import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

import common  # noqa: F401
import retrieve


def make_chunk(cid, text, location="line 1"):
    return {"id": cid, "text": text, "location": location, "overlap_words": 0}


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def write_chunks(self, chunks, raw=None):
        path = os.path.join(self.dir, "chunks.json")
        with open(path, "w", encoding="utf-8") as f:
            if raw is not None:
                f.write(raw)
            else:
                json.dump({"source": "doc.txt", "sha256": "x", "format": "txt",
                           "size": 250, "overlap": 50, "chunks": chunks},
                          f, ensure_ascii=False)
        return path

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with redirect_stdout(out), redirect_stderr(err):
            try:
                retrieve.main(argv)
            except SystemExit as e:
                code = e.code if isinstance(e.code, int) else 1
        return code, out.getvalue(), err.getvalue()

    def search(self, chunks, query, extra=None, raw=None):
        path = self.write_chunks(chunks, raw=raw)
        qpath = os.path.join(self.dir, "question.txt")
        with open(qpath, "w", encoding="utf-8") as f:
            f.write(query)
        argv = ["search", "--chunks", path, "--query-file", qpath]
        if extra:
            argv += extra
        code, out, err = self.run_cli(argv)
        return code, out, err

    def test_s1_positive_pairs(self):
        chunks = [make_chunk(1, "chunk chunks chunking"),
                  make_chunk(2, "policy policies")]
        for q in ("chunk", "chunks", "chunking"):
            code, out, _ = self.search(chunks, q)
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)[0]["id"], 1, q)
        for q in ("policy", "policies"):
            code, out, _ = self.search(chunks, q)
            self.assertEqual(json.loads(out)[0]["id"], 2, q)

    def test_s1_negative_pairs(self):
        chunks = [make_chunk(1, "category"), make_chunk(2, "care"),
                  make_chunk(3, "article"), make_chunk(4, "cat car art")]
        for q in ("cat", "car", "art"):
            code, out, _ = self.search(chunks, q)
            ids = [c["id"] for c in json.loads(out)]
            self.assertEqual(ids, [4], q)

    def test_paraphrase_finds_nothing(self):
        code, out, err = self.search(
            [make_chunk(1, "Guido started Python in 1989")], "invented")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [])
        self.assertIn("No matching chunks", err)

    def test_no_match(self):
        code, out, err = self.search([make_chunk(1, "python")], "zzzz")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [])

    def test_stopwords_only(self):
        code, out, err = self.search([make_chunk(1, "python")], "the and is")
        self.assertNotEqual(code, 0)
        self.assertIn("stopwords", err)

    def test_top_k_default_custom_and_order(self):
        chunks = [make_chunk(i, "python") for i in range(1, 9)]
        chunks.append(make_chunk(9, "python snake"))
        code, out, _ = self.search(chunks, "python")
        self.assertEqual(len(json.loads(out)), 5)
        code, out, _ = self.search(chunks, "python", ["--top-k", "2"])
        self.assertEqual(len(json.loads(out)), 2)
        code, out, _ = self.search(chunks, "python snake")
        results = json.loads(out)
        self.assertEqual(results[0]["id"], 9)
        self.assertEqual(results[0]["score"], 2)

    def test_top_k_invalid(self):
        code, _, err = self.search([make_chunk(1, "python")], "python",
                                   ["--top-k", "0"])
        self.assertNotEqual(code, 0)
        self.assertIn("top-k", err)
        code, _, _ = self.search([make_chunk(1, "python")], "python",
                                 ["--top-k", "abc"])
        self.assertNotEqual(code, 0)

    def test_offset(self):
        chunks = [make_chunk(i, "python") for i in range(1, 9)]
        code, out, err = self.search(chunks, "python",
                                     ["--top-k", "3", "--offset", "3"])
        self.assertEqual([c["id"] for c in json.loads(out)], [4, 5, 6])
        self.assertIn("--offset 6", err)

    def test_show_neighbours(self):
        path = self.write_chunks([make_chunk(i, "text %d" % i) for i in range(1, 6)])
        code, out, _ = self.run_cli(
            ["show", "--chunks", path, "--ids", "3", "--neighbors", "1"])
        self.assertEqual(code, 0)
        self.assertEqual([c["id"] for c in json.loads(out)], [2, 3, 4])

    def test_show_missing_id_warning(self):
        path = self.write_chunks([make_chunk(1, "text")])
        code, out, err = self.run_cli(["show", "--chunks", path, "--ids", "99"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [])
        self.assertIn("not found", err)

    def test_batch(self):
        path = self.write_chunks([make_chunk(i, "text %d" % i) for i in range(1, 6)])
        code, out, err = self.run_cli(
            ["batch", "--chunks", path, "--start", "1", "--count", "2"])
        self.assertEqual(code, 0)
        self.assertEqual([c["id"] for c in json.loads(out)], [2, 3])
        self.assertIn("--start 3", err)
        code, _, _ = self.run_cli(
            ["batch", "--chunks", path, "--count", "0"])
        self.assertNotEqual(code, 0)

    def test_bad_json(self):
        code, out, err = self.search(None, "python", raw="not json")
        self.assertNotEqual(code, 0)
        self.assertTrue(err.startswith("error:"))
        self.assertNotIn("Traceback", err)

    def test_missing_fields(self):
        code, _, err = self.search(None, "python", raw="{}")
        self.assertNotEqual(code, 0)
        self.assertIn("chunks", err)
        code, _, err = self.search(None, "python",
                                   raw=json.dumps({"chunks": []}))
        self.assertNotEqual(code, 0)
        self.assertIn("no chunks", err)
        code, _, err = self.search(None, "python",
                                   raw=json.dumps({"chunks": [{"id": 1}]}))
        self.assertNotEqual(code, 0)
        self.assertIn("missing id or text", err)

    def test_dangerous_query_text_is_data(self):
        code, out, err = self.search(
            [make_chunk(1, "python")], '$(echo pwned)"; -rf / tmp')
        self.assertEqual(code, 0)
        self.assertIsInstance(json.loads(out), list)
        self.assertNotIn("Traceback", err)
        self.assertFalse(os.path.exists("/tmp/pwned"))

    def test_unicode_tokenize(self):
        self.assertEqual(retrieve.tokenize("नाम"), ["नाम"])
        self.assertEqual(retrieve.tokenize("café"), ["café"])
        code, out, _ = self.search([make_chunk(1, "नाम है python")], "नाम")
        self.assertEqual(json.loads(out)[0]["id"], 1)

    def test_search_result_fields(self):
        code, out, _ = self.search([make_chunk(1, "python", "page 2")], "python")
        entry = json.loads(out)[0]
        for key in ("id", "score", "source", "location"):
            self.assertIn(key, entry)
        self.assertEqual(entry["location"], "page 2")
        self.assertEqual(entry["source"], "doc.txt")

    def test_output_cap(self):
        big = "word " * 1600  # 8000 characters: one fits the cap, two do not
        path = self.write_chunks([make_chunk(1, big), make_chunk(2, big)])
        code, out, err = self.run_cli(
            ["show", "--chunks", path, "--ids", "1,2"])
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out)), 1)
        self.assertIn("capped", err)
        huge = "word " * 3000  # one chunk larger than the whole cap
        path = self.write_chunks([make_chunk(1, huge)])
        code, out, err = self.run_cli(
            ["show", "--chunks", path, "--ids", "1"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [])
        self.assertIn("capped", err)


if __name__ == "__main__":
    unittest.main()
