from decimal import Decimal

MAX_BYTES = 1000000
USAGE = "error: expected one argument: JSON_FILE or -"
LINE = Decimal("600.00")
CAP = Decimal("750000.00")
CENT = Decimal("0.01")
LIMIT = Decimal(10 ** 12)
INFO = ("below-threshold",)
ID_ORDER = (
    "below-threshold", "origination-date", "acquisition-date", "box2-negative", "box1-mismatch",
    "box4-same-year", "box4-mismatch", "mip-below-threshold", "mip-mismatch", "points-not-reportable",
    "box6-mismatch", "points-over-cap-review", "property-missing", "box9-invalid",
    "property-count-missing", "box9-mismatch", "missing-fact",
)
BOXES = ("box1", "box2", "box3", "box4", "box5", "box6", "box7", "box8")
MONEY_BOXES = ("box1", "box2", "box4", "box5", "box6")
MONEY_FACTS = (
    "interest_from_borrower", "interest_from_seller", "interest_from_government", "refund_paid_same_year",
    "refund_prior_year_paid_in_year", "prepaid_accrued_by_dec31", "prepaid_accrued_jan1_to_jan15",
    "prepaid_accrued_after_jan15", "points_paid", "mip_paid", "loan_principal",
)
BOOL_FACTS = (
    "refund_given_as_credit", "points_designated_on_closing_statement", "points_percent_of_principal",
    "points_customary_in_area", "purchase_of_principal_residence", "points_paid_directly_by_payer",
    "loan_is_refinance", "loan_is_home_equity_or_line_of_credit",
)
POINTS_TESTS = (
    ("points_designated_on_closing_statement", True), ("points_percent_of_principal", True),
    ("points_customary_in_area", True), ("purchase_of_principal_residence", True),
    ("points_paid_directly_by_payer", True), ("loan_is_refinance", False),
    ("loan_is_home_equity_or_line_of_credit", False),
)
