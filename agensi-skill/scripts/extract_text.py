"""Extract plain text from a .txt, .pdf, .pptx or .csv file.

Usage: python3 extract_text.py <document-path>
Prints the extracted text to stdout. Errors go to stderr with exit code 1.
"""
import csv
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET


def read_txt(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def read_csv(path):
    rows = []
    with open(path, "r", encoding="utf-8", errors="replace", newline="") as f:
        for row in csv.reader(f):
            rows.append(" ".join(row))
    return "\n".join(rows)


def read_pptx(path):
    # A .pptx file is a ZIP archive of XML. Parse the slide text with the
    # standard library so no third-party package is needed.
    with zipfile.ZipFile(path) as z:
        slide_names = [
            n for n in z.namelist()
            if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)
        ]
        slide_names.sort(
            key=lambda n: int(re.search(r"\d+", os.path.basename(n)).group())
        )
        parts = []
        for name in slide_names:
            root = ET.fromstring(z.read(name))
            for elem in root.iter():
                if elem.tag.endswith("}t") and elem.text:
                    parts.append(elem.text)
    return "\n".join(parts)


def read_pdf(path):
    try:
        from pypdf import PdfReader
    except ImportError:
        sys.exit(
            "PDF extraction needs the 'pypdf' package. "
            "Install it with: pip install pypdf"
        )
    reader = PdfReader(path)
    parts = []
    for page in reader.pages:
        parts.append(page.extract_text() or "")
    return "\n".join(parts)


def load_file(path):
    ext = os.path.splitext(path)[1].lower()
    readers = {
        ".txt": read_txt,
        ".csv": read_csv,
        ".pptx": read_pptx,
        ".pdf": read_pdf,
    }
    if ext not in readers:
        sys.exit(
            "Unsupported file format: " + (ext or "(none)") +
            ". Supported formats: .txt .pdf .pptx .csv"
        )
    return readers[ext](path)


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 extract_text.py <document-path>")
    path = sys.argv[1]
    if not os.path.isfile(path):
        sys.exit("File not found: " + path)
    text = load_file(path)
    if not text.strip():
        sys.exit(
            "The file contains no readable text. "
            "It may be a scanned image PDF or an empty file."
        )
    sys.stdout.write(text)


if __name__ == "__main__":
    main()
