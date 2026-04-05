from __future__ import annotations

import pandas as pd

from faa_mailer.schema import FilterConfig
from faa_mailer.transform import filter_and_transform, split_owner_name


def _master_row(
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
) -> dict[str, str]:
    return {
        "N_NUMBER": n_number,
        "MFR_MDL_CODE": mfr_mdl_code,
        "YEAR_MFR": year_mfr,
        "TYPE_REGISTRANT": type_registrant,
        "NAME": name,
        "STREET": street,
        "STREET2": street2,
        "CITY": city,
        "STATE": state,
        "ZIP_CODE": zip_code,
        "CERT_ISSUE_DATE": cert_issue_date,
        "STATUS_CODE": status_code,
    }


def _acftref_row(*, code: str, mfr: str, model: str) -> dict[str, str]:
    return {"CODE": code, "MFR": mfr, "MODEL": model}


def test_split_owner_name_handles_comma_and_non_comma_formats() -> None:
    assert split_owner_name("DOE, JOHN A") == ("JOHN", "DOE")
    assert split_owner_name("JANE SMITH") == ("JANE", "SMITH")
    assert split_owner_name("SINGLE") == ("SINGLE", "")
    assert split_owner_name("") == ("", "")


def test_filter_and_transform_applies_join_and_business_rules() -> None:
    master_df = pd.DataFrame(
        [
            _master_row(
                n_number="12345",
                mfr_mdl_code="C172A",
                year_mfr="1978",
                type_registrant="1",
                name="DOE, JOHN",
                street="1 MAIN ST",
                street2="APT 2",
                city="COLUMBUS",
                state="OH",
                zip_code="43001",
                cert_issue_date="20111231",
                status_code="V",
            ),
            _master_row(
                n_number="22222",
                mfr_mdl_code="C172A",
                year_mfr="1980",
                type_registrant="1",
                name="LATE, OWNER",
                street="2 MAIN ST",
                street2="",
                city="INDIANAPOLIS",
                state="IN",
                zip_code="46201",
                cert_issue_date="20120101",
                status_code="V",
            ),
            _master_row(
                n_number="33333",
                mfr_mdl_code="C172A",
                year_mfr="1981",
                type_registrant="2",
                name="CORP HOLDER",
                street="3 MAIN ST",
                street2="",
                city="LOUISVILLE",
                state="KY",
                zip_code="40201",
                cert_issue_date="20100101",
                status_code="V",
            ),
            _master_row(
                n_number="44444",
                mfr_mdl_code="C172A",
                year_mfr="1982",
                type_registrant="1",
                name="WRONG STATE",
                street="4 MAIN ST",
                street2="",
                city="AUSTIN",
                state="TX",
                zip_code="73301",
                cert_issue_date="20100101",
                status_code="V",
            ),
            _master_row(
                n_number="55555",
                mfr_mdl_code="C172A",
                year_mfr="1983",
                type_registrant="1",
                name="BAD STATUS",
                street="5 MAIN ST",
                street2="",
                city="MIAMI",
                state="FL",
                zip_code="33101",
                cert_issue_date="20100101",
                status_code="C",
            ),
            _master_row(
                n_number="66666",
                mfr_mdl_code="C182A",
                year_mfr="1984",
                type_registrant="1",
                name="NOT 172",
                street="6 MAIN ST",
                street2="",
                city="ATLANTA",
                state="GA",
                zip_code="30301",
                cert_issue_date="20100101",
                status_code="V",
            ),
            _master_row(
                n_number="77777",
                mfr_mdl_code="C172A",
                year_mfr="1985",
                type_registrant="1",
                name="MISSING ADDRESS",
                street="7 MAIN ST",
                street2="",
                city="",
                state="SC",
                zip_code="29001",
                cert_issue_date="20100101",
                status_code="V",
            ),
            _master_row(
                n_number="88888",
                mfr_mdl_code="UNKNOWN",
                year_mfr="1986",
                type_registrant="1",
                name="UNMATCHED CODE",
                street="8 MAIN ST",
                street2="",
                city="RALEIGH",
                state="NC",
                zip_code="27601",
                cert_issue_date="20100101",
                status_code="V",
            ),
            _master_row(
                n_number="99999",
                mfr_mdl_code="C172S",
                year_mfr="1998",
                type_registrant="1",
                name="JANE SMITH",
                street="9 MAIN ST",
                street2="",
                city="NASHVILLE",
                state="TN",
                zip_code="37201",
                cert_issue_date="20100101",
                status_code="T",
            ),
            _master_row(
                n_number="12121",
                mfr_mdl_code="C172A",
                year_mfr="1987",
                type_registrant="1",
                name="BAD DATE",
                street="10 MAIN ST",
                street2="",
                city="COLUMBUS",
                state="OH",
                zip_code="43002",
                cert_issue_date="NOTADATE",
                status_code="V",
            ),
        ]
    )

    acftref_df = pd.DataFrame(
        [
            _acftref_row(code="C172A", mfr="CESSNA", model="172A"),
            _acftref_row(code="C172S", mfr="CESSNA", model="SKYHAWK SP"),
            _acftref_row(code="C182A", mfr="CESSNA", model="182A"),
        ]
    )

    mailing_df, matched_models_df, report = filter_and_transform(
        master_df=master_df,
        acftref_df=acftref_df,
        config=FilterConfig(),
    )

    assert len(mailing_df) == 2
    assert sorted(mailing_df["N-Number"].tolist()) == ["N12345", "N99999"]
    assert set(mailing_df["Certificate Issue Date"]) == {"2010-01-01", "2011-12-31"}
    assert "Owner Name Raw" in mailing_df.columns

    doe_row = mailing_df.loc[mailing_df["N-Number"] == "N12345"].iloc[0]
    assert doe_row["Owner First Name"] == "JOHN"
    assert doe_row["Owner Last Name"] == "DOE"
    assert doe_row["Owner Mailing Street"] == "1 MAIN ST APT 2"

    smith_row = mailing_df.loc[mailing_df["N-Number"] == "N99999"].iloc[0]
    assert smith_row["Owner First Name"] == "JANE"
    assert smith_row["Owner Last Name"] == "SMITH"

    assert report["quality"]["unmatched_join_rows"] == 1
    assert report["quality"]["date_parse_failures"] == 1
    assert report["counts"]["after_cutoff_date_filter"] == 3
    assert report["counts"]["after_address_filter"] == 2

    assert len(matched_models_df) == 2
    assert set(matched_models_df["Model"]) == {"172A", "SKYHAWK SP"}
