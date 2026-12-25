"""`/library/pdf/<left>/with/<right>/` and `/library/pdf/<left>/`: the whole work as a
facing-page PDF (PDF-EXPORT-PLAN.md §5.1). Version-level URNs only. Cached, or built within
the request when the pair is small, the file is returned as a download; otherwise the build
starts in the background and a small waiting page reloads until the file exists.
`…/status/` says the same as JSON. Both answers change from one request to the next, so
they carry never-cache headers: the site-wide cache middleware would otherwise keep
serving the waiting page after the file exists (the PDF itself streams and is never
cached by it)."""
import os

from django.http import FileResponse, HttpResponse, JsonResponse
from django.views.decorators.cache import never_cache

from scaife_viewer.core import cts

from . import build, cache, document, impose

OUTPUTS = ("pages", "sheets")

WAITING = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Preparing the PDF</title>
<meta http-equiv="refresh" content="15">
<style>body{{font-family:'Noto Serif',Georgia,serif;max-width:36em;margin:4em auto;padding:0 1em;line-height:1.5}}
.err{{color:#a00}} small{{color:#666}}</style></head>
<body><h1>Preparing the PDF</h1>
<p>{what} is being typeset as a facing-page edition. This page reloads every 15 seconds and the download starts when the file is ready; the longest works take about a minute.</p>
{error}
<p><small>{detail}</small></p></body></html>"""


def _texts(left_urn, right_urn):
    try:
        left = document.text_for(left_urn)
        right = document.text_for(right_urn) if right_urn else None
    except ValueError as e:
        return None, None, HttpResponse(str(e), status=400, content_type="text/plain")
    except (cts.CollectionDoesNotExist, cts.InvalidURN) as e:
        return None, None, HttpResponse(str(e), status=404, content_type="text/plain")
    if right is not None and str(right.urn.upTo(cts.URN.WORK)) != str(left.urn.upTo(cts.URN.WORK)):
        return None, None, HttpResponse("the two editions must belong to the same work", status=400, content_type="text/plain")
    return left, right, None


def _what(left, right):
    author, work = document.names(left)
    s = f"{author}, {work}: {document.version_label(left)}"
    return s + (f" with {document.version_label(right)}" if right is not None else "")


@never_cache
def pdf(request, left_urn, right_urn=None):
    output = request.GET.get("output", "pages")
    if output not in OUTPUTS:
        return HttpResponse("output must be pages or sheets", status=400, content_type="text/plain")
    left, right, err = _texts(left_urn, right_urn)
    if err is not None:
        return err
    p = cache.paths(cache.key(left, right))
    if not os.path.exists(p["pdf"]):
        if cache.is_building(p):
            return _waiting(left, right, p)
        if build.synchronous(left, right):
            try:
                build.build(left, right)
            except Exception as e:
                return HttpResponse(f"the PDF could not be built: {e}", status=500, content_type="text/plain")
        else:
            build.start_background(left, right)
            return _waiting(left, right, p)
    if not os.path.exists(p["pdf"]):
        return _waiting(left, right, p)
    if output == "sheets" and not os.path.exists(p["sheets"]):
        impose.sheets(p["pdf"], p["sheets"])
    path = p["sheets"] if output == "sheets" else p["pdf"]
    cache.touch(p["pdf"])
    cache.touch(path)
    return FileResponse(open(path, "rb"), content_type="application/pdf", as_attachment=True, filename=document.file_name(left, right, output))


def _waiting(left, right, p):
    report = build.read_report(p)
    error = f'<p class="err">The last attempt failed: {report["error"]}</p>' if report.get("error") and not cache.is_building(p) else ""
    detail = f"{str(left.urn)}" + (f" · {str(right.urn)}" if right is not None else "")
    resp = HttpResponse(WAITING.format(what=_what(left, right), error=error, detail=detail), status=202, content_type="text/html")
    resp["Refresh"] = "15"
    return resp


@never_cache
def status(request, left_urn, right_urn=None):
    left, right, err = _texts(left_urn, right_urn)
    if err is not None:
        return JsonResponse({"state": "error", "reason": err.content.decode()}, status=err.status_code)
    p = cache.paths(cache.key(left, right))
    state = "ready" if os.path.exists(p["pdf"]) else "building" if cache.is_building(p) else "absent"
    return JsonResponse({"state": state, "left": str(left.urn), "right": str(right.urn) if right is not None else None,
                         "synchronous": build.synchronous(left, right), "report": build.read_report(p)})
