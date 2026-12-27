"""Rank document chunks by keyword overlap with a question.

Usage: python3 retrieve.py <question> <chunks-file> [top_k]
<chunks-file> is the JSON array written by chunk_text.py.
Prints a JSON array of the top_k most relevant chunks:
[{"id": 1, "text": "...", "score": 4}, ...]
score = number of distinct question words (stopwords excluded) found in the
chunk. Chunks with score 0 share no keywords with the question.
"""
import json
import re
import sys

STOPWORDS = set(
    "a an and are as at be but by can could do does for from how i if in is it "
    "may might of on or should that the this to was we what when where which "
    "who why will with would you your".split()
)


def words(text):
    # Single letters are noise from possessives and contractions ("Python's").
    return {
        w for w in re.findall(r"[a-z0-9]+", text.lower())
        if len(w) > 1 or w.isdigit()
    }


def main():
    if len(sys.argv) < 3:
        sys.exit("Usage: python3 retrieve.py <question> <chunks-file> [top_k]")
    question = sys.argv[1]
    top_k = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    with open(sys.argv[2], "r", encoding="utf-8") as f:
        chunks = json.load(f)
    qwords = words(question) - STOPWORDS
    if not qwords:
        qwords = words(question)
    scored = []
    for chunk in chunks:
        score = len(qwords & words(chunk["text"]))
        scored.append({"id": chunk["id"], "text": chunk["text"], "score": score})
    scored.sort(key=lambda c: (-c["score"], c["id"]))
    json.dump(scored[:top_k], sys.stdout, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
