import os
import csv
from pypdf import PdfReader
from pptx import Presentation


def read_txt(path):
    with open(path, 'r', encoding='utf-8') as file:
        return file.read()


def read_pdf(path):
    reader = PdfReader(path)
    content = ""

    for page in reader.pages:
        content += (page.extract_text() or "") + "\n"

    return content


def read_pptx(path):
    presentation = Presentation(path)
    content = ""

    for slide in presentation.slides:
        for shape in slide.shapes:
            if hasattr(shape, "text"):
                content += shape.text + "\n"

    return content


def read_csv(path):
    content = []

    with open(path, 'r', encoding='utf-8') as file:
        reader = csv.reader(file)

        for row in reader:
            content.append(" ".join(row))

    return "\n".join(content)


def load_file(path):
    ext = os.path.splitext(path)[1].lower()

    if ext == ".txt":
        return read_txt(path)

    elif ext == ".pdf":
        return read_pdf(path)

    elif ext == ".pptx":
        return read_pptx(path)

    elif ext == ".csv":
        return read_csv(path)

    else:
        raise ValueError("Unsupported file format.")