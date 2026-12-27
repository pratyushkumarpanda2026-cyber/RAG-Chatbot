"""Split plain text into chunks for retrieval.

Usage: python3 chunk_text.py <text-file> <chunks-output-file>
Reads a UTF-8 text file and writes a JSON array to the output file:
[{"id": 1, "text": "..."}, ...]
Lines are kept together where possible; lines longer than MAX_WORDS are
split on word boundaries with OVERLAP_WORDS of overlap.
"""
import json
import sys

MAX_WORDS = 250
OVERLAP_WORDS = 50


def split_long_line(line):
    words = line.split()
    parts = []
    start = 0
    step = MAX_WORDS - OVERLAP_WORDS
    while start < len(words):
        parts.append(" ".join(words[start:start + MAX_WORDS]))
        start += step
    return parts


def chunk_text(text):
    chunks = []
    current = ""
    current_words = 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        line_words = len(line.split())
        if line_words > MAX_WORDS:
            if current:
                chunks.append(current)
                current, current_words = "", 0
            chunks.extend(split_long_line(line))
            continue
        if current and current_words + line_words > MAX_WORDS:
            chunks.append(current)
            current, current_words = "", 0
        current = (current + "\n" + line).strip()
        current_words += line_words
    if current:
        chunks.append(current)
    return [{"id": i + 1, "text": c} for i, c in enumerate(chunks)]


def main():
    if len(sys.argv) != 3:
        sys.exit("Usage: python3 chunk_text.py <text-file> <chunks-output-file>")
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        text = f.read()
    chunks = chunk_text(text)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(chunks, f, indent=2)
    print("Wrote %d chunks to %s" % (len(chunks), sys.argv[2]))


if __name__ == "__main__":
    main()
