# form-1098-check

Check made-up Form 1098 mortgage-interest records against the stated IRS box rules.

[![Checks](https://github.com/bde-labs/form-1098-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/form-1098-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing. Pass a JSON file on your machine.
uvx --from git+https://github.com/bde-labs/form-1098-check form-1098-check path/to/records.json

# Or install as a CLI command, then pass a local file
pipx install git+https://github.com/bde-labs/form-1098-check
form-1098-check path/to/records.json

# Or clone the repository and run on a bundled sample
git clone https://github.com/bde-labs/form-1098-check.git && cd form-1098-check
python3 -B -m form_1098_check samples/clean.json
```

`uvx` and `pipx` do not ship the bundled samples. Pass a file that already exists on your machine. After you clone the repository, `samples/clean.json` exits 0:

```
findings: 0, info: 0
```

Pass one JSON file, or `-` to read standard input. A flag, including `--bogus`, exits 2 and writes `error: expected one argument: JSON_FILE or -` on standard error. Exit 1 when any finding other than the info-only `below-threshold` line exists. Exit 0 otherwise.

A small offline tool that reads one JSON file of made-up mortgage interest statement records (the data behind IRS Form 1098) and lists where a record breaks the stated IRS rules: a record under the 600.00 reporting line, a date in the wrong year, interest that includes seller-paid or government money, a refund counted in the wrong box, mortgage insurance under 600.00, or points on a loan that cannot report points. It only reads the file. It uses the Python standard library, `decimal.Decimal` for money, and no network.

## What a clean result does not mean

- This is an arithmetic and consistency check of stated rules, for engineering and teaching. It is not tax or legal advice.
- It does not file or validate an information return. It does not check deadlines, corrections, penalties, TIN rules or e-file formats (Pub. 1099).
- A clean result does not mean a statement is correct. It means the stated boxes agree with the stated facts under the rules below.
- The rules come from the IRS Instructions for Form 1098, https://www.irs.gov/instructions/i1098, as read on Dec 1, 2026 (page headed 12/2026, last reviewed 30-Apr-2026). The box layout is the April 2025 revision, which that page says to use for information filed in early 2027. Rule names are quoted, no form layout is copied. The 750,000.00 points cap is quoted from the instructions and was not checked against current law.
- The tool never reads or prints a name, a tax ID or a box 8 or box 10 value. Keys it does not know, such as a name or a tax ID, are ignored. Every id, address and description in the samples is made up.
- The even daily spread used for the prepaid sample (a 3,200.00 payment for Dec 20 to Jan 20 accrues 100.00 a day, 1,200.00 by Dec 31) is an assumption for the test, not an IRS rule.

## Run

From this folder: `python3 -B -m form_1098_check JSON_FILE` (use `-` to read standard input). `bash check` runs the unit tests and the committed samples, offline. To regenerate a sample: `python3 -B samples/make_samples.py NAME > samples/NAME.json`.

## Input

One JSON object of at most 1,000,000 bytes: `{"tax_year": 2026, "records": [...]}` with at least one record. Each record has a unique non-empty `id`, the boxes `box1` to `box11` and a `facts` object.

| Key | Meaning |
|---|---|
| `box1`, `box2`, `box4`, `box5`, `box6` | Money in whole cents (interest, principal, refund of overpaid interest, mortgage insurance premiums, points). Required. A boolean, a string or a value with a fraction of a cent exits 2. |
| `box3` | Required text, the origination date as `YYYY-MM-DD`. |
| `box7` | Required true or false: the property address is the borrower's mailing address. |
| `box8`, `box10` | Required text. Never printed. |
| `box9` | Whole number or null (number of properties securing the loan). |
| `box11` | Text or null (acquisition date). |
| `facts` | Optional object. Money facts: `interest_from_borrower`, `interest_from_seller`, `interest_from_government`, `refund_paid_same_year`, `refund_prior_year_paid_in_year`, `prepaid_accrued_by_dec31`, `prepaid_accrued_jan1_to_jan15`, `prepaid_accrued_after_jan15`, `points_paid`, `mip_paid`, `loan_principal`. True or false facts: `refund_given_as_credit`, `points_designated_on_closing_statement`, `points_percent_of_principal`, `points_customary_in_area`, `purchase_of_principal_residence`, `points_paid_directly_by_payer`, `loan_is_refinance`, `loan_is_home_equity_or_line_of_credit`. Whole number fact: `property_count`. |

A rule runs only when the facts it needs are present. Otherwise the record gets one `missing-fact` line for that rule that lists the missing facts, and nothing is guessed. The points tests are needed when `box6` or `points_paid` is not zero; `loan_principal` is needed only when `box6` is not zero.

## Output and exit codes

One line per finding, `CHECK-ID RECORD-ID: message`, in record order and then rule order; a `below-threshold` line carries the prefix `info: `. Last line: `findings: F, info: I (id count, ...)`. Exit 1 if any finding other than the info-only `below-threshold` exists, 0 otherwise, 2 for unusable input (one line `error: FILE: reason` on standard error, nothing on standard output). Each record is judged alone; nothing is added up across records.

## Checks

| Check id | Meaning |
|---|---|
| `below-threshold` | Info. `box1` plus `box6` is under 600.00 and `box5` and `box4` are each under 600.00. Filing below 600.00 is optional. Points count toward the 600.00. |
| `origination-date` | `box3` is not a real date, or is after December 31 of `tax_year`. |
| `acquisition-date` | `box11` is not a real date, is not in `tax_year`, or is before `box3`. |
| `box2-negative` | `box2` is below zero. |
| `box1-mismatch` | `box1` differs by a cent or more from borrower interest, minus same-year refund, plus the prior-year refund when it was given as a credit, plus prepaid interest accrued by Dec 31. Seller and government interest are never included. When `prepaid_accrued_after_jan15` is zero, adding `prepaid_accrued_jan1_to_jan15` is also accepted, so two values are shown. The message says when the gap equals seller or government interest. |
| `box4-same-year` | `box4` is not zero although the refund was paid in the year it was overpaid (it is netted in `box1`). |
| `box4-mismatch` | `box4` differs from `refund_prior_year_paid_in_year`. |
| `mip-below-threshold` | `box5` is above zero and under 600.00. |
| `mip-mismatch` | `box5` does not match `mip_paid` when `mip_paid` is 600.00 or more, or `box5` is populated when `mip_paid` is below 600.00 (other than a below-threshold `box5` equal to `mip_paid`, which reports `mip-below-threshold`). |
| `points-not-reportable` | `box6` is not zero and a points test fails; the message names each failing test. |
| `box6-mismatch` | Points are reportable and `box6` differs from `points_paid` (nonreportable points are expected to leave `box6` at 0.00). |
| `points-over-cap-review` | `box6` is not zero and `loan_principal` is above 750,000.00. The tool does not compute the split. |
| `property-missing` | `box7` is false and `box8` is empty. |
| `box9-invalid` | `box9` is a whole number below 2. |
| `property-count-missing` | `property_count` is above 1 and `box9` is null. |
| `box9-mismatch` | `box9` is 2 or more and differs from `property_count`. |
| `missing-fact` | A rule needs a fact that is not in the record. |

Not modeled: construction loans, collection agents, corrections and voids, 1098-T and 1098-E, and any real filing format.

## Contributing

Bug reports and sanitized fixtures are welcome. Open an [issue](https://github.com/bde-labs/form-1098-check/issues) or start a [discussion](https://github.com/bde-labs/form-1098-check/discussions). Run `bash check` from the repository root to verify all tests offline.
