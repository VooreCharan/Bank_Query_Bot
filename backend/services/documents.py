"""Read uploaded documents (PDF or text) and pick the parts relevant to a question."""
import io
import re

MAX_BYTES = 5 * 1024 * 1024
MAX_PAGES = 60
MAX_CHARS = 120_000
ALLOWED = {'.pdf', '.txt'}

_STOP = set("""a an and are as at be by can do does for from how i if in is it me my of on or our
should so that the their them there this to was what when where which who why will with you your
please tell explain about any much many document file pdf statement letter""".split())


class DocumentError(ValueError):
    """A problem the user can fix (wrong type, too big, no text)."""


def extract_text(data: bytes, filename: str):
    """Return (text, pages). Raises DocumentError with a friendly message."""
    name = (filename or '').lower()
    ext = name[name.rfind('.'):] if '.' in name else ''
    if ext not in ALLOWED:
        raise DocumentError('Please upload a PDF or a .txt file.')
    if len(data) > MAX_BYTES:
        raise DocumentError('That file is over 5 MB. Please upload a smaller one.')
    if not data:
        raise DocumentError('That file is empty.')

    if ext == '.txt':
        for encoding in ('utf-8', 'utf-16', 'latin-1'):
            try:
                text = data.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        pages = 1
    else:
        from pypdf import PdfReader
        try:
            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted:
                try:
                    reader.decrypt('')
                except Exception:
                    raise DocumentError('That PDF is password-protected. Please upload an unlocked copy.')
            pages = len(reader.pages)
            parts = []
            for page in reader.pages[:MAX_PAGES]:
                parts.append(page.extract_text() or '')
            text = '\n\n'.join(parts)
        except DocumentError:
            raise
        except Exception:
            raise DocumentError("Couldn't read that PDF. It may be damaged; please try another copy.")

    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text).strip()
    if len(re.sub(r'\W', '', text)) < 40:
        raise DocumentError("Couldn't find any text in that file. Scanned PDFs (photos of pages) "
                            "can't be read yet; please upload a text-based PDF.")
    return text[:MAX_CHARS], pages


def _words(text):
    return {w for w in re.findall(r'[a-z0-9ऀ-෿]+', text.lower()) if len(w) > 2 and w not in _STOP}


def relevant_excerpts(text, question, budget=7000, chunk_size=1400):
    """The document itself if short, else the chunks that best match the question (in order)."""
    if len(text) <= budget:
        return text
    paragraphs = re.split(r'\n\s*\n', text)
    chunks, current = [], ''
    for para in paragraphs:
        if len(current) + len(para) > chunk_size and current:
            chunks.append(current)
            current = ''
        current += para + '\n\n'
        while len(current) > chunk_size * 1.5:
            chunks.append(current[:chunk_size])
            current = current[chunk_size:]
    if current.strip():
        chunks.append(current)

    q = _words(question)
    scored = []
    for i, chunk in enumerate(chunks):
        words = _words(chunk)
        score = len(q & words)
        scored.append((score, -i, i))
    # Always keep the start (title, parties, summary), then the best matches
    picked = {0}
    for score, _, i in sorted(scored, reverse=True):
        if sum(len(chunks[j]) for j in picked) + len(chunks[i]) > budget:
            continue
        picked.add(i)
    return '\n[...]\n'.join(chunks[i].strip() for i in sorted(picked))
