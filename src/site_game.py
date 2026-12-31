"""Pick random trial pairs for the website's "beat the model" game.   python -m src.site_game

Each pair is one test trial that stopped early and one that was completed. ROC-AUC is the
share of all such pairs where the model gives the stopped trial the higher risk, so the
game lets a visitor feel what that score means. Pairs are random, except that the model is
right on the same share of them as over the whole test set, so a lucky draw cannot flatter it.
"""
import json

import pandas as pd

from .clean import load_raw, parse_date
from .config import PROCESSED, REPORTS, ROOT

PAIRS, SEED = 40, 2026


def main():
    p = pd.read_csv(REPORTS / "test_predictions.csv").set_index("nct_id")
    d = pd.read_parquet(PROCESSED / "cohort.parquet").set_index("nct_id").loc[p.index]
    g = pd.read_csv(ROOT / "data" / "powerbi" / "trials.csv").set_index("NCT ID").loc[p.index]
    ends = {}
    for s in load_raw():
        end = s["protocolSection"]["statusModule"].get("completionDateStruct", {})
        if end.get("type") == "ACTUAL":
            ends[s["protocolSection"]["identificationModule"]["nctId"]] = parse_date(end["date"])[0]
    years = (pd.Series(ends).reindex(d.index) - d.start_date).dt.days / 365.25
    years[d.post_status == "WITHDRAWN"] = 0
    # A line needs an end date, and a title must not give the outcome away.
    ok = years.ge(0) & ~d.title.str.contains("terminated|withdrawn|stopped early", case=False)

    def card(i):
        return {"id": i, "title": d.title[i], "start": int(d.start_year[i]), "phase": g.Phase[i],
                "sponsor": g.Sponsor[i], "cancer": g["Cancer type"][i],
                "arms": None if pd.isna(d.n_arms[i]) else int(d.n_arms[i]), "criteria": int(d.n_criteria[i]),
                "years": round(float(years[i]), 2), "stopped": int(p.stopped_early[i]), "risk": float(p.predicted_risk[i])}

    picks = [p.index[ok & (p.stopped_early == v)].to_series().sample(PAIRS * 5, random_state=SEED + v) for v in (1, 0)]
    pairs = [(a, b) for a, b in zip(*picks) if p.predicted_risk[a] != p.predicted_risk[b]]
    test = json.loads((REPORTS / "test_results.json").read_text())
    want = round(PAIRS * test["models"][test["chosen"]]["roc_auc"]["value"])
    good = [x for x in pairs if p.predicted_risk[x[0]] > p.predicted_risk[x[1]]]
    bad = [x for x in pairs if p.predicted_risk[x[0]] < p.predicted_risk[x[1]]]
    pairs = pd.Series(good[:want] + bad[:PAIRS - want]).sample(frac=1, random_state=SEED).tolist()
    side = pd.Series(range(PAIRS)).sample(frac=1, random_state=SEED) % 2      # stopped trial on the left half the time
    rows = [[card(i) for i in (pair if s else pair[::-1])] for pair, s in zip(pairs, side)]
    right = sum(p.predicted_risk[a] > p.predicted_risk[b] for a, b in pairs)
    out = {"pairs": rows, "model_right": int(right), "left_out": int((~ok).sum())}
    (REPORTS / "site_game.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(rows)} pairs, model right on {right}, {out['left_out']} trials could not be used")


if __name__ == "__main__":
    main()
