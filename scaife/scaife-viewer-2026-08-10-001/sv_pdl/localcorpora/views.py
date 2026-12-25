"""`/corpora/`: which corpus set the front door serves, and the toggle to the other (README "Corpus
sets"). Both sets run all the time, each in its own viewer container (this one serves the set its
ATLAS directory names); port 8000 is a front door (nginx) that forwards to one of them, named in the
shared folder's `served` file (SCAIFE_SWITCH_DIR, default /sv-data/switch; `available` lists the sets
that run, `generation` counts the switches). A container cannot move the front door, so the page writes
a request into that folder and the host's switch agent (scripts/switch-agent.sh, started by bootstrap.sh)
runs scripts/switch-corpora.sh for it, writing its status beside the request. `/corpora/status/`
reports it all as JSON and the page polls it until the requested set is served (about a second).
`/library/json/info` is served from here too: its api_version rises with the generation, so the
reader drops the library list it cached in the browser when the set changes. SCAIFE_CORPORA_SWITCH=off
makes the page read-only (a shared deployment). Never cached: every answer changes."""
import os
import time

from django.conf import settings
from django.http import HttpResponse, HttpResponseForbidden, HttpResponseBadRequest, HttpResponseRedirect, JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

SETS = {
    "clones": {"name": "Perseus, First1K and PTA (live clones)",
               "what": "canonical-greekLit, First1KGreek and pta_data as cloned today, with the kit's translations made from them: the set the Perseus queue translates into."},
    "oga": {"name": "OGA snapshot",
            "what": "the 2024 Opera Graeca Adnotata snapshot of the same three corpora, with the kit's translations made from it: the set the OGA queue translates into."},
}
HEARTBEAT_STALE_S = 60          # the agent touches its heartbeat every 5 s; a minute without one means no agent runs


def served_set():
    """The set this container serves, from its ATLAS directory: `atlas` is the clones, `atlas-<set>` the other."""
    base = os.path.basename(str(getattr(settings, "SV_ATLAS_DATA_DIR", "atlas")).rstrip("/"))
    return base[len("atlas-"):] if base.startswith("atlas-") else "clones"


def switch_dir():
    return os.environ.get("SCAIFE_SWITCH_DIR", "/sv-data/switch")


def _word(name):
    """The first word of a file in the switch folder, or ''."""
    try:
        return open(os.path.join(switch_dir(), name), encoding="utf-8").read().split()[0]
    except (OSError, IndexError):
        return ""


def front_set():
    """The set the front door (port 8000) serves: the switch folder's `served` file; this container's own set
    when the file is missing (a stack without the front door)."""
    w = _word("served")
    return w if w in SETS else served_set()


def available_sets():
    """The sets whose viewers run (the switch folder's `available` file, written by bootstrap.sh); without
    the file, every set (the switch script checks the viewer itself and the agent reports a failure)."""
    try:
        words = open(os.path.join(switch_dir(), "available"), encoding="utf-8").read().split()
    except OSError:
        return list(SETS)
    found = [s for s in SETS if s in words]
    return found or list(SETS)


def generation():
    """How many switches the front door has made (the switch folder's `generation` file), 0 without it."""
    w = _word("generation")
    return int(w) if w.isdigit() else 0


def switching_enabled():
    return os.environ.get("SCAIFE_CORPORA_SWITCH", "on").lower() not in ("off", "0", "no", "false")


def read_request(d):
    """The pending request as (set, serial), or (None, 0)."""
    try:
        parts = open(os.path.join(d, "request"), encoding="utf-8").read().split()
        return parts[0], int(parts[1])
    except (OSError, IndexError, ValueError):
        return None, 0


def read_status(d):
    """The agent's status file as a dict (state, set, serial, message, time), empty when none."""
    try:
        lines = open(os.path.join(d, "status"), encoding="utf-8").read().splitlines()
    except OSError:
        return {}
    return dict(l.split("=", 1) for l in lines if "=" in l)


def agent_alive(d):
    try:
        return time.time() - os.path.getmtime(os.path.join(d, "heartbeat")) < HEARTBEAT_STALE_S
    except OSError:
        return False


def state():
    d = switch_dir()
    req_set, serial = read_request(d)
    status = read_status(d)
    served, front, available = served_set(), front_set(), available_sets()
    pending = req_set is not None and str(serial) != str(status.get("serial", "")) or status.get("state") == "switching"
    other = next((s for s in available if s != front), None)
    return {"served": served, "served_name": SETS.get(served, {}).get("name", served), "sets": SETS,
            "front": front, "front_name": SETS.get(front, {}).get("name", front), "direct": served != front,
            "available": available, "generation": generation(),
            "request": {"set": req_set, "serial": serial}, "status": status, "pending": bool(pending),
            "agent_alive": agent_alive(d), "enabled": switching_enabled(),
            "other": other, "other_name": SETS[other]["name"] if other else None}


@never_cache
def corpora(request):
    return render(request, "corpora.html", state())


@never_cache
def status(request):
    return JsonResponse(state())


@never_cache
def library_info(request):
    """`/library/json/info` in place of scaife_viewer.core's: the reader keeps the library list in the browser
    while the server's api_version is not above the one it stored, so the version rises with every switch of
    the front door and the list is fetched again from the set now served."""
    return JsonResponse({"api_version": settings.LIBRARY_VIEW_API_VERSION + generation()})


@never_cache
@require_POST
def switch(request):
    if not switching_enabled():
        return HttpResponseForbidden("switching corpus sets is off on this viewer (SCAIFE_CORPORA_SWITCH=off)")
    target = request.POST.get("set", "")
    if target not in SETS:
        return HttpResponseBadRequest(f"no such corpus set: {target!r}")
    if target not in available_sets():
        return HttpResponseBadRequest(f"the {target} set's viewer is not running on this machine")
    if target == front_set():
        return HttpResponseRedirect(reverse("corpora"))
    d = switch_dir()
    # a serial above every one the folder knows: the last request's, the agent's `handled` and its status's,
    # so a request file that was removed does not start again below what the agent has already handled
    _, serial = read_request(d)
    handled = _word("handled")
    serial = max(serial, int(handled) if handled.isdigit() else 0, int(read_status(d).get("serial") or 0))
    tmp = os.path.join(d, "request.tmp")
    try:
        os.makedirs(d, exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(f"{target} {serial + 1}\n")
        os.replace(tmp, os.path.join(d, "request"))
    except OSError as e:
        return HttpResponse(f"the switch folder {d} is not writable by the viewer ({e.strerror}); on the host: "
                            "chmod a+rwx sv-data/switch (bootstrap.sh does this at the next start)", status=503, content_type="text/plain")
    return HttpResponseRedirect(reverse("corpora"))
