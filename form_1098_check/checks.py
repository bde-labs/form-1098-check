import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from . import rules
from .model import Finding, Record, money

ZERO = Decimal("0.00")


def parse_date(text: str) -> Optional[datetime.date]:
    if len(text) != 10 or text[4] != "-" or text[7] != "-" or any(c not in "0123456789" for c in text[:4] + text[5:7] + text[8:]):
        return None
    try:
        return datetime.date(int(text[:4]), int(text[5:7]), int(text[8:]))
    except ValueError:
        return None


def need(rec: Record, rule: str, names: List[str], out: List[Finding]) -> bool:
    missing = [n for n in names if n not in rec.facts]
    if missing:
        out.append(Finding("missing-fact", rec.id, "%s cannot be checked: missing %s" % (rule, ", ".join(missing))))
    return not missing


def differs(a: Decimal, b: Decimal) -> bool:
    return abs(a - b) >= rules.CENT


def threshold_and_dates(rec: Record, year: int) -> List[Finding]:
    b = rec.boxes
    out: List[Finding] = []
    if not (b["box1"] + b["box6"] >= rules.LINE or b["box5"] >= rules.LINE or b["box4"] >= rules.LINE):
        out.append(Finding("below-threshold", rec.id, "box1 plus box6 is %s and box5 and box4 are each under 600.00, so filing is optional" % money(b["box1"] + b["box6"])))
    made = parse_date(b["box3"])
    if made is None:
        out.append(Finding("origination-date", rec.id, "box3 is not a real date written YYYY-MM-DD"))
    elif made > datetime.date(year, 12, 31):
        out.append(Finding("origination-date", rec.id, "box3 %s is after December 31, %d" % (b["box3"], year)))
    if rec.box11 is not None:
        bought = parse_date(rec.box11)
        if bought is None:
            out.append(Finding("acquisition-date", rec.id, "box11 is not a real date written YYYY-MM-DD"))
        elif bought.year != year:
            out.append(Finding("acquisition-date", rec.id, "box11 %s is not in tax year %d" % (rec.box11, year)))
        elif made is not None and bought < made:
            out.append(Finding("acquisition-date", rec.id, "box11 %s is before box3 %s" % (rec.box11, b["box3"])))
    if b["box2"] < 0:
        out.append(Finding("box2-negative", rec.id, "box2 is %s, a principal balance cannot be negative" % money(b["box2"])))
    return out


def interest_adjustments(rec: Record) -> List[Finding]:
    out: List[Finding] = []
    f, b = rec.facts, rec.boxes
    names = ["interest_from_borrower", "refund_paid_same_year", "refund_prior_year_paid_in_year", "refund_given_as_credit", "prepaid_accrued_by_dec31", "prepaid_accrued_jan1_to_jan15", "prepaid_accrued_after_jan15"]
    if need(rec, "box1", names, out):
        expected = f["interest_from_borrower"] - f["refund_paid_same_year"] + f["prepaid_accrued_by_dec31"]
        if f["refund_given_as_credit"]:
            expected += f["refund_prior_year_paid_in_year"]
        accepted = [expected]
        if f["prepaid_accrued_after_jan15"] == 0 and f["prepaid_accrued_jan1_to_jan15"] != 0:
            accepted.append(expected + f["prepaid_accrued_jan1_to_jan15"])
        if all(differs(b["box1"], a) for a in accepted):
            text = "box1 is %s but the facts give %s" % (money(b["box1"]), " or ".join(money(a) for a in accepted))
            gap = b["box1"] - expected
            seller, govt = f.get("interest_from_seller", ZERO), f.get("interest_from_government", ZERO)
            for label, value in (("seller interest", seller), ("government interest", govt), ("seller and government interest", seller + govt)):
                if value != 0 and not differs(gap, value):
                    text += " (the difference equals the %s)" % label
                    break
            out.append(Finding("box1-mismatch", rec.id, text))
    if need(rec, "box4", ["refund_prior_year_paid_in_year", "refund_paid_same_year"], out):
        prior, same = f["refund_prior_year_paid_in_year"], f["refund_paid_same_year"]
        if same != 0 and prior == 0 and b["box4"] != 0:
            out.append(Finding("box4-same-year", rec.id, "box4 is %s but the refund was paid in the same year it was overpaid; it is netted in box1 and box4 is 0.00" % money(b["box4"])))
        elif differs(b["box4"], prior):
            out.append(Finding("box4-mismatch", rec.id, "box4 is %s but a prior-year overpayment of %s was refunded in the year" % (money(b["box4"]), money(prior))))
    return out


def insurance_and_points(rec: Record) -> List[Finding]:
    out: List[Finding] = []
    f, b = rec.facts, rec.boxes
    if ZERO < b["box5"] < rules.LINE:
        out.append(Finding("mip-below-threshold", rec.id, "box5 is %s; mortgage insurance is reported only from 600.00" % money(b["box5"])))
    if need(rec, "box5", ["mip_paid"], out):
        mip_paid = f["mip_paid"]
        if mip_paid >= rules.LINE:
            if differs(b["box5"], mip_paid):
                out.append(Finding("mip-mismatch", rec.id, "box5 is %s but mortgage insurance paid is %s" % (money(b["box5"]), money(mip_paid))))
        elif b["box5"] != ZERO and (b["box5"] >= rules.LINE or b["box5"] < ZERO or differs(b["box5"], mip_paid)):
            out.append(Finding("mip-mismatch", rec.id, "box5 is %s but mortgage insurance paid is %s" % (money(b["box5"]), money(mip_paid))))
    points_reportable: Optional[bool] = None
    if b["box6"] != ZERO or ("points_paid" in f and f["points_paid"] != ZERO):
        if need(rec, "points", [name for name, _ in rules.POINTS_TESTS], out):
            failing = ["%s is %s" % (name, "false" if want else "true") for name, want in rules.POINTS_TESTS if f[name] != want]
            if failing:
                points_reportable = False
                if b["box6"] != ZERO:
                    out.append(Finding("points-not-reportable", rec.id, "box6 is %s but a points test fails: %s" % (money(b["box6"]), ", ".join(failing))))
            else:
                points_reportable = True
    if need(rec, "box6", ["points_paid"], out):
        if points_reportable is True or f["points_paid"] == ZERO:
            if differs(b["box6"], f["points_paid"]):
                out.append(Finding("box6-mismatch", rec.id, "box6 is %s but points paid is %s" % (money(b["box6"]), money(f["points_paid"]))))
    if b["box6"] != 0 and need(rec, "the points cap", ["loan_principal"], out) and f["loan_principal"] > rules.CAP:
        out.append(Finding("points-over-cap-review", rec.id, "loan principal %s is above %s; points on principal above acquisition indebtedness are not reportable and this tool does not compute the split" % (money(f["loan_principal"]), money(rules.CAP))))
    return out


def property_boxes(rec: Record) -> List[Finding]:
    out: List[Finding] = []
    b = rec.boxes
    if not b["box7"] and b["box8"].strip() == "":
        out.append(Finding("property-missing", rec.id, "box7 is false, so box8 must describe the property"))
    if rec.box9 is not None and rec.box9 < 2:
        out.append(Finding("box9-invalid", rec.id, "box9 is %d; it must be empty or at least 2" % rec.box9))
    if need(rec, "box9", ["property_count"], out):
        count = rec.facts["property_count"]
        if count > 1 and rec.box9 is None:
            out.append(Finding("property-count-missing", rec.id, "the loan has %d properties but box9 is empty" % count))
        elif rec.box9 is not None and rec.box9 != count and rec.box9 >= 2:
            out.append(Finding("box9-mismatch", rec.id, "box9 is %d but the property count is %d" % (rec.box9, count)))
    return out


def run_checks(year: int, records: List[Record]) -> List[Finding]:
    found: List[Finding] = []
    for rec in records:
        found.extend(threshold_and_dates(rec, year))
        found.extend(interest_adjustments(rec))
        found.extend(insurance_and_points(rec))
        found.extend(property_boxes(rec))
    return found
