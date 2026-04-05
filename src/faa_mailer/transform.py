from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .schema import (
    ACFTREF_SELECTED_COLUMNS,
    ACFTREF_USECOLS,
    MASTER_SELECTED_COLUMNS,
    MASTER_USECOLS,
    OUTPUT_COLUMNS,
    FilterConfig,
)


def load_master_df(master_path: Path) -> pd.DataFrame:
    df = pd.read_csv(
        master_path,
        header=None,
        usecols=MASTER_USECOLS,
        dtype=str,
        keep_default_na=False,
        na_filter=False,
        encoding="latin-1",
    )
    df = df.rename(columns=MASTER_SELECTED_COLUMNS)
    ordered_columns = [MASTER_SELECTED_COLUMNS[idx] for idx in MASTER_USECOLS]
    df = df[ordered_columns]

    header_mask = df["N_NUMBER"].str.upper().eq("N-NUMBER") | df[
        "MFR_MDL_CODE"
    ].str.upper().eq("MFR MDL CODE")
    return df.loc[~header_mask].reset_index(drop=True)


def load_acftref_df(acftref_path: Path) -> pd.DataFrame:
    df = pd.read_csv(
        acftref_path,
        header=None,
        usecols=ACFTREF_USECOLS,
        dtype=str,
        keep_default_na=False,
        na_filter=False,
        encoding="latin-1",
    )
    df = df.rename(columns=ACFTREF_SELECTED_COLUMNS)
    ordered_columns = [ACFTREF_SELECTED_COLUMNS[idx] for idx in ACFTREF_USECOLS]
    df = df[ordered_columns]

    header_mask = df["CODE"].str.upper().eq("CODE")
    return df.loc[~header_mask].reset_index(drop=True)


def normalize_text(series: pd.Series) -> pd.Series:
    return series.fillna("").astype(str).str.strip()


def parse_faa_date(series: pd.Series) -> pd.Series:
    normalized = normalize_text(series)
    return pd.to_datetime(normalized, format="%Y%m%d", errors="coerce")


def format_n_number(raw_value: str) -> str:
    value = (raw_value or "").strip().upper()
    if not value:
        return ""
    if value.startswith("N"):
        return value
    return f"N{value}"


def split_owner_name(raw_name: str) -> tuple[str, str]:
    normalized = " ".join((raw_name or "").strip().split())
    if not normalized:
        return "", ""

    if "," in normalized:
        last_part, first_part = normalized.split(",", 1)
        first_tokens = first_part.strip().split()
        first_name = first_tokens[0] if first_tokens else ""
        return first_name, last_part.strip()

    tokens = normalized.split()
    if len(tokens) == 1:
        return tokens[0], ""

    return tokens[0], tokens[-1]


def combine_street(street: str, street2: str) -> str:
    parts = [p.strip() for p in [street, street2] if (p or "").strip()]
    return " ".join(parts)


def filter_and_transform(
    master_df: pd.DataFrame, acftref_df: pd.DataFrame, config: FilterConfig
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    master = master_df.copy()
    acftref = acftref_df.copy()

    master_cols_to_normalize = [
        "N_NUMBER",
        "MFR_MDL_CODE",
        "YEAR_MFR",
        "TYPE_REGISTRANT",
        "NAME",
        "STREET",
        "STREET2",
        "CITY",
        "STATE",
        "ZIP_CODE",
        "CERT_ISSUE_DATE",
        "STATUS_CODE",
    ]

    acftref_cols_to_normalize = ["CODE", "MFR", "MODEL"]

    for col in master_cols_to_normalize:
        master[col] = normalize_text(master[col])
    for col in acftref_cols_to_normalize:
        acftref[col] = normalize_text(acftref[col])

    counts: dict[str, int] = {
        "master_rows": int(len(master)),
        "acftref_rows": int(len(acftref)),
    }

    merged = master.merge(
        acftref[["CODE", "MFR", "MODEL"]],
        how="left",
        left_on="MFR_MDL_CODE",
        right_on="CODE",
        indicator=True,
    )
    counts["post_join_rows"] = int(len(merged))

    unmatched = merged[merged["_merge"] == "left_only"]
    unmatched_keys = (
        unmatched["MFR_MDL_CODE"]
        .value_counts(dropna=False)
        .head(25)
        .astype(int)
        .to_dict()
    )

    filtered = merged[merged["_merge"] == "both"].copy()
    counts["after_join_match"] = int(len(filtered))

    make_upper = config.make.upper()
    model_regex = "|".join(re.escape(keyword.upper()) for keyword in config.model_keywords)

    make_model_mask = filtered["MFR"].str.upper().eq(make_upper) & filtered[
        "MODEL"
    ].str.upper().str.contains(model_regex, regex=True, na=False)
    filtered = filtered[make_model_mask].copy()
    counts["after_make_model_filter"] = int(len(filtered))

    filtered = filtered[filtered["TYPE_REGISTRANT"] == config.registrant_type].copy()
    counts["after_registrant_filter"] = int(len(filtered))

    status_set = {status.upper() for status in config.valid_status_codes}
    filtered = filtered[filtered["STATUS_CODE"].str.upper().isin(status_set)].copy()
    counts["after_status_filter"] = int(len(filtered))

    state_set = {state.upper() for state in config.states}
    filtered = filtered[filtered["STATE"].str.upper().isin(state_set)].copy()
    counts["after_state_filter"] = int(len(filtered))

    filtered["CERT_ISSUE_DATE_PARSED"] = parse_faa_date(filtered["CERT_ISSUE_DATE"])
    non_empty_cert_dates = filtered["CERT_ISSUE_DATE"].ne("")
    date_parse_failures = int(
        (non_empty_cert_dates & filtered["CERT_ISSUE_DATE_PARSED"].isna()).sum()
    )

    filtered = filtered[filtered["CERT_ISSUE_DATE_PARSED"].notna()].copy()
    counts["after_valid_cert_date_filter"] = int(len(filtered))

    filtered = filtered[
        filtered["CERT_ISSUE_DATE_PARSED"].dt.date <= config.cutoff_date
    ].copy()
    counts["after_cutoff_date_filter"] = int(len(filtered))

    filtered["OWNER_MAILING_STREET"] = (
        filtered["STREET"].fillna("").str.strip()
        + " "
        + filtered["STREET2"].fillna("").str.strip()
    ).str.replace(r"\s+", " ", regex=True).str.strip()

    if config.require_complete_address:
        address_mask = (
            filtered["OWNER_MAILING_STREET"].ne("")
            & filtered["CITY"].ne("")
            & filtered["STATE"].ne("")
            & filtered["ZIP_CODE"].ne("")
        )
        filtered = filtered[address_mask].copy()
    counts["after_address_filter"] = int(len(filtered))

    parsed_names = filtered["NAME"].apply(split_owner_name)
    filtered["OWNER_FIRST_NAME"] = parsed_names.str[0]
    filtered["OWNER_LAST_NAME"] = parsed_names.str[1]

    filtered["N_NUMBER_FMT"] = filtered["N_NUMBER"].apply(format_n_number)
    filtered["MAKE_MODEL_FMT"] = (
        filtered["MFR"].str.strip() + " " + filtered["MODEL"].str.strip()
    ).str.strip()
    filtered["CERT_ISSUE_DATE_FMT"] = filtered["CERT_ISSUE_DATE_PARSED"].dt.strftime(
        "%Y-%m-%d"
    )

    output_df = pd.DataFrame(
        {
            "N-Number": filtered["N_NUMBER_FMT"],
            "Aircraft Year": filtered["YEAR_MFR"],
            "Make & Model": filtered["MAKE_MODEL_FMT"],
            "Owner First Name": filtered["OWNER_FIRST_NAME"],
            "Owner Last Name": filtered["OWNER_LAST_NAME"],
            "Owner Name Raw": filtered["NAME"],
            "Owner Mailing Street": filtered["OWNER_MAILING_STREET"],
            "Owner Mailing City": filtered["CITY"],
            "Owner Mailing State": filtered["STATE"],
            "Owner Mailing Zip": filtered["ZIP_CODE"],
            "Certificate Issue Date": filtered["CERT_ISSUE_DATE_FMT"],
        }
    )

    output_df = output_df[OUTPUT_COLUMNS].reset_index(drop=True)

    matched_models_df = (
        filtered.groupby(["MFR", "MODEL"], dropna=False)
        .size()
        .reset_index(name="Record Count")
        .rename(columns={"MFR": "Make", "MODEL": "Model"})
        .sort_values(["Record Count", "Make", "Model"], ascending=[False, True, True])
        .reset_index(drop=True)
    )

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "counts": counts,
        "quality": {
            "date_parse_failures": date_parse_failures,
            "unmatched_join_rows": int(len(unmatched)),
            "unmatched_join_keys_top_25": unmatched_keys,
        },
        "warnings": [],
    }

    if output_df.empty:
        report["warnings"].append("No records matched all filters.")

    return output_df, matched_models_df, report
