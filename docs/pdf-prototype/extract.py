"""Host-side prototype feeder for edition.typ: two TEI editions -> passages.json (PDF-EXPORT-PLAN.md §6 step 1).
Units are the deepest citation level both files share; a unit's text is its words. The app's markup.py
replaces this with the reader's rendering (editorial marks, heads, page breaks); this only feeds the layout.
    python3 -I extract.py SOURCE.xml TRANSLATION.xml OUT.json [BOOK]"""
import json, re, sys
from xml.etree import ElementTree as ET
NS = {"t": "http://www.tei-c.org/ns/1.0"}

def leaves(path):
    root = ET.parse(path).getroot(); out = {}
    subtypes = []
    def walk(div, pre, pre_sub=[]):
        for d in div.findall("t:div", NS):
            if d.get("type") != "textpart": continue
            ref = pre + [d.get("n")]
            kids = [k for k in d.findall("t:div", NS) if k.get("type") == "textpart"]
            if kids: walk(d, ref, pre_sub + [d.get("subtype")])
            else:
                heads = [re.sub(r"\s+", " ", "".join(h.itertext())).strip() for h in d.findall("t:head", NS)]
                for h in d.findall("t:head", NS): d.remove(h)
                out[tuple(ref)] = (re.sub(r"\s+", " ", "".join(d.itertext())).strip().split(), heads)
                if not subtypes: subtypes.extend(s or "" for s in pre_sub + [d.get("subtype")])
    body = root.find(".//t:body", NS); walk(body.find("t:div", NS), []); return root, out, subtypes

def header(root, subtypes=()):
    g = lambda xp: re.sub(r"\s+", " ", "".join(root.find(xp, NS).itertext())).strip() if root.find(xp, NS) is not None else ""
    return {"title": g(".//t:titleStmt/t:title"), "author": g(".//t:titleStmt/t:author"),
            "translator": g(".//t:titleStmt/t:editor"), "urn": g(".//t:publicationStmt/t:idno"),
            "licence": g(".//t:availability/t:licence"), "quality": g(".//t:notesStmt/t:note[@type='quality']"),
            "project": g(".//t:encodingDesc/t:projectDesc"), "lang": root.find(".//t:body/t:div", NS).get("{http://www.w3.org/XML/1998/namespace}lang", ""),
            "labels": [c.get("n") or (subtypes[i] if i < len(subtypes) else "") or "part" for i, c in enumerate(root.findall(".//t:refsDecl/t:cRefPattern", NS)[::-1])]}

def main(src, tgt, out, book=None):
    sroot, S, ssub = leaves(src); troot, T, tsub = leaves(tgt)
    depth = min(min(len(k) for k in S), min(len(k) for k in T))
    def trunc(U):
        o = {}
        for k, (w, h) in U.items():
            kk = k[:depth]; ww, hh = o.get(kk, ([], []))
            o[kk] = (ww + w, hh + h)
        return o
    S, T = trunc(S), trunc(T)
    refs = [k for k in S if k in T and (book is None or k[0] == book)]
    hs, ht = header(sroot, ssub), header(troot, tsub)
    units = []; prev_book = None
    for k in refs:
        units.append({"ref": ".".join(k), "path": list(k), "src": S[k][0], "tgt": T[k][0],
                      "heads_src": S[k][1], "heads_tgt": T[k][1], "book_start": k[0] != prev_book})
        prev_book = k[0]
    meta = {"title": ht["title"] or hs["title"], "author": hs["author"] or ht["author"], "src_lang": hs["lang"] or "grc", "tgt_lang": ht["lang"] or "eng",
            "src_label": hs["urn"].split(".")[-1] if hs["urn"] else "", "tgt_label": ht["urn"].split(".")[-1] if ht["urn"] else "",
            "src_urn": hs["urn"], "tgt_urn": ht["urn"], "translator": ht["translator"], "src_licence": hs["licence"], "tgt_licence": ht["licence"],
            "quality": ht["quality"], "project": ht["project"], "labels": hs["labels"][:depth], "generated": "2026-12-02"}
    json.dump({"meta": meta, "units": units}, open(out, "w"), ensure_ascii=False)
    print(f"{len(units)} units at depth {depth} ({'.'.join(meta['labels'])}); {sum(len(u['src']) for u in units):,} source words, {sum(len(u['tgt']) for u in units):,} translation words")

if __name__ == "__main__": main(*sys.argv[1:])
