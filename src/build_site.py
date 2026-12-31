"""Write the interactive one-page site from the saved result files.

index.html and data.js are generated here. style.css and app.js are written by hand."""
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


def share_curve():
    """Of the riskiest 5%, 10%, ... of test trials: how many, and how many stopped early."""
    t = pd.read_csv(REPORTS / "test_predictions.csv").sort_values("predicted_risk", ascending=False, kind="stable")
    counts = [(p, round(len(t) * p / 100)) for p in range(5, 101, 5)]
    return [[p, n, int(t.stopped_early.head(n).sum())] for p, n in counts]


def page_data(quality, test, reasons):
    """Everything app.js draws."""
    trials = pd.read_csv(ROOT / "data" / "powerbi" / "trials.csv")
    trials = trials[trials["Is finished"] == 1]
    levels = [sorted(trials[c].unique()) for c in ("Phase", "Sponsor", "Cancer type")]
    cube = trials.groupby(["Phase", "Sponsor", "Cancer type"])["Is stopped early"].agg(["size", "sum"])
    order = reasons[reasons.cut == "all"].sort_values("share", ascending=False).group
    return {"trials": json.loads((REPORTS / "site_sample.json").read_text(encoding="utf-8"))["trials"],
            "reasons": {c: [[r.group, round(r.share, 5), round(r.ci_low, 5), round(r.ci_high, 5)]
                            for r in reasons[reasons.cut == c].set_index("group", drop=False).loc[order].itertuples()]
                        for c in ("all", "industry", "universities")},
            "levels": levels, "overall": quality["share_stopped_early"], "testBase": test["test_base_rate"],
            "cube": [[*(lv.index(v) for lv, v in zip(levels, key)), int(n), int(k)]
                     for key, n, k in cube.itertuples()], "risk": share_curve(),
            "auc": test["models"][test["chosen"]]["roc_auc"]["value"],
            "pairs": json.loads((REPORTS / "site_game.json").read_text(encoding="utf-8"))["pairs"]}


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
    sample = json.loads((REPORTS / "site_sample.json").read_text(encoding="utf-8"))
    stopped = [t for t in sample["trials"] if t["status"] != "completed"]
    withdrawn = int(reasons[reasons.cut == "withdrawn"].trials.iloc[0])
    slow_sample = sum("slow recruitment" in t["reasons"] for t in stopped)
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
<script>
var saved; try {{ saved = localStorage.getItem("theme"); }} catch (e) {{}}
document.documentElement.dataset.theme = saved || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
</script>
</head>
<body class="no-js">
<script>document.body.className = "";</script>
<div class="story">
<div class="steps">
<section class="step">
<h1>Which cancer trials stop early, and why?</h1>
<p>Each line is a real Phase 2-3 cancer trial, running from its start to its end. All 100 are over. Some were completed and some stopped early.</p>
<div class="guess">
<label for="guess">How many of the 100 stopped early?</label>
<output id="guess-out" for="guess">50</output>
<input id="guess" type="range" min="0" max="100" value="50">
<button id="reveal" type="button">Show the answer</button>
</div>
<div class="code"><a href="https://github.com/harisankar-work/cancer-trials-early-stopping">See the code on GitHub</a>
<button id="theme" type="button"><svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor"/></svg><span>Dark mode</span></button>
</div>
</section>
<section class="step" id="answer">
<p id="feedback" role="status"></p>
<h2>{len(stopped)} of these 100 stopped early</h2>
<p>Across all {quality['cohort']:,} finished trials that started in 2008-2020, it is {pct(quality['share_stopped_early'])}.</p>
<p class="note">Stopped early means terminated or withdrawn. It says nothing about whether a treatment works. This is not a medical tool.</p>
<div class="live clock">
<p><strong>Watch it happen.</strong> Start all 100 trials on the same day and let the years pass.</p>
<div class="row"><button id="play" type="button">Play</button><input id="clock" type="range" min="0" max="17" step="0.1" value="17" aria-label="Years since the start"></div>
<p id="clock-text"></p>
</div>
</section>
<section class="step">
<h2>{sample['counts']['WITHDRAWN']} ended before anyone joined</h2>
<p>These withdrawn trials are the circles at the start line. In the full data there are {withdrawn:,} of them.</p>
</section>
<section class="step">
<h2>{slow_sample} say recruitment was too slow</h2>
<p>It is the reason sponsors give most often, in {pct(slow.share)} of all {labels['stopped']:,} stopped trials.</p>
<div class="live">
<fieldset class="choice" id="reason-choice"><legend>Light up another reason</legend></fieldset>
<p id="reason-text" role="status"></p>
</div>
<p class="note">The 100 trials are a random sample with the same mix of outcomes as the full data. Every percentage on this page comes from the full data.</p>
</section>
<section class="step">
<h2>Now all {quality['cohort']:,}</h2>
<p>Each dot is one finished trial. Pick a group to gather its trials at the top. Earlier phases stopped more often than Phase 3.</p>
<div class="live">
<div class="picks">
<label for="pick-phase">Phase<select id="pick-phase"><option value="">Any phase</option></select></label>
<label for="pick-sponsor">Run by<select id="pick-sponsor"><option value="">Anyone</option></select></label>
<label for="pick-cancer">Cancer type<select id="pick-cancer"><option value="">Any cancer type</option></select></label>
</div>
<p class="answer" id="group-text" role="status"></p>
<svg id="group" class="chart" role="img" aria-label="The chosen group's share on a scale, next to the share for all trials."></svg>
<div class="row"><button id="surprise" type="button">Surprise me</button><button id="clear" class="quiet" type="button">Show all trials</button></div>
</div>
<p class="note">Band: 95% interval. These are associations, not causes, and not a forecast for any one trial. Small groups can look high or low by chance.</p>
</section>
</div>
<div class="stage" data-step="0">
<svg id="lanes" role="img" aria-label="One hundred trials drawn as lines from start to end. Use the Previous and Next buttons to read about each one."></svg>
<svg id="dots" role="img" aria-label="Every finished trial as a dot. The chosen group comes first, starting with those that stopped early."></svg>
<p class="key" aria-hidden="true"><span class="k-stop">Stopped early</span><span class="k-done">Completed</span><span class="k-rest">Not in this group</span></p>
<div class="detail">
<div aria-live="polite"><p class="title" id="title">Point at or tap a line to see its trial</p><p id="facts"></p></div>
<div class="pager"><button id="previous" type="button">Previous</button><button id="next" type="button">Next</button></div>
</div>
</div>
</div>
<main>
<section>
<h2>Companies and universities give different reasons</h2>
<p>Business decisions account for {pct(reason('industry', 'sponsor or business decision').share)} of stopped industry trials, against {pct(reason('universities', 'sponsor or business decision').share)} for universities, hospitals and others. For slow recruitment it is {pct(reason('industry', 'slow recruitment').share)} against {pct(reason('universities', 'slow recruitment').share)}.</p>
<div class="live">
<fieldset class="choice"><legend>Show stopped trials run by</legend>
<label><input type="radio" name="cut" value="all" checked><span>Everyone</span></label>
<label><input type="radio" name="cut" value="industry"><span>Industry</span></label>
<label><input type="radio" name="cut" value="universities"><span>Universities, hospitals and others</span></label>
</fieldset>
<svg id="reasons" class="chart" role="img" aria-label="Bar chart of stated reasons. The table below has the same numbers."></svg>
<p class="note" id="reasons-key"></p>
</div>
<p class="note">A trial can give more than one reason. Keyword rules did the grouping. They match {pct(labels['exact_match_on_200'], 0)} of 200 labels {labels['label_origin']}.</p>
<details><summary>See the numbers for all stopped trials</summary>
{bar_table("Share of stopped trials giving each reason", "Reason", reason_rows, "95% interval")}
</details>
</section>
<section class="live" id="game">
<h2>Can you beat the model?</h2>
<p>One of these two real trials stopped early and the other was completed. Pick the one you think stopped. The model has picked too, from details in the registration.</p>
<svg id="score" class="chart" role="img" aria-label="Score so far for you and the model."></svg>
<div class="pair" id="pair"></div>
<div class="row"><p id="game-text" role="status">Pair 1 of 10. Which one stopped early?</p><button id="next-pair" type="button" hidden>Next pair</button></div>
<p class="note">Pairs come at random from the test trials, which the model never saw in training. The set of 40 is balanced so the model is right as often as it is over the full test data.</p>
</section>
<section>
<h2>Can it be predicted at registration? Only weakly</h2>
<p>A model ranked {test['test_trials']:,} later trials by risk, using only details known when each was registered. Among the riskiest 10%, {pct(model['precision_top10']['value'])} stopped early, against {pct(test['test_base_rate'])} of all test trials.</p>
<div class="live">
<div class="riskier"><label for="risk-slider">Look only at the trials ranked riskiest</label>
<input id="risk-slider" type="range" min="5" max="100" step="5" value="10"></div>
<p class="answer" id="risk-text" role="status"></p>
<svg id="risk" class="chart" role="img" aria-label="Line chart: share that stopped early among the riskiest trials, falling towards the average as more trials are included."></svg>
<p class="note">A strong model would start near 100% on the left. The vertical scale starts at 30%.</p>
</div>
<p>That may help decide which trials to look at first. It is not good enough to judge a single trial.</p>
<details><summary>See the full test results</summary>
<table class="plain"><caption>Results on {test['test_trials']:,} later trials, with 95% intervals</caption>
<thead><tr><th scope="col">Measure</th><th scope="col">Always predict the average</th><th scope="col">Model (boosted trees)</th></tr></thead>
<tbody>
{score("Stopped early in riskiest 10%", "precision_top10", True)}
{score("ROC-AUC (0.5 is guessing)", "roc_auc")}
{score("PR-AUC (higher is better)", "pr_auc")}
{score("Brier score (lower is better)", "brier")}
</tbody></table>
<p class="note">Trained on trials started 2008-2015, chosen on 2016-2017 and tested once on 2018-2020. Its predicted risks average {pct(test['mean_predicted'])}, which is too low, so use the ranking and not the percentage. A simpler logistic regression scored about the same.</p>
</details>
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
<details><summary>See the numbers by phase</summary>
{bar_table("Share of finished trials that stopped early, by phase", "Phase", phase_rows, "95% interval and trials")}
</details>
</section>
<section>
<h2>The Power BI report</h2>
<p>The full report has five pages. The first two can be filtered, for example by phase or sponsor.</p>
<div class="pictures">
<figure><a href="images/overview.jpg"><img src="images/overview.jpg" width="1456" height="822" loading="lazy" alt="Overview page of the report: cards for finished trials and share stopped early, and charts by phase, sponsor, cancer type and start year"></a><figcaption>Overview. Select the picture to see it full size.</figcaption></figure>
<figure><a href="images/reasons.jpg"><img src="images/reasons.jpg" width="1456" height="822" loading="lazy" alt="Reasons page of the report: stated reasons ranked, industry against universities, and a table of sponsors' own words"></a><figcaption>Reasons for stopping early.</figcaption></figure>
</div>
</section>
</main>
<footer><p>Not a medical tool. Differences are associations, not causes.</p><p><a href="https://github.com/harisankar-work/cancer-trials-early-stopping">See the code on GitHub</a></p></footer>
<script src="data.js"></script>
<script src="app.js"></script>
</body>
</html>
"""
    SITE.mkdir(exist_ok=True)
    (SITE / "index.html").write_text(html, encoding="utf-8", newline="\n")
    data = json.dumps(page_data(quality, test, reasons), ensure_ascii=False, separators=(",", ":"))
    (SITE / "data.js").write_text(f"window.DATA = {data};\n", encoding="utf-8", newline="\n")
    print(f"Wrote {SITE / 'index.html'}")


if __name__ == "__main__":
    build()
