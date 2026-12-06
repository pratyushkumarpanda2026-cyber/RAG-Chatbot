
import requests
import tkinter as tk
from tkinter import filedialog
from PROJECT import load_file
root = tk.Tk()
root.withdraw()

file_path = filedialog.askopenfilename(
    title="Select your notes",
    filetypes=[
        ("Supported files", "*.txt *.pdf *.pptx *.csv"),
        ("All files", "*.*")
    ]
)

root.destroy()
if not file_path:
    print("No file selected. Exiting.")
    exit()

try:
    document_text = load_file(file_path)

    if not document_text.strip():
        print("The selected file contains no readable text.")
        exit()

    print("File loaded successfully!")

except FileNotFoundError:
    print("File not found.")
    exit()

except ValueError as e:
    print(e)
    exit()

except Exception as e:
    print("Error loading file:", e)
    exit()
notes = []

for line in document_text.splitlines():
    if line.strip():
        notes.append(line)
def retrieve(question, notes):

    question_words = question.lower().split()

    relevant_notes = []

    for note in notes:
        for word in question_words:
            if word in note.lower().split():
                relevant_notes.append(note)
                break

    if relevant_notes:
        return "\n".join(relevant_notes)

    return "No relevant information found in the document."

def augment(question, context):

    prompt = f"""
You are a helpful AI assistant.

Answer the question using the context provided.

Rules:
- Use simple English.
- Answer in 3-5 sentences.
- Maximum 100 words.
- Do not generate random characters or codes.
- Do not include unnecessary text.
- If the answer is not present in the context,
  clearly say that the document does not contain the answer.

Question: {question}

Context: {context}
"""

    return prompt
def generate_response(prompt):

    api_key = "Place Your API-KEY"

    url = "PLACE YOUR MODEL SPECIFIC LINK WHICH WORKS ON YOUR API-KEY, U CAN GENERATE FREE API-KEY FROM groq.com or Gemini API-KEY"

    data = {
        "contents": [
            {
                "parts": [
                    {"text": prompt}
                ]
            }
        ]
    }

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key
    }

    response = requests.post(
        url,
        headers=headers,
        json=data,
        timeout=30
    )

    response.raise_for_status()

    result = response.json()

    answer = result["candidates"][0]["content"]["parts"][0]["text"]

    return answer
while True:

    question = input("\nEnter Your Question (or exit): ")

    if question.lower() == "exit":
        print("Chatbot closed.")
        break

    context = retrieve(question, notes)

    prompt = augment(question, context)

    try:
        answer = generate_response(prompt)
        print("\nAI:", answer)

    except requests.exceptions.RequestException as e:
        print("API connection error:", e)

    except (KeyError, IndexError, TypeError):
        print("Could not understand the API response.")
