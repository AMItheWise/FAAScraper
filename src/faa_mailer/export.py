from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pandas as pd


def export_results(
    mailing_df: pd.DataFrame,
    matched_models_df: pd.DataFrame,
    report: dict,
    output_dir: Path,
    run_timestamp: datetime,
) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    date_stamp = run_timestamp.strftime("%Y%m%d")
    base_name = f"faa_mail_list_{date_stamp}"

    xlsx_path = output_dir / f"{base_name}.xlsx"
    csv_path = output_dir / f"{base_name}.csv"
    report_path = output_dir / f"{base_name}_run_report.json"
    matched_models_path = output_dir / f"{base_name}_matched_models.csv"

    mailing_df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    matched_models_df.to_csv(matched_models_path, index=False, encoding="utf-8-sig")

    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        mailing_df.to_excel(writer, sheet_name="mailing_list", index=False)
        matched_models_df.to_excel(writer, sheet_name="matched_models", index=False)

    with report_path.open("w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False, default=str)

    return {
        "xlsx": xlsx_path,
        "csv": csv_path,
        "run_report": report_path,
        "matched_models": matched_models_path,
    }
