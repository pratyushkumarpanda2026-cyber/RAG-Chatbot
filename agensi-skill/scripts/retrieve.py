"""Search, show and batch commands over a chunks file.

Usage:
  python3 retrieve.py search --chunks chunks.json --query-file question.txt [--top-k 5] [--offset 0]
  python3 retrieve.py show --chunks chunks.json --ids 4,5 [--neighbors 1]
  python3 retrieve.py batch --chunks chunks.json [--start 0] [--count 20]

Matching is case-insensitive whole-word matching with simple ending
normalisation (plurals and -ing/-ed endings). It is keyword search, not
semantic search. Only chunks scoring above zero are returned, ordered by
score then ID. The query is read from a file so no shell parses user text.
"""
import argparse
import json
import sys
import unicodedata

DEFAULT_TOP_K = 5
DEFAULT_BATCH_COUNT = 20
MAX_OUTPUT_CHARS = 12000

STOPWORDS = set(
    "a an and are as at be but by can could do does for from how i if in is it "
    "may might of on or should that the this to was we what when where which "
    "who why will with would you your".split()
)


def fail(message):
    print("error: " + message, file=sys.stderr)
    sys.exit(1)


def tokenize(text):
    # Keeps combining marks inside words so scripts such as Hindi are not
    # cut apart at vowel signs.
    tokens = []
    current = []
    for ch in text.lower():
        if ch.isalnum() or ch == "_" or unicodedata.category(ch).startswith("M"):
            current.append(ch)
        else:
            if current:
                tokens.append("".join(current))
                current = []
    if current:
        tokens.append("".join(current))
    return tokens


def normalize(word):
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith(("ses", "xes", "zes", "ches", "shes")):
        return word[:-2]
    if len(word) > 5 and word.endswith("ing"):
        return word[:-3]
    if len(word) > 4 and word.endswith("ed"):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def load_chunks(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except OSError as e:
        fail("cannot read chunks file: %s" % e)
    except json.JSONDecodeError as e:
        fail("invalid JSON in chunks file: %s" % e)
    if not isinstance(data, dict) or not isinstance(data.get("chunks"), list):
        fail("chunks file is missing the 'chunks' list")
    chunks = data["chunks"]
    if not chunks:
        fail("chunks file contains no chunks")
    for c in chunks:
        if not isinstance(c, dict) or "id" not in c or "text" not in c:
            fail("chunks file has a chunk with a missing id or text")
    return data.get("source", "unknown"), chunks


def chunk_entry(source, c):
    return {
        "id": c["id"],
        "source": source,
        "location": c.get("location", ""),
        "overlap_words": c.get("overlap_words", 0),
        "text": c["text"],
    }


def emit_capped(entries):
    out = []
    total = 0
    skipped = 0
    for e in entries:
        size = len(e["text"])
        if total + size > MAX_OUTPUT_CHARS:
            skipped += 1
            continue
        total += size
        out.append(e)
    print(json.dumps(out, indent=2, ensure_ascii=False))
    if skipped:
        print("Output capped at %d characters: %d chunk(s) not shown; "
              "request fewer." % (MAX_OUTPUT_CHARS, skipped), file=sys.stderr)


def cmd_search(args):
    source, chunks = load_chunks(args.chunks)
    try:
        with open(args.query_file, "r", encoding="utf-8") as f:
            query = f.read()
    except OSError as e:
        fail("cannot read query file: %s" % e)
    qtokens = [t for t in tokenize(query) if t not in STOPWORDS]
    if not qtokens:
        fail("query has no searchable words (stopwords only)")
    qnorm = {normalize(t) for t in qtokens}
    scored = []
    for c in chunks:
        cnorm = {normalize(t) for t in tokenize(c["text"])}
        score = len(qnorm & cnorm)
        if score > 0:
            scored.append({
                "id": c["id"],
                "score": score,
                "source": source,
                "location": c.get("location", ""),
            })
    scored.sort(key=lambda c: (-c["score"], c["id"]))
    if not scored:
        print("No matching chunks.", file=sys.stderr)
        print("[]")
        return
    page = scored[args.offset:args.offset + args.top_k]
    print(json.dumps(page, indent=2, ensure_ascii=False))
    remaining = len(scored) - args.offset - len(page)
    if remaining > 0:
        print("%d more matching chunk(s) remain; use --offset %d"
              % (remaining, args.offset + len(page)), file=sys.stderr)


def cmd_show(args):
    source, chunks = load_chunks(args.chunks)
    by_id = {c["id"]: c for c in chunks}
    try:
        ids = [int(x) for x in args.ids.split(",") if x.strip()]
    except ValueError:
        fail("ids must be comma-separated whole numbers")
    if not ids:
        fail("no ids given")
    if args.neighbors < 0:
        fail("neighbors must not be negative")
    selected = []
    for i in ids:
        if i not in by_id:
            print("warning: id %d not found" % i, file=sys.stderr)
        for j in range(i - args.neighbors, i + args.neighbors + 1):
            if j in by_id and j not in selected:
                selected.append(j)
    selected.sort()
    emit_capped([chunk_entry(source, by_id[j]) for j in selected])


def cmd_batch(args):
    source, chunks = load_chunks(args.chunks)
    if args.start < 0:
        fail("start must not be negative")
    if args.count < 1:
        fail("count must be at least 1")
    page = chunks[args.start:args.start + args.count]
    if not page:
        print("No chunks in this range.", file=sys.stderr)
        print("[]")
        return
    emit_capped([chunk_entry(source, c) for c in page])
    remaining = len(chunks) - (args.start + len(page))
    if remaining > 0:
        print("%d more chunk(s) remain; use --start %d"
              % (remaining, args.start + len(page)), file=sys.stderr)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="retrieve.py", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("search", help="rank chunks by keyword match")
    s.add_argument("--chunks", required=True)
    s.add_argument("--query-file", required=True)
    s.add_argument("--top-k", type=int, default=DEFAULT_TOP_K)
    s.add_argument("--offset", type=int, default=0)
    h = sub.add_parser("show", help="full text of selected ids with neighbours")
    h.add_argument("--chunks", required=True)
    h.add_argument("--ids", required=True)
    h.add_argument("--neighbors", type=int, default=0)
    b = sub.add_parser("batch", help="full text of chunks in a range")
    b.add_argument("--chunks", required=True)
    b.add_argument("--start", type=int, default=0)
    b.add_argument("--count", type=int, default=DEFAULT_BATCH_COUNT)
    args = parser.parse_args(argv)
    if args.command == "search":
        if args.top_k < 1:
            fail("top-k must be a whole number of at least 1")
        if args.offset < 0:
            fail("offset must not be negative")
        cmd_search(args)
    elif args.command == "show":
        cmd_show(args)
    else:
        cmd_batch(args)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        fail("unexpected error: %s" % e)
