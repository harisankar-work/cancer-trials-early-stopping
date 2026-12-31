import numpy as np
import pandas as pd
import pytest

from src.config import PROCESSED
from src.clean import count_criteria
from src.features import BASE, OPTIONAL, SOURCES, SPLITS, build, split

BANNED = ("status", "why", "completion", "enroll", "enrol", "result", "adverse", "last_update", "site",
          "countr", "precision")
needs_data = pytest.mark.skipif(not (PROCESSED / "cohort.parquet").exists(), reason="no data yet")


@pytest.fixture(scope="module")
def cohort():
    return pd.read_parquet(PROCESSED / "cohort.parquet")


def test_banned_names_never_listed():
    for c in SOURCES + BASE + OPTIONAL:
        assert not c.startswith("post_") and not any(b in c for b in BANNED), c


@needs_data
def test_features_ignore_banned_columns(cohort):
    """Scrambling every banned column and the target must change nothing."""
    d = cohort.head(500)
    dirty = d.copy()
    for c in [c for c in d if c not in SOURCES]:
        dirty[c] = None
    pd.testing.assert_frame_equal(build(d), build(dirty))


@needs_data
def test_splits_do_not_overlap_and_cover_everything(cohort):
    parts = {k: split(cohort, k) for k in SPLITS}
    ids = [set(p.nct_id) for p in parts.values()]
    assert sum(map(len, ids)) == len(set().union(*ids)) == len(cohort)
    assert parts["train"].start_date.max() < parts["validate"].start_date.min()
    assert parts["validate"].start_date.max() < parts["test"].start_date.min()


@needs_data
def test_model_accepts_missing_and_unseen_values(cohort):
    from src.train import make_model
    d = cohort.head(400)
    X = build(d)[BASE]
    m = make_model("logistic", {"alpha": 10}, BASE).fit(X, d.stopped_early.astype(int))
    X2 = X.head(3).copy()
    X2["sponsor_class"], X2["n_arms"], X2["masking"] = "NEW", np.nan, None
    p = m.predict_proba(X2)[:, 1]
    assert ((p > 0) & (p < 1)).all()


def test_count_criteria():
    assert count_criteria("Inclusion Criteria:\n\n* A\n* B\n\nExclusion:\n1. C") == 3
    assert count_criteria("Healthy adults\n\nNo disease") == 2
    assert count_criteria(None) == 0
