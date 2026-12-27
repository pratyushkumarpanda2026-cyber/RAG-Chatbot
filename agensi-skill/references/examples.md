# Worked examples

These examples show the expected answer format of this skill. They use the
sample document below. Chunk ids depend on how `chunk_text.py` splits your own
document, so always use the ids from your own `/tmp/chunks.json`.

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

With this document, `chunk_text.py` produces 2 chunks: chunk 1 holds the first
33 lines and chunk 2 holds the last line.

## Example 1: answer found in the document

User: "Who started Python and when?"

Retrieval: chunk 1 has the highest keyword score and contains the relevant line.

Answer:

> Guido van Rossum started Python in the late 1980s. Python is a high-level
> programming language that emphasizes code readability and a clean syntax.
> It supports procedural, object-oriented and functional programming styles.
> Source: chunk 1

## Example 2: another answer from the same chunk

User: "How do decorators work?"

Answer:

> Python decorators modify the behavior of functions. A decorator is written
> with the at sign syntax. Decorators can register functions or add logging.
> Source: chunk 1

## Example 3: answer not in the document

User: "What is Python's market share in 2025?"

Retrieval: chunks match only the generic word "Python". A keyword score above
zero does not mean the answer is present - judge relevance by meaning.

Answer:

> The document does not contain the answer to this question. It discusses
> Python's features and history but gives no market share figures.
> Source: none

Do not invent a percentage or cite an outside source. Abstaining is the correct
behavior here.

## Example 4: question wording differs from the document

User: "Who created it and when?" (meaning Python)

Retrieval: the only meaningful question word is "created". The document says
"started" instead, so keyword scores can be 0 for every chunk. The semantic
scan in Step 4 still finds chunk 1, because it states who started Python and
when. This is why retrieval never relies on keyword scores alone.

Answer:

> Guido van Rossum started Python in the late 1980s. The document presents
> Python as a high-level programming language with a clean, readable syntax.
> Source: chunk 1
