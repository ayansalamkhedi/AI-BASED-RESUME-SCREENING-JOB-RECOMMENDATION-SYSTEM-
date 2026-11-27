"""Extract readable text from PDF and DOCX resume files."""
from io import BytesIO
from pathlib import Path

from docx import Document
from pypdf import PdfReader

ALLOWED_EXTENSIONS = {".pdf", ".docx"}


def extract_resume_text(file_storage) -> str:
    """Extract text from a Werkzeug FileStorage upload without saving it to disk."""
    filename = (file_storage.filename or "").strip()
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Please upload a PDF or DOCX file.")

    data = file_storage.read()
    file_storage.stream.seek(0)
    if not data:
        raise ValueError("The uploaded file is empty. Please choose another file.")

    try:
        if extension == ".pdf":
            reader = PdfReader(BytesIO(data))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        else:
            document = Document(BytesIO(data))
            paragraphs = [p.text for p in document.paragraphs if p.text.strip()]
            table_text = [cell.text for table in document.tables for row in table.rows for cell in row.cells]
            text = "\n".join(paragraphs + table_text)
    except Exception as exc:
        raise ValueError("Could not read this file. Please upload a valid, text-based PDF or DOCX.") from exc

    text = text.strip()
    if not text:
        raise ValueError("No readable text was found. If this is a scanned PDF, run OCR on it first.")
    return text
