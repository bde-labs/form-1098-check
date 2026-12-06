import contextlib
import io
import json
import os
import runpy
import sys
from typing import Any, Dict, List, Optional, Union
import unittest

from form_1098_check import rules
from form_1098_check.cli import main

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
M = runpy.run_path(os.path.join(ROOT, "samples", "make_samples.py"))
rec = M["rec"]
document = M["document"]


def sample(name: str) -> str:
    return os.path.join(ROOT, "samples", name)


def run(argv: List[str], stdin: Optional[Union[str, bytes]] = None) -> List[Any]:
    out, err = io.StringIO(), io.StringIO()
    saved = sys.stdin
    if stdin is not None:
        raw = stdin if isinstance(stdin, bytes) else stdin.encode("utf-8")
        sys.stdin = io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8")
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv)
    finally:
        sys.stdin = saved
    return [code, out.getvalue(), err.getvalue()]


def check(doc: Dict[str, Any]) -> List[Any]:
    return run(["-"], stdin=json.dumps(doc))


def ids(result: List[Any]) -> List[str]:
    return [ln.split(" ")[0] for ln in result[1].splitlines() if not ln.startswith("findings:")]


def bad_input(text: Union[str, bytes]) -> str:
    code, out, err = run(["-"], stdin=text)
    assert code == 2 and out == "", (code, out)
    assert err.startswith("error: -: "), err
    return err[len("error: -: "):].rstrip(chr(10))


def one(**kw: Any) -> List[Any]:
    return check(document(rec(**kw)))


class Form1098Tests(unittest.TestCase):
    def test_clean_12000_interest_record_exits_0(self) -> None:
        self.assertEqual(check(document(rec())), [0, "findings: 0, info: 0" + chr(10), ""])
        self.assertEqual(run([sample("clean.json")]), [0, "findings: 0, info: 0" + chr(10), ""])

    def test_interest_599_99_is_below_the_line(self) -> None:
        got = run([sample("below_threshold.json")])
        self.assertEqual(got[0], 0)
        self.assertEqual(got[1], "below-threshold loan-001: info: box1 plus box6 is 599.99 and box5 and box4 are each under 600.00, so filing is optional" + chr(10) + "findings: 0, info: 1 (below-threshold 1)" + chr(10))

    def test_interest_300_plus_points_300_is_reportable(self) -> None:
        self.assertEqual(run([sample("points_split.json")]), [0, "findings: 0, info: 0" + chr(10), ""])
        just_under = one(box1=300.0, box6=299.99, facts={"interest_from_borrower": 300.0, "points_paid": 299.99})
        self.assertEqual(ids(just_under), ["below-threshold"])

    def test_box5_or_box4_alone_reaches_the_line(self) -> None:
        got = one(box1=100.0, box5=600.0, facts={"interest_from_borrower": 100.0, "mip_paid": 600.0})
        self.assertEqual(ids(got), [])
        refund = one(box1=100.0, box4=600.0, facts={"interest_from_borrower": 100.0, "refund_prior_year_paid_in_year": 600.0})
        self.assertEqual(ids(refund), [])

    def test_mortgage_insurance_599_99_and_600_00(self) -> None:
        got = run([sample("mip_599.json")])
        self.assertEqual((got[0], ids(got)), (1, ["mip-below-threshold"]))
        self.assertIn("box5 is 599.99; mortgage insurance is reported only from 600.00", got[1])
        ok = one(box5=600.0, facts={"mip_paid": 600.0})
        self.assertEqual((ok[0], ids(ok)), (0, []))

    def test_mortgage_insurance_must_match_what_was_paid(self) -> None:
        got = one(box5=0.0, facts={"mip_paid": 900.0})
        self.assertEqual(ids(got), ["mip-mismatch"])
        self.assertIn("box5 is 0.00 but mortgage insurance paid is 900.00", got[1])
        small = one(box5=0.0, facts={"mip_paid": 300.0})
        self.assertEqual(ids(small), [])
        phantom = one(box5=600.0, facts={"mip_paid": 0.0})
        self.assertEqual((phantom[0], ids(phantom)), (1, ["mip-mismatch"]))
        self.assertIn("box5 is 600.00 but mortgage insurance paid is 0.00", phantom[1])
        inflated = one(box5=600.0, facts={"mip_paid": 300.0})
        self.assertEqual((inflated[0], ids(inflated)), (1, ["mip-mismatch"]))
        self.assertIn("box5 is 600.00 but mortgage insurance paid is 300.00", inflated[1])
        sub_mismatch = one(box5=500.0, facts={"mip_paid": 0.0})
        self.assertEqual((sub_mismatch[0], ids(sub_mismatch)), (1, ["mip-below-threshold", "mip-mismatch"]))
        negative = one(box5=-100.0, facts={"mip_paid": 0.0})
        self.assertEqual((negative[0], ids(negative)), (1, ["mip-mismatch"]))

    def test_same_year_refund_5000_less_500(self) -> None:
        self.assertEqual(run([sample("same_year.json")])[0], 0)
        wrong = one(box1=5000.0, facts={"interest_from_borrower": 5000.0, "refund_paid_same_year": 500.0})
        self.assertEqual(ids(wrong), ["box1-mismatch"])
        self.assertIn("box1 is 5000.00 but the facts give 4500.00", wrong[1])
        in_box4 = one(box1=4500.0, box4=500.0, facts={"interest_from_borrower": 5000.0, "refund_paid_same_year": 500.0})
        self.assertEqual(ids(in_box4), ["box4-same-year"])

    def test_credit_example_includes_the_credit_in_box1(self) -> None:
        self.assertEqual(run([sample("credit.json")])[0], 0)
        left_out = one(box1=5000.0, box4=500.0, facts={"interest_from_borrower": 5000.0, "refund_prior_year_paid_in_year": 500.0, "refund_given_as_credit": True})
        self.assertEqual(ids(left_out), ["box1-mismatch"])
        self.assertIn("the facts give 5500.00", left_out[1])
        paid_out = one(box1=5000.0, box4=500.0, facts={"interest_from_borrower": 5000.0, "refund_prior_year_paid_in_year": 500.0})
        self.assertEqual(ids(paid_out), [])
        no_box4 = one(box1=5000.0, box4=0.0, facts={"interest_from_borrower": 5000.0, "refund_prior_year_paid_in_year": 500.0})
        self.assertEqual(ids(no_box4), ["box4-mismatch"])

    def test_prepaid_interest_dec_20_to_jan_20_split(self) -> None:
        self.assertEqual(run([sample("prepaid.json")])[0], 0)
        both = run([sample("prepaid_wrong.json")])
        self.assertEqual((both[0], ids(both)), (1, ["box1-mismatch"]))
        self.assertIn("box1 is 12700.00 but the facts give 11200.00" + chr(10), both[1])

    def test_prepaid_through_january_15_has_two_accepted_values(self) -> None:
        self.assertEqual(run([sample("prepaid_option.json")])[0], 0)
        short = one(box1=11200.0, facts={"interest_from_borrower": 10000.0, "prepaid_accrued_by_dec31": 1200.0, "prepaid_accrued_jan1_to_jan15": 1500.0})
        self.assertEqual(ids(short), [])
        neither = one(box1=11000.0, facts={"interest_from_borrower": 10000.0, "prepaid_accrued_by_dec31": 1200.0, "prepaid_accrued_jan1_to_jan15": 1500.0})
        self.assertIn("box1 is 11000.00 but the facts give 11200.00 or 12700.00", neither[1])

    def test_one_cent_difference_is_a_mismatch(self) -> None:
        self.assertEqual(ids(one(box1=12000.01)), ["box1-mismatch"])
        self.assertEqual(ids(one(box1=11999.99)), ["box1-mismatch"])

    def test_seller_interest_included_in_box1(self) -> None:
        got = run([sample("seller_interest.json")])
        self.assertEqual((got[0], ids(got)), (1, ["box1-mismatch"]))
        self.assertIn("(the difference equals the seller interest)", got[1])

    def test_government_interest_included_in_box1(self) -> None:
        got = run([sample("government_interest.json")])
        self.assertEqual((got[0], ids(got)), (1, ["box1-mismatch"]))
        self.assertIn("(the difference equals the government interest)", got[1])
        both = one(box1=12650.0, facts={"interest_from_seller": 400.0, "interest_from_government": 250.0})
        self.assertIn("(the difference equals the seller and government interest)", both[1])

    def test_box3_after_year_end(self) -> None:
        got = run([sample("late_origination.json")])
        self.assertEqual((got[0], ids(got)), (1, ["origination-date"]))
        self.assertIn("box3 2027-01-05 is after December 31, 2026", got[1])
        self.assertEqual(ids(one(box3="2026-12-31")), [])

    def test_box3_must_be_a_real_date(self) -> None:
        for text in ("2026-02-30", "20260215", "2026-2-15", "next year", "", "2026-02-1" + chr(1633)):
            self.assertEqual(ids(one(box3=text)), ["origination-date"], text)

    def test_box11_in_the_wrong_year(self) -> None:
        got = run([sample("acquisition_year.json")])
        self.assertEqual((got[0], ids(got)), (1, ["acquisition-date"]))
        self.assertIn("box11 2025-03-01 is not in tax year 2026", got[1])

    def test_box11_rules(self) -> None:
        self.assertEqual(ids(one(box3="2026-02-01", box11="2026-03-01")), [])
        before = one(box3="2026-05-01", box11="2026-03-01")
        self.assertIn("box11 2026-03-01 is before box3 2026-05-01", before[1])
        self.assertEqual(ids(one(box11="2026-13-01")), ["acquisition-date"])

    def test_box2_must_not_be_negative(self) -> None:
        got = one(box2=-1.0)
        self.assertEqual(ids(got), ["box2-negative"])
        self.assertEqual(ids(one(box2=0.0)), [])

    def test_points_on_a_refinance(self) -> None:
        got = run([sample("refinance_points.json")])
        self.assertEqual((got[0], ids(got)), (1, ["points-not-reportable"]))
        self.assertIn("a points test fails: loan_is_refinance is true", got[1])

    def test_points_on_a_line_of_credit(self) -> None:
        got = run([sample("heloc_points.json")])
        self.assertIn("a points test fails: loan_is_home_equity_or_line_of_credit is true", got[1])

    def test_points_with_a_failing_percentage_test(self) -> None:
        got = run([sample("percent_points.json")])
        self.assertIn("a points test fails: points_percent_of_principal is false", got[1])
        many = one(box6=3000.0, facts={"points_paid": 3000.0, "points_customary_in_area": False, "purchase_of_principal_residence": False})
        self.assertIn("points_customary_in_area is false, purchase_of_principal_residence is false", many[1])

    def test_points_are_fine_when_every_test_holds(self) -> None:
        self.assertEqual(ids(one(box6=3000.0, facts={"points_paid": 3000.0})), [])

    def test_box6_must_equal_points_paid(self) -> None:
        got = one(box6=0.0, facts={"points_paid": 3000.0})
        self.assertEqual(ids(got), ["box6-mismatch"])
        self.assertIn("box6 is 0.00 but points paid is 3000.00", got[1])
        refi_zero = one(box6=0.0, facts={"points_paid": 3000.0, "loan_is_refinance": True})
        self.assertEqual((refi_zero[0], ids(refi_zero)), (0, []))
        heloc_zero = one(box6=0.0, facts={"points_paid": 3000.0, "loan_is_home_equity_or_line_of_credit": True})
        self.assertEqual((heloc_zero[0], ids(heloc_zero)), (0, []))
        missing_elig = check(document(rec(box6=0.0, facts={"points_paid": 3000.0}, drop=["loan_is_refinance"])))
        self.assertEqual((missing_elig[0], ids(missing_elig)), (1, ["missing-fact"]))
        self.assertIn("points cannot be checked: missing loan_is_refinance", missing_elig[1])
        nonzero_box6_zero_paid_missing_elig = check(document(rec(box6=500.0, facts={"points_paid": 0.0}, drop=["loan_is_refinance"])))
        self.assertEqual((nonzero_box6_zero_paid_missing_elig[0], ids(nonzero_box6_zero_paid_missing_elig)), (1, ["missing-fact", "box6-mismatch"]))
        self.assertIn("box6 is 500.00 but points paid is 0.00", nonzero_box6_zero_paid_missing_elig[1])
        nonzero_box6_zero_paid_refi = one(box6=500.0, facts={"points_paid": 0.0, "loan_is_refinance": True})
        self.assertEqual((nonzero_box6_zero_paid_refi[0], ids(nonzero_box6_zero_paid_refi)), (1, ["points-not-reportable", "box6-mismatch"]))

    def test_principal_800000_with_points(self) -> None:
        got = run([sample("over_cap.json")])
        self.assertEqual((got[0], ids(got)), (1, ["points-over-cap-review"]))
        self.assertEqual(ids(one(box6=3000.0, facts={"points_paid": 3000.0, "loan_principal": 750000.0})), [])
        self.assertEqual(ids(one(box6=0.0, facts={"loan_principal": 800000.0})), [])

    def test_box7_false_and_empty_box8(self) -> None:
        got = run([sample("property_missing.json")])
        self.assertEqual((got[0], ids(got)), (1, ["property-missing"]))
        self.assertEqual(ids(one(box7=False, box8="  ")), ["property-missing"])
        self.assertEqual(ids(one(box7=True, box8="")), [])
        self.assertEqual(ids(one(box7=False, box8="2 Sample Road, made-up")), [])

    def test_box9_of_1(self) -> None:
        got = run([sample("box9_one.json")])
        self.assertEqual((got[0], ids(got)), (1, ["box9-invalid"]))
        self.assertEqual(ids(one(box9=0)), ["box9-invalid"])

    def test_two_properties_with_box9_null(self) -> None:
        got = run([sample("two_properties.json")])
        self.assertEqual((got[0], ids(got)), (1, ["property-count-missing"]))
        self.assertEqual(ids(one(box9=2, facts={"property_count": 2})), [])

    def test_box9_must_equal_the_property_count(self) -> None:
        got = one(box9=3, facts={"property_count": 2})
        self.assertEqual(ids(got), ["box9-mismatch"])
        self.assertIn("box9 is 3 but the property count is 2", got[1])
        self.assertEqual(ids(one(box9=2, facts={"property_count": 1})), ["box9-mismatch"])

    def test_a_missing_fact_is_reported_not_guessed(self) -> None:
        got = run([sample("missing_fact.json")])
        self.assertEqual((got[0], ids(got)), (1, ["missing-fact"]))
        self.assertIn("missing-fact loan-001: box5 cannot be checked: missing mip_paid", got[1])

    def test_missing_facts_are_listed_per_rule(self) -> None:
        got = check(document(rec(drop=["interest_from_borrower", "prepaid_accrued_after_jan15", "property_count", "points_paid"])))
        self.assertEqual(got[1].splitlines()[:3], [
            "missing-fact loan-001: box1 cannot be checked: missing interest_from_borrower, prepaid_accrued_after_jan15",
            "missing-fact loan-001: box6 cannot be checked: missing points_paid",
            "missing-fact loan-001: box9 cannot be checked: missing property_count",
        ])
        points = check(document(rec(box6=100.0, drop=["points_paid", "loan_is_refinance", "loan_principal"])))
        self.assertIn("points cannot be checked: missing loan_is_refinance", points[1])
        self.assertIn("the points cap cannot be checked: missing loan_principal", points[1])

    def test_no_facts_object_means_every_rule_is_missing_a_fact(self) -> None:
        bare = rec()
        del bare["facts"]
        got = check(document(bare))
        self.assertEqual(got[0], 1)
        self.assertEqual(ids(got), ["missing-fact", "missing-fact", "missing-fact", "missing-fact", "missing-fact"])

    def test_each_record_is_judged_alone(self) -> None:
        got = run([sample("several.json")])
        self.assertEqual(got[1].splitlines()[-1], "findings: 1, info: 1 (below-threshold 1, box1-mismatch 1)")
        self.assertEqual(ids(got), ["below-threshold", "box1-mismatch"])
        self.assertIn("below-threshold loan-002", got[1])
        self.assertIn("box1-mismatch loan-003", got[1])
        self.assertEqual(got[0], 1)

    def test_info_alone_does_not_fail(self) -> None:
        self.assertEqual(run([sample("below_threshold.json")])[0], 0)

    def test_names_and_tax_ids_are_never_read_or_printed(self) -> None:
        secret = rec(box1=12400.0, facts={"interest_from_seller": 400.0})
        secret["borrower_name"] = "Zed Placeholder"
        secret["tin"] = "000-00-0000"
        secret["box10"] = "Zed Placeholder note"
        secret["box8"] = "99 Hidden Street"
        got = check(document(secret))
        self.assertEqual(got[0], 1)
        for word in ("Zed", "000-00", "Hidden", "Placeholder"):
            self.assertNotIn(word, got[1] + got[2])

    def test_record_ids_are_shown_as_printable_text(self) -> None:
        got = check(document(rec("loan-" + chr(233) + "-1", box1=1.0)))
        self.assertIn("below-threshold loan-?-1:", got[1])

    def test_summary_counts_follow_the_id_order(self) -> None:
        got = one(box3="2027-02-01", box2=-5.0, box9=1, box1=12400.0, facts={"interest_from_seller": 400.0})
        self.assertEqual(got[1].splitlines()[-1], "findings: 4, info: 0 (origination-date 1, box2-negative 1, box1-mismatch 1, box9-invalid 1)")

    def test_money_is_exact(self) -> None:
        self.assertEqual(bad_input(json.dumps(document(rec(box1=0.1 + 0.2)))), "records[0].box1 must be whole cents")
        self.assertEqual(ids(one(box1=0.3, facts={"interest_from_borrower": 0.3})), ["below-threshold"])
        text = json.dumps(document(rec(box1=12000.0))).replace("12000.0,", "12000.005,", 1)
        self.assertEqual(bad_input(text), "records[0].box1 must be whole cents")

    def test_input_must_be_a_json_object_with_records(self) -> None:
        self.assertEqual(bad_input("[]"), "the top level must be an object")
        self.assertEqual(bad_input(json.dumps({"tax_year": 2026})), "records must be a non-empty list")
        self.assertEqual(bad_input(json.dumps({"tax_year": 2026, "records": []})), "records must be a non-empty list")
        self.assertEqual(bad_input(json.dumps({"tax_year": "2026", "records": [1]})), "tax_year must be a whole number from 2000 to 2100")
        self.assertEqual(bad_input(json.dumps({"tax_year": 1999, "records": [1]})), "tax_year must be a whole number from 2000 to 2100")
        self.assertEqual(bad_input(json.dumps({"tax_year": 2026, "records": [1]})), "records[0] must be an object")
        self.assertEqual(bad_input('{"tax_year": NaN}'), "the constant NaN is not allowed")
        self.assertEqual(bad_input(bytes([255, 254])), "the file is not UTF-8 text")
        self.assertTrue(bad_input("{").startswith("Expecting property name"))

    def test_record_shapes_are_checked(self) -> None:
        def broken(**kw: Any) -> str:
            return bad_input(json.dumps(document(rec(**kw))))
        self.assertEqual(broken(box1="12000"), "records[0].box1 must be a number")
        self.assertEqual(broken(box4=True), "records[0].box4 must be a number")
        self.assertEqual(broken(box1=2e12), "records[0].box1 is out of range")
        self.assertEqual(broken(box3=20260101), "records[0].box3 must be text")
        self.assertEqual(broken(box7="yes"), "records[0].box7 must be true or false")
        self.assertEqual(broken(box8=None), "records[0].box8 must be text")
        self.assertEqual(broken(box9="2"), "records[0].box9 must be a whole number or null")
        self.assertEqual(broken(box9=True), "records[0].box9 must be a whole number or null")
        self.assertEqual(broken(box10=5), "records[0].box10 must be text")
        self.assertEqual(broken(box11=2026), "records[0].box11 must be text or null")
        self.assertEqual(broken(rid=""), "records[0].id must be a non-empty string")
        bare = document(rec())
        bare["records"][0]["facts"] = 5
        self.assertEqual(bad_input(json.dumps(bare)), "records[0].facts must be an object")

    def test_required_boxes_and_fact_types(self) -> None:
        gone = rec()
        del gone["box5"]
        self.assertEqual(bad_input(json.dumps(document(gone))), "records[0].box5 is required")
        self.assertEqual(bad_input(json.dumps(document(rec(), rec()))), "records[1].id repeats an earlier record")
        self.assertEqual(bad_input(json.dumps(document(rec(facts={"mip_paid": "5"})))), "records[0].facts.mip_paid must be a number")
        self.assertEqual(bad_input(json.dumps(document(rec(facts={"loan_is_refinance": 0})))), "records[0].facts.loan_is_refinance must be true or false")
        self.assertEqual(bad_input(json.dumps(document(rec(facts={"property_count": -1})))), "records[0].facts.property_count must be a whole number of 0 or more")
        self.assertEqual(bad_input(json.dumps(document(rec(facts={"points_paid": 0.001})))), "records[0].facts.points_paid must be whole cents")

    def test_stdin_and_file_agree(self) -> None:
        with open(sample("several.json")) as fh:
            text = fh.read()
        self.assertEqual(run([sample("several.json")]), run(["-"], stdin=text))

    def test_usage_and_unreadable_file_exit_2(self) -> None:
        for argv in ([], ["a", "b"], ["--bogus"], [""]):
            self.assertEqual(run(argv), [2, "", rules.USAGE + chr(10)])
        code, out, err = run(["no" + chr(233) + "/missing.json"])
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "error: no?/missing.json: cannot read the file" + chr(10))

    def test_oversized_and_non_json_input_exit_2(self) -> None:
        big = run(["-"], stdin=" " * (rules.MAX_BYTES + 1))
        self.assertEqual(big, [2, "", "error: -: the file is too large (limit is 1000000 bytes)" + chr(10)])
        code, out, err = run([sample("not_json.txt")])
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.endswith(": Expecting value: line 1 column 1 (char 0)" + chr(10)))

    def test_high_precision_and_huge_exponent_money_exit_2(self) -> None:
        with open(sample("clean.json")) as fh:
            clean = fh.read()
        subcent = clean.replace('"box1": 12000.0', '"box1": 12000.00000000000000000000000000001')
        self.assertNotEqual(subcent, clean)
        code, out, err = run(["-"], stdin=subcent)
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "error: -: records[0].box1 must be whole cents" + chr(10))

        exact_many_zeros = clean.replace('"box1": 12000.0', '"box1": 12000.00000000000000000000000000000')
        self.assertEqual(run(["-"], stdin=exact_many_zeros)[0], 0)

        over_limit_subcent = clean.replace('"box1": 12000.0', '"box1": 1000000000000.00000000000000000000000000001')
        self.assertEqual(run(["-"], stdin=over_limit_subcent), [2, "", "error: -: records[0].box1 is out of range" + chr(10)])

        huge_exp = clean.replace('"box1": 12000.0', '"box1": 1e1000000')
        self.assertEqual(run(["-"], stdin=huge_exp), [2, "", "error: -: records[0].box1 is out of range" + chr(10)])

        tiny_exp = clean.replace('"box1": 12000.0', '"box1": 1e-1000000')
        self.assertEqual(run(["-"], stdin=tiny_exp), [2, "", "error: -: records[0].box1 must be whole cents" + chr(10)])

        huge_zero = clean.replace('"box4": 0.0', '"box4": 0e1000000')
        self.assertEqual(run(["-"], stdin=huge_zero)[0], 0)

        extreme_exp = clean.replace('"box1": 12000.0', '"box1": 1e99999999999999999999')
        code_ext, out_ext, err_ext = run(["-"], stdin=extreme_exp)
        self.assertEqual((code_ext, out_ext), (2, ""))
        self.assertTrue(err_ext.startswith("error: -: "))

    def test_samples_match_the_generator(self) -> None:
        for name in M["NAMES"]:
            with open(sample(name + ".json")) as fh:
                self.assertEqual(fh.read(), json.dumps(M["build"](name), indent=1) + chr(10), name)
        want = sorted([n + ".json" for n in M["NAMES"]] + ["make_samples.py", "not_json.txt"])
        self.assertEqual(sorted(os.listdir(os.path.join(ROOT, "samples"))), want)


if __name__ == "__main__":
    unittest.main()
