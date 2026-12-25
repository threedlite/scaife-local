"""The front matter's fields from a TEI header (sv_pdl/localpdf/header.py), on an invented file."""
import os
import tempfile

from django.test import SimpleTestCase

from sv_pdl.localpdf import header

TEI = """<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader><fileDesc>
<titleStmt><title>On Nothing (development)</title><author>Nobody of Nowhere</author>
<editor role="translator">translate_kit 9.9 with model-a, model-b</editor><respStmt><persName>model-a</persName><resp>drafter</resp></respStmt></titleStmt>
<publicationStmt><idno type="urn">urn:cts:greekLit:tlg9999.tlg001.kit-eng1</idno><date when="2026-01-02">2026-01-02</date>
<availability><licence target="https://creativecommons.org/licenses/by-sa/4.0/">Available under CC BY-SA 4.0</licence></availability></publicationStmt>
<notesStmt><note type="quality">Quality, as judged by nobody: 3 open issues.</note><note type="quality-part" n="all"><measure type="x" quantity="1"/></note></notesStmt>
<sourceDesc><biblStruct><monogr><author>Nobody</author><title xml:lang="lat">Opera omnia</title><editor>E. Ditor</editor>
<imprint><publisher>Teubner</publisher><pubPlace>Leipzig</pubPlace><date>1859</date></imprint><biblScope unit="volume">2</biblScope></monogr></biblStruct>
<bibl type="digital-source">Greek text: canonical-greekLit, file x.xml, edition urn:cts:greekLit:tlg9999.tlg001.perseus-grc1, clone commit abc</bibl>
<bibl type="digital-source">Greek text: canonical-greekLit, file y.xml, edition urn:cts:greekLit:tlg9999.tlg001.perseus-grc2, clone commit abc</bibl></sourceDesc>
</fileDesc><encodingDesc><refsDecl n="CTS"><cRefPattern n="section" matchPattern="(\\w+).(\\w+)" replacementPattern="#xpath(x)"/><cRefPattern n="book" matchPattern="(\\w+)" replacementPattern="#xpath(y)"/></refsDecl>
<projectDesc><p>Machine translation by translate_kit 9.9.</p></projectDesc></encodingDesc></teiHeader>
<text><body><div n="urn:cts:greekLit:tlg9999.tlg001.kit-eng1" type="translation" xml:lang="eng">
<div type="textpart" subtype="book" n="1"><div type="textpart" subtype="section" n="1"><p>Words.</p></div></div></div></body></text></TEI>"""


class HeaderTests(SimpleTestCase):
    def test_fields(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "t.xml")
            with open(path, "w", encoding="utf-8") as f:
                f.write(TEI)
            h = header.read(path)
        self.assertEqual(h["title"], "On Nothing (development)")
        self.assertEqual(h["author"], "Nobody of Nowhere")
        self.assertEqual(h["translator"], "translate_kit 9.9 with model-a, model-b")
        self.assertEqual(h["licence"], "Available under CC BY-SA 4.0")
        self.assertEqual(h["quality"], "Quality, as judged by nobody: 3 open issues.")
        self.assertEqual(h["project"], "Machine translation by translate_kit 9.9.")
        self.assertEqual(h["source"], "Opera omnia, ed. E. Ditor, Teubner, Leipzig, 1859 (vol. 2)")
        self.assertEqual(h["source_urn"], "urn:cts:greekLit:tlg9999.tlg001.perseus-grc1")
        self.assertEqual(h["source_urns"], ["urn:cts:greekLit:tlg9999.tlg001.perseus-grc1", "urn:cts:greekLit:tlg9999.tlg001.perseus-grc2"])   # every edition file the translation was made from
        self.assertEqual(h["date"], "2026-01-02")
        self.assertEqual(h["lang"], "eng")
        self.assertEqual(h["subtypes"], ["book", "section"])

    def test_english_title_and_author_for_the_cover(self):
        """The cover and title page name the work and author in English: the translation header's
        `title`/`author` with `xml:lang="eng"` when the kit wrote them, else the corpus's English work
        title from `__cts__.xml` beside the edition, else the catalogue's labels (header.english_names)."""
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "t.xml")
            with open(path, "w", encoding="utf-8") as f:
                f.write(TEI.replace("<author>Nobody of Nowhere</author>",
                                    '<title xml:lang="eng">About Nothing</title><author>Nobody of Nowhere</author><author xml:lang="eng">Nobody of Nowhere (Eng.)</author>'))
            with open(os.path.join(d, "__cts__.xml"), "w", encoding="utf-8") as f:
                f.write('<ti:work xmlns:ti="http://chs.harvard.edu/xmlns/cts" urn="x"><ti:title xml:lang="lat">De nihilo</ti:title><ti:title xml:lang="eng">On Nothing</ti:title>'
                        '<ti:translation urn="y"><ti:label xml:lang="eng">3 works — kit translation</ti:label></ti:translation></ti:work>')
            h = header.read(path)
            self.assertEqual((h["title_en"], h["author_en"]), ("About Nothing", "Nobody of Nowhere (Eng.)"))
            self.assertEqual(header.work_title_en(path), "On Nothing")                       # the work's title, never a translation's label
            self.assertEqual(header.english_names(h, "On Nothing", ("De nihilo", "Nobody")), ("About Nothing", "Nobody of Nowhere (Eng.)"))
            self.assertEqual(header.english_names({"title_en": "", "author_en": ""}, "On Nothing", ("De nihilo", "Nobody")), ("On Nothing", "Nobody"))
            self.assertEqual(header.english_names({"title_en": "", "author_en": ""}, "", ("De nihilo", "Nobody")), ("De nihilo", "Nobody"))
            self.assertEqual(header.english_names(None, "", ("De nihilo", "Nobody")), ("De nihilo", "Nobody"))
            os.remove(os.path.join(d, "__cts__.xml"))
            self.assertEqual(header.work_title_en(path), "")
