"""Turn uploaded files (PDF, DOCX, TXT, MD) into plain text."""
import io

MAX_BYTES = 5 * 1024 * 1024   # 5 MB upload cap
SUPPORTED = ["pdf", "docx", "txt", "md"]


def extract_text(filename: str, data: bytes, max_chars: int):
    """Return (text, was_truncated). Raises ValueError with a user-friendly message."""
    if len(data) > MAX_BYTES:
        raise ValueError("File is larger than 5 MB.")
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if ext in ("txt", "md"):
        text = data.decode("utf-8", errors="replace")
    elif ext == "pdf":
        text = _pdf(data)
    elif ext == "docx":
        text = _docx(data)
    elif ext == "doc":
        raise ValueError("Old .doc files are not supported. Save it as .docx or PDF and upload again.")
    else:
        raise ValueError(f"Unsupported file type '.{ext}'. Use PDF, DOCX, TXT or MD.")

    text = "\n".join(line.rstrip() for line in text.splitlines()).strip()
    if len(text) < 50:
        raise ValueError("No readable text found. If this is a scanned PDF or an image, "
                         "upload a text-based PDF, DOCX or TXT instead.")
    truncated = len(text) > max_chars
    return (text[:max_chars], truncated)


def _pdf(data: bytes) -> str:
    from pypdf import PdfReader
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            reader.decrypt("")
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception as e:
        raise ValueError(f"Could not read this PDF ({type(e).__name__}).")


def _docx(data: bytes) -> str:
    from docx import Document
    try:
        doc = Document(io.BytesIO(data))
        parts = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(c.text.strip() for c in row.cells))
        return "\n".join(parts)
    except Exception as e:
        raise ValueError(f"Could not read this DOCX ({type(e).__name__}).")
