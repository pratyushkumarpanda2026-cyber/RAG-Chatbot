# RAG Guide (reference)

Short background on retrieval-augmented generation (RAG), for the agent loading
this skill. You do not need to follow these steps yourself; the skill's scripts
already implement the pipeline.

## The pipeline

1. **Load** - read documents (TXT, PDF, PPTX, CSV).
2. **Clean** - remove noise and repeated formatting.
3. **Chunk** - split documents into smaller pieces that can be retrieved.
4. **Retrieve** - find the chunks relevant to the user's question.
5. **Generate** - give the retrieved evidence and the question to the model,
   which writes the answer grounded in that evidence.

The vector or keyword index is not a replacement for the original text: always
answer from the original chunk text, never from a summary of it.

## Chunking

- Smaller chunks make retrieval more focused, but can remove context or split a
  statement from its example.
- This skill keeps whole lines together and targets chunks of about 250 words,
  splitting only very long lines (with 50 words of overlap).
- Parent-child retrieval (index small child chunks, return larger parent
  context) is a possible improvement for large documents.

## Retrieval quality

- **Recall@K** - fraction of all relevant chunks found in the top K results.
- **Precision@K** - fraction of the top K retrieved chunks that are relevant.
- Keyword overlap (what `retrieve.py` uses) is simple and fast, but semantic
  similarity is better when wording differs between question and document.

## Faithfulness and abstention

- **Faithfulness** - how well the generated claims are supported by the supplied
  context. Newer models reduce hallucinations but do not eliminate them.
- A checker must compare claims with the original evidence, not with whether an
  answer merely sounds plausible.
- When evidence is insufficient, abstain: say the document does not contain the
  answer. This skill enforces that rule in Step 4 of SKILL.md.

## Verification

Before finalizing an answer, check each factual claim against the original
chunk text. Claims without supporting evidence must be removed or rewritten;
if the main claim is unsupported, abstain. Keyword scores are only a retrieval
aid: relevance must be judged by meaning, because paraphrased questions can
score 0 even when a relevant chunk exists. Adjacent chunks overlap by up to 50
words so that context at chunk boundaries is preserved.

## When RAG is not the right tool

- Structured database questions are often better answered with SQL.
- Exact calculations should use code, not the model.
- Current facts (prices, office holders, versions) may require live retrieval
  from authoritative sources instead of a static document.
