"""Optional meaning-based matching through a local Ollama embedding model.

Off unless OLLAMA_URL is set. With it on, passages that say the same thing in
other words still rank. The default model, nomic-embed-text, is about 270 MB and
is unloaded a couple of minutes after use (keep_alive), so it doesn't sit in
memory all day. If Ollama is down, matching falls back to words only.

Requirement vectors are cached in the database, so only the policy is embedded
on each upload.
"""

import hashlib
import json
import os
import struct
import urllib.request
from urllib.parse import urlsplit

OLLAMA_URL = os.environ.get("OLLAMA_URL", "").rstrip("/")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "nomic-embed-text")
BATCH = 32
TIMEOUT_SECONDS = 120

# nomic-embed-text expects these task prefixes; other models ignore them harmlessly.
PREFIX = {True: "search_query: ", False: "search_document: "}


def enabled() -> bool:
    return bool(OLLAMA_URL) and urlsplit(OLLAMA_URL).scheme in ("http", "https")


def _post(texts: list[str]) -> list[list[float]]:
    body = json.dumps({"model": EMBED_MODEL, "input": texts, "keep_alive": "2m"}).encode()
    req = urllib.request.Request(f"{OLLAMA_URL}/api/embed", data=body, headers={"Content-Type": "application/json"})
    # The URL comes from the operator's own settings and is checked to be http(s) in enabled().
    with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:  # nosec B310
        return json.loads(resp.read())["embeddings"]


def _pack(vec: list[float]) -> bytes:
    return struct.pack(f"{len(vec)}f", *vec)


def _unpack(blob: bytes) -> list[float]:
    return list(struct.unpack(f"{len(blob) // 4}f", blob))


def make_embedder(conn):
    """Return embed(texts, query) -> vectors or None, caching query vectors in the database."""
    if not enabled():
        return None

    def embed(texts: list[str], query: bool):
        try:
            out: list = [None] * len(texts)
            keys = [hashlib.sha256(f"{EMBED_MODEL}|{query}|{t}".encode()).hexdigest() for t in texts]
            if query:
                for i, k in enumerate(keys):
                    row = conn.execute("SELECT vector FROM embedding_cache WHERE key=?", (k,)).fetchone()
                    if row:
                        out[i] = _unpack(row["vector"])
            todo = [i for i, v in enumerate(out) if v is None]
            for start in range(0, len(todo), BATCH):
                idx = todo[start:start + BATCH]
                vecs = _post([PREFIX[query] + texts[i] for i in idx])
                for i, v in zip(idx, vecs):
                    out[i] = v
                    if query:
                        conn.execute("INSERT OR REPLACE INTO embedding_cache (key, vector) VALUES (?, ?)", (keys[i], _pack(v)))
            if query:
                conn.commit()
            return out
        except Exception:
            return None  # model missing or Ollama down: fall back to words only

    return embed
