"""Built PDFs on the writable volume. The key names the two editions, their files' size and
modification time (a re-export makes the old PDF stale by itself), the template version
and the page size. Least-recently-served files go first when the directory exceeds
PDF_CACHE_MAX_MB; a `.building` marker older than PDF_BUILD_TIMEOUT is treated as absent.
Several builders may share the volume (the viewer and backlog containers): eviction never touches a
build in progress or a file younger than the timeout, and a file another builder's eviction takes
between the listing and its turn is passed over, never an error."""
import hashlib
import os
import socket
import time

from django.conf import settings

from .document import TEMPLATE_VERSION


def _sig(path):
    st = os.stat(path)
    return f"{path}:{st.st_mtime_ns}:{st.st_size}"


def key(left, right=None, page=None):
    parts = [str(left.urn), _sig(left.metadata.path)]
    if right is not None:
        parts += [str(right.urn), _sig(right.metadata.path)]
    parts += [TEMPLATE_VERSION, page or settings.PDF_PAGE]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:24]


def paths(k, volume=None):
    """The files of one build: the book, its sheets, cover, report and building marker; with `volume`,
    that volume's book and cover (`<key>.vol<n>.pdf`, `<key>.vol<n>.cover.pdf`)."""
    d = settings.PDF_CACHE_DIR
    v = f".vol{volume}" if volume else ""
    return {"pdf": os.path.join(d, f"{k}{v}.pdf"), "sheets": os.path.join(d, f"{k}.sheets.pdf"),
            "cover": os.path.join(d, f"{k}{v}.cover.pdf"),
            "report": os.path.join(d, f"{k}.json"), "building": os.path.join(d, f"{k}.building")}


def is_building(p):
    """A marker younger than PDF_BUILD_TIMEOUT whose writer (its pid, on this host) is still alive.
    A container restart kills a build thread without a `finally`, so a marker whose pid is gone is
    stale at once, not after the timeout. A marker written on another host (a second container
    building the backlog against the same volume, `pid@host`) is trusted for the timeout: its pids
    cannot be seen from here."""
    try:
        if time.time() - os.stat(p["building"]).st_mtime >= settings.PDF_BUILD_TIMEOUT:
            return False
        with open(p["building"]) as f:
            pid, _, host = f.read().strip().partition("@")
    except FileNotFoundError:
        return False
    if pid.isdigit() and host in ("", socket.gethostname()):
        try:
            os.kill(int(pid), 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            pass
    return True


def claim(p):
    """Create the marker atomically; False when another build holds it."""
    os.makedirs(settings.PDF_CACHE_DIR, exist_ok=True)
    try:
        fd = os.open(p["building"], os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        if is_building(p):
            return False
        os.remove(p["building"])
        fd = os.open(p["building"], os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.write(fd, f"{os.getpid()}@{socket.gethostname()}".encode())
    os.close(fd)
    return True


def release(p):
    try:
        os.remove(p["building"])
    except FileNotFoundError:
        pass


def touch(path):
    try:
        os.utime(path, None)
    except FileNotFoundError:
        pass


def _stat(path):
    try:
        return os.stat(path)
    except FileNotFoundError:          # another builder's eviction took it since the listing
        return None


def clear(k):
    """Every file of one build (book, sheets, cover, report, volumes and their covers) removed:
    a build whose report is a failed build's is cleared before it is built again."""
    d = settings.PDF_CACHE_DIR
    for n in os.listdir(d):
        if n == f"{k}.json" or (n.startswith(f"{k}.") and n.endswith(".pdf")):
            try:
                os.remove(os.path.join(d, n))
            except FileNotFoundError:
                pass


def evict(max_mb=None, min_age=None):
    """Remove the least recently served builds (a build's book with its sheets, cover, volumes and
    report: every file named by its key) until the cache is under the cap; returns the names removed.
    A build served or made within `min_age` seconds (PDF_BUILD_TIMEOUT) is never removed, nor any
    single file that young, nor a build whose building marker stands: a collector copies a book out
    right after its build, a second builder may be setting the same key again, and a second builder's
    eviction must not take their files. A file gone since the listing (taken by another builder's
    eviction) is passed over."""
    d = settings.PDF_CACHE_DIR
    cap = (max_mb if max_mb is not None else settings.PDF_CACHE_MAX_MB) * 1024 * 1024
    young = time.time() - (min_age if min_age is not None else settings.PDF_BUILD_TIMEOUT)
    try:
        names = [n for n in os.listdir(d) if n.endswith(".pdf")]
    except FileNotFoundError:
        return []
    groups, sizes, times = {}, {}, {}
    for n in names:
        st = _stat(os.path.join(d, n))
        if st is None:
            continue
        groups.setdefault(n.split(".")[0], []).append(n)
        sizes[n], times[n] = st.st_size, st.st_mtime
    served = sorted((max(times[n] for n in ns), k) for k, ns in groups.items())
    total = sum(sizes.values())
    removed = []
    for t, k in served:
        if total <= cap:
            break
        if t > young or os.path.exists(os.path.join(d, f"{k}.building")):
            continue
        for n in sorted(groups[k]) + [f"{k}.json"]:
            path = os.path.join(d, n)
            st = _stat(path)
            if st is None or st.st_mtime > young:
                continue
            try:
                os.remove(path)
            except FileNotFoundError:
                continue
            if n.endswith(".pdf"):
                total -= sizes.get(n, 0)
                removed.append(n)
    return removed
