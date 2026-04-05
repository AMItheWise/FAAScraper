from __future__ import annotations

import argparse
import sys
import tomllib
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from .download import download_zip, extract_required_files
from .export import export_results
from .schema import (
    DEFAULT_CUTOFF_DATE,
    DEFAULT_MAKE,
    DEFAULT_MODEL_KEYWORDS,
    DEFAULT_REGISTRANT_TYPE,
    DEFAULT_TARGET_STATES,
    DEFAULT_VALID_STATUS_CODES,
    FAA_ZIP_URL,
    FilterConfig,
)
from .transform import filter_and_transform, load_acftref_df, load_master_df


def _load_toml_config(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("rb") as handle:
        data = tomllib.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Config at {path} must contain a TOML table.")
    return data


def _get_cfg(cfg: dict[str, Any], section: str, key: str, default: Any) -> Any:
    section_map = cfg.get(section, {})
    if isinstance(section_map, dict) and key in section_map:
        return section_map[key]
    return default


def _parse_csv_arg(value: str | None) -> list[str] | None:
    if value is None:
        return None
    items = [item.strip() for item in value.split(",")]
    return [item for item in items if item]


def _to_upper_tuple(values: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    return tuple(str(v).strip().upper() for v in values if str(v).strip())


def _resolve_filter_config(args: argparse.Namespace, cfg: dict[str, Any]) -> FilterConfig:
    cfg_make = _get_cfg(cfg, "filters", "make", DEFAULT_MAKE)
    cfg_model_keywords = _get_cfg(cfg, "filters", "model_keywords", list(DEFAULT_MODEL_KEYWORDS))
    cfg_registrant = _get_cfg(cfg, "filters", "registrant_type", DEFAULT_REGISTRANT_TYPE)
    cfg_cutoff = _get_cfg(cfg, "filters", "cutoff_date", DEFAULT_CUTOFF_DATE.isoformat())
    cfg_states = _get_cfg(cfg, "filters", "states", list(DEFAULT_TARGET_STATES))
    cfg_statuses = _get_cfg(cfg, "filters", "valid_status_codes", list(DEFAULT_VALID_STATUS_CODES))
    cfg_require_complete_address = _get_cfg(
        cfg, "filters", "require_complete_address", True
    )

    make = (args.make or cfg_make or DEFAULT_MAKE).strip().upper()
    model_keywords = _parse_csv_arg(args.model_keywords)
    if model_keywords is None:
        model_keywords = [str(v) for v in cfg_model_keywords]

    registrant_type = (args.registrant_type or cfg_registrant or DEFAULT_REGISTRANT_TYPE).strip()

    cutoff_input = args.cutoff_date or str(cfg_cutoff)
    try:
        cutoff_date = date.fromisoformat(cutoff_input)
    except ValueError as exc:
        raise ValueError(
            f"Invalid cutoff date '{cutoff_input}'. Expected YYYY-MM-DD."
        ) from exc

    states = _parse_csv_arg(args.states)
    if states is None:
        states = [str(v) for v in cfg_states]

    status_codes = _parse_csv_arg(args.status_codes)
    if status_codes is None:
        status_codes = [str(v) for v in cfg_statuses]

    require_complete_address = bool(cfg_require_complete_address)
    if args.keep_incomplete_address:
        require_complete_address = False

    return FilterConfig(
        make=make,
        model_keywords=_to_upper_tuple(tuple(model_keywords)),
        registrant_type=registrant_type,
        cutoff_date=cutoff_date,
        states=_to_upper_tuple(tuple(states)),
        valid_status_codes=_to_upper_tuple(tuple(status_codes)),
        require_complete_address=require_complete_address,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="faa_mailer",
        description=(
            "Download FAA releasable database files, join MASTER and ACFTREF, "
            "apply targeted mailing filters, and export Excel/CSV output."
        ),
    )

    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run", help="Execute the FAA mailing pipeline.")

    run_parser.add_argument(
        "--config",
        default="config/faa_mailer.toml",
        help="Path to optional TOML config file.",
    )
    run_parser.add_argument(
        "--output-dir",
        default=None,
        help="Directory to write output files (default from config or ./output).",
    )
    run_parser.add_argument(
        "--work-dir",
        default=None,
        help="Directory for temporary downloaded/extracted files (default from config or ./.work).",
    )
    run_parser.add_argument(
        "--zip-url",
        default=None,
        help="FAA ZIP URL override (default official FAA releasable ZIP).",
    )

    run_parser.add_argument("--make", default=None, help="Aircraft make filter.")
    run_parser.add_argument(
        "--model-keywords",
        default=None,
        help="Comma-separated model keywords (example: 172,SKYHAWK).",
    )
    run_parser.add_argument(
        "--registrant-type", default=None, help="FAA registrant type code (default: 1)."
    )
    run_parser.add_argument(
        "--cutoff-date", default=None, help="Registration cutoff date (YYYY-MM-DD)."
    )
    run_parser.add_argument(
        "--states",
        default=None,
        help="Comma-separated state list (example: OH,IN,KY,TN,FL,GA,SC,NC).",
    )
    run_parser.add_argument(
        "--status-codes",
        default=None,
        help="Comma-separated registration status codes (example: V,T,M).",
    )
    run_parser.add_argument(
        "--keep-incomplete-address",
        action="store_true",
        help="Include rows with incomplete mailing address fields.",
    )

    return parser


def run_command(args: argparse.Namespace) -> int:
    config_path = Path(args.config)
    config_data = _load_toml_config(config_path)

    output_dir_cfg = _get_cfg(config_data, "run", "output_dir", "./output")
    work_dir_cfg = _get_cfg(config_data, "run", "work_dir", "./.work")
    zip_url_cfg = _get_cfg(config_data, "run", "zip_url", FAA_ZIP_URL)

    output_dir = Path(args.output_dir or output_dir_cfg).resolve()
    work_dir = Path(args.work_dir or work_dir_cfg).resolve()
    zip_url = str(args.zip_url or zip_url_cfg)
    filter_config = _resolve_filter_config(args, config_data)

    downloads_dir = work_dir / "downloads"
    extract_dir = work_dir / "extracted"
    zip_path = downloads_dir / "ReleasableAircraft.zip"

    run_timestamp = datetime.now(timezone.utc)
    run_id = run_timestamp.strftime("%Y%m%d_%H%M%S")
    run_extract_dir = extract_dir / run_id

    download_zip(zip_url, zip_path)
    extracted = extract_required_files(zip_path, run_extract_dir)

    master_path = extracted["MASTER.txt"]
    acftref_path = extracted["ACFTREF.txt"]

    master_df = load_master_df(master_path)
    acftref_df = load_acftref_df(acftref_path)
    mailing_df, matched_models_df, report = filter_and_transform(
        master_df, acftref_df, filter_config
    )

    report["input"] = {
        "zip_url": zip_url,
        "zip_path": str(zip_path),
        "master_path": str(master_path),
        "acftref_path": str(acftref_path),
    }
    report["filters"] = {
        "make": filter_config.make,
        "model_keywords": list(filter_config.model_keywords),
        "registrant_type": filter_config.registrant_type,
        "cutoff_date": filter_config.cutoff_date.isoformat(),
        "states": list(filter_config.states),
        "valid_status_codes": list(filter_config.valid_status_codes),
        "require_complete_address": filter_config.require_complete_address,
    }
    report["runtime"] = {
        "run_id": run_id,
        "generated_at_utc": run_timestamp.isoformat(),
    }

    output_files = export_results(
        mailing_df=mailing_df,
        matched_models_df=matched_models_df,
        report=report,
        output_dir=output_dir,
        run_timestamp=run_timestamp,
    )

    print(f"Rows exported: {len(mailing_df)}")
    print(f"XLSX: {output_files['xlsx']}")
    print(f"CSV: {output_files['csv']}")
    print(f"Run report: {output_files['run_report']}")
    print(f"Matched models: {output_files['matched_models']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "run":
        try:
            return run_command(args)
        except Exception as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    parser.print_help()
    return 1
