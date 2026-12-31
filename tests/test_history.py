"""The history features must never see the future."""
import json

import numpy as np
import pandas as pd
import pytest

from src.config import PROCESSED, REPORTS, ROOT
from src.history import COMPETITION, SPONSOR, compute, known_date


def day(x):
    return pd.Timestamp(x)


@pytest.fixture(scope="module")
def trials():
    rng = np.random.default_rng(1); n = 600
    reg = pd.Timestamp("2008-01-01") + pd.to_timedelta(rng.integers(0, 3000, n), "D")
    known = pd.Series(reg + pd.to_timedelta(rng.integers(30, 1500, n), "D")).where(rng.random(n) > .2)
    return pd.DataFrame({"sponsor": rng.choice(list("abcdefgh"), n), "cancer_type": rng.choice(["x", "y", "z"], n),
                         "registered": reg, "known": known.to_numpy(), "stopped": rng.integers(0, 2, n)},
                        index=[f"N{i}" for i in range(n)])


def test_small_example_by_hand():
    t = pd.DataFrame([("a", "x", day("2010-01-01"), day("2011-01-01"), 1),
                      ("a", "x", day("2010-06-01"), day("2013-01-01"), 1),
                      ("b", "y", day("2010-07-01"), day("2011-02-01"), 0),
                      ("b", "x", day("2010-08-01"), pd.NaT, 0),
                      ("a", "x", day("2011-06-01"), pd.NaT, 0)],
                     columns=["sponsor", "cancer_type", "registered", "known", "stopped"])
    r = compute(t).iloc[4]
    counts = np.expm1(r[["sponsor_trials", "sponsor_ended", "similar_new", "similar_open", "sponsor_similar_open"]])
    assert np.allclose(counts, [2, 1, 3, 2, 1])
    assert np.isclose(r.sponsor_stop_gap, (1 - .5) / 11)


@pytest.mark.parametrize("cut", ["2010-01-01", "2012-06-01", "2015-01-01"])
def test_future_changes_nothing(trials, cut):
    """Drop everything registered later and flip every outcome not yet known."""
    cut = day(cut); past = trials[trials.registered <= cut].copy()
    later = ~(past.known < cut)
    past.loc[later, "stopped"] = 1 - past.loc[later, "stopped"]
    past.loc[later, "known"] = pd.NaT
    expected = compute(trials).loc[past.index]
    pd.testing.assert_frame_equal(compute(past), expected)


def test_own_outcome_is_never_used(trials):
    before = compute(trials)
    for name in trials.index[::60]:
        t = trials.copy(); t.loc[name, "stopped"] = 1 - t.loc[name, "stopped"]; t.loc[name, "known"] = pd.NaT
        pd.testing.assert_series_equal(compute(t).loc[name], before.loc[name])
    assert list(before) == SPONSOR + COMPETITION


def test_known_date_is_never_early():
    assert known_date("RECRUITING", "2015-01-01", "ESTIMATED", "2016-01-01") is pd.NaT
    assert known_date("COMPLETED", "2015-02", "ACTUAL", "2016-01-01") == day("2015-03-30")
    assert known_date("WITHDRAWN", "2015-02", "ACTUAL", "2016-01-01") == day("2016-01-01")
    assert known_date("TERMINATED", "2030-02", "ESTIMATED", "2016-01-01") == day("2016-01-01")


def test_followup_is_reported_as_measured():
    c, r = (json.loads((REPORTS / f"followup_{n}.json").read_text()) for n in ("choice", "test"))
    first = json.loads((REPORTS / "test_results.json").read_text())
    assert r["chosen"] == c["chosen"]
    assert np.isclose(r["models"]["first model"]["roc_auc"]["value"],
                      first["models"][first["chosen"]]["roc_auc"]["value"])
    text = (REPORTS / "followup.md").read_text(encoding="utf-8")
    assert f"{r['models']['with new features']['roc_auc']['value']:.3f}" in text
    old, new = (r["models"][k]["roc_auc"]["value"] for k in ("first model", "with new features"))
    assert f"went from {old:.3f} to {new:.3f}" in (ROOT / "README.md").read_text(encoding="utf-8")


def test_saved_history_has_no_sponsor_names():
    h = pd.read_parquet(PROCESSED / "history.parquet")
    assert list(h) == ["nct_id"] + SPONSOR + COMPETITION
    assert all(pd.api.types.is_float_dtype(h[c]) for c in SPONSOR + COMPETITION)
