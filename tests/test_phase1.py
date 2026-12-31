import pandas as pd
import pytest

from src import download
from src.clean import (age_years, flatten, parse_date, registered_after_start,
                       select_cohort, target)
from src.config import PROCESSED


def test_status_maps_to_target():
    assert target("TERMINATED") == target("WITHDRAWN") == 1
    assert target("COMPLETED") == 0
    for other in ("UNKNOWN", "RECRUITING", "ACTIVE_NOT_RECRUITING", "SUSPENDED"):
        assert target(other) is None


def test_full_partial_and_missing_dates():
    assert parse_date("2015-03-17") == (pd.Timestamp("2015-03-17"), "day")
    assert parse_date("2015-03") == (pd.Timestamp("2015-03-01"), "month")
    assert parse_date("2015") == (pd.Timestamp("2015-01-01"), "year")
    assert parse_date(None)[0] is pd.NaT
    with pytest.raises(ValueError):
        parse_date("March 2015")


def test_registered_after_start():
    t = pd.Timestamp
    assert registered_after_start(t("2015-03-20"), t("2015-03-17"), "day") is True
    assert registered_after_start(t("2015-03-17"), t("2015-03-17"), "day") is False
    assert registered_after_start(t("2015-03-20"), t("2015-03-01"), "month") is False
    assert registered_after_start(t("2015-04-01"), t("2015-03-01"), "month") is True
    assert registered_after_start(t("2015-04-01"), pd.NaT, None) is None


def test_ages():
    assert age_years("18 Years") == 18
    assert age_years("6 Months") == 0.5
    assert age_years(None) is None


def test_flatten_survives_a_minimal_record():
    row = flatten({"protocolSection": {"identificationModule": {"nctId": "NCT1"},
                                       "statusModule": {"overallStatus": "WITHDRAWN"}}})
    assert row["nct_id"] == "NCT1" and row["stopped_early"] == 1
    assert row["phase"] is None and row["post_n_sites"] == 0


def test_cohort_filter():
    df = pd.DataFrame({"start_year": [2007, 2008, 2020, 2021, 2015, None],
                       "post_status": ["COMPLETED"] * 4 + ["UNKNOWN", "COMPLETED"]})
    assert select_cohort(df).start_year.tolist() == [2008, 2020]


def fake_api(total, chunks):
    def fetch(path, params):
        i = int(params.get("pageToken", 0))
        page = {"studies": chunks[i]}
        if i == 0:
            page["totalCount"] = total
        if i + 1 < len(chunks):
            page["nextPageToken"] = str(i + 1)
        return page
    return fetch


def test_pagination_collects_everything():
    pages, total = download.fetch_all({}, fake_api(5, [[1, 2], [3, 4], [5]]))
    assert [x for p in pages for x in p] == [1, 2, 3, 4, 5] and total == 5


def test_pagination_fails_when_short():
    with pytest.raises(RuntimeError):
        download.fetch_all({}, fake_api(6, [[1, 2], [3, 4], [5]]))


@pytest.mark.skipif(not (PROCESSED / "cohort.parquet").exists(), reason="no data yet")
def test_saved_cohort():
    df = pd.read_parquet(PROCESSED / "cohort.parquet")
    assert df.nct_id.is_unique
    assert df.start_year.between(2008, 2020).all()
    assert (df.study_type == "INTERVENTIONAL").all()
    assert df.phase.str.contains("PHASE2|PHASE3").all()
    assert (df.stopped_early == df.post_status.map(target)).all()
    # Month-only start dates nearly give away the outcome from 2017 onwards.
    assert "start_precision" not in df and "post_start_precision" in df
