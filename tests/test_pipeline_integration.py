from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from faa_mailer.export import export_results
from faa_mailer.schema import FilterConfig
from faa_mailer.transform import filter_and_transform, load_acftref_df, load_master_df


def _to_csv_line(columns: list[str]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="")
    writer.writerow(columns)
    return buffer.getvalue()


def _build_master_line(
    *,
    n_number: str,
    mfr_mdl_code: str,
    year_mfr: str,
    type_registrant: str,
    name: str,
    street: str,
    street2: str,
    city: str,
    state: str,
    zip_code: str,
    cert_issue_date: str,
    status_code: str,
) -> str:
    columns = [""] * 34
    columns[0] = n_number
    columns[2] = mfr_mdl_code
    columns[4] = year_mfr
    columns[5] = type_registrant
    columns[6] = name
    columns[7] = street
    columns[8] = street2
    columns[9] = city
    columns[10] = state
    columns[11] = zip_code
    columns[16] = cert_issue_date
    columns[20] = status_code
    return _to_csv_line(columns)


def _build_acftref_line(*, code: str, mfr: str, model: str) -> str:
    columns = [""] * 11
    columns[0] = code
    columns[1] = mfr
    columns[2] = model
    return _to_csv_line(columns)


def test_parse_files_transform_and_export(tmp_path: Path) -> None:
    master_path = tmp_path / "MASTER.txt"
    acftref_path = tmp_path / "ACFTREF.txt"

    master_lines = [
        _build_master_line(
            n_number="1234A",
            mfr_mdl_code="C172A",
            year_mfr="1976",
            type_registrant="1",
            name="DOE, JOHN",
            street="1 MAIN ST",
            street2="",
            city="COLUMBUS",
            state="OH",
            zip_code="43001",
            cert_issue_date="20110101",
            status_code="V",
        ),
        _build_master_line(
            n_number="1234B",
            mfr_mdl_code="C172A",
            year_mfr="1978",
            type_registrant="1",
            name="LATE OWNER",
            street="2 MAIN ST",
            street2="",
            city="COLUMBUS",
            state="OH",
            zip_code="43001",
            cert_issue_date="20150101",
            status_code="V",
        ),
    ]

    acftref_lines = [
        _build_acftref_line(code="C172A", mfr="CESSNA", model="172A"),
    ]

    master_path.write_text("\n".join(master_lines) + "\n", encoding="utf-8")
    acftref_path.write_text("\n".join(acftref_lines) + "\n", encoding="utf-8")

    master_df = load_master_df(master_path)
    acftref_df = load_acftref_df(acftref_path)

    mailing_df, matched_models_df, report = filter_and_transform(
        master_df, acftref_df, FilterConfig()
    )

    assert len(mailing_df) == 1
    assert mailing_df.iloc[0]["N-Number"] == "N1234A"
    assert mailing_df.iloc[0]["Certificate Issue Date"] == "2011-01-01"

    output_dir = tmp_path / "output"
    artifacts = export_results(
        mailing_df,
        matched_models_df,
        report,
        output_dir,
        datetime(2026, 3, 2, tzinfo=timezone.utc),
    )

    assert artifacts["csv"].exists()
    assert artifacts["xlsx"].exists()
    assert artifacts["run_report"].exists()
    assert artifacts["matched_models"].exists()

    exported_csv = pd.read_csv(artifacts["csv"])
    assert list(exported_csv.columns) == list(mailing_df.columns)
    assert len(exported_csv) == 1

    run_report = json.loads(artifacts["run_report"].read_text(encoding="utf-8"))
    assert "counts" in run_report


def test_empty_result_emits_warning(tmp_path: Path) -> None:
    master_df = pd.DataFrame(
        [
            {
                "N_NUMBER": "12345",
                "MFR_MDL_CODE": "C182A",
                "YEAR_MFR": "1980",
                "TYPE_REGISTRANT": "1",
                "NAME": "DOE, JANE",
                "STREET": "1 MAIN ST",
                "STREET2": "",
                "CITY": "COLUMBUS",
                "STATE": "OH",
                "ZIP_CODE": "43001",
                "CERT_ISSUE_DATE": "20100101",
                "STATUS_CODE": "V",
            }
        ]
    )
    acftref_df = pd.DataFrame([{"CODE": "C182A", "MFR": "CESSNA", "MODEL": "182A"}])

    mailing_df, _, report = filter_and_transform(master_df, acftref_df, FilterConfig())
    assert mailing_df.empty
    assert "No records matched all filters." in report["warnings"]


def test_loader_drops_embedded_header_rows(tmp_path: Path) -> None:
    master_path = tmp_path / "MASTER.txt"
    acftref_path = tmp_path / "ACFTREF.txt"

    master_header = _build_master_line(
        n_number="N-NUMBER",
        mfr_mdl_code="MFR MDL CODE",
        year_mfr="YEAR MFR",
        type_registrant="TYPE REGISTRANT",
        name="NAME",
        street="STREET",
        street2="STREET2",
        city="CITY",
        state="STATE",
        zip_code="ZIP CODE",
        cert_issue_date="CERT ISSUE DATE",
        status_code="STATUS CODE",
    )
    master_data = _build_master_line(
        n_number="1234A",
        mfr_mdl_code="C172A",
        year_mfr="1976",
        type_registrant="1",
        name="DOE, JOHN",
        street="1 MAIN ST",
        street2="",
        city="COLUMBUS",
        state="OH",
        zip_code="43001",
        cert_issue_date="20110101",
        status_code="V",
    )

    acftref_header = _build_acftref_line(code="CODE", mfr="MFR", model="MODEL")
    acftref_data = _build_acftref_line(code="C172A", mfr="CESSNA", model="172A")

    master_path.write_text("\n".join([master_header, master_data]) + "\n", encoding="utf-8")
    acftref_path.write_text(
        "\n".join([acftref_header, acftref_data]) + "\n", encoding="utf-8"
    )

    master_df = load_master_df(master_path)
    acftref_df = load_acftref_df(acftref_path)

    assert len(master_df) == 1
    assert master_df.iloc[0]["N_NUMBER"] == "1234A"
    assert len(acftref_df) == 1
    assert acftref_df.iloc[0]["CODE"] == "C172A"
