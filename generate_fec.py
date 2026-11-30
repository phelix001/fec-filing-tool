#!/usr/bin/env python3
"""Generate a .fec file for FEC Form 3X (PAC quarterly report).

Produces ASCII-28 (File Separator) delimited .fec files per FEC Electronic
Filing Format Specification v8.5.  Field order, names, and types are derived
from three authoritative sources cross-referenced against each other:

  1. FEC_EFO_Format_Specifications.xlsx (the official Excel spec)
  2. fecgov/fecfile-validate JSON schemas (COL_SEQ + required flags)
  3. fecgov/fecfile-web-api schema_fields JSON + dot_fec_serializer.py

Line endings: The spec references CRLF, but every actual .fec file served
from docquery.fec.gov (including filings by this committee) uses bare LF.
We default to LF to match what the FEC's own FECFile software produces.

Usage:
    python generate_fec.py                      # writes to stdout
    python generate_fec.py -o filing.fec        # writes to file
    python generate_fec.py --crlf -o filing.fec # force CRLF endings
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from decimal import Decimal
from typing import Any

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

FS = "\x1c"  # ASCII 28 — File Separator, the .fec field delimiter

# ---------------------------------------------------------------------------
# HDR row — 8 fields (COL_SEQ 1-8)
#
# COL  FIELD              TYPE     REQUIRED  NOTES
# ---  -----------------  -------  --------  -----
#  1   record_type        A/N-3    ERROR     Always "HDR"
#  2   ef_type            A/N-3    ERROR     Always "FEC"
#  3   fec_version        A/N-4    ERROR     "8.5"
#  4   soft_name          A/N-90   optional  Software name
#  5   soft_ver           A/N-16   optional  Software version
#  6   rpt_id             A/N-16   optional  FEC report ID (amendments only)
#  7   rpt_number         N-3      optional  Sequential amendment number
#  8   hdrcomment         A/N-200  optional  Free text comment
# ---------------------------------------------------------------------------

HDR_FIELDS = [
    "record_type",       # 1
    "ef_type",           # 2
    "fec_version",       # 3
    "soft_name",         # 4
    "soft_ver",          # 5
    "rpt_id",            # 6
    "rpt_number",        # 7
    "hdrcomment",        # 8
]

# ---------------------------------------------------------------------------
# F3X row — 123 fields (COL_SEQ 1-123)
#
# Required (error if missing):
#   form_type, filer_committee_id_number, committee_name, street_1, city,
#   state, zip, report_code, coverage_from_date, coverage_through_date,
#   treasurer_last_name, treasurer_first_name, date_signed
#
# Conditionally required:
#   election_code, date_of_election, state_of_election
#   (only when report_code is 12G/12P/12S/etc. or 30G/30R/30S)
#
# All monetary fields: AMT-12 format = decimal with 2 places ("0.00")
# Date fields: NUM-8 format = YYYYMMDD
# Boolean fields: "X" if true, empty if false
# ---------------------------------------------------------------------------

F3X_FIELDS = [
    # --- Header/identity (COL 1-9) ---
    "form_type",                                    #  1  A/N-4   REQUIRED  "F3XN" (New), "F3XA" (Amended), "F3XT" (Termination)
    "filer_committee_id_number",                    #  2  A/N-9   REQUIRED  e.g. "C00777466"
    "committee_name",                               #  3  A/N-200 REQUIRED
    "change_of_address",                            #  4  A-1     optional  "X" or ""
    "street_1",                                     #  5  A/N-34  REQUIRED
    "street_2",                                     #  6  A/N-34  optional
    "city",                                         #  7  A/N-30  REQUIRED
    "state",                                        #  8  A-2     REQUIRED
    "zip",                                          #  9  A/N-9   REQUIRED
    # --- Report identification (COL 10-15) ---
    "report_code",                                  # 10  A-3     REQUIRED  Q1, Q2, Q3, YE, MY, 12G, 12P, etc.
    "election_code",                                # 11  A/N-5   COND.     e.g. "G2024", "P2024"
    "date_of_election",                             # 12  NUM-8   COND.     YYYYMMDD
    "state_of_election",                            # 13  A-2     COND.
    "coverage_from_date",                           # 14  NUM-8   REQUIRED  YYYYMMDD
    "coverage_through_date",                        # 15  NUM-8   REQUIRED  YYYYMMDD
    # --- Committee status (COL 16) ---
    "qualified_committee",                          # 16  A-1     optional  "X" or ""
    # --- Treasurer (COL 17-22) ---
    "treasurer_last_name",                          # 17  A/N-30  REQUIRED
    "treasurer_first_name",                         # 18  A/N-20  REQUIRED
    "treasurer_middle_name",                        # 19  A/N-20  optional
    "treasurer_prefix",                             # 20  A/N-10  optional
    "treasurer_suffix",                             # 21  A/N-10  optional
    "date_signed",                                  # 22  NUM-8   REQUIRED  YYYYMMDD
    # --- Column A: This Period (COL 23-73) ---
    "L6b_cash_on_hand_beginning_period",            # 23  AMT-12
    "L6c_total_receipts_period",                    # 24  AMT-12  = Line 19
    "L6d_subtotal_period",                          # 25  AMT-12  = 6b + 6c
    "L7_total_disbursements_period",                # 26  AMT-12  = Line 31
    "L8_cash_on_hand_at_close_period",              # 27  AMT-12  = 6d - 7
    "L9_debts_to_period",                           # 28  AMT-12
    "L10_debts_by_period",                          # 29  AMT-12
    "L11ai_itemized_period",                        # 30  AMT-12
    "L11aii_unitemized_period",                     # 31  AMT-12
    "L11aiii_total_period",                         # 32  AMT-12  = 11ai + 11aii
    "L11b_political_party_committees_period",       # 33  AMT-12
    "L11c_other_political_committees_pacs_period",  # 34  AMT-12
    "L11d_total_contributions_period",              # 35  AMT-12  = 11aiii + 11b + 11c
    "L12_transfers_from_affiliated_other_party_cmtes_period",  # 36  AMT-12
    "L13_all_loans_received_period",                # 37  AMT-12
    "L14_loan_repayments_received_period",          # 38  AMT-12
    "L15_offsets_to_operating_expenditures_refunds_period",    # 39  AMT-12
    "L16_refunds_of_federal_contributions_period",  # 40  AMT-12
    "L17_other_federal_receipts_dividends_period",  # 41  AMT-12
    "L18a_transfers_from_nonfederal_account_h3_period",        # 42  AMT-12
    "L18b_transfers_from_nonfederal_levin_h5_period",          # 43  AMT-12
    "L18c_total_nonfederal_transfers_18a_18b_period",          # 44  AMT-12  = 18a + 18b
    "L19_total_receipts_period",                    # 45  AMT-12  = 11d+12+...+18c
    "L20_total_federal_receipts_period",            # 46  AMT-12  = 19 - 18c
    "L21ai_federal_share_period",                   # 47  AMT-12
    "L21aii_nonfederal_share_period",               # 48  AMT-12
    "L21b_other_federal_operating_expenditures_period",        # 49  AMT-12
    "L21c_total_operating_expenditures_period",     # 50  AMT-12  = 21ai + 21aii + 21b
    "L22_transfers_to_affiliated_other_party_cmtes_period",    # 51  AMT-12
    "L23_contributions_to_federal_candidates_cmtes_period",    # 52  AMT-12
    "L24_independent_expenditures_period",          # 53  AMT-12
    "L25_coordinated_expend_made_by_party_cmtes_period",       # 54  AMT-12
    "L26_loan_repayments_period",                   # 55  AMT-12
    "L27_loans_made_period",                        # 56  AMT-12
    "L28a_individuals_persons_period",              # 57  AMT-12
    "L28b_political_party_committees_period",       # 58  AMT-12
    "L28c_other_political_committees_period",       # 59  AMT-12
    "L28d_total_contributions_refunds_period",      # 60  AMT-12  = 28a + 28b + 28c
    "L29_other_disbursements_period",               # 61  AMT-12
    "L30ai_shared_federal_activity_h6_fed_share_period",       # 62  AMT-12
    "L30aii_shared_federal_activity_h6_nonfed_period",         # 63  AMT-12
    "L30b_nonallocable_fed_election_activity_period",          # 64  AMT-12
    "L30c_total_federal_election_activity_period",  # 65  AMT-12  = 30ai + 30aii + 30b
    "L31_total_disbursements_period",               # 66  AMT-12  = 21c + 22-27 + 28d + 29
    "L32_total_federal_disbursements_period",       # 67  AMT-12  = 31 - (21aii + 30aii)
    "L33_total_contributions_period",               # 68  AMT-12  = 11d
    "L34_total_contribution_refunds_period",        # 69  AMT-12  = 28d
    "L35_net_contributions_period",                 # 70  AMT-12  = 11d - 28d
    "L36_total_federal_operating_expenditures_period",         # 71  AMT-12  = 21ai + 21b
    "L37_offsets_to_operating_expenditures_period",            # 72  AMT-12  = Line 15
    "L38_net_operating_expenditures_period",        # 73  AMT-12  = 36 - 37
    # --- Column B: Year-to-Date (COL 74-123) ---
    "L6a_cash_on_hand_jan_1_ytd",                   # 74  AMT-12
    "L6a_year_for_above_ytd",                       # 75  NUM-4   e.g. "2026"
    "L6c_total_receipts_ytd",                       # 76  AMT-12
    "L6d_subtotal_ytd",                             # 77  AMT-12  = 6a + 6c
    "L7_total_disbursements_ytd",                   # 78  AMT-12
    "L8_cash_on_hand_close_ytd",                    # 79  AMT-12  = 6d - 7
    "L11ai_itemized_ytd",                           # 80  AMT-12
    "L11aii_unitemized_ytd",                        # 81  AMT-12
    "L11aiii_total_ytd",                            # 82  AMT-12
    "L11b_political_party_committees_ytd",          # 83  AMT-12
    "L11c_other_political_committees_pacs_ytd",     # 84  AMT-12
    "L11d_total_contributions_ytd",                 # 85  AMT-12
    "L12_transfers_from_affiliated_other_party_cmtes_ytd",     # 86  AMT-12
    "L13_all_loans_received_ytd",                   # 87  AMT-12
    "L14_loan_repayments_received_ytd",             # 88  AMT-12
    "L15_offsets_to_operating_expenditures_refunds_ytd",       # 89  AMT-12
    "L16_refunds_of_federal_contributions_ytd",     # 90  AMT-12
    "L17_other_federal_receipts_dividends_ytd",     # 91  AMT-12
    "L18a_transfers_from_nonfederal_account_h3_ytd",           # 92  AMT-12
    "L18b_transfers_from_nonfederal_levin_h5_ytd",             # 93  AMT-12
    "L18c_total_nonfederal_transfers_18a_18b_ytd",             # 94  AMT-12
    "L19_total_receipts_ytd",                       # 95  AMT-12
    "L20_total_federal_receipts_ytd",               # 96  AMT-12
    "L21ai_federal_share_ytd",                      # 97  AMT-12
    "L21aii_nonfederal_share_ytd",                  # 98  AMT-12
    "L21b_other_federal_operating_expenditures_ytd",           # 99  AMT-12
    "L21c_total_operating_expenditures_ytd",        # 100 AMT-12
    "L22_transfers_to_affiliated_other_party_cmtes_ytd",       # 101 AMT-12
    "L23_contributions_to_federal_candidates_cmtes_ytd",       # 102 AMT-12
    "L24_independent_expenditures_ytd",             # 103 AMT-12
    "L25_coordinated_expend_made_by_party_cmtes_ytd",          # 104 AMT-12
    "L26_loan_repayments_made_ytd",                 # 105 AMT-12
    "L27_loans_made_ytd",                           # 106 AMT-12
    "L28a_individuals_persons_ytd",                 # 107 AMT-12
    "L28b_political_party_committees_ytd",          # 108 AMT-12
    "L28c_other_political_committees_ytd",          # 109 AMT-12
    "L28d_total_contributions_refunds_ytd",         # 110 AMT-12
    "L29_other_disbursements_ytd",                  # 111 AMT-12
    "L30ai_shared_federal_activity_h6_fed_share_ytd",          # 112 AMT-12
    "L30aii_shared_federal_activity_h6_nonfed_ytd",            # 113 AMT-12
    "L30b_nonallocable_fed_election_activity_ytd",             # 114 AMT-12
    "L30c_total_federal_election_activity_ytd",     # 115 AMT-12
    "L31_total_disbursements_ytd",                  # 116 AMT-12
    "L32_total_federal_disbursements_ytd",          # 117 AMT-12
    "L33_total_contributions_ytd",                  # 118 AMT-12
    "L34_total_contribution_refunds_ytd",           # 119 AMT-12
    "L35_net_contributions_ytd",                    # 120 AMT-12
    "L36_total_federal_operating_expenditures_ytd",            # 121 AMT-12
    "L37_offsets_to_operating_expenditures_ytd",               # 122 AMT-12
    "L38_net_operating_expenditures_ytd",           # 123 AMT-12
]

# Fields that hold monetary amounts (formatted as "0.00")
_AMT_FIELDS = {f for f in F3X_FIELDS if f.startswith("L") and f != "L6a_year_for_above_ytd"}

# Fields that hold dates (formatted as YYYYMMDD)
_DATE_FIELDS = {
    "date_of_election",
    "coverage_from_date",
    "coverage_through_date",
    "date_signed",
}

# Fields that are boolean checkboxes ("X" or "")
_BOOL_FIELDS = {
    "change_of_address",
    "qualified_committee",
}


# ---------------------------------------------------------------------------
# Serialization helpers
# ---------------------------------------------------------------------------

def fmt_amount(val: Any) -> str:
    """Format a monetary value as FEC AMT-12: e.g. '0.00', '1234.56'."""
    if val is None:
        return ""
    return f"{Decimal(str(val)):.2f}"


def fmt_date(val: Any) -> str:
    """Format a date as YYYYMMDD."""
    if val is None:
        return ""
    if isinstance(val, (date, datetime)):
        return val.strftime("%Y%m%d")
    # Already a string in YYYYMMDD
    return str(val)


def fmt_bool(val: Any) -> str:
    """Format a boolean as 'X' (true) or '' (false/None)."""
    return "X" if val else ""


def serialize_field(field_name: str, value: Any) -> str:
    """Serialize a single field value to its .fec string representation."""
    if field_name in _AMT_FIELDS:
        return fmt_amount(value)
    if field_name in _DATE_FIELDS:
        return fmt_date(value)
    if field_name in _BOOL_FIELDS:
        return fmt_bool(value)
    if value is None:
        return ""
    return str(value)


def build_row(field_names: list[str], data: dict[str, Any]) -> str:
    """Build an FS-delimited row from a field list and data dict."""
    return FS.join(serialize_field(f, data.get(f)) for f in field_names)


# ---------------------------------------------------------------------------
# Filing data builders
# ---------------------------------------------------------------------------

def build_hdr(
    *,
    soft_name: str = "fec-tools",
    soft_ver: str = "1.0",
    fec_version: str = "8.5",
    rpt_id: str | None = None,
    rpt_number: int | None = None,
    comment: str | None = None,
) -> str:
    """Build the HDR row."""
    data = {
        "record_type": "HDR",
        "ef_type": "FEC",
        "fec_version": fec_version,
        "soft_name": soft_name,
        "soft_ver": soft_ver,
        "rpt_id": rpt_id,
        "rpt_number": rpt_number,
        "hdrcomment": comment,
    }
    return build_row(HDR_FIELDS, data)


def build_f3x_zero_activity(
    *,
    committee_id: str,
    committee_name: str,
    street_1: str,
    street_2: str | None = None,
    city: str,
    state: str,
    zip_code: str,
    report_code: str,
    coverage_from: date,
    coverage_through: date,
    treasurer_last_name: str,
    treasurer_first_name: str,
    treasurer_middle_name: str | None = None,
    treasurer_prefix: str | None = None,
    treasurer_suffix: str | None = None,
    date_signed: date | None = None,
    cash_on_hand_beginning: Decimal = Decimal("0.00"),
    cash_on_hand_jan_1: Decimal = Decimal("0.00"),
    form_type: str = "F3XN",
    election_code: str | None = None,
    date_of_election: date | None = None,
    state_of_election: str | None = None,
    change_of_address: bool = False,
    qualified_committee: bool = False,
) -> str:
    """Build a zero-activity F3X row.

    All monetary fields default to 0.00 except cash_on_hand_beginning and
    cash_on_hand_jan_1 which carry forward from prior period.
    """
    if date_signed is None:
        date_signed = date.today()

    year = str(coverage_from.year)

    data: dict[str, Any] = {
        "form_type": form_type,
        "filer_committee_id_number": committee_id,
        "committee_name": committee_name,
        "change_of_address": change_of_address,
        "street_1": street_1,
        "street_2": street_2,
        "city": city,
        "state": state,
        "zip": zip_code,
        "report_code": report_code,
        "election_code": election_code,
        "date_of_election": date_of_election,
        "state_of_election": state_of_election,
        "coverage_from_date": coverage_from,
        "coverage_through_date": coverage_through,
        "qualified_committee": qualified_committee,
        "treasurer_last_name": treasurer_last_name,
        "treasurer_first_name": treasurer_first_name,
        "treasurer_middle_name": treasurer_middle_name,
        "treasurer_prefix": treasurer_prefix,
        "treasurer_suffix": treasurer_suffix,
        "date_signed": date_signed,
    }

    # Column A — This Period: all zeros for zero-activity
    # Cash on hand beginning carries forward
    data["L6b_cash_on_hand_beginning_period"] = cash_on_hand_beginning
    data["L6c_total_receipts_period"] = Decimal("0.00")
    data["L6d_subtotal_period"] = cash_on_hand_beginning  # = 6b + 6c
    data["L7_total_disbursements_period"] = Decimal("0.00")
    data["L8_cash_on_hand_at_close_period"] = cash_on_hand_beginning  # = 6d - 7

    # All remaining Column A amount fields = 0.00
    for field in F3X_FIELDS:
        if field.endswith("_period") and field not in data:
            data[field] = Decimal("0.00")

    # Column B — Year-to-Date
    data["L6a_cash_on_hand_jan_1_ytd"] = cash_on_hand_jan_1
    data["L6a_year_for_above_ytd"] = year
    data["L6c_total_receipts_ytd"] = Decimal("0.00")
    data["L6d_subtotal_ytd"] = cash_on_hand_jan_1  # = 6a + 6c
    data["L7_total_disbursements_ytd"] = Decimal("0.00")
    data["L8_cash_on_hand_close_ytd"] = cash_on_hand_jan_1  # = 6d - 7

    # All remaining Column B amount fields = 0.00
    for field in F3X_FIELDS:
        if field.endswith("_ytd") and field not in data:
            data[field] = Decimal("0.00")

    return build_row(F3X_FIELDS, data)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def generate_filing(
    *,
    line_ending: str = "\n",
    report_code: str = "Q1",
    coverage_from: date = date(2026, 1, 1),
    coverage_through: date = date(2026, 3, 31),
    election_code: str | None = None,
    date_of_election: date | None = None,
    state_of_election: str | None = None,
) -> str:
    """Generate the complete .fec file content for a THE INTERNET zero-activity F3X."""

    hdr = build_hdr()

    f3x = build_f3x_zero_activity(
        committee_id="C00777466",
        committee_name="THE INTERNET",
        street_1="49 SAMPLE BRIDGE RD",
        city="MECHANCISBURG",
        state="PA",
        zip_code="17050",
        report_code=report_code,
        coverage_from=coverage_from,
        coverage_through=coverage_through,
        election_code=election_code,
        date_of_election=date_of_election,
        state_of_election=state_of_election,
        treasurer_last_name="FREEDMAN",
        treasurer_first_name="JOSHUA",
        date_signed=date.today(),
    )

    return hdr + line_ending + f3x + line_ending


def main():
    parser = argparse.ArgumentParser(
        description="Generate a .fec file for a zero-activity FEC Form 3X"
    )
    parser.add_argument(
        "-o", "--output",
        help="Output file path (default: stdout)",
    )
    parser.add_argument(
        "--crlf",
        action="store_true",
        help="Use CRLF line endings instead of LF",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Parse the generated file and print field-by-field breakdown",
    )
    parser.add_argument("--report-code", default="Q1", help="Q1, Q2, Q3, YE, 12G, 30G, ...")
    parser.add_argument("--from", dest="coverage_from", default="2026-01-01", help="Coverage start YYYY-MM-DD")
    parser.add_argument("--through", dest="coverage_through", default="2026-03-31", help="Coverage end YYYY-MM-DD")
    parser.add_argument("--election-code", help="e.g. G2026 (required for 12x/30x reports)")
    parser.add_argument("--election-date", help="YYYY-MM-DD (required for 12x/30x reports)")
    parser.add_argument("--election-state", help="e.g. PA (required for 12x/30x reports)")
    args = parser.parse_args()

    cov_from = date.fromisoformat(args.coverage_from)
    cov_through = date.fromisoformat(args.coverage_through)
    if cov_from > cov_through:
        parser.error("--from is after --through")
    election = (args.election_code, args.election_date, args.election_state)
    if args.report_code[:2] in ("12", "30") and not all(election):
        parser.error(f"{args.report_code} needs --election-code, --election-date and --election-state")

    line_ending = "\r\n" if args.crlf else "\n"
    content = generate_filing(
        line_ending=line_ending,
        report_code=args.report_code,
        coverage_from=cov_from,
        coverage_through=cov_through,
        election_code=args.election_code,
        date_of_election=date.fromisoformat(args.election_date) if args.election_date else None,
        state_of_election=args.election_state,
    )

    if args.output:
        # Write as binary to control line endings exactly
        with open(args.output, "wb") as f:
            f.write(content.encode("utf-8"))
        print(f"Wrote {len(content)} bytes to {args.output}", file=sys.stderr)
    else:
        sys.stdout.write(content)

    if args.validate:
        print("\n--- Validation / Field Breakdown ---", file=sys.stderr)
        lines = content.strip().split(line_ending)
        for i, line in enumerate(lines):
            fields = line.split(FS)
            field_names = HDR_FIELDS if i == 0 else F3X_FIELDS
            label = "HDR" if i == 0 else "F3X"
            print(f"\n{label} row ({len(fields)} fields):", file=sys.stderr)
            for j, val in enumerate(fields):
                name = field_names[j] if j < len(field_names) else f"UNKNOWN_{j}"
                print(f"  [{j+1:>3}] {name:<60} = {val!r}", file=sys.stderr)


if __name__ == "__main__":
    main()
