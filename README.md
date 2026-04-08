# FEC Filing Tool

Python-based tool for generating and submitting FEC campaign finance reports electronically via the FEC's SOAP web services, without needing the Windows-only FECFile desktop software.

## What This Does

- Generates `.fec` files (ASCII-28 delimited format) per FEC specification
- Validates filings via FEC's Web Check SOAP service
- Submits filings via FEC's Web Upload SOAP service
- Renders filing PDFs via FEC's Web Print SOAP service

## Requirements

- Python 3.10+
- FEC Vendor API key (register at https://efilingapps.fec.gov/registration/vendorregistration.htm)
- FEC Committee e-filing password (set up at https://webforms.fec.gov/psa/getstarted.htm)

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your API keys and credentials
```

## FEC SOAP Services

| Service | Endpoint | Purpose |
|---------|----------|---------|
| Web Upload | `efoservices.fec.gov/webload/services/upload?wsdl` | Submit .fec files |
| Web Check | `efoservices.fec.gov/webcheck/services/validate?wsdl` | Validate before submission |
| Web Print | `efoservices.fec.gov/webprint/services/print?wsdl` | Render PDFs |

## .fec File Format

Files use ASCII character 28 (File Separator) as the field delimiter, with CRLF line endings. Format spec: https://docquery.fec.gov/formatspecs/FEC_EFO_Format_Specifications.xlsx

## References

- FEC Electronic Filing Overview: https://www.fec.gov/help-candidates-and-committees/filing-reports/electronic-filing/
- FEC SOAP Services: https://efoservices.fec.gov/
- FEC Format Spec: https://docquery.fec.gov/formatspecs/FEC_EFO_Format_Specifications.xlsx
- FEC's own web filing source (reference implementation): https://github.com/fecgov/fecfile-web-api
- FEC Validation Schemas: https://github.com/fecgov/fecfile-validate
