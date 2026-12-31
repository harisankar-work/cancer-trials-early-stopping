"""Write the one-page static site from the saved result files."""
import datetime as dt
import json
from html import escape

import pandas as pd

from src.config import REPORTS, ROOT

SITE = ROOT / "site"


def pct(x, digits=1):
    return f"{100 * x:.{digits}f}%"


def bar_table(caption, first, rows, extra):
    """A real table with a bar in each row. Rows: label, share, extra text, bar class."""
    top = max(r[1] for r in rows)
    body = "\n".join(
        f'<tr><th scope="row">{escape(label)}</th>'
        f'<td class="bar" aria-hidden="true"><i class="{css}" style="width:{100 * share / top:.1f}%"></i></td>'
        f'<td>{pct(share)}</td><td class="ci">{more}</td></tr>'
        for label, share, more, css in rows)
    return (f'<table class="bars"><caption>{escape(caption)}</caption><thead><tr><th scope="col">{first}</th>'
            f'<td aria-hidden="true"></td><th scope="col">Share</th><th scope="col">{extra}</th></tr></thead>'
            f"<tbody>\n{body}\n</tbody></table>")


def interval(low, high):
    return f"{pct(low)} to {pct(high)}"


def build():
    quality = json.loads((REPORTS / "data_quality.json").read_text())
    test = json.loads((REPORTS / "test_results.json").read_text())
    labels = json.loads((REPORTS / "stop_reasons.json").read_text())
    explore = pd.read_csv(REPORTS / "exploration.csv", encoding="utf-8-sig")
    reasons = pd.read_csv(REPORTS / "stop_reasons.csv")
    india = pd.read_csv(ROOT / "data" / "powerbi" / "india.csv").set_index("Site group")
    gaps = pd.read_csv(REPORTS / "india_differences.csv").query("outcome == 'terminated or withdrawn'").set_index("group")

    def reason(cut, group):
        return reasons[(reasons.cut == cut) & (reasons.group == group)].iloc[0]

    def gap(group):
        g = gaps.loc[group]
        return f"{100 * g.difference:+.1f} points (95% interval {100 * g.ci_low:+.1f} to {100 * g.ci_high:+.1f})"

    slow = reason("all", "slow recruitment")
    phase = explore[explore.breakdown == "phase"].sort_values("share", ascending=False)
    model, base = test["models"][test["chosen"]], test["models"]["average"]
    only = india.loc["India only"]
    date = dt.datetime.fromisoformat(quality["downloaded_at_utc"])

    reason_rows = [(r.group[0].upper() + r.group[1:], r.share, interval(r.ci_low, r.ci_high), "")
                   for r in reasons[reasons.cut == "all"].sort_values("share", ascending=False).itertuples()]
    phase_rows = [(r.group, r.share, f"{interval(r.ci_low, r.ci_high)}, {r.trials:,} trials", "") for r in phase.itertuples()]
    india_rows = [(name, r.Share, f"{interval(r.Low, r.High)}, {r.Finished:,} trials", "india" if name.startswith("India") else "")
                  for name, r in india.iterrows()]

    def score(label, key, percent=False):
        def cell(m):
            v, (low, high) = m[key]["value"], m[key]["ci"]
            shown, limits = (pct(v), interval(low, high)) if percent else (f"{v:.3f}", f"{low:.3f} to {high:.3f}")
            return f'{shown} <span class="ci">({limits})</span>'
        return f'<tr><th scope="row">{label}</th><td>{cell(base)}</td><td>{cell(model)}</td></tr>'

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Which cancer trials stop early?</title>
<meta name="description" content="How often Phase 2-3 cancer trials stop early, what sponsors say, and whether registration details can predict it.">
<link rel="icon" href="data:,">
<link rel="stylesheet" href="style.css">
</head>
<body>
<header>
<h1>Which Phase 2-3 cancer trials are likely to stop early, and why?</h1>
<p class="lead">About three in ten finished trials stopped early, and slow recruitment is the reason sponsors give most often. Details known at registration predict it only weakly.</p>
<p class="note">Stopped early means terminated or withdrawn. It says nothing about whether a treatment works. This is not a medical tool.</p>
<p><a href="https://github.com/harisankar-work/cancer-trials-early-stopping">See the code on GitHub</a></p>
<dl class="numbers">
<div><dt>finished trials studied, started 2008-2020</dt><dd>{quality['cohort']:,}</dd></div>
<div><dt>stopped early ({quality['stopped_early']:,} trials)</dt><dd>{pct(quality['share_stopped_early'])}</dd></div>
<div><dt>of stopped trials cite slow recruitment</dt><dd>{pct(slow.share)}</dd></div>
</dl>
</header>
<main>
<section>
<h2>What sponsors say</h2>
<p>Industry and universities give different reasons. Business decisions account for {pct(reason('industry', 'sponsor or business decision').share)} of stopped industry trials, against {pct(reason('universities', 'sponsor or business decision').share)} for universities, hospitals and others. For slow recruitment it is {pct(reason('industry', 'slow recruitment').share)} against {pct(reason('universities', 'slow recruitment').share)}.</p>
{bar_table("Share of stopped trials giving each reason", "Reason", reason_rows, "95% interval")}
<p class="note">Of {labels['stopped']:,} stopped trials. A trial can give more than one reason. Keyword rules did the grouping. They match {pct(labels['exact_match_on_200'], 0)} of 200 labels {labels['label_origin']}.</p>
</section>
<section>
<h2>Earlier phases stop more often</h2>
{bar_table("Share of finished trials that stopped early, by phase", "Phase", phase_rows, "95% interval and trials")}
<p class="note">These are associations, not causes. Phases also differ in other ways, such as who runs the trial.</p>
</section>
<section>
<h2>Can it be predicted at registration?</h2>
<p>Only weakly. Among the 10% of trials the model ranked riskiest, {pct(model['precision_top10']['value'])} stopped early, against {pct(test['test_base_rate'])} of all test trials. That may help decide which trials to look at first. It is not good enough to judge a single trial.</p>
<table class="plain"><caption>Results on {test['test_trials']:,} later trials, with 95% intervals</caption>
<thead><tr><th scope="col">Measure</th><th scope="col">Always predict the average</th><th scope="col">Model (boosted trees)</th></tr></thead>
<tbody>
{score("Stopped early in riskiest 10%", "precision_top10", True)}
{score("ROC-AUC (0.5 is guessing)", "roc_auc")}
{score("PR-AUC (higher is better)", "pr_auc")}
{score("Brier score (lower is better)", "brier")}
</tbody></table>
<p class="note">Trained on trials started 2008-2015, chosen on 2016-2017 and tested once on 2018-2020. Its predicted risks average {pct(test['mean_predicted'])}, which is too low, so use the ranking and not the percentage. A simpler logistic regression scored about the same.</p>
</section>
<section>
<h2>Trials with Indian sites</h2>
<p>The evidence is thin. Only {only.Finished:.0f} India-only trials have finished, {only.Stopped:.0f} of those stopped early, and {pct(only.Unknown, 0)} of all registered India-only trials have an unknown status.</p>
{bar_table("Share of finished trials that stopped early, by where the sites are", "Sites", india_rows, "95% interval and trials")}
<p>India-only trials against other single-country trials: {gap('India only')}. That is a hint, not a finding. Among trials in several countries, with and without India: {gap('India and other countries')}, so there is no clear difference.</p>
<p class="note">Trials with Indian sites are more often Phase 3 and industry-run, and these figures are not adjusted for that. This is not all Indian trials: many may be only in India's own registry, CTRI.</p>
</section>
<section>
<h2>Method and limits</h2>
<ul>
<li>The data is public, from <a href="https://clinicaltrials.gov/">ClinicalTrials.gov</a>, downloaded {date.day} {date:%B %Y}. Of {quality['all_statuses']:,} registered trials, those still unfinished or with unknown status are left out.</li>
<li>Most unfinished trials are recent, so the share for recent years looks higher than it is.</li>
<li>The model never sees the status, stated reason, results, completion dates, enrolment, or number of sites, because these can give away the outcome.</li>
<li>The registry shows the latest version of each record. Some details may have been edited after registration.</li>
<li>Stated reasons are the sponsor's own account and may be incomplete.</li>
</ul>
</section>
<section>
<h2>The Power BI report</h2>
<p>The full report has five pages. The first two can be filtered, for example by phase or sponsor.</p>
<figure><a href="images/overview.jpg"><img src="images/overview.jpg" width="1456" height="822" loading="lazy" alt="Overview page of the report: cards for finished trials and share stopped early, and charts by phase, sponsor, cancer type and start year"></a><figcaption>Overview. Select the picture to see it full size.</figcaption></figure>
<figure><a href="images/reasons.jpg"><img src="images/reasons.jpg" width="1456" height="822" loading="lazy" alt="Reasons page of the report: stated reasons ranked, industry against universities, and a table of sponsors' own words"></a><figcaption>Reasons for stopping early.</figcaption></figure>
</section>
</main>
<footer><p class="note">Not a medical tool. Differences are associations, not causes.</p></footer>
</body>
</html>
"""
    SITE.mkdir(exist_ok=True)
    (SITE / "index.html").write_text(html, encoding="utf-8", newline="\n")
    print(f"Wrote {SITE / 'index.html'}")


if __name__ == "__main__":
    build()
