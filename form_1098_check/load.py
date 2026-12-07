import json
from decimal import Decimal, DecimalException
from typing import Any, Dict, List, Optional, Tuple

from . import rules
from .model import Record, show


def no_constant(name: str) -> Any:
    raise ValueError("the constant %s is not allowed" % name)


def cents(value: Any, what: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, Decimal)):
        raise ValueError("%s must be a number" % what)
    number = Decimal(value)
    if not number.is_finite():
        raise ValueError("%s is out of range" % what)
    if number.is_zero():
        return Decimal("0.00")
    t = number.as_tuple()
    assert isinstance(t.exponent, int)
    digits = t.digits
    end = len(digits)
    while end > 0 and digits[end - 1] == 0:
        end -= 1
    start = 0
    while start < end and digits[start] == 0:
        start += 1
    sig = digits[start:end]
    lsb_exp = t.exponent + (len(digits) - end)
    msb_exp = lsb_exp + len(sig) - 1
    if msb_exp > 12 or (msb_exp == 12 and sig != (1,)):
        raise ValueError("%s is out of range" % what)
    if lsb_exp < -2:
        raise ValueError("%s must be whole cents" % what)
    return Decimal((t.sign, sig, lsb_exp)).quantize(rules.CENT)


def parse_record(raw: Any, i: int, seen: List[str]) -> Record:
    where = "records[%d]" % i
    if not isinstance(raw, dict):
        raise ValueError("%s must be an object" % where)
    rid = raw.get("id")
    if not isinstance(rid, str) or rid == "":
        raise ValueError("%s.id must be a non-empty string" % where)
    if rid in seen:
        raise ValueError("%s.id repeats an earlier record" % where)
    seen.append(rid)
    boxes: Dict[str, Any] = {}
    for key in rules.BOXES:
        if key not in raw:
            raise ValueError("%s.%s is required" % (where, key))
        value = raw[key]
        if key in rules.MONEY_BOXES:
            value = cents(value, "%s.%s" % (where, key))
        elif key == "box7" and not isinstance(value, bool):
            raise ValueError("%s.box7 must be true or false" % where)
        elif key in ("box3", "box8") and not isinstance(value, str):
            raise ValueError("%s.%s must be text" % (where, key))
        boxes[key] = value
    box9 = raw.get("box9")
    if box9 is not None and (isinstance(box9, bool) or not isinstance(box9, int)):
        raise ValueError("%s.box9 must be a whole number or null" % where)
    box11 = raw.get("box11")
    if box11 is not None and not isinstance(box11, str):
        raise ValueError("%s.box11 must be text or null" % where)
    if "box10" in raw and not isinstance(raw["box10"], str):
        raise ValueError("%s.box10 must be text" % where)
    facts_raw = raw.get("facts", {})
    if not isinstance(facts_raw, dict):
        raise ValueError("%s.facts must be an object" % where)
    facts: Dict[str, Any] = {}
    for key in rules.MONEY_FACTS:
        if key in facts_raw:
            facts[key] = cents(facts_raw[key], "%s.facts.%s" % (where, key))
    for key in rules.BOOL_FACTS:
        if key in facts_raw:
            if not isinstance(facts_raw[key], bool):
                raise ValueError("%s.facts.%s must be true or false" % (where, key))
            facts[key] = facts_raw[key]
    if "property_count" in facts_raw:
        count = facts_raw["property_count"]
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError("%s.facts.property_count must be a whole number of 0 or more" % where)
        facts["property_count"] = count
    return Record(rid, boxes, box9, box11, facts)


def parse_input(blob: bytes) -> Tuple[Optional[Tuple[int, List[Record]]], str]:
    try:
        doc = json.loads(blob.decode("utf-8"), parse_float=Decimal, parse_constant=no_constant)
        if not isinstance(doc, dict):
            raise ValueError("the top level must be an object")
        year = doc.get("tax_year")
        if isinstance(year, bool) or not isinstance(year, int) or year < 2000 or year > 2100:
            raise ValueError("tax_year must be a whole number from 2000 to 2100")
        raw = doc.get("records")
        if not isinstance(raw, list) or not raw:
            raise ValueError("records must be a non-empty list")
        seen: List[str] = []
        records = [parse_record(r, i, seen) for i, r in enumerate(raw)]
    except UnicodeDecodeError:
        return None, "the file is not UTF-8 text"
    except (ValueError, RecursionError, DecimalException) as exc:
        return None, show(str(exc), 120)
    return (year, records), ""
