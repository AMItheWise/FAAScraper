from __future__ import annotations

from dataclasses import dataclass
from datetime import date

FAA_ZIP_URL = "https://registry.faa.gov/database/ReleasableAircraft.zip"

DEFAULT_TARGET_STATES = ("OH", "IN", "KY", "TN", "FL", "GA", "SC", "NC")
DEFAULT_VALID_STATUS_CODES = ("V", "T", "M")
DEFAULT_MODEL_KEYWORDS = ("172", "SKYHAWK")
DEFAULT_CUTOFF_DATE = date(2011, 12, 31)
DEFAULT_REGISTRANT_TYPE = "1"
DEFAULT_MAKE = "CESSNA"

MASTER_COLUMN_NAMES = [
    "N_NUMBER",
    "SERIAL_NUMBER",
    "MFR_MDL_CODE",
    "ENG_MFR_MDL",
    "YEAR_MFR",
    "TYPE_REGISTRANT",
    "NAME",
    "STREET",
    "STREET2",
    "CITY",
    "STATE",
    "ZIP_CODE",
    "REGION",
    "COUNTY",
    "COUNTRY",
    "LAST_ACTION_DATE",
    "CERT_ISSUE_DATE",
    "CERTIFICATION",
    "TYPE_AIRCRAFT",
    "TYPE_ENGINE",
    "STATUS_CODE",
    "MODE_S_CODE",
    "FRACT_OWNER",
    "AIR_WORTH_DATE",
    "OTHER_NAMES_1",
    "OTHER_NAMES_2",
    "OTHER_NAMES_3",
    "OTHER_NAMES_4",
    "OTHER_NAMES_5",
    "EXPIRATION_DATE",
    "UNIQUE_ID",
    "KIT_MFR",
    "KIT_MODEL",
    "MODE_S_CODE_HEX",
]

MASTER_USECOLS = [0, 2, 4, 5, 6, 7, 8, 9, 10, 11, 16, 20]
MASTER_SELECTED_COLUMNS = {
    0: "N_NUMBER",
    2: "MFR_MDL_CODE",
    4: "YEAR_MFR",
    5: "TYPE_REGISTRANT",
    6: "NAME",
    7: "STREET",
    8: "STREET2",
    9: "CITY",
    10: "STATE",
    11: "ZIP_CODE",
    16: "CERT_ISSUE_DATE",
    20: "STATUS_CODE",
}

ACFTREF_COLUMN_NAMES = [
    "CODE",
    "MFR",
    "MODEL",
    "TYPE_AIRCRAFT",
    "TYPE_ENGINE",
    "AIRCRAFT_CATEGORY",
    "BUILD_CERT_INDICATOR",
    "NO_ENGINES",
    "NO_SEATS",
    "AIRCRAFT_WEIGHT",
    "CRUISE_SPEED",
]

ACFTREF_USECOLS = [0, 1, 2]
ACFTREF_SELECTED_COLUMNS = {
    0: "CODE",
    1: "MFR",
    2: "MODEL",
}

OUTPUT_COLUMNS = [
    "N-Number",
    "Aircraft Year",
    "Make & Model",
    "Owner First Name",
    "Owner Last Name",
    "Owner Name Raw",
    "Owner Mailing Street",
    "Owner Mailing City",
    "Owner Mailing State",
    "Owner Mailing Zip",
    "Certificate Issue Date",
]


@dataclass(frozen=True)
class FilterConfig:
    make: str = DEFAULT_MAKE
    model_keywords: tuple[str, ...] = DEFAULT_MODEL_KEYWORDS
    registrant_type: str = DEFAULT_REGISTRANT_TYPE
    cutoff_date: date = DEFAULT_CUTOFF_DATE
    states: tuple[str, ...] = DEFAULT_TARGET_STATES
    valid_status_codes: tuple[str, ...] = DEFAULT_VALID_STATUS_CODES
    require_complete_address: bool = True
