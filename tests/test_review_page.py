"""Saving a review must change one row, keep the drafts and refuse bad input."""
import json
import shutil
import threading
import urllib.error
import urllib.request

import pytest

from src.config import REPORTS
from src.review_page import FILES, make_server, read, save, shown


@pytest.fixture
def folder(tmp_path):
    for name, _, _ in FILES.values():
        shutil.copy(REPORTS / name, tmp_path / name)
    return tmp_path


def test_only_one_row_changes(folder):
    before = read(folder, "reasons")
    save(folder, "reasons", before[4]["nct_id"], ["safety", "slow recruitment"], " not   sure ")
    after = read(folder, "reasons")
    assert after[4]["your_labels"] == "slow recruitment; safety" and after[4]["your_note"] == "not sure"
    assert after[4]["draft_labels"] == before[4]["draft_labels"]
    assert after[:4] + after[5:] == before[:4] + before[5:]
    save(folder, "reasons", before[4]["nct_id"], [], "")
    assert read(folder, "reasons")[4]["your_labels"] == ""


def test_bad_input_is_refused(folder):
    nct = read(folder, "relevance")[0]["nct_id"]
    old = (folder / "relevance_review.csv").read_bytes()
    for args in ((nct, ["nonsense"], ""), (nct, ["benign", "unrelated"], ""), ("NCT0", ["benign"], ""), (nct, ["benign"], "x" * 501)):
        with pytest.raises(ValueError):
            save(folder, "relevance", *args)
    assert (folder / "relevance_review.csv").read_bytes() == old


def test_trial_ids_are_unique():
    for kind in FILES:
        ids = [r["nct_id"] for r in read(REPORTS, kind)]
        assert len(ids) == len(set(ids))


def test_other_websites_cannot_save(folder):
    server = make_server(folder, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    nct = read(folder, "relevance")[0]["nct_id"]
    old = (folder / "relevance_review.csv").read_bytes()
    body = json.dumps({"kind": "relevance", "nct_id": nct, "labels": ["benign"], "note": ""}).encode()

    def post(**headers):
        r = urllib.request.Request(url + "/save", body, {"Content-Type": "application/json", **headers})
        return urllib.request.urlopen(r, timeout=5).status
    try:
        for bad in ({"Origin": "https://example.com"}, {"Host": "example.com"}, {"Content-Type": "text/plain"}):
            with pytest.raises(urllib.error.HTTPError):
                post(**bad)
        assert (folder / "relevance_review.csv").read_bytes() == old
        assert post(Origin=url) == 200 and read(folder, "relevance")[0]["your_label"] == "benign"
    finally:
        server.shutdown()
        server.server_close()


def test_second_look_keeps_the_same_list(folder):
    first = shown(folder, "recheck")
    assert 0 < len(first) < 50
    save(folder, "recheck", first[0]["nct_id"], ["not stated"], "")
    again = shown(folder, "recheck")
    assert [r["nct_id"] for r in again] == [r["nct_id"] for r in first]
    assert again[0]["rechecked"] == "yes" and again[0]["your_labels"] == "not stated"
    assert again[0]["draft_labels"] == first[0]["draft_labels"]
    others = [r for r in read(folder, "reasons") if r["nct_id"] != first[0]["nct_id"]]
    assert others == [r for r in read(REPORTS, "reasons") if r["nct_id"] != first[0]["nct_id"]]
