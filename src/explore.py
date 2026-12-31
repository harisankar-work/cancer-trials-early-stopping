"""Describe how often trials stop early.   python -m src.explore

Writes reports/exploration.csv, exploration.md and four charts. Descriptive
only: differences are associations, not causes.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import PercentFormatter

from .cancer_type import cancer_type
from .config import PROCESSED, REPORTS
from .quality_report import pct, table, wilson

FIG = REPORTS / "figures"
BLUE, ORANGE, INK, MUTED, GRID, AXIS = "#257de0", "#f47230", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
PHASE = {"PHASE1/PHASE2": "Phase 1/2", "PHASE2": "Phase 2", "PHASE2/PHASE3": "Phase 2/3", "PHASE3": "Phase 3"}
SPONSOR = {"INDUSTRY": "Industry", "OTHER": "Universities, hospitals and other", "NIH": "US NIH",
           "NETWORK": "Research networks", "OTHER_GOV": "Government outside the US"}
SMALL = "Other small groups"
plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 10, "text.color": INK,
                     "axes.edgecolor": AXIS, "xtick.color": MUTED, "ytick.color": INK,
                     "axes.spines.top": False, "axes.spines.right": False})


def shares(d, by, name):
    """One row per group: count, share stopped early, 95% interval, checks."""
    out = []
    for g, x in d.groupby(by):
        k, n = int(x.stopped_early.sum()), len(x)
        lo, hi = wilson(k, n)
        early = x[x.start_year <= 2015]
        term = x[x.post_status != "WITHDRAWN"]
        out.append({"breakdown": name, "group": str(g), "trials": n, "stopped": k,
                    "share": k / n, "ci_low": lo, "ci_high": hi,
                    "share_2008_2015": float(early.stopped_early.mean()) if len(early) else None,
                    "share_terminated_only": float(term.stopped_early.mean())})
    return pd.DataFrame(out)


def dot_chart(t, title, overall, path, order=None):
    t = t.set_index("group").loc[order[::-1]] if order else t.sort_values("share").set_index("group")
    fig, ax = plt.subplots(figsize=(8, 1.5 + 0.34 * len(t)), layout="constrained")
    y = range(len(t))
    ax.axvline(overall, color=AXIS, lw=1, zorder=1)
    ax.hlines(y, t.ci_low, t.ci_high, color=BLUE, lw=2, alpha=.45, zorder=2)
    ax.plot(t.share, y, "o", color=BLUE, ms=8, mec="white", mew=1.5, zorder=3)
    for i, r in enumerate(t.itertuples()):
        ax.text(r.ci_high + .006, i, pct(r.share, 0), va="center", color=INK, fontsize=9)
    ax.set_yticks(y, [f"{g}  ({n:,})" for g, n in zip(t.index, t.trials)])
    ax.set_ylim(-.6, len(t) - .4)
    ax.set_xlim(0, max(.5, t.ci_high.max() + .06))
    ax.xaxis.set_major_formatter(PercentFormatter(1, 0))
    ax.grid(axis="x", color=GRID, lw=.8); ax.set_axisbelow(True)
    ax.tick_params(length=0); ax.spines["left"].set_visible(False)
    ax.set_xlabel(f"Share stopped early. Bars: 95% confidence interval. Vertical line: all trials, {pct(overall, 0)}.",
                  color=MUTED, fontsize=9)
    fig.suptitle(title, x=.01, ha="left", fontsize=12, fontweight="bold")
    fig.savefig(path, dpi=160); plt.close(fig)


def year_chart(years, path):
    fig, ax = plt.subplots(figsize=(8, 4.3), layout="constrained")
    for c, name, col in (("share", "Of finished trials", BLUE), ("reg_share", "Of all registered trials", ORANGE)):
        lo, hi = ("ci_low", "ci_high") if c == "share" else ("reg_low", "reg_high")
        ax.fill_between(years.year, years[lo], years[hi], color=col, alpha=.15, lw=0)
        ax.plot(years.year, years[c], color=col, lw=2, marker="o", ms=6, mec="white", label=name)
        ax.text(2020.2, years[c].iloc[-1], pct(years[c].iloc[-1], 0), va="center")
    ax.set_ylim(0, .5); ax.set_xlim(2007.7, 2020.9); ax.set_xticks(range(2008, 2021, 2))
    ax.yaxis.set_major_formatter(PercentFormatter(1, 0))
    ax.grid(axis="y", color=GRID, lw=.8); ax.set_axisbelow(True); ax.tick_params(length=0)
    ax.spines["left"].set_visible(False); ax.legend(frameon=False, loc="upper left")
    ax.set_xlabel("Start year. Shaded: 95% confidence interval.", color=MUTED, fontsize=9)
    fig.suptitle("The rise in early stopping appears only among finished trials", x=.01, ha="left",
                 fontsize=12, fontweight="bold")
    fig.savefig(path, dpi=160); plt.close(fig)


def main():
    d = pd.read_parquet(PROCESSED / "cohort.parquet")
    every = pd.read_parquet(PROCESSED / "all_statuses.parquet")
    d["phase_name"] = d.phase.map(PHASE)
    d["sponsor_group"] = d.sponsor_class.map(SPONSOR).fillna(SMALL)
    d["cancer_type"] = [cancer_type(t, c) for t, c in zip(d.title, d.conditions)]
    overall = float(d.stopped_early.mean())

    phase = shares(d, "phase_name", "phase")
    sponsor = shares(d, "sponsor_group", "sponsor class")
    cancer = shares(d, "cancer_type", "cancer type")
    years = shares(d, "start_year", "start year")
    years["year"] = years.group.astype(int)
    years["registered"] = years.year.map(every.groupby("start_year").size())
    years["reg_share"] = years.stopped / years.registered
    ci = [wilson(k, n) for k, n in zip(years.stopped, years.registered)]
    years["reg_low"], years["reg_high"] = zip(*ci)
    d["cell"] = d.sponsor_group + ", " + d.phase_name
    cells = shares(d[d.sponsor_group.isin([SPONSOR["INDUSTRY"], SPONSOR["OTHER"]])], "cell", "sponsor by phase")

    FIG.mkdir(parents=True, exist_ok=True)
    pd.concat([phase, sponsor, cancer, years.drop(columns="year"), cells]).to_csv(
        REPORTS / "exploration.csv", index=False, encoding="utf-8-sig")
    dot_chart(phase, "Phase 3 trials stopped early least often", overall, FIG / "by_phase.png", list(PHASE.values()))
    dot_chart(sponsor[sponsor.group != SMALL], "Early stopping by type of lead sponsor", overall, FIG / "by_sponsor.png")
    dot_chart(cancer, "Early stopping by cancer type", overall, FIG / "by_cancer_type.png")
    year_chart(years, FIG / "by_start_year.png")

    def rows(t):
        return table(["Group", "Trials", "Stopped early", "95% interval", "2008-2015 starts", "Without withdrawn"],
                     [(r.group, f"{r.trials:,}", pct(r.share), f"{pct(r.ci_low)} to {pct(r.ci_high)}",
                       "n/a" if pd.isna(r.share_2008_2015) else pct(r.share_2008_2015),
                       pct(r.share_terminated_only)) for r in t.itertuples()])
    by_share = lambda t: t.sort_values("share", ascending=False)
    md = f"""# Exploration: how often trials stop early

Generated by `src/explore.py` from {len(d):,} trials. Overall, {pct(overall)} stopped early.
All differences here are associations. They do not show what makes a trial stop.

Two extra columns test whether a pattern holds up: trials started in 2008-2015 only, where
fewer trials are still unfinished, and results without withdrawn trials.

## Phase

![Phase](figures/by_phase.png)

{rows(phase)}

## Sponsor class

![Sponsor](figures/by_sponsor.png)

{rows(by_share(sponsor))}

Sponsor and phase overlap, so this splits the two largest sponsor classes by phase:

{rows(cells)}

## Cancer type

![Cancer type](figures/by_cancer_type.png)

{rows(by_share(cancer))}

Cancer types come from keyword rules in `src/cancer_type.py`, not a clinical classification.
With this many groups, some will look different by chance, so small gaps mean little.

## Start year

![Start year](figures/by_start_year.png)

{table(['Start year', 'Finished', 'Stopped, % of finished', '95% interval', 'Registered', 'Stopped, % of registered', '95% interval'],
       [(r.group, f'{r.trials:,}', pct(r.share), f'{pct(r.ci_low)} to {pct(r.ci_high)}', f'{r.registered:,}', pct(r.reg_share), f'{pct(r.reg_low)} to {pct(r.reg_high)}') for r in years.itertuples()])}

"Finished" means completed, terminated or withdrawn. Recent years leave out many trials that are
still open or have unknown status, so neither line alone gives the true trend.
"""
    (REPORTS / "exploration.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
