"""Builds the made-up Form 1098 records used by the samples and the tests.

Usage: python3 -B samples/make_samples.py NAME > samples/NAME.json
Every id and address is invented. There is no name or tax ID field anywhere.
"""
import json
import sys
from typing import Any, Dict, List, Optional

BASE_FACTS: Dict[str, Any] = {
    "interest_from_borrower": 12000.0, "interest_from_seller": 0.0, "interest_from_government": 0.0,
    "refund_paid_same_year": 0.0, "refund_prior_year_paid_in_year": 0.0, "refund_given_as_credit": False,
    "prepaid_accrued_by_dec31": 0.0, "prepaid_accrued_jan1_to_jan15": 0.0, "prepaid_accrued_after_jan15": 0.0,
    "points_paid": 0.0, "mip_paid": 0.0, "loan_principal": 300000.0,
    "points_designated_on_closing_statement": True, "points_percent_of_principal": True,
    "points_customary_in_area": True, "purchase_of_principal_residence": True,
    "points_paid_directly_by_payer": True, "loan_is_refinance": False,
    "loan_is_home_equity_or_line_of_credit": False, "property_count": 1,
}


def rec(rid: str = "loan-001", facts: Optional[Dict[str, Any]] = None, drop: Optional[List[str]] = None, **boxes: Any) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "id": rid, "box1": 12000.0, "box2": 3500.0, "box3": "2020-06-15", "box4": 0.0, "box5": 0.0,
        "box6": 0.0, "box7": True, "box8": "1 Example Lane, made-up", "box9": None, "box10": "", "box11": None,
    }
    out.update(boxes)
    merged = dict(BASE_FACTS)
    merged.update(facts or {})
    for name in drop or []:
        del merged[name]
    out["facts"] = merged
    return out


def document(*records: Dict[str, Any], year: int = 2026) -> Dict[str, Any]:
    return {"tax_year": year, "records": list(records)}


def build(name: str) -> Dict[str, Any]:
    prepaid = {"interest_from_borrower": 10000.0, "prepaid_accrued_by_dec31": 1200.0, "prepaid_accrued_jan1_to_jan15": 1500.0, "prepaid_accrued_after_jan15": 500.0}
    points = {"points_paid": 3000.0}
    cases: Dict[str, Dict[str, Any]] = {
        "clean": document(rec()),
        "below_threshold": document(rec(box1=599.99, facts={"interest_from_borrower": 599.99})),
        "points_split": document(rec(box1=300.0, box6=300.0, facts={"interest_from_borrower": 300.0, "points_paid": 300.0})),
        "mip_599": document(rec(box5=599.99, facts={"mip_paid": 599.99})),
        "same_year": document(rec(box1=4500.0, facts={"interest_from_borrower": 5000.0, "refund_paid_same_year": 500.0})),
        "credit": document(rec(box1=5500.0, box4=500.0, facts={"interest_from_borrower": 5000.0, "refund_prior_year_paid_in_year": 500.0, "refund_given_as_credit": True})),
        "prepaid": document(rec(box1=11200.0, facts=prepaid)),
        "prepaid_wrong": document(rec(box1=12700.0, facts=prepaid)),
        "prepaid_option": document(rec(box1=12700.0, facts=dict(prepaid, prepaid_accrued_after_jan15=0.0))),
        "seller_interest": document(rec(box1=12400.0, facts={"interest_from_seller": 400.0})),
        "government_interest": document(rec(box1=12250.0, facts={"interest_from_government": 250.0})),
        "late_origination": document(rec(box3="2027-01-05")),
        "acquisition_year": document(rec(box11="2025-03-01")),
        "refinance_points": document(rec(box6=3000.0, facts=dict(points, loan_is_refinance=True))),
        "heloc_points": document(rec(box6=3000.0, facts=dict(points, loan_is_home_equity_or_line_of_credit=True))),
        "percent_points": document(rec(box6=3000.0, facts=dict(points, points_percent_of_principal=False))),
        "over_cap": document(rec(box6=3000.0, facts=dict(points, loan_principal=800000.0))),
        "property_missing": document(rec(box7=False, box8="")),
        "box9_one": document(rec(box9=1)),
        "two_properties": document(rec(facts={"property_count": 2})),
        "missing_fact": document(rec(drop=["mip_paid"])),
        "several": document(rec("loan-001"), rec("loan-002", box1=300.0, box2=900.0, facts={"interest_from_borrower": 300.0}), rec("loan-003", box1=12400.0, facts={"interest_from_seller": 400.0})),
    }
    return cases[name]


NAMES = ("clean", "below_threshold", "points_split", "mip_599", "same_year", "credit", "prepaid", "prepaid_wrong", "prepaid_option", "seller_interest", "government_interest", "late_origination", "acquisition_year", "refinance_points", "heloc_points", "percent_points", "over_cap", "property_missing", "box9_one", "two_properties", "missing_fact", "several")


def main(argv: List[str]) -> int:
    if len(argv) != 1 or argv[0] not in NAMES:
        sys.stderr.write("usage: make_samples.py " + "|".join(NAMES) + chr(10))
        return 2
    sys.stdout.write(json.dumps(build(argv[0]), indent=1) + chr(10))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
