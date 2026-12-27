---
name: rag-document-chatbot
description: Answers questions from the user's own TXT, PDF, PPTX or CSV documents using retrieval-augmented generation. Use when the user asks to chat with a document, ask questions about an uploaded file, query their notes, slides or CSV data, get answers grounded in their documents, or check whether a document contains an answer.
summary: Chat with your own documents. Extracts text from TXT, PDF, PPTX and CSV files, retrieves the relevant passages and answers only from them, saying clearly when the document does not contain the answer. No API keys required.
version: 1.0.0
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

- `scripts/extract_text.py` - extracts plain text from .txt, .pdf, .pptx and .csv
- `scripts/chunk_text.py` - splits text into chunks (JSON with ids)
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

If PDF extraction reports that `pypdf` is missing, install it with
`pip install pypdf` and run the command again. If the file contains no readable
text (for example a scanned image PDF), tell the user and ask for another file.

## Step 3: Split the text into chunks

Write `scripts/chunk_text.py` unchanged to a temporary file and run:

    python3 <temp-file> /tmp/document.txt /tmp/chunks.json

This creates a JSON array of text chunks, each with an `id`.

## Step 4: Answer each question

For every question the user asks:

1. Write `scripts/retrieve.py` unchanged to a temporary file and run:

       python3 <temp-file> "<question>" /tmp/chunks.json 3

   This prints the 3 most relevant chunks with a keyword `score`. A chunk with
   score 0 shares no keywords with the question.
2. Answer using ONLY the retrieved chunks, following these rules:
   - Use simple English. Answer in 3-5 sentences, maximum 100 words.
   - Do not add facts that are not present in the chunks.
   - If the chunks do not contain the answer, say clearly: "The document does
     not contain the answer to this question." Do not guess or make up facts.
   - If every retrieved chunk has score 0, first check whether any chunk is
     relevant by meaning. If none is relevant, give the "does not contain"
     answer above instead.
3. End the answer with a `Source:` line listing the chunk ids you used, for
   example: `Source: chunks 2, 5`.

See `references/examples.md` for worked examples of this format.

## Step 5: Keep the conversation going

After each answer, invite the user to ask another question or to provide a
different document. The word `exit` ends the conversation.

## About

Based on the RAG-Chatbot project by pratyushkumarpanda2026-cyber
(github.com/pratyushkumarpanda2026-cyber/RAG-Chatbot), packaged as an Agensi
skill. The original project used a Gemini API key; this version needs none,
because the agent generates the answer itself.
