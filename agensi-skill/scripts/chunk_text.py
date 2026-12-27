"""Split an extracted document into overlapping chunks.

Usage: python3 chunk_text.py <document.json> <chunks.json> [--size N] [--overlap N]

<document.json> is written by extract_text.py. It records the source file
name, its SHA-256, the format and a list of parts. Each part has a location
("page 2", "slide 1", "slide 1 notes", "document") and text. CSV documents
instead carry a header (a list of cell strings or null) and parts with cells.

Chunks never cross a part boundary, so a chunk never crosses a page or slide
boundary. CSV chunks are built from whole rows without overlap; the header is
repeated in every chunk and counts toward the size.

Size contract: size is a hard maximum in words and includes the overlap.
Pieces are non-overlapping and hold at most (size - overlap) words. Overlap is
added once, here: each chunk after the first piece of a part starts with the
last N words of the previous chunk, N = min(overlap, words in that chunk).
Dropping the first overlap_words words of every chunk and joining the rest
reproduces the extracted word sequence exactly.

Defaults: size 250, overlap 50.
"""
import argparse
import json
import sys

DEFAULT_SIZE = 250
DEFAULT_OVERLAP = 50


def fail(message):
    print("error: " + message, file=sys.stderr)
    sys.exit(1)


def tag_lines(text):
    tagged = []
    for number, line in enumerate(text.splitlines(), start=1):
        for word in line.split():
            tagged.append((word, number))
    return tagged


def line_location(piece):
    first = piece[0][1]
    last = piece[-1][1]
    if first == last:
        return "line %d" % first
    return "lines %d-%d" % (first, last)


def chunk_rows(doc, size):
    header = doc.get("header")
    header_line = "Header: " + " | ".join(header) if header else None
    header_words = len(header_line.split()) if header_line else 0
    chunks = []
    current_lines = []
    current_words = 0
    current_labels = []

    def flush(oversize_line=None, oversize_label=None):
        nonlocal current_lines, current_words, current_labels
        if not current_labels and oversize_line is None:
            return
        if oversize_line is not None:
            lines = ([header_line] if header_line else []) + [oversize_line]
            chunks.append({
                "id": len(chunks) + 1,
                "text": "\n".join(lines),
                "location": oversize_label,
                "overlap_words": 0,
                "oversize": True,
            })
            return
        lines = ([header_line] if header_line else []) + current_lines
        if len(current_labels) == 1:
            location = current_labels[0]
        else:
            location = "%s to %s" % (current_labels[0], current_labels[-1])
        chunks.append({
            "id": len(chunks) + 1,
            "text": "\n".join(lines),
            "location": location,
            "overlap_words": 0,
        })
        current_lines = []
        current_words = 0
        current_labels = []

    for part in doc["parts"]:
        label = part["location"]
        row_line = "%s: %s" % (label, " | ".join(part["cells"]))
        row_words = len(row_line.split())
        if header_words + row_words > size:
            flush()
            flush(oversize_line=row_line, oversize_label=label)
            continue
        if current_labels and current_words + row_words > size:
            flush()
        if not current_labels and header_line:
            current_words = header_words
        current_lines.append(row_line)
        current_words += row_words
        current_labels.append(label)
    flush()
    return chunks


def chunk_document(doc, size, overlap):
    if doc.get("format") == "csv":
        return chunk_rows(doc, size)
    target = size - overlap
    chunks = []
    for part in doc["parts"]:
        text = part.get("text", "")
        if doc.get("format") == "txt":
            tagged = tag_lines(text)
        else:
            tagged = [(word, None) for word in text.split()]
        if not tagged:
            continue
        previous_chunk_words = None
        for i in range(0, len(tagged), target):
            piece = tagged[i:i + target]
            piece_words = [word for word, _ in piece]
            if previous_chunk_words is None:
                n = 0
                chunk_words = piece_words
            else:
                n = min(overlap, len(previous_chunk_words))
                chunk_words = (previous_chunk_words[-n:] if n else []) + piece_words
            if len(chunk_words) > size:
                fail("internal error: chunk exceeds the size limit")
            if doc.get("format") == "txt":
                location = line_location(piece)
            else:
                location = part["location"]
            chunks.append({
                "id": len(chunks) + 1,
                "text": " ".join(chunk_words),
                "location": location,
                "overlap_words": n,
            })
            previous_chunk_words = chunk_words
    return chunks


def load_document(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            doc = json.load(f)
    except OSError as e:
        fail("cannot read document file: %s" % e)
    except json.JSONDecodeError as e:
        fail("invalid JSON in document file: %s" % e)
    if not isinstance(doc, dict) or not isinstance(doc.get("parts"), list):
        fail("document file is missing required fields (source, sha256, format, parts)")
    for key in ("source", "sha256", "format"):
        if key not in doc:
            fail("document file is missing required field: %s" % key)
    return doc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", help="document JSON written by extract_text.py")
    parser.add_argument("output", help="chunks JSON to write")
    parser.add_argument("--size", type=int, default=DEFAULT_SIZE,
                        help="hard maximum words per chunk, including overlap")
    parser.add_argument("--overlap", type=int, default=DEFAULT_OVERLAP,
                        help="words of overlap carried into the next chunk")
    args = parser.parse_args(argv)
    if args.size < 1:
        fail("size must be at least 1")
    if args.overlap < 0:
        fail("overlap must not be negative")
    if args.overlap >= args.size:
        fail("overlap must be smaller than size")
    doc = load_document(args.document)
    try:
        chunks = chunk_document(doc, args.size, args.overlap)
    except (KeyError, TypeError) as e:
        fail("document file has an unexpected structure: %s" % e)
    output = {
        "source": doc["source"],
        "sha256": doc["sha256"],
        "format": doc["format"],
        "size": args.size,
        "overlap": args.overlap,
        "chunks": chunks,
    }
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print("Wrote %d chunks to %s" % (len(chunks), args.output))


if __name__ == "__main__":
    main()
