import pandas as pd
import pytest

from src.config import REPORTS
from src.explore import shares
from src.quality_report import wilson


def test_wilson_matches_known_value():
    lo, hi = wilson(4, 50)  # published Wilson interval for 4/50
    assert lo == pytest.approx(0.0315, abs=1e-3) and hi == pytest.approx(0.1884, abs=1e-3)


def test_shares():
    d = pd.DataFrame({"g": list("aabb"), "stopped_early": [1, 0, 1, 1], "start_year": [2010, 2018, 2010, 2010],
                      "post_status": ["TERMINATED", "COMPLETED", "WITHDRAWN", "TERMINATED"]})
    t = shares(d, "g", "x").set_index("group")
    assert t.loc["a", "share"] == 0.5 and t.loc["a", "share_2008_2015"] == 1
    assert t.loc["b", "trials"] == 2


@pytest.mark.skipif(not (REPORTS / "exploration.csv").exists(), reason="no results yet")
def test_every_breakdown_covers_the_whole_cohort():
    t = pd.read_csv(REPORTS / "exploration.csv")
    totals = t[t.breakdown != "sponsor by phase"].groupby("breakdown").trials.sum()
    assert len(totals) == 4 and totals.nunique() == 1
