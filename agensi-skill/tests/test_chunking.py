import io
import json
import os
import random
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

import common  # noqa: F401
import chunk_text


def make_doc(parts, fmt="txt", header=None):
    doc = {"source": "sample.txt", "sha256": "abc123", "format": fmt, "parts": parts}
    if fmt == "csv":
        doc["header"] = header
    return doc


def text_parts(text):
    return [{"location": "document", "text": text}]


def reconstruct(chunks):
    words = []
    for c in chunks:
        words.extend(c["text"].split()[c["overlap_words"]:])
    return words


class ChunkingTests(unittest.TestCase):
    def test_multi_chunk_and_hard_max(self):
        doc = make_doc(text_parts(" ".join("w%02d" % i for i in range(30))))
        chunks = chunk_text.chunk_document(doc, 10, 3)
        self.assertGreater(len(chunks), 1)
        for c in chunks:
            self.assertLessEqual(len(c["text"].split()), 10)

    def test_exact_overlap(self):
        doc = make_doc(text_parts(" ".join("w%02d" % i for i in range(20))))
        chunks = chunk_text.chunk_document(doc, 10, 3)
        for prev, curr in zip(chunks, chunks[1:]):
            prev_words = prev["text"].split()
            n = min(3, len(prev_words))
            self.assertEqual(curr["overlap_words"], n)
            self.assertEqual(curr["text"].split()[:n], prev_words[-n:])

    def test_short_previous_chunk(self):
        doc = make_doc(text_parts("aa bb cc dd ee ff"))
        chunks = chunk_text.chunk_document(doc, 10, 8)
        self.assertEqual(len(chunks), 3)
        self.assertEqual(chunks[1]["overlap_words"], 2)
        self.assertEqual(chunks[2]["overlap_words"], 4)
        for c in chunks:
            self.assertLessEqual(len(c["text"].split()), 10)
        self.assertEqual(reconstruct(chunks), ["aa", "bb", "cc", "dd", "ee", "ff"])

    def test_oversized_line(self):
        doc = make_doc(text_parts(" ".join("w%02d" % i for i in range(25))))
        chunks = chunk_text.chunk_document(doc, 10, 3)
        self.assertGreater(len(chunks), 1)
        self.assertEqual(len(reconstruct(chunks)), 25)

    def test_empty(self):
        doc = make_doc([{"location": "document", "text": ""}])
        self.assertEqual(chunk_text.chunk_document(doc, 10, 3), [])

    def test_one_chunk(self):
        doc = make_doc(text_parts("one two three"))
        chunks = chunk_text.chunk_document(doc, 10, 3)
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0]["overlap_words"], 0)

    def test_unicode(self):
        text = "नाम है दुनिया का नाम"
        doc = make_doc(text_parts(text))
        chunks = chunk_text.chunk_document(doc, 4, 1)
        self.assertEqual(reconstruct(chunks), text.split())

    def test_page_boundary(self):
        doc = make_doc([
            {"location": "page 1", "text": "alpha beta gamma"},
            {"location": "page 2", "text": "delta epsilon"},
        ], fmt="pdf")
        chunks = chunk_text.chunk_document(doc, 10, 5)
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[1]["overlap_words"], 0)
        self.assertEqual(chunks[1]["text"], "delta epsilon")
        self.assertEqual(chunks[1]["location"], "page 2")

    def test_slide_boundary(self):
        doc = make_doc([
            {"location": "slide 1", "text": "one two"},
            {"location": "slide 1 notes", "text": "note text"},
            {"location": "slide 2", "text": "three four"},
        ], fmt="pptx")
        chunks = chunk_text.chunk_document(doc, 10, 5)
        self.assertEqual([c["location"] for c in chunks],
                         ["slide 1", "slide 1 notes", "slide 2"])
        for c in chunks:
            self.assertEqual(c["overlap_words"], 0)

    def test_txt_line_locations(self):
        doc = make_doc(text_parts("a b c\nd e f\ng h i"))
        chunks = chunk_text.chunk_document(doc, 4, 1)
        self.assertEqual(chunks[0]["location"], "line 1")
        self.assertEqual(chunks[1]["location"], "line 2")
        chunks2 = chunk_text.chunk_document(doc, 10, 1)
        self.assertEqual(chunks2[0]["location"], "lines 1-3")

    def test_invalid_settings_cli(self):
        with tempfile.TemporaryDirectory() as d:
            doc_path = os.path.join(d, "doc.json")
            out_path = os.path.join(d, "out.json")
            with open(doc_path, "w", encoding="utf-8") as f:
                json.dump(make_doc(text_parts("a b c")), f)
            cases = (["--size", "0"], ["--overlap", "-1"],
                     ["--size", "10", "--overlap", "10"],
                     ["--size", "10", "--overlap", "11"])
            for extra in cases:
                with self.assertRaises(SystemExit) as ctx:
                    with redirect_stderr(io.StringIO()):
                        chunk_text.main([doc_path, out_path] + extra)
                self.assertNotEqual(ctx.exception.code, 0)
            self.assertFalse(os.path.exists(out_path))

    def test_malformed_document_cli(self):
        with tempfile.TemporaryDirectory() as d:
            doc_path = os.path.join(d, "doc.json")
            out_path = os.path.join(d, "out.json")
            with open(doc_path, "w", encoding="utf-8") as f:
                f.write("not json")
            err = io.StringIO()
            with self.assertRaises(SystemExit) as ctx:
                with redirect_stderr(err):
                    chunk_text.main([doc_path, out_path])
            self.assertNotEqual(ctx.exception.code, 0)
            self.assertTrue(err.getvalue().startswith("error:"))
            self.assertNotIn("Traceback", err.getvalue())
            self.assertFalse(os.path.exists(out_path))

    def test_cli_writes_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            doc_path = os.path.join(d, "doc.json")
            out_path = os.path.join(d, "out.json")
            with open(doc_path, "w", encoding="utf-8") as f:
                json.dump(make_doc(text_parts("one two three four")), f)
            with redirect_stdout(io.StringIO()):
                chunk_text.main([doc_path, out_path, "--size", "3", "--overlap", "1"])
            with open(out_path, encoding="utf-8") as f:
                data = json.load(f)
            self.assertEqual(data["source"], "sample.txt")
            self.assertEqual(data["sha256"], "abc123")
            self.assertEqual(data["size"], 3)
            self.assertEqual(data["overlap"], 1)
            for c in data["chunks"]:
                for key in ("id", "text", "location", "overlap_words"):
                    self.assertIn(key, c)

    def test_determinism_and_c5_random(self):
        rng = random.Random(42)
        for size, overlap in ((5, 0), (5, 2), (10, 3), (25, 10)):
            words = ["w%d" % rng.randrange(1000) for _ in range(rng.randrange(1, 60))]
            doc = make_doc(text_parts(" ".join(words)))
            chunks1 = chunk_text.chunk_document(doc, size, overlap)
            chunks2 = chunk_text.chunk_document(doc, size, overlap)
            self.assertEqual(chunks1, chunks2)
            for c in chunks1:
                self.assertLessEqual(len(c["text"].split()), size)
            self.assertEqual(reconstruct(chunks1), words)

    def test_c5_multipage_random(self):
        rng = random.Random(7)
        for size, overlap in ((8, 3), (20, 5)):
            parts = []
            expected = []
            for p in range(3):
                words = ["p%dw%d" % (p, rng.randrange(100))
                         for _ in range(rng.randrange(1, 25))]
                parts.append({"location": "page %d" % (p + 1), "text": " ".join(words)})
                expected.extend(words)
            doc = make_doc(parts, fmt="pdf")
            chunks = chunk_text.chunk_document(doc, size, overlap)
            for c in chunks:
                self.assertLessEqual(len(c["text"].split()), size)
                self.assertTrue(c["location"].startswith("page "))
            self.assertEqual(reconstruct(chunks), expected)

    def test_csv_header_repeated_and_size(self):
        doc = make_doc(
            [{"location": "row 2", "cells": ["Alice", "30"]},
             {"location": "row 3", "cells": ["Bob", "25"]},
             {"location": "row 4", "cells": ["Carol", "41"]}],
            fmt="csv", header=["name", "age"])
        chunks = chunk_text.chunk_document(doc, 12, 50)
        self.assertGreaterEqual(len(chunks), 1)
        for c in chunks:
            self.assertIn("Header: name | age", c["text"])
            self.assertEqual(c["overlap_words"], 0)
            self.assertLessEqual(len(c["text"].split()), 12)

    def test_csv_oversize_row(self):
        big_row = ["row"] + ["cell%d" % i for i in range(20)]
        doc = make_doc(
            [{"location": "row 2", "cells": ["ok", "fine"]},
             {"location": "row 3", "cells": big_row}],
            fmt="csv", header=["h1", "h2"])
        chunks = chunk_text.chunk_document(doc, 10, 3)
        oversize = [c for c in chunks if c.get("oversize")]
        self.assertEqual(len(oversize), 1)
        self.assertEqual(oversize[0]["location"], "row 3")
        self.assertTrue(any("row 2" in c["text"] and not c.get("oversize")
                            for c in chunks))


if __name__ == "__main__":
    unittest.main()
