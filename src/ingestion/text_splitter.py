"""Page-aware, paragraph-first token chunking for research PDFs."""
import re

try:
    import tiktoken
except ImportError:
    tiktoken = None

_HEADING_RE = re.compile(r"^(?:\d+(?:\.\d+)*\s+)?[A-Z][A-Z0-9 ,:()/-]{3,100}$")


def _encoding():
    if tiktoken is None:
        return None
    try:
        return tiktoken.get_encoding("cl100k_base")
    except Exception:
        return None


def create_chunks(pages, chunk_size=450, chunk_overlap=70):
    """Prefer paragraph boundaries, retain page/section metadata, and cap tokens."""
    chunks = []
    enc = _encoding()
    next_index = 0
    for page in pages or []:
        page_number = page.get("page_number", 0)
        raw = page.get("text", "") or ""
        if not raw.strip():
            continue
        paragraphs = [part.strip() for part in re.split(r"\n\s*\n", raw) if part.strip()]
        section = ""
        current, current_size = [], 0

        def count(text):
            return len(enc.encode(text)) if enc else max(1, len(re.findall(r"\w+|[^\w\s]", text)))

        def emit(parts):
            nonlocal next_index
            text = "\n\n".join(parts).strip()
            if text:
                chunks.append({
                    "text": text, "page_number": page_number, "chunk_index": next_index,
                    "section": section, "start_char": 0, "end_char": len(text),
                })
                next_index += 1

        for paragraph in paragraphs:
            if _HEADING_RE.match(paragraph) and len(paragraph) < 110:
                section = paragraph
            size = count(paragraph)
            if size > chunk_size:
                if current:
                    emit(current)
                    current, current_size = [], 0
                if enc:
                    tokens = enc.encode(paragraph)
                    step = max(1, chunk_size - chunk_overlap)
                    for start in range(0, len(tokens), step):
                        emit([enc.decode(tokens[start:start + chunk_size])])
                        if start + chunk_size >= len(tokens):
                            break
                else:
                    words = paragraph.split()
                    step = max(1, chunk_size - chunk_overlap)
                    for start in range(0, len(words), step):
                        emit([" ".join(words[start:start + chunk_size])])
                        if start + chunk_size >= len(words):
                            break
                continue
            if current and current_size + size > chunk_size:
                emit(current)
                overlap, overlap_size = [], 0
                for old in reversed(current):
                    old_size = count(old)
                    if overlap_size + old_size > chunk_overlap:
                        break
                    overlap.insert(0, old)
                    overlap_size += old_size
                current, current_size = overlap, overlap_size
            current.append(paragraph)
            current_size += size
        if current:
            emit(current)
    return chunks


if __name__ == "__main__":
    print("Page-aware token splitter loaded.")
