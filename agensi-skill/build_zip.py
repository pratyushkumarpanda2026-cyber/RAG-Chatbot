"""Build the Agensi upload ZIP from an explicit file list.

Usage: python3 build_zip.py
Writes rag-document-chatbot.zip next to this script and prints its SHA-256.
This script, the tests and the development requirements stay out of the ZIP.
"""
import hashlib
import os
import zipfile

PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))

FILE_LIST = [
    "SKILL.md",
    "scripts/extract_text.py",
    "scripts/chunk_text.py",
    "scripts/retrieve.py",
    "references/rag-guide.md",
    "references/examples.md",
    "requirements.txt",
]

ZIP_NAME = "rag-document-chatbot.zip"


def main():
    zip_path = os.path.join(PACKAGE_DIR, ZIP_NAME)
    with zipfile.ZipFile(zip_path, "w") as z:
        for rel in FILE_LIST:
            # Fixed timestamp and permissions make the ZIP byte-identical for
            # identical file contents, so hashes are comparable across clones.
            info = zipfile.ZipInfo(rel, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(os.path.join(PACKAGE_DIR, rel), "rb") as f:
                z.writestr(info, f.read())
    with open(zip_path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    print("Wrote %s" % zip_path)
    print("Files: %d" % len(FILE_LIST))
    print("SHA-256: %s" % digest)


if __name__ == "__main__":
    main()
