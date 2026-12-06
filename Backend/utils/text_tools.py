import io
import re
from pypdf import PdfReader

SUPPORTED_EXTENSIONS = (".txt", ".md", ".pdf")


def extract_text(filename, data):
    """Plain text of an uploaded .txt, .md or .pdf file."""
    name = filename.lower()
    if name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(data))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    if name.endswith((".txt", ".md")):
        return data.decode("utf-8-sig", errors="replace")
    raise ValueError(f"Unsupported file type. Upload {', '.join(SUPPORTED_EXTENSIONS)}")


def split_into_chunks(text, size=1000, overlap=150):
    """Cut text into pieces of about `size` characters, keeping paragraphs together.

    Each piece is embedded separately, so a question finds just the part of
    the document that answers it. A paragraph longer than `size` is cut with
    a small overlap, so a sentence on the border is not lost.
    """
    text = re.sub(r"[ \t]+", " ", text).strip()
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]

    pieces = []
    for p in paragraphs:
        if len(p) <= size:
            pieces.append(p)
        else:
            step = size - overlap
            pieces.extend(p[i:i + size] for i in range(0, len(p), step))

    chunks, current = [], ""
    for piece in pieces:
        if current and len(current) + len(piece) + 2 > size:
            chunks.append(current)
            current = piece
        else:
            current = f"{current}\n\n{piece}" if current else piece
    if current:
        chunks.append(current)
    return chunks


def make_slug(name):
    """'Bella Hair Studio!' -> 'bella-hair-studio' (may be empty for non-Latin names)."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40]
