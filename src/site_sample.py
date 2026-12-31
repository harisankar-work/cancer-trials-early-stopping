"""Pick 100 real trials for the website's opening picture.   python -m src.site_sample

The sample is random within each status, sized so that completed, terminated and withdrawn
trials appear in the same proportions as in all finished trials. It is for illustration:
every percentage on the site comes from the full data.
"""
import json

import pandas as pd

from .clean import load_raw, parse_date
from .config import PROCESSED, REPORTS
from .reasons import classify

SIZE, SEED = 100, 2026


def main():
    d = pd.read_parquet(PROCESSED / "cohort.parquet").set_index("nct_id")
    ends = {}
    for s in load_raw():
        end = s["protocolSection"]["statusModule"].get("completionDateStruct", {})
        if end.get("type") == "ACTUAL":
            ends[s["protocolSection"]["identificationModule"]["nctId"]] = parse_date(end["date"])[0]
    d["years"] = (pd.Series(ends).reindex(d.index) - d.start_date).dt.days / 365.25
    d.loc[d.post_status == "WITHDRAWN", "years"] = 0        # withdrawn means nobody had joined
    usable = d[d.years.ge(0)]

    share = d.post_status.value_counts() / len(d) * SIZE
    counts = share.round().astype(int)
    assert counts.sum() == SIZE
    picked = pd.concat([usable[usable.post_status == s].sample(n, random_state=SEED) for s, n in counts.items()])
    picked = picked.sample(frac=1, random_state=SEED)
    words = {i: w for i, w in picked.post_why_stopped.items() if isinstance(w, str)}
    rows = [{"id": i, "title": r.title, "start": int(r.start_year), "years": round(float(r.years), 2),
             "status": r.post_status.lower(),
             "words": words.get(i) if r.stopped_early else None,
             "reasons": classify(words.get(i)) if r.stopped_early else []}
            for i, r in picked.iterrows()]
    out = {"size": SIZE, "counts": {s: int(n) for s, n in counts.items()},
           "left_out_no_end_date": int(len(d) - len(usable)), "trials": rows}
    (REPORTS / "site_sample.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(out["counts"], out["left_out_no_end_date"], pd.Series([r["years"] for r in rows]).describe().round(1).to_dict())
    print(sum("slow recruitment" in r["reasons"] for r in rows), "cite slow recruitment")


if __name__ == "__main__":
    main()
