import os
import tempfile
from types import SimpleNamespace
"""From the reader's HTML to words (sv_pdl/localpdf/markup.py), on invented markup shaped
like sv_pdl/tei.xsl's output."""
from django.test import SimpleTestCase

from lxml import etree

from sv_pdl.localpdf import markup

HTML = (
    '<text-part class="book" reference="1"><div class="head">On the first things</div>'
    '<text-part class="chapter leaf o" reference="1.1"><p><t t="w" w="Alpha">Alpha</t> <t t="w">beta</t><t t="p">,</t> '
    '<span class="supplied">[gamma]</span> <span class="gap">⋯</span> <div class="pb">p.3</div>'
    '<a class="note" v-popover:bottom="{content: `Cobet: &lt;em&gt;delta&lt;/em&gt; for\n alpha`, trigger: \'click\'}">[*]</a> <t t="w">delta</t><div class="milestone">5</div></p></text-part>'
    '<text-part class="chapter leaf o" reference="1.2"><div class="head">Second</div><p><t t="w">Eps</t> <t t="w">zeta</t></p>'
    '<a class="note" v-popover:bottom="{content: `Uncertain passage.`, trigger: \'click\'}">[*]</a></text-part>'
    '</text-part>'
    '<text-part class="book" reference="2"><text-part class="chapter leaf o" reference="2.1"><p><t t="w">Eta</t></p></text-part></text-part>'
)
# a prose section quoting one verse line: the stylesheet gives the section no `leaf` class and the line no reference
PROSE_WITH_VERSE = (
    '<text-part class="section" reference="1249"><div class="milestone">1249a</div><p><t t="w">Theta</t> <t t="w">iota</t></p>'
    '<text-part class=" leaf o"><t t="w">kappa</t> <t t="w">lambda</t></text-part><p><t t="w">mu</t></p></text-part>'
)
# a verse drama: the speaker set before the line it opens, a label and a line break inside a line of the translation
DRAMA = (
    '<div class="speak"><span class="speaker"><t t="w">Χάρων</t></span>'
    '<text-part class=" leaf o" reference="200"><t t="w">οὔκουν</t> <t t="w">καθεδεῖ</t></text-part></div>'
    '<div class="speak"><span class="speaker"><t t="w">ΔΙ.</t></span><text-part class=" leaf o" reference="201"><t t="w">ἰδού</t></text-part>'
    '<text-part class=" leaf o" reference="202"><t t="w">ὦ</t></text-part></div>'
    '<text-part class=" leaf o" reference="203"><t t="w">Χάρων</t><t t="p">:</t><br><t t="w">is</t> <t t="w">it</t><br></text-part>'
    '<text-part class=" leaf o" reference="204"><span class="speaker">Nu</span> <t t="w">xi</t></text-part>'
    '<text-part class=" leaf o" reference="205" corresp="urn:cts:greekLit:tlg0019.tlg009.perseus-grc2:205 urn:cts:greekLit:tlg0019.tlg009.perseus-grc2:206"><t t="w">omicron</t></text-part>'
)

# a passage the editor struck out whole, one struck out in part, one without words (a hidden placeholder line)
DELETED = (
    '<text-part class=" leaf o" reference="3.1"><p><span class="del">{<t t="w">rho</t> <t t="w">sigma</t>}</span></p></text-part>'
    '<text-part class=" leaf o" reference="3.2"><p><t t="w">tau</t> <span class="del">{<t t="w">upsilon</t>}</span></p></text-part>'
    '<text-part class=" leaf o" reference="3.3"></text-part>'
)

# a poem whose lines inside a speech the scheme does not cite: the Greek (every line referenced by the
# stylesheet, the speaker outside the lines) and the kit's English (the lines after 8.1 served under the poem)
POEM_GREEK = (
    '<text-part class="poem" reference="8"><div class="head">Eight</div>'
    '<text-part class=" leaf o" reference="8.1"><t t="w">alpha</t></text-part>'
    '<div class="speak"><span class="speaker"><t t="w">Daphnis</t></span><div class="lg">'
    '<text-part class=" leaf o" reference="8.2"><t t="w">beta</t></text-part>'
    '<text-part class=" leaf o" reference="8.3"><t t="w">gamma</t></text-part></div></div></text-part>'
)
POEM_ENGLISH = (
    '<text-part class="poem" reference="8"><div class="head">Eight</div>'
    '<text-part class=" leaf o" reference="8.1"><t t="w">alpha</t></text-part>'
    '<div class="lg"><text-part class=" leaf o"><t t="w">Daphnis</t><t t="p">:</t></text-part>'
    '<text-part class=" leaf o"><t t="w">beta</t></text-part><text-part class=" leaf o"><t t="w">gamma</t></text-part></div></text-part>'
    '<text-part class="poem" reference="9"><div class="lg"><text-part class=" leaf o"><t t="w">delta</t></text-part></div></text-part>'
)


class MarkupTests(SimpleTestCase):
    def test_words_marks_heads_page_breaks_and_notes(self):
        leaves = markup.leaves(HTML)
        self.assertEqual(sorted(leaves), ["1.1", "1.2", "2.1"])
        self.assertEqual(leaves["1.1"]["words"], ["Alpha", "beta,", "[gamma]", "⋯" + markup.NOTE_MARK + "0" + markup.NOTE_MARK, "delta"])   # the note's mark on the word before it
        self.assertEqual(leaves["1.1"]["heads"], ["On the first things"])      # the book's head goes to its first leaf
        self.assertEqual(leaves["1.1"]["pbs"], ["p.3"])
        self.assertEqual(leaves["1.1"]["notes"], ["Cobet: delta for alpha"])          # the popover's text, its markup gone
        self.assertEqual(leaves["1.2"]["notes"], ["Uncertain passage."])
        self.assertEqual(leaves["1.2"]["words"], ["Eps", "zeta" + markup.NOTE_MARK + "0" + markup.NOTE_MARK])   # a note after the paragraph marks its last word
        self.assertEqual(leaves["1.2"]["heads"], ["Second"])
        self.assertEqual(leaves["2.1"], {"words": ["Eta"], "heads": [], "pbs": [], "notes": [], "covers": [], "owed": True})

    def test_a_rendering_without_referenced_parts_is_one_passage(self):
        """A scheme citing `seg` elements inside one paragraph (First1K's Diogenes Laertius excerpts): the stylesheet
        renders no referenced part, so the whole text is the passage "" and every leaf folds up to it (align.ascend)."""
        leaves = markup.leaves('<div class="head">Title</div><p><t t="w">Alpha</t> <t t="w">beta</t></p><p><t t="w">gamma</t></p>')
        self.assertEqual(list(leaves), [""])
        self.assertEqual((leaves[""]["words"], leaves[""]["heads"]), (["Alpha", "beta", "gamma"], ["Title"]))   # paragraphs run on, as in a passage
        self.assertEqual(markup.leaves(""), {"": {"words": [], "heads": [], "pbs": [], "notes": [], "covers": [], "owed": False}})

    def test_a_divisions_own_text_outside_its_cited_parts_is_a_passage_of_its_own(self):
        L = markup.LINE_MARK
        greek = markup.leaves(POEM_GREEK)
        self.assertEqual(list(greek), ["8.1", "8.2", "8.3"])                                 # every line the stylesheet references; no remainder
        self.assertEqual(greek["8.2"]["words"], ["Daphnis:", L, "beta"])                      # the speaker outside the lines labels the next
        self.assertEqual(greek["8.1"]["heads"], ["Eight"])
        english = markup.leaves(POEM_ENGLISH)
        self.assertEqual(list(english), ["8.1", "8", "9"])                                   # the remainder where its first word stands
        self.assertEqual(english["8"]["words"], ["Daphnis:", L, "beta", L, "gamma"])          # one line per uncited line
        self.assertEqual((english["8"]["heads"], english["8.1"]["heads"]), ([], ["Eight"]))  # the head once, on the first passage
        self.assertEqual(english["9"]["words"], ["delta"])                                   # a poem with no cited line is a passage already
        self.assertTrue(english["8"]["owed"])
        # an unnumbered line among the cited ones (an exclamation the editor did not count) goes under the line before
        # it; the speakers before the cited lines label those lines
        html = ('<text-part class="poem" reference="8"><div class="speak"><span class="speaker"><t t="w">A</t></span>'
                '<text-part class=" leaf o" reference="8.1"><t t="w">alpha</t></text-part>'
                '<text-part class=" leaf o"><t t="w">oh</t></text-part>'
                '<text-part class=" leaf o" reference="8.2"><t t="w">beta</t></text-part></div>'
                '<div class="speak"><span class="speaker"><t t="w">B</t></span>'
                '<text-part class=" leaf o" reference="8.3"><t t="w">gamma</t></text-part></div></text-part>')
        leaves = markup.leaves(html)
        self.assertEqual(list(leaves), ["8.1", "8.2", "8.3"])                                 # the uncounted line is set under the line before it
        self.assertEqual([leaves[r]["words"] for r in leaves], [["A:", L, "alpha", L, "oh"], ["beta"], ["B:", L, "gamma"]])
        html = ('<text-part class="poem" reference="8"><div class="speak"><span class="speaker"><t t="w">A</t></span>'
                '<text-part class=" leaf o"><t t="w">oh</t></text-part>'
                '<text-part class=" leaf o" reference="8.1"><t t="w">alpha</t></text-part></div></text-part>')
        leaves = markup.leaves(html)                                                            # opening its group: with the first counted line after it
        self.assertEqual([(r, leaves[r]["words"]) for r in leaves], [("8.1", ["A:", L, "oh", L, "alpha"])])

    def test_a_passage_struck_out_whole_or_without_words_owes_no_counterpart(self):
        leaves = markup.leaves(DELETED)
        self.assertEqual(leaves["3.1"]["words"], ["{rho", "sigma}"])                       # set as the reader shows it
        self.assertEqual([leaves[r]["owed"] for r in ("3.1", "3.2", "3.3")], [False, True, False])
        self.assertEqual(leaves["3.3"]["words"], [])
        self.assertFalse(markup.unit_words(["3.1", "3.3"], leaves, False)["owed"])
        self.assertTrue(markup.unit_words(["3.1", "3.2"], leaves, False)["owed"])          # one word outside a del in the unit is enough
        self.assertEqual(markup.count([markup.NONE_MARK]), 0)

    def test_a_referenced_part_with_no_referenced_part_inside_is_a_passage_whatever_its_class(self):
        leaves = markup.leaves(PROSE_WITH_VERSE)
        self.assertEqual(list(leaves), ["1249"])
        L = markup.LINE_MARK
        self.assertEqual(leaves["1249"]["words"], ["Theta", "iota", L, "kappa", "lambda", L, "mu"])   # the quoted verse line on its own line
        self.assertEqual(markup.leaves(HTML)["1.1"]["heads"], ["On the first things"])       # a division is still known by the parts inside it

    def test_speaker_labels_and_line_breaks_are_kept(self):
        L = markup.LINE_MARK
        leaves = markup.leaves(DRAMA)
        self.assertEqual(leaves["200"]["words"], ["Χάρων:", L, "οὔκουν", "καθεδεῖ"])   # the speaker before the line labels it
        self.assertEqual(leaves["201"]["words"], ["ΔΙ:", L, "ἰδού"])                    # a trailing full stop becomes the colon
        self.assertEqual(leaves["202"]["words"], ["ὦ"])                                  # the speech's second line carries no label
        self.assertEqual(leaves["203"]["words"], ["Χάρων:", L, "is", "it"])              # a break inside the line; a trailing one dropped
        self.assertEqual(leaves["204"]["words"], ["Nu:", L, "xi"])                       # a label inside the passage
        self.assertEqual(leaves["205"]["covers"], ["205", "206"])                         # the passages its corresp names
        self.assertEqual(leaves["204"]["covers"], [])
        self.assertEqual(markup.count(leaves["203"]["words"]), 3)
        self.assertEqual(markup.unit_words(["200", "202"], leaves, False)["words"], ["Χάρων:", L, "οὔκουν", "καθεδεῖ", "ὦ"])
        self.assertEqual(markup.unit_words(["200", "202"], leaves, False, lines=True)["words"], ["Χάρων:", L, "οὔκουν", "καθεδεῖ", L, "ὦ"])   # a folded unit: one line per leaf

    def test_unit_words_join_leaves_and_set_child_numbers_inline_on_the_deeper_side(self):
        leaves = markup.leaves(HTML)
        flat = markup.unit_words(["1.1", "1.2"], leaves, False)
        self.assertEqual(flat["words"], ["Alpha", "beta,", "[gamma]", "⋯" + markup.NOTE_MARK + "0" + markup.NOTE_MARK, "delta", "Eps", "zeta" + markup.NOTE_MARK + "1" + markup.NOTE_MARK])
        self.assertEqual(flat["notes"], ["Cobet: delta for alpha", "Uncertain passage."])    # the second leaf's note renumbered to the unit
        self.assertEqual(flat["heads"], ["On the first things", "Second"])
        deep = markup.unit_words(["1.1", "1.2"], leaves, True)
        self.assertEqual(deep["words"][0], markup.CHILD_MARK + "1")
        self.assertEqual(deep["words"][6], markup.CHILD_MARK + "2")
        self.assertEqual(markup.unit_words(["9.9"], leaves, False)["words"], [])   # a leaf the rendering lacks is skipped, never invented

    def test_a_large_edition_is_rendered_in_linear_time(self):
        # a scan of the document per passage would take minutes here; a single pass takes well under a second
        import time
        n = 6000
        html = "".join(
            f'<text-part class="o" reference="{b}">' + "".join(
                f'<span class="speaker">S{b}</span><text-part class="leaf o" reference="{b}.{i}"><t t="w">w{i}</t></text-part>'
                + ('<text-part class="leaf o"><t t="w">extra</t></text-part>' if i % 50 == 0 else "")
                for i in range(1, n // 3 + 1)) + "</text-part>"
            for b in (1, 2, 3))
        t0 = time.monotonic()
        out = markup.leaves(html)
        self.assertLess(time.monotonic() - t0, 10)
        self.assertEqual(len(out), n)
        self.assertEqual(out["2.50"]["words"], ["S2:", markup.LINE_MARK, "w50", markup.LINE_MARK, "extra"])

    def test_a_passage_with_no_word_in_the_editions_script_owes_no_counterpart(self):
        # a Greek edition: the editor's Latin source reference, lacuna note, preface or dots for lost letters owe nothing;
        # one Greek word outside a del does; without a script given, any letter counts (the English side)
        html = (
            '<text-part class="leaf o" reference="1"><t t="w">=</t> <t t="w">Stob.</t> <t t="w">(C)</t> <t t="w">4.</t> <t t="w">7.</t></text-part>'
            '<text-part class="leaf o" reference="2"><t t="w">[desunt</t> <t t="w">versus</t> <t t="w">tres]</t></text-part>'
            '<text-part class="leaf o" reference="3"><t t="w">o[.</t> <t t="w">.</t> <t t="w">.]</t></text-part>'
            '<text-part class="leaf o" reference="4"><t t="w">cf.</t> <t t="w">\u03bb\u03cc\u03b3\u03bf\u03c2</t></text-part>'
            '<text-part class="leaf o" reference="5"><span class="del"><t t="w">\u03bb\u03cc\u03b3\u03bf\u03c2</t></span> <t t="w">del.</t></text-part>')
        greek = markup.leaves(html, markup.GREEK)
        self.assertEqual([greek[r]["owed"] for r in "12345"], [False, False, False, True, False])
        self.assertEqual(greek["1"]["words"], ["=", "Stob.", "(C)", "4.", "7."])                  # the words are still set
        self.assertEqual([markup.leaves(html)[r]["owed"] for r in "12345"], [True, True, True, True, True])
        tei = etree.fromstring('<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader><profileDesc><langUsage><language ident="grc"/><language ident="lat"/></langUsage></profileDesc></teiHeader>'
                               '<text><body><div type="edition" n="x"/></body></text></TEI>')
        self.assertEqual(markup.edition_language(etree.ElementTree(tei)), "grc")                # the header's first language
        self.assertIs(markup.edition_script("grc"), markup.GREEK); self.assertIs(markup.edition_script("lat"), markup.ANY_LETTER)
        tei.find(".//{http://www.tei-c.org/ns/1.0}div").set("{http://www.w3.org/XML/1998/namespace}lang", "lat")
        self.assertEqual(markup.edition_language(etree.ElementTree(tei)), "lat")                # the edition division's own language first
        # tagged as another language (a Latin preface section, a foreign span): nothing owed even with Greek quoted inside;
        # the editor's paragraph in another script (ten or more such words, four times the Greek ones) owes nothing either
        G = "<t t='w'>\u03bb\u03cc\u03b3\u03bf\u03c2</t>"
        html = (f'<text-part class="leaf o" reference="1" lang="lat"><t t="w">In</t> <t t="w">codice</t> {G} {G}</text-part>'
                f'<text-part class="leaf o" reference="2"><span class="foreign" lang="lat"><t t="w">cf.</t> {G}</span></text-part>'
                f'<text-part class="leaf o" reference="3"><span class="foreign" lang="grc">{G}</span></text-part>'
                f'<text-part class="leaf o" reference="4">' + " ".join(f'<t t="w">verbum{i}</t>' for i in range(10)) + f" {G} {G}</text-part>"
                f'<text-part class="leaf o" reference="5">' + " ".join(f'<t t="w">verbum{i}</t>' for i in range(10)) + f" {G} {G} {G}</text-part>")
        tagged = markup.leaves(html, markup.GREEK, "grc")
        self.assertEqual([tagged[r]["owed"] for r in "12345"], [False, False, True, False, True])
        self.assertEqual([markup.leaves(html, markup.GREEK)[r]["owed"] for r in "123"], [True, True, True])   # no edition language known: tags are not read

    def test_a_block_holding_only_a_title_is_a_heading(self):
        # the stylesheet: a p or ab whose whole text is its title is a head (the kit reads it as a heading);
        # a p with a title and more text stays a text block; the head then goes to the division's first passage
        from scaife_viewer.core.cts.passage import TEIRenderer
        tei = etree.fromstring(
            '<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><div type="edition" n="urn:x">'
            '<div type="textpart" subtype="section" n="2"><ab><title>TITULUS.</title></ab>'
            '<div type="textpart" subtype="paragraph" n="1"><p><title>Alpha</title> beta gamma.</p></div>'
            '<div type="textpart" subtype="paragraph" n="2"><p>\u03bb\u03cc\u03b3\u03bf\u03c2.</p></div></div>'
            '<div type="textpart" subtype="section" n="praef" xml:lang="lat"><p>In codice <foreign xml:lang="grc">\u03bb\u03cc\u03b3\u03bf\u03c2</foreign> legitur.</p></div>'
            '</div></body></text></TEI>')
        html = TEIRenderer(etree.ElementTree(tei)).render()
        self.assertEqual(html.count('class="head"'), 1)                 # the stylesheet tokenises the words, so the text is checked through leaves
        self.assertIn('lang="lat"', html); self.assertIn('class="foreign" lang="grc"', html)   # the language tags reach the HTML
        self.assertFalse(markup.leaves(html, markup.GREEK, "grc")["praef"]["owed"])            # a Latin section with a Greek word quoted: not owed
        leaves = markup.leaves(html, markup.GREEK)
        self.assertNotIn("2", leaves)                                   # no remainder: the title is a head, not the division's own text
        first = next(ref for ref in leaves if ref.endswith(".1"))
        self.assertEqual(leaves[first]["heads"], ["TITULUS."]); self.assertEqual(leaves[first]["words"], ["Alpha", "beta", "gamma."])

    def test_a_top_division_of_another_type_holding_the_cited_text_is_the_edition(self):
        # the stylesheet: the division typed edition is the edition, and so is a top division of the body of any other
        # type (an ancient commentary typed `commentary`) whose n is the edition's CTS URN: the library resolves the
        # cited text inside it. A typed top division without the URN (apparatus, praefatio) stays out of the rendering.
        from scaife_viewer.core.cts.passage import TEIRenderer
        tei = etree.fromstring(
            '<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body>'
            '<div type="commentary" subtype="ancient" n="urn:cts:greekLit:x.y.z" xml:lang="grc">'
            '<div type="textpart" subtype="paragraph" n="1"><p>\u03bb\u03cc\u03b3\u03bf\u03c2 \u03b1\u03bb\u03c6\u03b1.</p></div></div>'
            '<div type="apparatus" xml:lang="lat"><p>apparatus verba.</p></div>'
            '<div type="praefatio" n="praef"><p>praefatio verba.</p></div>'
            '</body></text></TEI>')
        html = TEIRenderer(etree.ElementTree(tei)).render()
        leaves = markup.leaves(html, markup.GREEK)
        self.assertEqual(leaves["1"]["words"], ["\u03bb\u03cc\u03b3\u03bf\u03c2", "\u03b1\u03bb\u03c6\u03b1."])
        self.assertNotIn("apparatus", html); self.assertNotIn("praefatio", html)
        self.assertIn('id="edition"', html)

    def test_an_editions_line_break_in_prose_is_a_space_and_a_word_broken_there_joins(self):
        # the stylesheet: an edition's `lb` in prose is a newline (a space to the reader), one inside a verse
        # line a `<br>`, one with break="no" nothing; the words step joins a Greek word broken with a hyphen
        # at an lb or at a line end of the file, as the translate_kit does, and leaves a hyphen before a space alone
        from scaife_viewer.core.cts.passage import TEIRenderer
        tei = etree.fromstring(
            '<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><div type="edition" n="urn:x" xml:lang="grc">'
            '<div type="textpart" subtype="section" n="1"><p>\u1f04\u03bb\u03c6\u03b1 \u03b2\u1fc6-\n<lb n="5"/> \u03c4\u03b1 \u03b3\u03ac\u03bc-\n\u03bc\u03b1 '
            '\u03b4\u03ad\u03bb<lb break="no"/>\u03c4\u03b1 \u1f14\u03c8\u03b9- \u03bb\u03bf\u03bd</p></div>'
            '<div type="textpart" subtype="section" n="2"><lg><l n="1">\u03b6\u1fc6\u03c4\u03b1<lb/>\u1f26\u03c4\u03b1</l></lg></div>'
            '</div></body></text></TEI>')
        html = TEIRenderer(etree.ElementTree(tei)).render()
        self.assertEqual(html.count("<br"), 1)                                     # only the break inside the verse line
        leaves = markup.leaves(html, markup.GREEK, "grc")
        self.assertEqual(leaves["1"]["words"], ["\u1f04\u03bb\u03c6\u03b1", "\u03b2\u1fc6\u03c4\u03b1", "\u03b3\u03ac\u03bc\u03bc\u03b1", "\u03b4\u03ad\u03bb\u03c4\u03b1", "\u1f14\u03c8\u03b9-", "\u03bb\u03bf\u03bd"])

    def test_the_editors_back_matter_divisions_are_found_by_label_or_latin_heading(self):
        """markup.back_matter_refs mirrors the kit's rule: a division labelled index/addenda/sigla in `n` or
        `subtype`, or headed in Latin capitals (an OCR's Greek look-alikes included) with no Greek word and a
        back-matter word, is the editor's and goes with its subdivisions; a Greek table of contents before
        the text stays; a Latin heading that names a part of the work is not back matter."""
        tei = """<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><div type="edition" n="urn:cts:greekLit:tlg9999.tlg001.test-grc1" xml:lang="grc">
<div type="textpart" subtype="index" n="pin"><head>Πίναξ</head><p>ἄλφα βῆτα γάμμα</p></div>
<div type="textpart" subtype="book" n="1"><head>LIBER PRIMVS</head><div type="textpart" subtype="chapter" n="1"><p>ἄλφα</p></div>
  <div type="textpart" subtype="chapter" n="19"><head>SUPPLEMENTUM ET VARIETAS LECTIONIS E COD. BODL.</head><p>βῆτα] γάμμα</p></div></div>
<div type="textpart" subtype="book" n="2"><div type="textpart" subtype="chapter" n="1"><p>δέλτα</p></div></div>
<div type="textpart" subtype="chapter" n="ind"><head>ΙΝDEX ΝΟΜΙΝΥΜ</head><div type="textpart" subtype="entry" n="1"><p>ἔψιλον</p></div></div>
<div type="textpart" subtype="chapter" n="index1"><p>ζῆτα</p></div>
<div type="textpart" subtype="chapter" n="addenda"><p>ἦτα</p></div>
<div type="textpart" subtype="chapter" n="sigla"><p>θῆτα</p></div>
</div></body></text></TEI>"""
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "e.xml"); open(path, "w", encoding="utf-8").write(tei)
            self.assertEqual(markup.back_matter_refs(path), ["1.19", "ind", "index1", "addenda", "sigla"])
        # units under them go, the rest stay, and the report names what went
        from sv_pdl.localpdf import align
        U = lambda r: SimpleNamespace(ref=r)
        kept, gone = align.drop_under([U("pin"), U("1.1"), U("1.19"), U("2.1"), U("ind.1"), U("index1"), U("addenda-sigla")], ["1.19", "ind", "index1", "addenda", "sigla"])
        self.assertEqual(([u.ref for u in kept], gone), (["pin", "1.1", "2.1"], ["1.19", "ind.1", "index1", "addenda-sigla"]))

    def test_a_footnote_mark_with_a_closing_parenthesis_goes_from_a_greek_editions_text(self):
        # the printer's footnote reference ("λόγων 3) ἔφη") goes from a Greek edition, as the translate_kit drops it;
        # a number closing a parenthesis opened earlier stays; with no edition language known nothing is dropped
        html = ('<text-part class=" leaf o" reference="1"><p><t t="w">\u03bb\u03cc\u03b3\u03c9\u03bd</t> <t t="w">3</t><t t="p">)</t> '
                '<t t="w">\u1f14\u03c6\u03b7</t><t t="p">.</t><t t="w">1</t><t t="p">)</t> <t t="p">(</t><t t="w">\u1f41\u03c1\u1fb6\u03c4\u03b5</t> '
                '<t t="w">2</t><t t="p">)</t><t t="p">.</t></p></text-part>')
        self.assertEqual(markup.leaves(html, markup.GREEK, "grc")["1"]["words"], ["\u03bb\u03cc\u03b3\u03c9\u03bd", "\u1f14\u03c6\u03b7.", "(\u1f41\u03c1\u1fb6\u03c4\u03b5", "2)."])
        self.assertEqual(markup.leaves(html)["1"]["words"], ["\u03bb\u03cc\u03b3\u03c9\u03bd", "3)", "\u1f14\u03c6\u03b7.1)", "(\u1f41\u03c1\u1fb6\u03c4\u03b5", "2)."])

    def test_cjk_block_brackets_become_the_fonts_angle_and_corner_brackets(self):
        """An editor's supplement brackets set from the CJK block (〈 〉, U+3008/9; 『 』; full-width ［ ］) are not
        in the text font: they printed as nothing and their full-width advance ran the line past the margin.
        They become the angle, corner and square brackets of the same meaning that the font has (markup.GLYPHS),
        in words, heads and notes alike."""
        html = ('<text-part class=" leaf o" reference="1"><div class="head">〈Α〉</div><t t="w">〈τῶν〉</t> <t t="w">『δὲ』</t> <t t="w">［ἃ］</t></text-part>')
        leaves = markup.leaves(html)
        self.assertEqual(leaves["1"]["words"], ["⟨τῶν⟩", "⌜δὲ⌝", "[ἃ]"])
        self.assertEqual(leaves["1"]["heads"], ["⟨Α⟩"])

    def test_fullwidth_characters_fold_to_their_plain_forms(self):
        """A fullwidth parenthesis, comma, digit or letter (U+FF01–FF5E, an East Asian keyboard's forms) and the
        ideographic space have no glyph in the fonts and an em-wide advance that ran a word's box past the
        inside margin (a box in place of the glyph). Every one folds to its plain counterpart (markup.WIDE,
        in GLYPHS), in words, heads and notes alike; the plain characters are untouched."""
        html = ('<text-part class=" leaf o" reference="1"><div class="head">Ａ\u3000Β</div>'
                '<t t="w">φησι）</t> <t t="w">（ὁρᾶτε，</t> <t t="w">１２）.</t> <t t="w">(plain)</t></text-part>')
        leaves = markup.leaves(html)
        self.assertEqual(leaves["1"]["words"], ["φησι)", "(ὁρᾶτε,", "12).", "(plain)"])
        self.assertEqual(leaves["1"]["heads"], ["A Β"])
        self.assertEqual(len(markup.WIDE), 95)
        self.assertEqual("ＡＺａｚ０９！～".translate(markup.GLYPHS), "AZaz09!~")

    def test_an_empty_numbered_line_before_a_division_takes_nothing_of_the_division(self):
        """Perseus's Euripides files open with a hidden, empty line numbered 0 before the first episode's
        division, which has no number of its own. That division is not an uncounted line under the empty
        line: its text stays with its own numbered lines (once the first half of a play was set under "0"
        and again under its lines, the translation forty pages behind). The empty line keeps no words."""
        html = ('<text-part class=" leaf o" reference="0"></text-part>'
                '<text-part class="episode"><div class="speak"><span class="speaker"><t t="w">A</t></span>'
                '<text-part class=" leaf o" reference="1"><t t="w">alpha</t></text-part>'
                '<text-part class=" leaf o"><t t="w">oh</t></text-part></div></text-part>')
        leaves = markup.leaves(html)
        self.assertEqual(leaves.get("0", {"words": []})["words"], [])
        self.assertEqual(leaves["1"]["words"], ["A:", markup.LINE_MARK, "alpha", markup.LINE_MARK, "oh"])
        self.assertEqual([r for r in leaves if r not in ("0", "1")], [])

    def test_a_row_of_spaced_dots_can_break(self):
        """An editor's lacuna row ". . . . ." gets a zero-width space after each space (Unicode forbids a break
        before a full stop even after a space, so the row would never wrap); a run of two dots, or a stop that
        ends a sentence, is left alone."""
        html = '<text-part class=" leaf o" reference="1"><t t="w">ἃ</t> . . . . <t t="w">δὲ</t> . . <t t="w">ἔστι.</t></text-part>'
        self.assertEqual(markup.leaves(html)["1"]["words"], ["ἃ", ".", "\u200b.", "\u200b.", "\u200b.", "δὲ", ".", ".", "ἔστι."])
        self.assertEqual(markup.breakable_dots("a . . . . . b"), "a . \u200b. \u200b. \u200b. \u200b. b")

    def test_a_word_longer_than_a_line_can_break_with_a_hyphen(self):
        """A token of thirty characters or more with no break of its own gets a soft hyphen after every ten
        characters, never before a combining mark; shorter tokens, tokens with a hyphen or a zero-width space,
        and everything else are left alone. Typst honours the soft hyphen with Greek hyphenation off, so the
        word breaks at the margin with a hyphen instead of running into the gutter (two books of the OGA set,
        2026-12-22)."""
        H = "\u00ad"
        w = "πυροβρομολευκερεβινθοακανθουμικτριτυαδυπτο"                        # 42 letters
        self.assertEqual(markup.breakable_words(f"ἔφη {w} καί"), f"ἔφη {w[:10]}{H}{w[10:20]}{H}{w[20:30]}{H}{w[30:40]}{H}{w[40:]} καί")
        self.assertEqual(markup.breakable_words("a " + "β" * 29 + " b"), "a " + "β" * 29 + " b")           # under the length: whole
        self.assertEqual(markup.breakable_words("χρυσο-χόους" + "κ" * 30), "χρυσο-χόους" + "κ" * 30)        # a hyphen of its own: left alone
        self.assertEqual(markup.breakable_words("x" * 20 + "\u200b" + "x" * 20), "x" * 20 + "\u200b" + "x" * 20)
        marked = "α\u0301" * 20                                                   # a combining accent after every letter: never split before the mark
        out = markup.breakable_words(marked)
        self.assertEqual(out.count(H), 1); self.assertNotIn(H + "\u0301", out); self.assertEqual(out.replace(H, ""), marked)
        html = '<text-part class=" leaf o" reference="1"><t t="w">ἃ</t> ' + "κ" * 30 + ' <t t="w">δὲ</t></text-part>'
        self.assertEqual(markup.leaves(html)["1"]["words"], ["ἃ", "κ" * 10 + H + "κ" * 10 + H + "κ" * 10, "δὲ"])

    def test_a_run_of_one_repeated_symbol_can_break(self):
        """An encoder's row of hash signs (150 in a First1K file) or a rule of dashes has no break opportunity and
        ran past the gutter on one line: a zero-width space after every fourth sign lets it wrap. A short run,
        a word, a long number and a row of spaced signs are left alone."""
        Z = "\u200b"
        self.assertEqual(markup.breakable_runs("a " + "#" * 10 + " b"), f"a ####{Z}####{Z}## b")
        self.assertEqual(markup.breakable_runs("a ------- b"), "a ------- b")                       # seven: left alone
        self.assertEqual(markup.breakable_runs("a 1234567890 ἀαααααααααα b"), "a 1234567890 ἀαααααααααα b")
        html = '<text-part class=" leaf o" reference="1"><t t="w">ἃ</t> ' + "#" * 9 + ' <t t="w">δὲ</t></text-part>'
        self.assertEqual(markup.leaves(html)["1"]["words"], ["ἃ", f"####{Z}####{Z}#", "δὲ"])
