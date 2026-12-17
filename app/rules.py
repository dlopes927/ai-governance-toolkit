"""Governance rules: RACI checks and gap analysis metrics. Pure functions, easy to test."""

from collections import Counter

RACI_VALUES = ["", "R", "A", "C", "I"]
SEVERITY_ORDER = {"Critical": 0, "Significant": 1, "Advisory": 2, "": 3}
OPEN_STATUSES = {"Gap", "Partial", "In remediation"}
DONE_STATUSES = {"Covered", "Closed"}
MAX_CONSULTED = 3


def next_raci_value(current: str) -> str:
    """Cycle a cell: blank -> R -> A -> C -> I -> blank."""
    i = RACI_VALUES.index(current) if current in RACI_VALUES else 0
    return RACI_VALUES[(i + 1) % len(RACI_VALUES)]


def check_raci_row(values: list[str]) -> list[dict]:
    """Return problems for one task row. 'error' breaks RACI rules, 'warning' is a smell."""
    counts = Counter(v for v in values if v)
    issues = []
    if counts["A"] == 0:
        issues.append({"level": "error", "message": "No Accountable owner"})
    elif counts["A"] > 1:
        issues.append({"level": "error", "message": f"{counts['A']} Accountable owners; there must be exactly one"})
    if counts["R"] == 0:
        issues.append({"level": "error", "message": "Nobody is Responsible for doing the work"})
    if counts["C"] > MAX_CONSULTED:
        issues.append({"level": "warning", "message": f"{counts['C']} roles Consulted; this can slow decisions"})
    if values and all(v == "" for v in values):
        issues = [{"level": "error", "message": "Row is empty"}]
    return issues


def raci_summary(rows: list[list[str]], role_names: list[str]) -> dict:
    """Matrix-level view: rows with errors, and how accountability is spread across roles."""
    errors = sum(1 for r in rows if any(i["level"] == "error" for i in check_raci_row(r)))
    warnings = sum(1 for r in rows if any(i["level"] == "warning" for i in check_raci_row(r)))
    spread = {name: 0 for name in role_names}
    for r in rows:
        for name, value in zip(role_names, r):
            if value == "A":
                spread[name] += 1
    return {"tasks": len(rows), "errors": errors, "warnings": warnings, "accountability": spread}


def gap_metrics(items: list[dict]) -> dict:
    """KPIs for one assessment. Items need 'status' and 'severity'."""
    total = len(items)
    status = Counter(i["status"] for i in items)
    assessed = total - status["Not assessed"]
    done = sum(status[s] for s in DONE_STATUSES)
    open_items = [i for i in items if i["status"] in OPEN_STATUSES]
    by_severity = Counter(i["severity"] or "Unrated" for i in open_items)
    return {
        "total": total,
        "assessed": assessed,
        "assessed_pct": round(100 * assessed / total) if total else 0,
        "covered": done,
        "coverage_pct": round(100 * done / total) if total else 0,
        "open": len(open_items),
        "critical_open": by_severity["Critical"],
        "by_status": dict(status),
        "by_severity": dict(by_severity),
    }


def backlog_order(items: list[dict]) -> list[dict]:
    """Open items, most severe first, then by priority number, then by reference."""
    open_items = [i for i in items if i["status"] in OPEN_STATUSES]
    return sorted(
        open_items,
        key=lambda i: (SEVERITY_ORDER.get(i["severity"], 3), i["priority"] if i["priority"] is not None else 999, i["ref"]),
    )
