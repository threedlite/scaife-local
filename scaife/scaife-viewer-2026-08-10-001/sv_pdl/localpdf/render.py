"""Typst, the typesetter: one subprocess per build, fonts from the mounted directory only."""
import os
import subprocess
import time

from django.conf import settings


class BuildError(Exception):
    pass


def compile(build_dir, timeout=None, main="edition.typ", out="out.pdf"):
    """Compile `main` in `build_dir` to `out` (the book: edition.typ -> out.pdf; the cover:
    cover.typ -> cover.pdf); returns the seconds taken."""
    cmd = [settings.PDF_TYPST_BIN, "compile", "--root", build_dir, "--font-path", settings.PDF_FONT_DIR, "--ignore-system-fonts"]
    if settings.PDF_STANDARD:
        cmd += ["--pdf-standard", settings.PDF_STANDARD]
    cmd += [main, out]
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=build_dir, capture_output=True, text=True, timeout=timeout or settings.PDF_BUILD_TIMEOUT)
    except FileNotFoundError:
        raise BuildError(f"typst not found at {settings.PDF_TYPST_BIN} (mount deps/typst/bin, see README 'PDF export')")
    except subprocess.TimeoutExpired:
        raise BuildError(f"typst did not finish within {timeout or settings.PDF_BUILD_TIMEOUT} s")
    if r.returncode != 0 or not os.path.exists(os.path.join(build_dir, out)):
        raise BuildError((r.stderr or r.stdout)[-2000:])
    return time.time() - t0
