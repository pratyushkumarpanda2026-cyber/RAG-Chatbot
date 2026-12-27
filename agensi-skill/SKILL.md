---
name: rag-document-chatbot
description: Answers questions from the user's own TXT, PDF, PPTX or CSV documents using retrieval-augmented generation. Use when the user asks to chat with a document, ask questions about an uploaded file, query their notes, slides or CSV data, get answers grounded in their documents, or check whether a document contains an answer.
summary: Chat with your own documents. Extracts text from TXT, PDF, PPTX and CSV files, retrieves the relevant passages and answers only from them, saying clearly when the document does not contain the answer. No API keys required.
version: 1.1.0
tags:
  - rag
  - chatbot
  - documents
  - question-answering
keywords:
  - document chatbot
  - rag
  - ask questions about a file
use_cases:
  - Chat with study notes or reports
  - Ask questions about slide decks
  - Query a CSV data file with natural language
---

# RAG Document Chatbot

Answers questions from the user's own document. You (the agent) do the retrieval
and generation yourself, so no API keys or external accounts are needed.

## Files in this skill

- `scripts/extract_text.py` - extracts plain text from .txt, .pdf, .pptx and .csv;
  preserves CSV table structure and detects scanned PDFs
- `scripts/chunk_text.py` - splits text into overlapping chunks (JSON with ids)
- `scripts/retrieve.py` - ranks chunks by keyword overlap with a question
- `references/rag-guide.md` - short background on how retrieval-augmented generation works
- `references/examples.md` - worked examples of the expected answer format

## Step 1: Get the document

Ask the user to upload or provide the path of one document: .txt, .pdf, .pptx or
.csv. If they provide several, use the first one and tell them which file you use.

## Step 2: Extract the text

Write `scripts/extract_text.py` from this skill unchanged to a temporary file and
run it with the document path. The extracted text is printed to stdout. Save it
to a temporary text file, for example:

    python3 <temp-file> <document-path> > /tmp/document.txt

- If PDF extraction reports that `pypdf` is missing, install it with
  `pip install pypdf` and run the command again.
- If the script reports that a PDF is scanned (no extractable text), ask the
  user for an OCR'd or text-based version of the file. Do not try to answer
  questions from a scanned PDF.
- CSV output keeps the table structure: each line is `Row N:` followed by
  pipe-separated cells. The first row is usually the column header.

## Step 3: Split the text into chunks

Write `scripts/chunk_text.py` unchanged to a temporary file and run:

    python3 <temp-file> /tmp/document.txt /tmp/chunks.json

This creates a JSON array of text chunks, each with an `id`. Adjacent chunks
share up to 50 words of overlapping context, so information at a chunk
boundary is not lost.

## Step 4: Answer each question

For every question the user asks:

1. Write `scripts/retrieve.py` unchanged to a temporary file and run:

       python3 <temp-file> "<question>" /tmp/chunks.json 5

   This prints up to 5 of the most relevant chunks with a keyword `score`.
   Use 10 instead of 5 for large documents or broad questions, so relevant
   chunks are not cut off. A chunk with score 0 shares no recognized keywords
   with the question.
2. Select chunks by meaning as well. Keyword scores miss paraphrases: the
   question may use different words than the document (for example "created"
   where the document says "started"). Read `/tmp/chunks.json` and add any
   chunk that is relevant by meaning even when its score is 0. If every
   retrieved chunk has score 0, still do this semantic scan over the chunks
   before deciding that the answer is absent.
3. Answer using ONLY the selected chunks, following these rules:
   - Use simple English. Answer in 3-5 sentences, maximum 100 words.
   - Do not add facts that are not present in the selected chunks.
   - If the chunks do not contain the answer, say clearly: "The document does
     not contain the answer to this question." Do not guess or make up facts.
4. Verification pass, before giving the answer: list each factual claim in
   your draft answer and check it against the selected chunks one by one.
   Remove or rewrite any claim the chunks do not support. If the main claim
   of the answer is unsupported, give the "does not contain" answer from
   rule 3 instead.
5. End the answer with a `Source:` line listing the chunk ids you used, for
   example: `Source: chunks 2, 5`. Use `Source: none` when abstaining.

See `references/examples.md` for worked examples of this format, including a
question whose wording differs from the document.

## Step 5: Keep the conversation going

After each answer, invite the user to ask another question or to provide a
different document. The word `exit` ends the conversation.

## About

Based on the RAG-Chatbot project by pratyushkumarpanda2026-cyber
(github.com/pratyushkumarpanda2026-cyber/RAG-Chatbot), packaged as an Agensi
skill. The original project used a Gemini API key; this version needs none,
because the agent generates the answer itself.
