import pandas as pd
import pytest

from src.config import REPORTS
from src.reasons import (BUSINESS, COVID, FUNDING, GROUPS, NO_EFFECT, NOT_STATED, OTHER, POSITIVE, RECRUIT, SAFETY,
                         SITE, SUPPLY, classify)


@pytest.mark.parametrize("text, expected", [
    ("Slow accrual", [RECRUIT]),
    ("The study was closed for slow accrual", [RECRUIT]),
    ("Lack of funding and slow accrual due to COVID-19", [RECRUIT, FUNDING, COVID]),
    ("Business decision, not due to safety concerns", [BUSINESS]),
    ("Pharmaceutical company decision", [BUSINESS]),
    ("Sponsor decision due to toxicity", [SAFETY]),
    ("Data Safety Monitoring Board recommendation", [OTHER]),
    ("Futility", [NO_EFFECT]),
    ("Primary endpoint was not met", [NO_EFFECT]),
    ("The trial met its primary endpoint", [POSITIVE]),
    ("Drug shortage", [SUPPLY]),
    ("P.I. left institution", [SITE]),
    ("Terminated", [NOT_STATED]),
    (None, [NOT_STATED]),
])
def test_rules(text, expected):
    assert classify(text) == expected


@pytest.mark.skipif(not (REPORTS / "reason_labels.csv").exists(), reason="no labels yet")
def test_label_file_is_valid():
    t = pd.read_csv(REPORTS / "reason_labels.csv", dtype=str, keep_default_na=False)
    assert len(t) == 200 and t.nct_id.is_unique
    for col in ("draft_labels", "your_labels"):
        used = {g for x in t[col] if x for g in x.split("; ")}
        assert used <= set(GROUPS), used - set(GROUPS)
