"""Files that would be published must hold no personal details or large files."""
import re
from pathlib import Path

import pandas as pd
import pytest

from src.clean import hide_names
from src.config import PROCESSED, ROOT
from src.reasons import classify

SKIP = (".venv", "__pycache__", ".pytest_cache", ".claude", ".git", "data/raw", "pbi")


def public_files():
    for f in ROOT.rglob("*"):
        rel = f.relative_to(ROOT).as_posix()
        if f.is_file() and not any(rel == s or rel.startswith(s + "/") or f"/{s}/" in rel for s in SKIP):
            yield f


def test_no_paths_emails_or_large_files():
    for f in public_files():
        assert f.stat().st_size < 50_000_000, f
        if f.suffix not in (".parquet", ".png", ".jpg"):
            text = f.read_text(encoding="utf-8", errors="replace")
            assert not re.search(r"[A-Z]:[\\\\/]+Users[\\\\/]+\w|" + re.escape(Path.home().name) + r"\b", text), f
            assert not re.search(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", text), f


def test_names_are_hidden():
    assert hide_names("departure of Dr. Smith.", "NCT1") == "departure of Dr. [name hidden]."
    assert hide_names(None, "NCT1") is None


def test_hiding_a_name_does_not_change_the_reason_group():
    for text in ("Dr. Smith decided to run the study through a different group", "Dr Smith asked for this", "departure of Dr. Smith"):
        assert classify(hide_names(text, "NCT1")) == classify(text)


@pytest.mark.skipif(not (PROCESSED / "cohort.parquet").exists(), reason="no data yet")
def test_saved_tables_hold_no_free_text_or_names():
    for name in ("all_statuses", "cohort"):
        d = pd.read_parquet(PROCESSED / f"{name}.parquet")
        assert not {"eligibility_text", "sponsor_name"} & set(d)
        assert d.post_why_stopped.fillna("").str.contains("name hidden").sum() == 4
        for c in d.select_dtypes(["object", "string"]):
            assert not d[c].astype(str).str.contains(r"[\w.+-]+@[\w-]+\.[a-z]{2,}").any(), c
