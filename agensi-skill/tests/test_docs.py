import io
import json
import os
import re
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

import common  # noqa: F401
import chunk_text
import extract_text


def parse_stats(text):
    count = re.search(r"Chunk count: (\d+)", text)
    entries = re.findall(r"Chunk (\d+): (\d+) words \(overlap (\d+)\)", text)
    return count, entries


class DocsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref_dir = os.path.join(common.PACKAGE_DIR, "references")
        with open(os.path.join(cls.ref_dir, "examples.md"), encoding="utf-8") as f:
            cls.examples = f.read()
        with open(os.path.join(cls.ref_dir, "rag-guide.md"), encoding="utf-8") as f:
            cls.guide = f.read()
        match = re.search(r"```text\n(.*?)```", cls.examples, re.S)
        cls.sample = match.group(1)
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "sample.txt")
            with open(src, "w", encoding="utf-8") as f:
                f.write(cls.sample)
            doc_path = os.path.join(d, "doc.json")
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                extract_text.main([src, doc_path])
            with open(doc_path, encoding="utf-8") as f:
                doc = json.load(f)
        cls.chunks = chunk_text.chunk_document(doc, 250, 50)

    def assert_stats_match(self, text, label):
        count, entries = parse_stats(text)
        self.assertIsNotNone(count, "%s has no chunk count" % label)
        self.assertEqual(int(count.group(1)), len(self.chunks), label)
        self.assertEqual(len(entries), len(self.chunks), label)
        for (cid, words, overlap), chunk in zip(entries, self.chunks):
            self.assertEqual(int(cid), chunk["id"], label)
            self.assertEqual(int(words), len(chunk["text"].split()), label)
            self.assertEqual(int(overlap), chunk["overlap_words"], label)

    def test_examples_stats_match_real_output(self):
        self.assert_stats_match(self.examples, "examples.md")

    def test_rag_guide_stats_match_real_output(self):
        self.assert_stats_match(self.guide, "rag-guide.md")


if __name__ == "__main__":
    unittest.main()
