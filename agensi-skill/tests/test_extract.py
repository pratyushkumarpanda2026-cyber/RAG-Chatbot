import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import common  # noqa: F401
import chunk_text
import extract_text

LONG_TEXT = "Python is a high-level programming language used for many things."


def make_pdf(path, pages):
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(path)
    for content in pages:
        if content is None:
            c.rect(100, 700, 200, 100)  # image-only page, no text
        else:
            c.drawString(100, 750, content)
        c.showPage()
    c.save()


def make_full_pptx(path):
    from pptx import Presentation
    from pptx.util import Inches
    prs = Presentation()
    s1 = prs.slides.add_slide(prs.slide_layouts[1])
    s1.shapes.title.text = "First slide"
    s1.placeholders[1].text = "Some slide text"
    s1.notes_slide.notes_text_frame.text = "Speaker notes here"
    s2 = prs.slides.add_slide(prs.slide_layouts[5])
    s2.shapes.title.text = "Table slide"
    table = s2.shapes.add_table(2, 2, Inches(1), Inches(2),
                                Inches(4), Inches(1)).table
    table.cell(0, 0).text = "CellA"
    table.cell(0, 1).text = "CellB"
    table.cell(1, 0).text = "CellC"
    table.cell(1, 1).text = "CellD"
    s3 = prs.slides.add_slide(prs.slide_layouts[6])
    group = s3.shapes.add_group_shape()
    box = group.shapes.add_textbox(Inches(1), Inches(1), Inches(2), Inches(1))
    box.text_frame.text = "Grouped text"
    prs.slides.add_slide(prs.slide_layouts[6])  # empty slide 4
    prs.save(path)


class ExtractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        self.out = os.path.join(self.dir, "document.json")

    def tearDown(self):
        self.tmp.cleanup()

    def path(self, name, data=None):
        path = os.path.join(self.dir, name)
        if data is not None:
            mode = "wb" if isinstance(data, bytes) else "w"
            with open(path, mode) as f:
                f.write(data)
        return path

    def run_extract(self, path, extra=None):
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with redirect_stdout(out), redirect_stderr(err):
            try:
                extract_text.main([path, self.out] + (extra or []))
            except SystemExit as e:
                code = e.code if isinstance(e.code, int) else 1
        doc = None
        if os.path.exists(self.out):
            with open(self.out, encoding="utf-8") as f:
                doc = json.load(f)
        return code, doc, err.getvalue()

    def assert_fails(self, path, extra=None, message=None):
        code, doc, err = self.run_extract(path, extra)
        self.assertNotEqual(code, 0)
        self.assertIsNone(doc)
        self.assertTrue(err.startswith("error:"), err)
        self.assertNotIn("Traceback", err)
        if message:
            self.assertIn(message, err)

    # TXT
    def test_txt_bom_stripped(self):
        path = self.path("bom.txt", b"\xef\xbb\xbfHello world this is text")
        code, doc, _ = self.run_extract(path)
        self.assertEqual(code, 0)
        self.assertTrue(doc["parts"][0]["text"].startswith("Hello"))
        self.assertNotIn("﻿", doc["parts"][0]["text"])

    def test_txt_bad_bytes_warn_count(self):
        path = self.path("bad.txt", b"Hello \xff\xfe world")
        code, doc, err = self.run_extract(path)
        self.assertEqual(code, 0)
        self.assertTrue(any("undecodable" in w for w in doc["warnings"]))
        self.assertIn("warning:", err)

    def test_txt_empty(self):
        self.assert_fails(self.path("empty.txt", b""), message="no readable text")
        self.assert_fails(self.path("blank.txt", b"   \n  "), message="no readable text")

    def test_missing_file_and_unsupported(self):
        self.assert_fails(os.path.join(self.dir, "missing.txt"), message="not found")
        self.assert_fails(self.path("doc.docx", b"x"), message="unsupported")

    # CSV
    def test_csv_quoted_commas_and_header(self):
        path = self.path("q.csv", 'name,note\nAlice,"hello, world"\n')
        code, doc, _ = self.run_extract(path)
        self.assertEqual(code, 0)
        self.assertEqual(doc["header"], ["name", "note"])
        self.assertEqual(doc["parts"][0]["cells"], ["Alice", "hello, world"])
        self.assertEqual(doc["parts"][0]["location"], "row 2")

    def test_csv_multiline_cell(self):
        path = self.path("multi.csv", 'a,b\n1,"line1\nline2"\n')
        code, doc, _ = self.run_extract(path)
        self.assertEqual(code, 0)
        self.assertEqual(doc["parts"][0]["cells"], ["1", "line1\nline2"])

    def test_csv_empty_cells_kept(self):
        path = self.path("empty_cells.csv", "a,b\n1,\n")
        code, doc, _ = self.run_extract(path)
        self.assertEqual(code, 0)
        self.assertEqual(doc["parts"][0]["cells"], ["1", ""])

    def test_csv_header_detection(self):
        cases = [
            ("numeric.csv", "1,2\n3,4\n", None),
            ("dup.csv", "a,a\n1,2\n", None),
            ("unfilled.csv", "a,\n1,2\n", None),
            ("normal.csv", "name,age\nAlice,30\n", ["name", "age"]),
        ]
        for name, content, expected in cases:
            path = self.path(name, content)
            code, doc, _ = self.run_extract(path)
            self.assertEqual(code, 0, name)
            self.assertEqual(doc["header"], expected, name)

    def test_csv_header_overrides(self):
        path = self.path("numeric.csv", "1,2\n3,4\n")
        code, doc, _ = self.run_extract(path, ["--header"])
        self.assertEqual(code, 0)
        self.assertEqual(doc["header"], ["1", "2"])
        self.assertEqual(len(doc["parts"]), 1)
        path = self.path("normal.csv", "name,age\nAlice,30\n")
        code, doc, _ = self.run_extract(path, ["--no-header"])
        self.assertEqual(code, 0)
        self.assertIsNone(doc["header"])
        self.assertEqual(len(doc["parts"]), 2)
        self.assertEqual(doc["parts"][0]["location"], "row 1")

    def test_csv_bom(self):
        path = self.path("bom.csv", b"\xef\xbb\xbfname,age\nAlice,30\n")
        code, doc, _ = self.run_extract(path)
        self.assertEqual(code, 0)
        self.assertEqual(doc["header"], ["name", "age"])

    def test_csv_no_data_rows(self):
        self.assert_fails(self.path("headonly.csv", "name,age\n"),
                          message="no data rows")
        self.assert_fails(self.path("empty.csv", ""), message="no readable rows")

    # PDF
    def test_pdf_text_pages(self):
        path = os.path.join(self.dir, "text.pdf")
        make_pdf(path, [LONG_TEXT, "Second page has enough characters to read."])
        code, doc, err = self.run_extract(path)
        self.assertEqual(code, 0)
        self.assertEqual([p["location"] for p in doc["parts"]],
                         ["page 1", "page 2"])
        self.assertIn(LONG_TEXT, doc["parts"][0]["text"])
        self.assertEqual(doc["warnings"], [])
        self.assertIn("sha256", doc)

    def test_pdf_scanned_only(self):
        path = os.path.join(self.dir, "scanned.pdf")
        make_pdf(path, [None])
        self.assert_fails(path, message="OCR")

    def test_pdf_mixed_warns_page(self):
        path = os.path.join(self.dir, "mixed.pdf")
        make_pdf(path, [LONG_TEXT, None])
        code, doc, err = self.run_extract(path)
        self.assertEqual(code, 0)
        self.assertEqual(len(doc["parts"]), 1)
        self.assertTrue(any("page 2" in w and "OCR" in w
                            for w in doc["warnings"]))
        self.assertIn("warning: page 2", err)

    def test_pdf_short_page_flagged_but_kept(self):
        path = os.path.join(self.dir, "short.pdf")
        make_pdf(path, ["Hi"])
        code, doc, _ = self.run_extract(path)
        self.assertEqual(code, 0)
        self.assertEqual(len(doc["parts"]), 1)
        self.assertTrue(any("page 1" in w for w in doc["warnings"]))

    def test_pdf_encrypted(self):
        from pypdf import PdfReader, PdfWriter
        plain = os.path.join(self.dir, "plain.pdf")
        make_pdf(plain, [LONG_TEXT])
        encrypted = os.path.join(self.dir, "encrypted.pdf")
        writer = PdfWriter()
        writer.append(PdfReader(plain))
        writer.encrypt("secret")
        with open(encrypted, "wb") as f:
            writer.write(f)
        self.assert_fails(encrypted, message="encrypted")

    def test_pdf_empty_password_tried_first(self):
        from pypdf import PdfReader, PdfWriter
        plain = os.path.join(self.dir, "plain2.pdf")
        make_pdf(plain, [LONG_TEXT])
        opened = os.path.join(self.dir, "open.pdf")
        writer = PdfWriter()
        writer.append(PdfReader(plain))
        writer.encrypt("")
        with open(opened, "wb") as f:
            writer.write(f)
        code, doc, _ = self.run_extract(opened)
        self.assertEqual(code, 0)
        self.assertEqual(len(doc["parts"]), 1)

    def test_pdf_corrupt(self):
        self.assert_fails(self.path("corrupt.pdf", b"not a pdf at all"),
                          message="cannot read PDF")

    def test_pdf_missing_package(self):
        path = os.path.join(self.dir, "text2.pdf")
        make_pdf(path, [LONG_TEXT])
        with mock.patch.dict(sys.modules, {"pypdf": None}):
            self.assert_fails(path, message="pypdf")

    # PPTX
    def test_pptx_slides_table_group_notes_empty(self):
        path = os.path.join(self.dir, "deck.pptx")
        make_full_pptx(path)
        code, doc, _ = self.run_extract(path)
        self.assertEqual(code, 0)
        locations = [p["location"] for p in doc["parts"]]
        self.assertIn("slide 1", locations)
        self.assertIn("slide 1 notes", locations)
        self.assertIn("slide 2", locations)
        self.assertIn("slide 3", locations)
        self.assertNotIn("slide 4", locations)  # empty slide skipped
        by_location = {p["location"]: p["text"] for p in doc["parts"]}
        self.assertIn("Some slide text", by_location["slide 1"])
        self.assertIn("Speaker notes here", by_location["slide 1 notes"])
        for cell in ("CellA", "CellB", "CellC", "CellD"):
            self.assertIn(cell, by_location["slide 2"])
        self.assertIn("Grouped text", by_location["slide 3"])

    def test_pptx_corrupt(self):
        self.assert_fails(self.path("corrupt.pptx", b"garbage"),
                          message="cannot read PPTX")

    def test_pptx_missing_package(self):
        path = os.path.join(self.dir, "deck2.pptx")
        make_full_pptx(path)
        with mock.patch.dict(sys.modules, {"pptx": None}):
            self.assert_fails(path, message="python-pptx")

    # Integration: C5 proof on real extracted files
    def check_c5(self, path, fmt):
        code, doc, _ = self.run_extract(path)
        self.assertEqual(code, 0)
        chunks = chunk_text.chunk_document(doc, 25, 5)
        self.assertGreater(len(chunks), 0)
        reconstructed = []
        for c in chunks:
            words = c["text"].split()
            self.assertLessEqual(len(words), 25)
            reconstructed.extend(words[c["overlap_words"]:])
        expected = []
        for part in doc["parts"]:
            expected.extend(part["text"].split())
        self.assertEqual(reconstructed, expected)
        if fmt in ("pdf", "pptx"):
            seen = set()
            for c in chunks:
                if c["location"] not in seen:
                    self.assertEqual(c["overlap_words"], 0)
                    seen.add(c["location"])

    def test_c5_txt(self):
        path = self.path("c5.txt", LONG_TEXT + "\n" + LONG_TEXT)
        self.check_c5(path, "txt")

    def test_c5_pdf(self):
        path = os.path.join(self.dir, "c5.pdf")
        make_pdf(path, [LONG_TEXT, "Another page with enough text to chunk."])
        self.check_c5(path, "pdf")

    def test_c5_pptx(self):
        path = os.path.join(self.dir, "c5.pptx")
        make_full_pptx(path)
        self.check_c5(path, "pptx")


if __name__ == "__main__":
    unittest.main()
