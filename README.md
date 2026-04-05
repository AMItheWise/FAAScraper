# FAA Mailer Scraper

Automated FAA registry scraping pipeline that downloads the official **ReleasableAircraft** dataset, joins `MASTER.txt` and `ACFTREF.txt`, applies strict targeting filters, and exports a clean mailing list for outreach workflows.

This project is built to demonstrate practical scraping/data-engineering skills: resilient download handling, schema-aware parsing, deterministic filtering, reporting, and test coverage.

## What This Pipeline Does

1. Downloads the FAA archive from `https://registry.faa.gov/database/ReleasableAircraft.zip`.
2. Extracts required files (`MASTER.txt`, `ACFTREF.txt`).
3. Joins aircraft records (`MASTER.MFR_MDL_CODE` -> `ACFTREF.CODE`).
4. Applies configurable business filters (make, model keywords, state, status, registration type, cutoff date).
5. Normalizes owner/address fields and exports:
   - Excel mailing list
   - CSV mailing list
   - Matched-model summary CSV
   - JSON run report with stage-by-stage counts and quality signals

## Tech Stack

- Python 3.11+
- `pandas` for transformation
- `requests` (+ `curl` fallback) for robust download
- `openpyxl` for Excel export
- `pytest` for validation

## Repository Structure

```text
FAAScraper/
  config/faa_mailer.toml          # Default run + filter config
  src/faa_mailer/
    cli.py                        # CLI + config resolution
    download.py                   # Download and extraction
    transform.py                  # Join/filter/normalize logic
    export.py                     # CSV/XLSX/JSON artifact generation
    schema.py                     # Constants and FilterConfig model
  tests/                          # Unit + integration tests
  requirements.txt
  requirements-dev.txt
```

## Quick Start

### 1) Install dependencies

```powershell
py -3.11 -m pip install -r requirements.txt
```

For test tooling:

```powershell
py -3.11 -m pip install -r requirements-dev.txt
```

### 2) Run the pipeline

```powershell
py -3.11 -m faa_mailer run --output-dir ./output --work-dir ./.work
```

### 3) Review generated artifacts

Default artifact naming pattern:

- `output/faa_mail_list_YYYYMMDD.csv`
- `output/faa_mail_list_YYYYMMDD.xlsx`
- `output/faa_mail_list_YYYYMMDD_matched_models.csv`
- `output/faa_mail_list_YYYYMMDD_run_report.json`

## Configuration

Default config file: `config/faa_mailer.toml`

```toml
[run]
zip_url = "https://registry.faa.gov/database/ReleasableAircraft.zip"
output_dir = "./output"
work_dir = "./.work"

[filters]
make = "CESSNA"
model_keywords = ["172", "SKYHAWK"]
registrant_type = "1"
cutoff_date = "2011-12-31"
states = ["OH", "IN", "KY", "TN", "FL", "GA", "SC", "NC"]
valid_status_codes = ["V", "T", "M"]
require_complete_address = true
```

CLI flags override TOML values.

### Common CLI Overrides

```powershell
py -3.11 -m faa_mailer run `
  --make CESSNA `
  --model-keywords 172,SKYHAWK `
  --registrant-type 1 `
  --cutoff-date 2011-12-31 `
  --states OH,IN,KY,TN,FL,GA,SC,NC `
  --status-codes V,T,M
```

## Run Quality and Observability

The run report (`*_run_report.json`) includes:

- Row counts after each major filter stage
- Top unmatched join keys (`MASTER` code not found in `ACFTREF`)
- Date parse failures
- Warnings (for example, empty result set)

This gives a reproducible audit trail for each scrape run.

## Tests

Run all tests:

```powershell
py -3.11 -m pytest -q
```

Coverage focuses on:

- Name parsing behavior
- Filter correctness (join, date, state, status, registrant, address completeness)
- End-to-end parse/transform/export flow
- Header-row resilience in FAA text inputs

## Notes on Data Usage

- This project consumes data published by the FAA in releasable form.
- You are responsible for compliant downstream use in your jurisdiction and use case.
- Do not commit generated outputs containing personal information.

## Development Workflow

1. Adjust filters in `config/faa_mailer.toml`.
2. Run pipeline.
3. Inspect `*_run_report.json` and matched-model output.
4. Iterate until targeting quality is acceptable.
5. Run tests before publishing changes.

## License

This repository is licensed under the MIT License. See [LICENSE](./LICENSE).
