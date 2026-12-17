"""Instant matching: compare a policy's text against the library and suggest findings.

How it works, in order:
  1. Split the policy into sections (by headings) and short passages (three sentences).
  2. For each requirement, score every passage by the library's keywords and elements.
     If an embedding model is available, its similarity score is blended in so
     passages that say the same thing in different words still rank.
  3. Check the requirement's element checklist against the best passages.
     All elements found -> Covered, some -> Partial, none -> Gap.
  4. Downgrade Covered to Partial when the wording is optional ("where possible")
     or when AI isn't mentioned for a requirement that needs it.
  5. Draft the gap description, severity, remediation action and rationale.

Every quote shown to the user is copied from the policy text, never generated.
"""

import math
import re
from dataclasses import dataclass, field

from . import library

PASSAGE_SENTENCES = 3
PASSAGE_STRIDE = 2
EVIDENCE_MIN_SCORE = 2.5
EVIDENCE_PASSAGES = 4
EMBED_RELATED = 0.72  # cosine similarity that counts as "related text" without keywords
MAX_QUOTE = 320

HEADING_MD = re.compile(r"^\s{0,3}#{1,6}\s+(.*)$")
HEADING_NUMBERED = re.compile(r"^\s*((section|article|part|chapter)\s+)?\d+(\.\d+)*\.?\s+[A-Z][^.!?]{2,80}$", re.I)
BULLET = re.compile(r"^\s*([-*•‣▪◦]|\(?[a-z0-9]{1,3}[.)])\s+", re.I)
SENTENCE_END = re.compile(r"(?<=[.!?;:])\s+(?=[\"'(\[]?[A-Z0-9])")


@dataclass
class Passage:
    section: str
    sentences: list
    index: int

    @property
    def text(self) -> str:
        return " ".join(self.sentences)


@dataclass
class Policy:
    title: str
    sections: list = field(default_factory=list)  # (heading, [sentences])
    passages: list = field(default_factory=list)
    ai_focused: bool = False
    word_count: int = 0


# ---------- text to passages ----------

def _is_heading(line: str, next_line: str) -> str | None:
    m = HEADING_MD.match(line)
    if m:
        return m.group(1).strip()
    s = line.strip()
    if not s or len(s) > 90 or s[-1] in ".,;:":
        return None
    if HEADING_NUMBERED.match(s):
        return s
    letters = [c for c in s if c.isalpha()]
    if len(letters) >= 4 and s.isupper() and len(s.split()) <= 10:
        return s.title()
    words = s.split()
    if 1 <= len(words) <= 8 and s[0].isupper() and not BULLET.match(s) and next_line.strip() and s[-1] not in "!?":
        caps = sum(1 for w in words if w[0].isupper() or w.lower() in {"and", "of", "for", "the", "to", "in", "on", "a", "&"})
        if caps == len(words):
            return s
    return None


def split_sentences(block: str) -> list[str]:
    out = []
    for part in SENTENCE_END.split(block):
        part = part.strip()
        while len(part) > 500:  # very long run-on text: cut at a comma or space
            cut = part.rfind(", ", 200, 480)
            cut = cut + 1 if cut > 0 else part.rfind(" ", 200, 480)
            cut = cut if cut > 0 else 480
            out.append(part[:cut].strip())
            part = part[cut:].strip()
        if len(part) >= 3:
            out.append(part)
    return out


def parse_policy(text: str, title: str = "") -> Policy:
    lines = text.split("\n")
    sections: list[tuple[str, list[str]]] = []
    heading, buffer, blocks = "Introduction", [], []

    def flush_block():
        if buffer:
            blocks.append(" ".join(buffer))
            buffer.clear()

    def flush_section():
        flush_block()
        sentences = [s for b in blocks for s in split_sentences(b)]
        if sentences:
            sections.append((heading, sentences))
        blocks.clear()

    for i, raw in enumerate(lines):
        line = raw.strip()
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if not line:
            flush_block()
            continue
        h = _is_heading(raw, nxt)
        if h:
            flush_section()
            heading = h[:120]
            continue
        if BULLET.match(line):
            flush_block()
            line = BULLET.sub("", line)
        buffer.append(line)
    flush_section()

    passages = []
    for heading, sentences in sections:
        if len(sentences) <= PASSAGE_SENTENCES:
            passages.append(Passage(heading, sentences, len(passages)))
            continue
        for start in range(0, len(sentences) - PASSAGE_SENTENCES + PASSAGE_STRIDE, PASSAGE_STRIDE):
            chunk = sentences[start:start + PASSAGE_SENTENCES]
            if chunk:
                passages.append(Passage(heading, chunk, len(passages)))

    words = len(text.split())
    ai_mentions = len(library.AI_TERMS.findall(text))
    ai_focused = bool(library.AI_TERMS.search(title or "")) or (words > 0 and ai_mentions / words >= 1 / 250)
    return Policy(title=title, sections=sections, passages=passages, ai_focused=ai_focused, word_count=words)


# ---------- scoring ----------

def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def keyword_score(entry: library.Entry, text: str) -> tuple[float, int, int]:
    kw = sum(1 for rx in entry.compiled_keywords if rx.search(text))
    el = sum(1 for _, rx in entry.compiled_elements if rx.search(text))
    return kw + 1.5 * el, kw, el


def _quote(sentence: str) -> str:
    sentence = sentence.strip()
    return sentence if len(sentence) <= MAX_QUOTE else sentence[: MAX_QUOTE - 1].rsplit(" ", 1)[0] + "…"


def _lc(label: str) -> str:
    """Lowercase the first letter only, so "AI" and names keep their capitals."""
    first = label.split(" ", 1)[0]
    return label if first.isupper() and len(first) > 1 else label[:1].lower() + label[1:]


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


@dataclass
class Requirement:
    ref: str
    summary: str
    framework_id: str
    item_id: int | None = None
    current_status: str = "Not assessed"


def match_requirement(req: Requirement, policy: Policy, query_vec=None, passage_vecs=None) -> dict:
    entry = library.LIBRARY.get(req.ref)
    if entry is None:
        return {}
    scored = []
    for p in policy.passages:
        score, kw, el = keyword_score(entry, p.text)
        if score and any(rx.search(p.section) for rx in entry.compiled_keywords):
            score += 1.0  # the section heading is about this topic too
        sim = cosine(query_vec, passage_vecs[p.index]) if query_vec is not None and passage_vecs else None
        combined = score + (4 * max(0.0, sim - 0.5) if sim is not None else 0)
        scored.append((combined, score, sim, p))
    scored.sort(key=lambda t: t[0], reverse=True)

    evidence = [t for t in scored if t[1] >= EVIDENCE_MIN_SCORE][:EVIDENCE_PASSAGES]
    related = [t for t in scored if t[2] is not None and t[2] >= EMBED_RELATED and t not in evidence]
    evidence += related[: max(0, EVIDENCE_PASSAGES - len(evidence))]
    best_sim = max((t[2] for t in scored if t[2] is not None), default=None)

    # Element checklist against the evidence passages.
    elements = []
    for label, rx in entry.compiled_elements:
        found = None
        for _, _, _, p in evidence:
            sentence = next((s for s in p.sentences if rx.search(s)), None)
            if sentence:
                found = {"section": p.section, "quote": _quote(sentence)}
                break
        elements.append({"label": label, "found": bool(found), **(found or {})})
    found_n = sum(1 for e in elements if e["found"])
    missing = [e["label"] for e in elements if not e["found"]]

    evidence_text = " ".join(t[3].text for t in evidence)
    weak = sorted({m.group(0).lower() for m in library.WEAK_LANGUAGE.finditer(evidence_text)})
    ai_ok = (not entry.ai) or policy.ai_focused or bool(library.AI_TERMS.search(evidence_text)) or any(
        library.AI_TERMS.search(t[3].section) for t in evidence)

    notes = []
    if not evidence:
        status = "Gap"
        if any(keyword_score(entry, p.text)[1] for p in policy.passages):
            confidence = "Medium"
            notes.append("A few related words appear, but no passage deals with this requirement.")
        else:
            confidence = "High"
    elif found_n == len(elements):
        status, confidence = "Covered", "High" if evidence[0][1] >= 5 else "Medium"
    elif found_n:
        status = "Partial"
        confidence = "Medium" if found_n * 2 >= len(elements) else "Low"
    else:
        status, confidence = "Partial", "Low"
        notes.append("The policy touches on this topic but states none of the required elements.")

    if status == "Gap" and best_sim is not None and best_sim >= EMBED_RELATED and related:
        status, confidence = "Partial", "Low"
        notes.append("Similar wording found by meaning, but the key terms are missing.")
    if status == "Covered" and weak:
        status, confidence = "Partial", "Medium"
        notes.append("The wording is optional (" + ", ".join(f'"{w}"' for w in weak) + "), so it may not be enforceable.")
    if status in ("Covered", "Partial") and not ai_ok:
        if status == "Covered":
            status, confidence = "Partial", "Medium"
        notes.append("This covers systems in general but never mentions AI.")

    best = evidence[0][3] if evidence else None
    draft = draft_finding(req, status, elements, missing, notes, best, ai_ok)
    return {
        "ref": req.ref,
        "item_id": req.item_id,
        "current_status": req.current_status,
        "status": status,
        "confidence": confidence,
        "evidence": {
            "elements": elements,
            "notes": notes,
            "passages": [{"section": t[3].section, "text": _quote(t[3].text), "score": round(t[1], 1),
                          "similarity": round(t[2], 2) if t[2] is not None else None} for t in evidence[:3]],
            "weak": weak,
        },
        **draft,
    }


# ---------- drafting the finding ----------

def severity_for(ref: str, status: str, elements: list, ai_ok: bool) -> str:
    if status == "Covered":
        return ""
    if status == "Gap":
        return "Critical" if ref in library.FOUNDATIONAL else "Significant"
    missing = sum(1 for e in elements if not e["found"])
    if missing * 2 >= max(1, len(elements)) or not ai_ok:
        return "Significant"
    return "Advisory"


RATIONALE = {
    "Critical": "Foundational: other AI controls depend on this, and it is a likely audit finding while it stays open.",
    "Significant": "A clear gap an auditor would raise, but other controls don't depend on it. Plan it after the critical items.",
    "Advisory": "The policy mostly covers this. Tightening the wording closes it with little effort.",
}


def draft_finding(req: Requirement, status: str, elements: list, missing: list, notes: list, best, ai_ok: bool) -> dict:
    severity = severity_for(req.ref, status, elements, ai_ok)
    if best is not None:
        section = best.section
        quote = _quote(next((s for s in best.sentences if any(
            library.LIBRARY[req.ref].compiled_elements[i][1].search(s) for i in range(len(elements)))), best.sentences[0]))
        current = f'"{quote}"'
    else:
        section = "Not addressed"
        current = "The policy does not address this."

    if status == "Covered":
        gap, action = "", ""
    elif status == "Gap":
        gap = "Not addressed. The policy needs to cover: " + "; ".join(_lc(e["label"]) for e in elements) + "."
        action = f"Add a section for {req.ref} that covers: " + "; ".join(_lc(e["label"]) for e in elements) + "."
    else:
        parts = []
        if missing:
            parts.append("Missing: " + "; ".join(_lc(m) for m in missing) + ".")
        parts += notes
        gap = " ".join(parts) or "Partly covered."
        fixes = [_lc(m) for m in missing]
        if any("optional" in n for n in notes):
            fixes.append("replace optional wording with clear requirements (must, will)")
        if not ai_ok:
            fixes.append("state that it applies to AI systems")
        where = f'section "{section}"' if section != "Introduction" else "the policy"
        action = f"Update {where} to cover: " + "; ".join(fixes) + "." if fixes else ""
    return {
        "policy_section": section,
        "current_state": current,
        "gap_description": gap,
        "severity": severity,
        "remediation_action": action,
        "rationale": RATIONALE.get(severity, ""),
    }


def analyze(policy_text: str, title: str, requirements: list[Requirement], embed=None) -> tuple[list[dict], dict]:
    """Return (suggestions, info). `embed(texts, query: bool)` returns vectors or None."""
    policy = parse_policy(policy_text, title)
    info = {"passages": len(policy.passages), "words": policy.word_count, "ai_focused": policy.ai_focused,
            "method": "words", "library": library.LIBRARY_VERSION}
    passage_vecs = query_vecs = None
    if embed and policy.passages:
        passage_vecs = embed([p.text for p in policy.passages], False)
        if passage_vecs:
            query_vecs = embed([r.summary + " " + " ".join(lbl for lbl, _ in library.LIBRARY[r.ref].elements)
                                for r in requirements if r.ref in library.LIBRARY], True)
            if query_vecs:
                info["method"] = "words + meaning"
    out = []
    qi = 0
    for r in requirements:
        if r.ref not in library.LIBRARY:
            continue
        qv = query_vecs[qi] if query_vecs else None
        qi += 1
        out.append(match_requirement(r, policy, qv, passage_vecs if qv is not None else None))
    info["summary"] = {s: sum(1 for x in out if x["status"] == s) for s in ("Covered", "Partial", "Gap")}
    info["sections"] = len(policy.sections)
    info["note"] = (f"Read {_plural(policy.word_count, 'word')} in {_plural(len(policy.sections), 'section')}.")
    return out, info
