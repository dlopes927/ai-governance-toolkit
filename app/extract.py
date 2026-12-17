"""Turn an uploaded policy (PDF, Word, text or Markdown) into plain text.

Parsing untrusted files is the riskiest thing this app does, so it never happens
inside the web process. `extract_text()` runs this module as a short-lived child
process with memory and CPU limits and a timeout. If a file is malformed or
hostile, the child dies and the upload fails with a friendly message.

Headings found in Word files are written as "# Heading" lines so the matcher can
tell which section a sentence came from.
"""

import io
import json
import os
import re
# subprocess only ever runs this file with a fixed argument list (see extract_text).
import subprocess  # nosec B404
import sys
import zipfile

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_TEXT_CHARS = 400_000
MAX_PDF_PAGES = 300
MAX_DOCX_XML_BYTES = 25 * 1024 * 1024
CHILD_TIMEOUT_SECONDS = 40
CHILD_MEMORY_BYTES = 768 * 1024 * 1024
CHILD_CPU_SECONDS = 30

EXTENSIONS = {".pdf": "pdf", ".docx": "docx", ".txt": "text", ".md": "text", ".markdown": "text"}

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


class ExtractError(Exception):
    """A message that is safe to show to the user."""


def kind_for(filename: str) -> str:
    match = re.search(r"(\.[A-Za-z0-9]+)$", filename or "")
    kind = EXTENSIONS.get(match.group(1).lower()) if match else None
    if not kind:
        raise ExtractError("Upload a PDF, Word (.docx), text or Markdown file.")
    return kind


def clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()[:MAX_TEXT_CHARS]


# ---------- parsers (run in the child process) ----------

def _text(data: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _docx(data: bytes) -> str:
    from defusedxml import ElementTree  # safe against entity-expansion and external-entity tricks

    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        try:
            info = zf.getinfo("word/document.xml")
        except KeyError:
            raise ExtractError("That Word file has no document body.")
        if info.file_size > MAX_DOCX_XML_BYTES:
            raise ExtractError("That Word file is too large to read.")
        root = ElementTree.fromstring(zf.read(info))
    lines = []
    for para in root.iter(W + "p"):
        style = para.find(f"{W}pPr/{W}pStyle")
        style_name = (style.get(W + "val") or "") if style is not None else ""
        parts = []
        for node in para.iter():
            if node.tag == W + "t" and node.text:
                parts.append(node.text)
            elif node.tag == W + "tab":
                parts.append(" ")
            elif node.tag in (W + "br", W + "cr"):
                parts.append("\n")
        line = "".join(parts).strip()
        if not line:
            lines.append("")
        elif re.match(r"(?i)(heading|title)", style_name):
            lines.append(f"# {line}")
        elif para.find(f"{W}pPr/{W}numPr") is not None:
            lines.append(f"- {line}")
        else:
            lines.append(line)
    return "\n".join(lines)


def _pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        raise ExtractError("That PDF is password-protected. Remove the password and upload it again.")
    if len(reader.pages) > MAX_PDF_PAGES:
        raise ExtractError(f"That PDF has more than {MAX_PDF_PAGES} pages.")
    pages = []
    total = 0
    for p in reader.pages:
        text = p.extract_text() or ""
        pages.append(text)
        total += len(text)
        if total > MAX_TEXT_CHARS:
            break
    return "\n\n".join(pages)


PARSERS = {"text": _text, "docx": _docx, "pdf": _pdf}


def _child() -> None:
    _limit_self()  # before touching any untrusted bytes
    kind = sys.argv[1]
    data = sys.stdin.buffer.read(MAX_UPLOAD_BYTES + 1)
    try:
        text = clean(PARSERS[kind](data))
        out = {"ok": True, "text": text}
    except ExtractError as e:
        out = {"ok": False, "error": str(e)}
    except Exception:
        out = {"ok": False, "error": "That file couldn't be read. It may be damaged, or saved in a format we don't support."}
    sys.stdout.write(json.dumps(out))


def _limit_self() -> None:
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (CHILD_MEMORY_BYTES, CHILD_MEMORY_BYTES))
    resource.setrlimit(resource.RLIMIT_CPU, (CHILD_CPU_SECONDS, CHILD_CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))


# ---------- called by the web app ----------

def extract_text(filename: str, data: bytes) -> str:
    """Extract text from an uploaded file in a sandboxed child process. Raises ExtractError."""
    kind = kind_for(filename)
    if len(data) > MAX_UPLOAD_BYTES:
        raise ExtractError("That file is larger than 5 MB.")
    if not data:
        raise ExtractError("That file is empty.")
    try:
        # Fixed argument list: this interpreter, isolated mode, this file. No shell, no user input in argv.
        result = subprocess.run(  # nosec B603
            [sys.executable, "-I", os.path.abspath(__file__), kind],
            input=data,
            capture_output=True,
            timeout=CHILD_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        raise ExtractError("Reading that file took too long. Try a smaller file, or paste the text instead.")
    try:
        out = json.loads(result.stdout or b"{}")
    except ValueError:
        out = {}
    if not out.get("ok"):
        raise ExtractError(out.get("error") or "That file couldn't be read. Try pasting the text instead.")
    text = out["text"]
    if len(text) < 40:
        raise ExtractError("No readable text found. If it's a scanned PDF, paste the text instead.")
    return text


if __name__ == "__main__":
    _child()
