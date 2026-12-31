import pandas as pd
import pytest

from src.config import REPORTS
from src.india import INDIA_MULTI, INDIA_ONLY, NO_SITES, OTHER_MULTI, OTHER_ONLY, difference, site_group


def test_site_groups():
    assert site_group("India") == INDIA_ONLY
    assert site_group("France|India") == INDIA_MULTI
    assert site_group("British Indian Ocean Territory") == OTHER_ONLY
    assert site_group("France|Spain") == OTHER_MULTI
    assert site_group(None) == site_group("") == NO_SITES


def test_difference_matches_published_example():
    # Newcombe (1998), method 10: 56/70 against 48/80
    d, lo, hi = difference(56, 70, 48, 80)
    assert (d, lo, hi) == pytest.approx((0.2, 0.0524, 0.3339), abs=1e-3)


@pytest.mark.skipif(not (REPORTS / "india.csv").exists(), reason="no results yet")
def test_groups_add_up_to_the_cohort():
    t = pd.read_csv(REPORTS / "india.csv").set_index("group")
    parts = t.loc[[INDIA_ONLY, INDIA_MULTI, OTHER_ONLY, OTHER_MULTI, NO_SITES]]
    assert parts.trials.sum() == 16109 and parts.registered.sum() == 22904
    assert t.loc["Any Indian site", "trials"] == t.loc[[INDIA_ONLY, INDIA_MULTI], "trials"].sum()
