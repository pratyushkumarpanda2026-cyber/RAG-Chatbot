# Worked examples

All numbers below come from a real run of `extract_text.py` and
`chunk_text.py` (default size 250, overlap 50) on the sample document, and from
a real `retrieve.py search` run. `tests/test_docs.py` recomputes them and fails
if they stop matching.

## Sample document

```text
Python is a high-level programming language.
It emphasizes code readability and a clean syntax.
Guido van Rossum started Python in the late 1980s.
Python supports multiple programming paradigms.
These include procedural, object-oriented and functional styles.
The language uses dynamic typing and garbage collection.
Python's standard library is large and mature.
It includes modules for files, networks and web services.
Many beginners choose Python for its simple syntax.
Python is used in web development, data science and automation.
The Python Package Index hosts thousands of third-party libraries.
Virtual environments keep project dependencies separate.
Python decorators modify the behavior of functions.
A decorator is written with the at sign syntax.
Decorators can register functions or add logging.
Python classes support inheritance and composition.
The zen of Python highlights simplicity and clarity.
Python 2 was retired in 2020.
Python 3 is the current mainstream version.
Early Python versions influenced ABC and Modula-3.
The language name comes from Monty Python's Flying Circus.
PEP 8 defines the style guide for Python code.
Many companies run critical services on Python.
Researchers use Python for simulations and machine learning.
Automated tests can be written with the unittest module.
Python's philosophy favors explicit over implicit ideas.
Many tutorials start with printing hello world.
Libraries like Flask simplify web development.
Data analysts use Python for cleaning and exploring data.
Automation scripts save hours of repetitive work.
The Python community conferences are friendly and open.
Games can be built with Pygame.
Web APIs can be written with FastAPI.
Education systems often teach Python first.
```

## Real chunking output

```text
Chunk count: 2
Chunk 1: 200 words (overlap 0)
Chunk 2: 104 words (overlap 50)
```

Chunk 1 covers lines 1-27; chunk 2 covers lines 27-34 and starts with the last
50 words of chunk 1.

## Real search output

Question file containing `Who started Python?`:

```json
[
  {"id": 1, "score": 2, "source": "sample.txt", "location": "lines 1-27"},
  {"id": 2, "score": 2, "source": "sample.txt", "location": "lines 27-34"}
]
```

Both chunks match: chunk 1 contains "started" and "Python"; chunk 2 contains
"start" (line 27) and "Python". Read the full text with
`show --chunks chunks.json --ids 1` before answering.

## Example 1: answer found in the document

User: "Who started Python and when?"

Answer:

> Guido van Rossum started Python in the late 1980s. Python is a high-level
> programming language that emphasizes code readability and a clean syntax.
> Source: chunk 1 (lines 1-27)

## Example 2: question wording differs from the document

User: "Who created it and when?" (meaning Python)

The word "created" does not appear in the document, so a keyword search can
return no match. Follow SKILL.md Step 5: retry with other word forms
("started"), then `show` with neighbours, then `batch`. Chunk 1 states who
started Python and when.

Answer:

> Guido van Rossum started Python in the late 1980s. The document presents
> Python as a high-level programming language with a clean, readable syntax.
> Source: chunk 1 (lines 1-27)

## Example 3: answer not in the document

User: "What is Python's market share in 2025?"

The document discusses Python's features and history but gives no market share
figures. Keyword matches on the word "Python" do not mean the answer is present.

Answer:

> The document does not contain the answer to this question. It discusses
> Python's features and history but gives no market share figures.
> Source: none

Do not invent a percentage or cite an outside source. Abstaining is correct.

## Example 4: conflicting passages

If two chunks state different facts about the same question, show both sides
with their IDs instead of choosing silently, for example:

> Chunk 1 (lines 1-27) says X, while chunk 2 (lines 27-34) says Y. The document
> contains both statements and does not resolve the conflict.
