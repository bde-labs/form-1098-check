from decimal import Decimal
from typing import Any, Dict, List, NamedTuple, Optional

from . import rules


class Finding(NamedTuple):
    check: str
    record: str
    message: str


class Record(NamedTuple):
    id: str
    boxes: Dict[str, Any]
    box9: Optional[int]
    box11: Optional[str]
    facts: Dict[str, Any]


def show(text: str, limit: int = 40) -> str:
    out = "".join(c if " " <= c <= "~" else "?" for c in text)
    if out == "":
        return "(empty)"
    return out if len(out) <= limit else out[:limit] + "..."


def money(value: Decimal) -> str:
    return "%.2f" % value


def render(found: List[Finding]) -> str:
    lines = ["%s %s: %s%s" % (f.check, show(f.record), "info: " if f.check in rules.INFO else "", show(f.message, 300)) for f in found]
    counts: Dict[str, int] = {}
    for f in found:
        counts[f.check] = counts.get(f.check, 0) + 1
    info = len([f for f in found if f.check in rules.INFO])
    detail = ", ".join("%s %d" % (c, counts[c]) for c in rules.ID_ORDER if c in counts)
    lines.append("findings: %d, info: %d%s" % (len(found) - info, info, " (" + detail + ")" if detail else ""))
    return chr(10).join(lines) + chr(10)
