import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

import common  # noqa: F401
import build_zip
import yaml

PACKAGE = common.PACKAGE_DIR
SCRIPTS = common.SCRIPTS_DIR


class PackageTests(unittest.TestCase):
    def test_frontmatter_parses(self):
        with open(os.path.join(PACKAGE, "SKILL.md"), encoding="utf-8") as f:
            text = f.read()
        frontmatter = text.split("---")[1]
        data = yaml.safe_load(frontmatter)
        for key in ("name", "description", "summary", "version",
                    "tags", "keywords", "use_cases"):
            self.assertIn(key, data)
        self.assertRegex(data["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(data["description"]), 1024)
        self.assertIn("keyword", data["description"])

    def test_required_files_exist(self):
        for rel in build_zip.FILE_LIST:
            self.assertTrue(os.path.isfile(os.path.join(PACKAGE, rel)), rel)

    def test_packaging_limits(self):
        self.assertLessEqual(len(build_zip.FILE_LIST), 100)
        total = 0
        for rel in build_zip.FILE_LIST:
            self.assertFalse(rel.startswith("tests/"), rel)
            self.assertNotIn("fixture", rel)
            self.assertNotIn("__pycache__", rel)
            path = os.path.join(PACKAGE, rel)
            size = os.path.getsize(path)
            total += size
            with open(path, "r", encoding="utf-8") as f:
                f.read()  # raises if the file is not UTF-8 text
        self.assertLessEqual(total, 5 * 1024 * 1024)

    def test_script_sizes_under_20kb(self):
        for name in os.listdir(SCRIPTS):
            if name.endswith(".py"):
                size = os.path.getsize(os.path.join(SCRIPTS, name))
                self.assertLess(size, 20 * 1024, name)

    def test_requirements_listed_with_versions(self):
        with open(os.path.join(PACKAGE, "requirements.txt"), encoding="utf-8") as f:
            runtime = f.read()
        self.assertRegex(runtime, r"pypdf==\d")
        self.assertRegex(runtime, r"python-pptx==\d")
        with open(os.path.join(PACKAGE, "requirements-dev.txt"), encoding="utf-8") as f:
            dev = f.read()
        self.assertIn("PyYAML", dev)
        self.assertIn("reportlab", dev)

    def test_no_dangerous_patterns_in_package(self):
        patterns = ["os.system", "shell=True", "eval(", "exec(",
                    "rm -rf", "curl ", "wget ", "subprocess"]
        for rel in build_zip.FILE_LIST:
            with open(os.path.join(PACKAGE, rel), encoding="utf-8") as f:
                content = f.read()
            for pattern in patterns:
                self.assertNotIn(pattern, content, "%s contains %s" % (rel, pattern))

    def test_scripts_run_alone_under_other_names(self):
        with tempfile.TemporaryDirectory() as alone, tempfile.TemporaryDirectory() as work:
            # TXT input and query live in the working folder, not next to scripts.
            txt = os.path.join(work, "input.txt")
            with open(txt, "w", encoding="utf-8") as f:
                f.write("Python is a language. Guido started Python.")
            query = os.path.join(work, "question.txt")
            with open(query, "w", encoding="utf-8") as f:
                f.write("Who started Python?")

            renamed = {}
            for name in ("extract_text.py", "chunk_text.py", "retrieve.py"):
                target = os.path.join(alone, "renamed_" + name)
                with open(os.path.join(SCRIPTS, name), encoding="utf-8") as f:
                    content = f.read()
                with open(target, "w", encoding="utf-8") as f:
                    f.write(content)
                renamed[name] = target

            doc_json = os.path.join(work, "doc.json")
            result = subprocess.run(
                [sys.executable, renamed["extract_text.py"], txt, doc_json],
                cwd=work, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

            chunks_json = os.path.join(work, "chunks.json")
            result = subprocess.run(
                [sys.executable, renamed["chunk_text.py"], doc_json, chunks_json,
                 "--size", "10", "--overlap", "2"],
                cwd=work, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

            result = subprocess.run(
                [sys.executable, renamed["retrieve.py"], "search",
                 "--chunks", chunks_json, "--query-file", query],
                cwd=work, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            matches = json.loads(result.stdout)
            self.assertGreater(len(matches), 0)
            self.assertIn("location", matches[0])


if __name__ == "__main__":
    unittest.main()
