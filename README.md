# FEC Filing Tool

File FEC Form 3X reports (PAC and party committee reports) from Linux or macOS, without the Windows-only FECFile desktop software. It generates the `.fec` file, validates it with the FEC, and submits it through the FEC's own electronic filing web services.

**Scope today:** zero-activity Form 3X reports only (no receipts, no disbursements, cash on hand carried forward). That covers quarterly, monthly, pre-election, post-election and year-end reports. Reports with itemized transactions (Schedules A/B etc.) and amendments are not supported yet.

## Quick start with Claude Code

If you use [Claude Code](https://claude.com/claude-code), open a terminal in an empty folder, start `claude`, and paste the prompt below. Claude installs the tool, walks you through getting each credential, works out which reports you owe, and generates and validates them. It files nothing until you explicitly tell it to.

```text
Help me file my committee's FEC Form 3X reports with the open-source tool at
https://github.com/phelix001/fec-filing-tool. Read its README.md first and follow it.

My committee ID is: <C00XXXXXX, or "I don't know" and look it up by name: <COMMITTEE NAME>>

Do this in order, and stop to ask me whenever you need something only I can do:

1. Clone the repo, create the .venv, install requirements, copy .env.example to .env
   and chmod 600 it.
2. Look up my committee on https://www.fec.gov/data/committees/ (or the OpenFEC API at
   https://api.open.fec.gov/v1/committee/<ID>/filings/ with api_key=DEMO_KEY). Show me:
   my filing history, the address and treasurer from my latest Form 1 or report, and any
   gaps in coverage dates.
3. Using https://www.fec.gov/help-candidates-and-committees/dates-and-deadlines/ and my
   filing history, list every report I owe (overdue and upcoming) with report code,
   coverage dates and due date. Ask me to confirm each one had zero activity; this tool
   only supports zero-activity reports, so if any had activity, stop and tell me.
4. Walk me through getting credentials, one step at a time, using the exact URLs in the
   README: the committee e-filing password (webforms.fec.gov/psa/getstarted.htm) and the
   vendor registration, vendor ID and API key
   (efilingapps.fec.gov/registration/vendorlogin.htm). I will do the logins myself.
   NEVER ask me to paste a password or API key into this chat. Tell me to put them in
   .env myself, or give you a password-manager reference (for example a 1Password
   op:// reference used with `op run`).
5. Update the committee details in generate_filing() in generate_fec.py to match my
   Form 1 exactly, and show me the diff.
6. Generate each owed report into filings/, oldest first, with matching coverage dates.
7. Validate each one with `submit_fec.py validate`, open its msg_url, and confirm it
   says "PASSED validation". Fix and re-validate anything that fails.
8. Show me a table of what is ready to file. Do NOT submit anything until I reply
   "file them". Then submit oldest first, one at a time, report each FEC report ID,
   and confirm each appears at https://docquery.fec.gov/dcdev/posted/<number>.fec.

Never commit .env or anything in filings/, and never print my credentials.
```

## What you need before you start

You need four things from the FEC. Get them in this order.

### 1. Committee ID (`C` + 8 digits)

Your committee gets this when it registers with the FEC by filing a Statement of Organization (Form 1).

- Already registered: search your committee name at https://www.fec.gov/data/committees/. The ID is on the committee's page (for example `C00777466`).
- Not registered yet: see https://www.fec.gov/help-candidates-and-committees/registering-pac/ and the forms at https://www.fec.gov/help-candidates-and-committees/forms/.

### 2. Committee e-filing password

This is the password the FEC uses to accept a filing on behalf of your committee. It belongs to the committee and is set by the treasurer.

1. Go to https://webforms.fec.gov/psa/getstarted.htm
2. Enter your committee ID.
3. First time, or forgotten password: click **Forgot Password** and enter the **first email address on your committee's most recent Form 1**. The FEC emails a validation link to that address.
4. Follow the link and set the password.

The FEC sometimes forces every committee to set a new password (it did after the October 2026 outage), and the new one cannot match the old one. If a submission is rejected for a bad password, reset it here.

### 3. Vendor ID and vendor API key

The FEC only accepts filings through registered software. You register once as a "vendor" (an individual is fine), and the FEC gives you a vendor ID and an API key for its web services.

1. Register at https://efilingapps.fec.gov/registration/vendorregistration.htm
2. The FEC emails you when the registration is approved. That email contains your **vendor ID** (8 characters).
3. Log in at https://efilingapps.fec.gov/registration/vendorlogin.htm with the username and password you registered with.
   (The bare domain `efilingapps.fec.gov` returns a 404; use this full URL.)
4. Click **Administration** (top right) > **Get New API Key** > confirm.

Forgot the portal password: use **Forgot password? Reset** on the same login page.

The FEC can invalidate all vendor keys at once (it did on 2026-10-28). If validation says `API Key is invalid`, log in and generate a new key the same way.

### 4. Committee email

The email address the FEC sends filing confirmations to. Use the one on your Form 1.

### Optional: OpenFEC API key

Only needed to query public FEC data (your filing history, deadlines). It is not used to file. Get one free at https://api.data.gov/signup/ (docs: https://api.open.fec.gov/developers/).

## Install

Requires Python 3.10+.

```bash
git clone https://github.com/phelix001/fec-filing-tool.git
cd fec-filing-tool
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
chmod 600 .env          # it will hold credentials: keep it owner-only
```

Edit `.env`:

```
FEC_VENDOR_API_KEY=<vendor API key from step 3>
FEC_EFILING_PASSWORD=<committee e-filing password from step 2>
FEC_COMMITTEE_ID=<your committee ID>
FEC_COMMITTEE_EMAIL=<committee email>
OPENFEC_API_KEY=<optional>
```

`.env` is in `.gitignore`. Never commit it.

**Keeping secrets out of files (recommended):** values already set in the environment override `.env`, so you can leave the secrets out of `.env` and inject them from a password manager at run time. With 1Password:

```bash
FEC_VENDOR_API_KEY="op://<vault>/<item>/<field>" \
FEC_EFILING_PASSWORD="op://<vault>/<item>/<field>" \
op run -- .venv/bin/python submit_fec.py validate filings/report.fec
```

## Set your committee details

The committee name, address and treasurer are currently set in `generate_filing()` in `generate_fec.py`. Edit them once to match your Form 1 **exactly** (the FEC compares against it):

```python
committee_id="C00000000",
committee_name="YOUR COMMITTEE NAME",
street_1="123 MAIN ST",
city="ANYTOWN",
state="PA",
zip_code="12345",
treasurer_last_name="LAST",
treasurer_first_name="FIRST",
```

## Use

Three steps: generate, validate, submit.

### 1. Find out what is due

- Deadlines for your committee type: https://www.fec.gov/help-candidates-and-committees/dates-and-deadlines/
- The FEC also emails reminders (from `rad@fec.gov`) to the address on your Form 1.
- Each report's coverage starts the day after your previous report ended. Check your last filing on your committee page at https://www.fec.gov/data/committees/.

### 2. Generate the report

```bash
mkdir -p filings

# Quarterly report (Q1, Q2, Q3), year-end (YE), mid-year (MY), monthly (M2..M12)
.venv/bin/python generate_fec.py --report-code Q2 \
  --from 2026-04-01 --through 2026-06-30 -o filings/2026_Q2.fec

# Pre- or post-election report (12P, 12G, 30G, ...) also needs the election fields
.venv/bin/python generate_fec.py --report-code 30G \
  --from 2026-10-01 --through 2026-11-23 \
  --election-code G2026 --election-date 2026-11-03 --election-state PA \
  -o filings/2026_30G.fec
```

Add `--validate` to print a field-by-field breakdown of what was generated.

`filings/` is in `.gitignore` because filed reports contain your committee's address and treasurer name.

### 3. Validate with the FEC (files nothing)

```bash
.venv/bin/python submit_fec.py validate filings/2026_Q2.fec
```

A good result has `"status":"SUCCESS"`. Open the `msg_url` in the result to read the FEC validator's full report; it should say `FEC data file PASSED validation!`. Fix any errors it lists before submitting.

### 4. Submit (this is a real, public filing)

```bash
.venv/bin/python submit_fec.py submit filings/2026_Q2.fec
```

It asks you to type `YES`. A successful filing returns `"status":"ACCEPTED"` and a report ID such as `FEC-2050557`. The filing appears at `https://docquery.fec.gov/dcdev/posted/<number>.fec` within minutes, and on your committee page at fec.gov within about a day.

### Optional: render a PDF

```bash
.venv/bin/python submit_fec.py print filings/2026_Q2.fec -o report.pdf
```

## Troubleshooting

| Message | Fix |
|---|---|
| `API Key is invalid` | Generate a new vendor API key (step 3). |
| Password rejected on submit | Reset the committee e-filing password (step 2). |
| `X not set in .env` | Add that variable to `.env` or the environment. |
| Late or failure-to-file notice | File the missing report anyway, then contact your analyst: https://www.fec.gov/help-candidates-and-committees/question-rad/ or 1-800-424-9530 (press 5). |
| Technical filing problems | FEC Electronic Filing Office: 202-694-1307 or 1-800-424-9530 (press 4), eFiletechsupport@fec.gov |

## How it works

The `.fec` format is plain text: a `HDR` line and an `F3XN` line, with fields separated by ASCII character 28 (File Separator). LF line endings are accepted (`--crlf` is available if needed). Field definitions come from the FEC format spec, included as `FEC_EFO_Format_Specifications.xlsx` (latest: https://docquery.fec.gov/formatspecs/FEC_EFO_Format_Specifications.xlsx).

| Service | Endpoint | Purpose |
|---|---|---|
| Web Check | `https://efoservices.fec.gov/webcheck/services/validate?wsdl` | Validate before submission |
| Web Upload | `https://efoservices.fec.gov/webload/services/upload?wsdl` | Submit the filing |
| Web Print | `https://efoservices.fec.gov/webprint/services/print?wsdl` | Render a PDF |

## References

- Electronic filing overview: https://www.fec.gov/help-candidates-and-committees/filing-reports/electronic-filing/
- FEC web services: https://efoservices.fec.gov/
- FECFile (the FEC's own software): https://www.fec.gov/help-candidates-and-committees/filing-reports/fecfile-software/
- FEC's web filing source: https://github.com/fecgov/fecfile-web-api
- FEC validation schemas: https://github.com/fecgov/fecfile-validate
