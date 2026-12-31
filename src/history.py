"""Sponsor track record and competition, as known on each trial's registration day.   python -m src.history

A trial only counts towards another if it was registered on an earlier day. Its outcome only
counts once it was known. Sponsor names are used here but never saved.
"""
import numpy as np
import pandas as pd

from .cancer_type import cancer_type
from .clean import load_raw, parse_date, target
from .config import PROCESSED

SPONSOR = ["sponsor_trials", "sponsor_ended", "sponsor_stop_gap"]
COMPETITION = ["similar_new", "similar_open", "sponsor_similar_open"]
WINDOW = np.timedelta64(730, "D")   # two years
DELAY = pd.Timedelta(days=30)       # sponsors get about a month to update the registry
PULL = 10                           # small sponsors are pulled towards the average, as if by 10 extra trials


def known_date(status, end, end_type, updated):
    """First day the outcome can be counted. Late is safe, early would leak.
    Withdrawn trials often keep a planned end date, so they use the last update."""
    if target(status) is None:
        return pd.NaT
    day, precision = parse_date(end)
    if status == "WITHDRAWN" or end_type != "ACTUAL" or pd.isna(day):
        return parse_date(updated)[0]
    if precision == "month":
        day += pd.offsets.MonthEnd(0)
    elif precision == "year":
        day += pd.offsets.YearEnd(0)
    return day + DELAY


def read():
    rows = {}
    for s in load_raw():
        p = s["protocolSection"]; m = p["statusModule"]; end = m.get("completionDateStruct", {})
        rows[p["identificationModule"]["nctId"]] = {
            "sponsor": p["sponsorCollaboratorsModule"]["leadSponsor"]["name"].strip().lower(),
            "cancer_type": cancer_type(p["identificationModule"].get("briefTitle"),
                                       "|".join(p.get("conditionsModule", {}).get("conditions", [])) or None),
            "registered": parse_date(m["studyFirstSubmitDate"])[0],
            "known": known_date(m["overallStatus"], end.get("date"), end.get("type"), m.get("lastUpdateSubmitDate")),
            "stopped": target(m["overallStatus"]) or 0}
    return pd.DataFrame.from_dict(rows, orient="index").rename_axis("nct_id")


def compute(t):
    """One row per trial. Counts are on a log scale."""
    reg, known = t.registered.to_numpy("datetime64[ns]"), t.known.to_numpy("datetime64[ns]")
    stopped, sponsor = t.stopped.to_numpy(float), pd.factorize(t.sponsor)[0]
    out = np.zeros((len(t), 6))

    # Trials that stop also end sooner, so shares run high in early years. Comparing with the
    # average on the same day removes that. Average stop share among all trials whose outcome was known before each day.
    has = np.flatnonzero(~np.isnat(known) & ~np.isnat(reg))
    has = has[np.argsort(np.maximum(known[has], reg[has]), kind="stable")]
    seen = np.searchsorted(np.maximum(known[has], reg[has]), reg, side="left")
    average = np.concatenate([[0], np.cumsum(stopped[has])])[seen] / np.maximum(seen, 1)

    for rows in t.groupby("sponsor").indices.values():
        before = reg[rows][None, :] < reg[rows][:, None]
        ended = before & (known[rows][None, :] < reg[rows][:, None])   # a missing date compares as False
        n = ended.sum(1)
        out[rows, 0], out[rows, 1] = before.sum(1), n
        out[rows, 2] = (ended @ stopped[rows] - n * average[rows]) / (n + PULL)
    for rows in t.groupby("cancer_type").indices.values():
        gap = reg[rows][:, None] - reg[rows][None, :]
        new = (gap > np.timedelta64(0, "D")) & (gap <= WINDOW)
        still_open = new & ~(known[rows][None, :] < reg[rows][:, None])
        out[rows, 3], out[rows, 4] = new.sum(1), still_open.sum(1)
        out[rows, 5] = (still_open & (sponsor[rows][None, :] == sponsor[rows][:, None])).sum(1)
    out[:, [0, 1, 3, 4, 5]] = np.log1p(out[:, [0, 1, 3, 4, 5]])
    return pd.DataFrame(out, index=t.index, columns=SPONSOR + COMPETITION)


def main():
    out = compute(read())
    out.reset_index().to_parquet(PROCESSED / "history.parquet", index=False)
    print(out.describe().round(3).to_string())


if __name__ == "__main__":
    main()
