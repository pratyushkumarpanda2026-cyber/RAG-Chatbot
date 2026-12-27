# RAG Guide (reference)

Short background on retrieval-augmented generation (RAG) for the agent loading
this skill. The scripts implement the pipeline; this file explains it.

## The pipeline

1. **Load** - `extract_text.py` reads TXT, CSV, PDF or PPTX into a structured
   document JSON with a source SHA-256, per-part locations and warnings.
2. **Chunk** - `chunk_text.py` splits the document into overlapping chunks.
   Size is a hard maximum in words including the overlap; chunks never cross a
   page or slide boundary; CSV chunks are whole rows with the header repeated.
3. **Retrieve** - `retrieve.py search` ranks chunks by whole-word keyword
   match with simple ending normalisation. `show` reads full text of selected
   chunks with neighbours; `batch` lists the document in ranges.
4. **Generate** - you answer only from retrieved chunk text and cite chunk ID
   and location for each factual claim.

The index is not a replacement for the original text: always answer from the
original chunk text, never from a summary of it.

## Real example numbers

From a real run on the sample document in `examples.md` (default size 250,
overlap 50):

```text
Chunk count: 2
Chunk 1: 200 words (overlap 0)
Chunk 2: 104 words (overlap 50)
```

`tests/test_docs.py` recomputes these numbers and fails if the documentation
drifts from the scripts.

## Retrieval quality

- **Recall@K** - fraction of all relevant chunks found in the top K results.
- **Precision@K** - fraction of the top K retrieved chunks that are relevant.
- Keyword matching is fast but misses paraphrases; widen the search with other
  word forms, neighbours and batches before concluding anything is absent.

## Verification

Before finalizing an answer, check each factual claim against its cited chunk.
Claims without supporting evidence must be removed or rewritten; if the main
claim is unsupported, abstain. If passages conflict, show both sides with
their chunk IDs. Keyword scores are only a retrieval aid - relevance must be
judged by meaning.

## Limits

- Keyword search, not semantic search.
- No OCR: scanned pages are warnings, not readable text.
- Hallucination is not eliminated by a stronger model.
- Tables and layout can lose meaning during extraction.
- Word-based sizing assumes spaces between words.

## When RAG is not the right tool

- Structured database questions are often better answered with SQL.
- Exact calculations should use code, not the model.
- Current facts may require live retrieval from authoritative sources instead
  of a static document.
