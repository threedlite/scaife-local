"""What the front matter says, read from an edition's TEI header with lxml (the resolver
holds the file's path in `text.metadata.path`). Nothing here is invented: a field the
header does not give is empty and the template leaves its line out."""
import os
import re

from lxml import etree

NS = {"t": "http://www.tei-c.org/ns/1.0"}
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


def _text(node):
    return " ".join("".join(node.itertext()).split()) if node is not None else ""


CTS = {"ti": "http://chs.harvard.edu/xmlns/cts"}


def work_title_en(path):
    """The work's English title from the `__cts__.xml` beside an edition's file (`ti:work/ti:title
    xml:lang="eng"`): what the corpus itself calls the work in English; empty when it gives none."""
    try:
        root = etree.parse(os.path.join(os.path.dirname(path), "__cts__.xml")).getroot()
    except (OSError, etree.XMLSyntaxError):
        return ""
    for t in root.iter("{http://chs.harvard.edu/xmlns/cts}title"):
        if t.get(XML_LANG) == "eng" and t.getparent().tag == "{http://chs.harvard.edu/xmlns/cts}work" and _text(t):
            return _text(t)
    return ""


def english_names(hr, cts_title, fallback):
    """(title, author) in English for the cover and title page: the translation's header when it
    names them (`title`/`author` with `xml:lang="eng"`, the translate_kit's rendering of the work's
    title and the author's name), else the corpus's English work title with the header's author, else
    `fallback` (the catalogue's labels, often Latin). The kit's batch placeholder ("3 works …") is
    never a title."""
    title, author = fallback
    if hr:
        if hr.get("title_en"):
            title = hr["title_en"]
        elif cts_title:
            title = cts_title
        if hr.get("author_en"):
            author = hr["author_en"]
    elif cts_title:
        title = cts_title
    return title, author


def read(path):
    root = etree.parse(path).getroot()
    f = lambda xp: _text(root.find(xp, NS))
    editors = root.findall(".//t:titleStmt/t:editor", NS)
    translator = next((_text(e) for e in editors if e.get("role") == "translator"), "") or "; ".join(_text(e) for e in editors)
    monogr = root.find(".//t:sourceDesc//t:monogr", NS)
    source = ""
    if monogr is not None:
        g = lambda xp: _text(monogr.find(xp, NS))
        parts = [g("t:title"), ("ed. " + g("t:editor")) if g("t:editor") else "", ", ".join(p for p in (g("t:imprint/t:publisher"), g("t:imprint/t:pubPlace"), g("t:imprint/t:date")) if p)]
        source = ", ".join(p for p in parts if p)
        if g("t:biblScope"):
            source += f" (vol. {g('t:biblScope')})"
    # the edition(s) the translation was made from, in the header's order: a work whose source text the
    # repository keeps in several edition files (one per range of books) names each of them
    source_urns = []
    for b in root.findall(".//t:sourceDesc/t:bibl[@type='digital-source']", NS):
        m = re.search(r"urn:cts:\S+?(?=[,\s]|$)", _text(b))
        if m and m.group(0) not in source_urns: source_urns.append(m.group(0))
    body_div = root.find(".//t:body/t:div", NS)
    subtypes = []
    d = body_div
    while d is not None:
        d = next((c for c in d.findall("t:div", NS) if c.get("type") == "textpart"), None)
        if d is not None:
            subtypes.append(d.get("subtype") or "")
    en = lambda xp: next((_text(e) for e in root.findall(xp, NS) if e.get(XML_LANG) == "eng" and _text(e)), "")
    return {
        "title": f(".//t:titleStmt/t:title"),
        "author": f(".//t:titleStmt/t:author"),
        "title_en": en(".//t:titleStmt/t:title"),
        "author_en": en(".//t:titleStmt/t:author"),
        "translator": translator,
        "licence": f(".//t:availability/t:licence") or f(".//t:availability"),
        "quality": f(".//t:notesStmt/t:note[@type='quality']"),
        "project": f(".//t:encodingDesc/t:projectDesc"),
        "source": source,
        "source_urn": source_urns[0] if source_urns else "",
        "source_urns": source_urns,
        "date": (root.find(".//t:publicationStmt/t:date", NS).get("when") if root.find(".//t:publicationStmt/t:date", NS) is not None else "") or f(".//t:publicationStmt/t:date"),
        "lang": (body_div.get(XML_LANG) if body_div is not None else "") or "",
        "subtypes": subtypes,
    }
