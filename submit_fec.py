#!/usr/bin/env python3
"""Submit a .fec file to the FEC via SOAP web services.

Supports three operations:
  - validate: Check the .fec file against FEC's validator (no submission)
  - submit:   Upload the .fec file to FEC for real filing
  - print:    Render the .fec file as a PDF

Uses the FEC's SOAP endpoints at efoservices.fec.gov with the zeep library.

Usage:
    python submit_fec.py validate filing.fec
    python submit_fec.py submit filing.fec
    python submit_fec.py print filing.fec -o report.pdf
"""

from __future__ import annotations

import argparse
import os
import sys

from dotenv import load_dotenv
from zeep import Client
from zeep.transports import Transport

load_dotenv()

# SOAP service WSDLs
WSDL_VALIDATE = "https://efoservices.fec.gov/webcheck/services/validate?wsdl"
WSDL_UPLOAD = "https://efoservices.fec.gov/webload/services/upload?wsdl"
WSDL_PRINT = "https://efoservices.fec.gov/webprint/services/print?wsdl"


def get_env(key: str) -> str:
    val = os.getenv(key)
    if not val:
        print(f"Error: {key} not set in .env", file=sys.stderr)
        sys.exit(1)
    return val


def validate_filing(fec_path: str) -> dict:
    """Validate a .fec file via FEC Web Check service."""
    api_key = get_env("FEC_VENDOR_API_KEY")
    email = get_env("FEC_COMMITTEE_EMAIL")

    with open(fec_path, "rb") as f:
        fec_bytes = f.read()

    print(f"Validating {fec_path} ({len(fec_bytes)} bytes)...")
    client = Client(WSDL_VALIDATE)
    # SOAP signature: arg0=api_key, arg1=email, arg2=fec_bytes
    result = client.service.validate(api_key, email, fec_bytes)
    return result


def submit_filing(fec_path: str) -> dict:
    """Submit a .fec file via FEC Web Upload service."""
    api_key = get_env("FEC_VENDOR_API_KEY")
    committee_id = get_env("FEC_COMMITTEE_ID")
    password = get_env("FEC_EFILING_PASSWORD")
    email = get_env("FEC_COMMITTEE_EMAIL")

    with open(fec_path, "rb") as f:
        fec_bytes = f.read()

    print(f"Submitting {fec_path} ({len(fec_bytes)} bytes) for {committee_id}...")

    upload_json = (
        f'{{"committee_id": "{committee_id}", '
        f'"password": "{password}", '
        f'"api_key": "{api_key}", '
        f'"email_1": "{email}", '
        f'"email_2": "", '
        f'"agency_id": "FEC", '
        f'"amendment_id": "", '
        f'"wait": true}}'
    )

    client = Client(WSDL_UPLOAD)
    # SOAP signature: arg0=upload_json, arg1=fec_bytes
    result = client.service.upload(upload_json, fec_bytes)
    return result


def print_filing(fec_path: str, output_path: str | None = None) -> None:
    """Render a .fec file as PDF via FEC Web Print service."""
    api_key = get_env("FEC_VENDOR_API_KEY")

    with open(fec_path, "rb") as f:
        fec_bytes = f.read()

    print(f"Rendering PDF for {fec_path}...")
    client = Client(WSDL_PRINT)
    # SOAP signature: arg0=api_key, arg1=fec_bytes
    result = client.service.print(api_key, fec_bytes)

    if output_path:
        with open(output_path, "wb") as f:
            f.write(result)
        print(f"PDF saved to {output_path}")
    else:
        output_path = fec_path.replace(".fec", ".pdf")
        with open(output_path, "wb") as f:
            f.write(result)
        print(f"PDF saved to {output_path}")


def main():
    parser = argparse.ArgumentParser(description="Submit .fec files to FEC SOAP services")
    parser.add_argument("action", choices=["validate", "submit", "print"])
    parser.add_argument("fec_file", help="Path to the .fec file")
    parser.add_argument("-o", "--output", help="Output path (for print action)")
    args = parser.parse_args()

    if args.action == "validate":
        result = validate_filing(args.fec_file)
        print(f"\nValidation result:\n{result}")

    elif args.action == "submit":
        print("\n*** WARNING: This will submit a REAL filing to the FEC. ***")
        confirm = input("Type 'YES' to proceed: ")
        if confirm != "YES":
            print("Aborted.")
            sys.exit(0)
        result = submit_filing(args.fec_file)
        print(f"\nSubmission result:\n{result}")

    elif args.action == "print":
        print_filing(args.fec_file, args.output)


if __name__ == "__main__":
    main()
