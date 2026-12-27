"""Extract a document into a structured JSON document file.

Usage: python3 extract_text.py <input-file> <output-document.json> [--header | --no-header]

Supports .txt, .csv, .pdf and .pptx. The output JSON records the source file
name, its SHA-256, the format, warnings and a list of parts. TXT, PDF and
PPTX parts carry text with a location; CSV parts carry cells with a row
location and an optional header. The output file is written only after full
success; every failure is one line on stderr with a non-zero exit.

TXT: UTF-8 with any byte-order mark stripped; undecodable bytes are replaced
and reported with a count.
CSV: row 1 is a header only if its cells are all filled, unique and
non-numeric; --header and --no-header override this.
PDF: page by page with page numbers; pages with under 20 characters of text
are flagged as possibly needing OCR; an empty password is tried before a
password-protected PDF is reported.
PPTX: slide numbers, table cells, grouped shapes and speaker notes labelled
as notes.
"""
import argparse
import csv
import hashlib
import io
import json
import logging
import os
import sys


def fail(message):
    print("error: " + message, file=sys.stderr)
    sys.exit(1)


def read_bytes(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError as e:
        fail("cannot read file: %s" % e)


def decode_text(data):
    # utf-8-sig strips a byte-order mark; undecodable bytes are replaced and
    # counted so the warning can report how many.
    text = data.decode("utf-8-sig", errors="replace")
    replaced = text.count("�")
    warning = None
    if replaced:
        warning = "%d undecodable byte(s) replaced" % replaced
    return text, warning


def is_number(value):
    try:
        float(value)
        return True
    except ValueError:
        return False


def looks_like_header(cells):
    return (bool(cells)
            and all(cell.strip() for cell in cells)
            and len(set(cells)) == len(cells)
            and not any(is_number(cell) for cell in cells))


def parse_csv(text, header_mode):
    try:
        rows = [row for row in csv.reader(io.StringIO(text)) if row]
    except csv.Error as e:
        fail("cannot parse CSV: %s" % e)
    if not rows:
        fail("file contains no readable rows")
    header = None
    if header_mode is True or (header_mode is None and looks_like_header(rows[0])):
        header = rows[0]
        data_rows = rows[1:]
        first_row_number = 2
    else:
        data_rows = rows
        first_row_number = 1
    if not data_rows:
        fail("file contains no data rows")
    parts = [
        {"location": "row %d" % (first_row_number + i), "cells": row}
        for i, row in enumerate(data_rows)
    ]
    return header, parts


def extract_pdf(path):
    try:
        from pypdf import PdfReader
    except ImportError:
        fail("PDF extraction needs the 'pypdf' package. "
             "Install it with: pip install pypdf")
    # Keep failures to one clean line: pypdf logs parse warnings itself.
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        reader = PdfReader(path)
    except Exception as e:
        fail("cannot read PDF (corrupt or unsupported file): %s" % e)
    if reader.is_encrypted:
        try:
            result = reader.decrypt("")
        except Exception:
            result = 0
        if not result:
            fail("PDF is encrypted and requires a password")
    parts = []
    warnings = []
    try:
        if len(reader.pages) == 0:
            fail("PDF has no pages")
        for number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if len(text.strip()) < 20:
                warnings.append(
                    "page %d: under 20 characters of text; possibly needs OCR"
                    % number)
            if text.strip():
                parts.append({"location": "page %d" % number, "text": text})
    except SystemExit:
        raise
    except Exception as e:
        fail("cannot extract PDF text: %s" % e)
    if not parts:
        fail("PDF contains no extractable text; it may be a scanned image "
             "PDF - run OCR first or provide a text-based PDF")
    return parts, warnings


def shape_texts(shape):
    texts = []
    if getattr(shape, "has_text_frame", False) and shape.has_text_frame:
        texts.append(shape.text_frame.text)
    if getattr(shape, "has_table", False) and shape.has_table:
        for row in shape.table.rows:
            for cell in row.cells:
                texts.append(cell.text)
    if hasattr(shape, "shapes"):
        for sub in shape.shapes:
            texts.extend(shape_texts(sub))
    return texts


def extract_pptx(path):
    try:
        from pptx import Presentation
    except ImportError:
        fail("PPTX extraction needs the 'python-pptx' package. "
             "Install it with: pip install python-pptx")
    try:
        presentation = Presentation(path)
    except Exception as e:
        fail("cannot read PPTX (corrupt or unsupported file): %s" % e)
    parts = []
    try:
        for number, slide in enumerate(presentation.slides, start=1):
            texts = []
            for shape in slide.shapes:
                texts.extend(shape_texts(shape))
            text = "\n".join(t for t in texts if t and t.strip())
            if text.strip():
                parts.append({"location": "slide %d" % number, "text": text})
            if slide.has_notes_slide:
                frame = slide.notes_slide.notes_text_frame
                if frame is not None and frame.text.strip():
                    parts.append({"location": "slide %d notes" % number,
                                  "text": frame.text})
    except Exception as e:
        fail("cannot extract PPTX text: %s" % e)
    if not parts:
        fail("PPTX contains no readable text")
    return parts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="document to read: .txt .csv .pdf .pptx")
    parser.add_argument("output", help="document JSON to write")
    header = parser.add_mutually_exclusive_group()
    header.add_argument("--header", dest="header", action="store_true",
                        help="treat CSV row 1 as a header")
    header.add_argument("--no-header", dest="header", action="store_false",
                        help="treat CSV row 1 as data")
    parser.set_defaults(header=None)
    args = parser.parse_args(argv)
    if not os.path.isfile(args.input):
        fail("file not found: %s" % args.input)
    ext = os.path.splitext(args.input)[1].lower()
    data = read_bytes(args.input)
    doc = {
        "source": os.path.basename(args.input),
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    warnings = []
    if ext == ".txt":
        text, warning = decode_text(data)
        if warning:
            warnings.append(warning)
        if not text.strip():
            fail("file contains no readable text")
        doc["format"] = "txt"
        doc["parts"] = [{"location": "document", "text": text}]
    elif ext == ".csv":
        text, warning = decode_text(data)
        if warning:
            warnings.append(warning)
        header, parts = parse_csv(text, args.header)
        doc["format"] = "csv"
        doc["header"] = header
        doc["parts"] = parts
    elif ext == ".pdf":
        parts, pdf_warnings = extract_pdf(args.input)
        warnings.extend(pdf_warnings)
        doc["format"] = "pdf"
        doc["parts"] = parts
    elif ext == ".pptx":
        doc["format"] = "pptx"
        doc["parts"] = extract_pptx(args.input)
    else:
        fail("unsupported file format: %s. Supported: .txt .csv .pdf .pptx"
             % (ext or "(none)"))
    doc["warnings"] = warnings
    try:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(doc, f, indent=2, ensure_ascii=False)
    except OSError as e:
        fail("cannot write output file: %s" % e)
    for warning in warnings:
        print("warning: " + warning, file=sys.stderr)
    print("Wrote document with %d part(s) to %s" % (len(doc["parts"]), args.output))


if __name__ == "__main__":
    main()
