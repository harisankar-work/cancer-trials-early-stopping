# Which Phase 2-3 cancer trials stop early, and why?

**Question:** using only what is known when a trial is registered, which Phase 2-3 cancer trials are likely to stop early, and why?

**[See the one-page site](https://cancer-trials-early-stopping.vercel.app/)**

## Main finding

Of 16,109 finished trials that started in 2008-2020, **29.8% stopped early** (95% interval 29.1% to 30.5%). Slow recruitment is the reason sponsors give most often, in 39.3% of stopped trials. **Registration details predict early stopping only weakly**, so the model can help rank trials but cannot judge a single one.

![Reasons sponsors give for stopping early](reports/figures/stop_reasons.png)

- **Sponsor:** business decisions are cited in 33.9% of stopped industry trials, against 4.8% for universities, hospitals and others. Slow recruitment is the reverse: 19.6% against 49.2%.
- **Phase:** 35.5% of Phase 1/2 trials stopped early, against 21.4% of Phase 3 trials.
- **India:** only 38 India-only trials have finished, and 4 stopped early. That is too few for a firm conclusion.

"Stopped early" means terminated or withdrawn. It says nothing about whether a treatment works. This is not a medical tool.

## Method

1. **Data:** public records from ClinicalTrials.gov, downloaded on 31 December 2026. Trials still unfinished or with unknown status are left out.
2. **Leakage check:** fields that can give away the outcome, such as status, enrolment and number of sites, are never shown to the model. See the [leakage audit](docs/leakage_audit.md).
3. **Model:** logistic regression and boosted trees, trained on trials started in 2008-2015. Boosted trees were chosen on 2016-2017 and tested once on 2018-2020.
4. **Reasons:** keyword rules group the reasons sponsors wrote. A trial can have more than one.

The main choices are explained in [decisions](docs/decisions.md).

## Results against the baseline

Tested on 3,298 later trials. Brackets show 95% intervals.

| Model | Stopped early in riskiest 10% | PR-AUC | ROC-AUC | Brier score |
|---|---|---|---|---|
| Always predict the average | 38.1% (36.3% to 39.7%) | 0.381 (0.363 to 0.397) | 0.500 (0.500 to 0.500) | 0.248 (0.240 to 0.255) |
| Logistic regression | 49.4% (43.6% to 54.5%) | 0.436 (0.411 to 0.464) | 0.566 (0.548 to 0.586) | 0.244 (0.236 to 0.252) |
| Boosted trees (chosen) | 48.5% (42.4% to 53.9%) | 0.432 (0.407 to 0.460) | 0.563 (0.543 to 0.582) | 0.246 (0.238 to 0.253) |

Higher is better, except for the Brier score. The two models are about equal. Boosted trees stay the chosen model because switching now would mean choosing on the test data.

**Follow-up:** adding each sponsor's track record and the number of competing trials looked useful on 2016-2017, but test ROC-AUC went from 0.563 to 0.550, so I kept the first model. See the [follow-up](reports/followup.md).

## Limits

- **Edited records:** the registry shows the latest version of each record, so some fields may have changed after registration. How often is not measured.
- **Recent years look worse than they are:** many recent trials are unfinished and left out.
- **Predicted risks are too low:** 26.8% on average, against 38.1% in reality. Use the ranking, not the percentage.
- **The label check is not independent:** the rules match 90% of 200 reason labels. AI drafted those labels, and one person then reviewed them and agreed with all.
- **Some trials may not be about cancer:** in a sample of 50, labelled the same way, 8.0% were unrelated or benign.
- **Associations, not causes:** groups also differ in ways not adjusted for. India's own registry, CTRI, is not included.

## How to run

Needs Python and Windows. Everything is free. Power BI Desktop is needed only to open the report.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m src.quality_report
.venv\Scripts\python -m src.explore
.venv\Scripts\python -m src.train
.venv\Scripts\python -m src.evaluate
.venv\Scripts\python -m src.model_report
.venv\Scripts\python -m src.reasons_report
.venv\Scripts\python -m src.india
.venv\Scripts\python -m src.export_bi
.venv\Scripts\python -m src.build_powerbi
.venv\Scripts\python -m src.build_site
.venv\Scripts\python -m pytest
```

This starts from the cleaned data in `data/processed` and gives the numbers above. It takes about three minutes after installing. Keep the `reports` folder: it holds the reason labels and the saved reference counts.

To start from new data instead, run `src.download --refresh`, `src.clean`, `src.site_sample` and `src.site_game` first. The numbers will change.

- **Power BI report:** the commands above create it. Open `pbi/trials.pbip` and press Refresh. Pictures: [overview](site/images/overview.jpg), [reasons](site/images/reasons.jpg).
- **One-page site:** [online](https://cancer-trials-early-stopping.vercel.app/), or open `site/index.html` in a browser.
- **Full results:** [data quality](reports/data_quality.md), [exploration](reports/exploration.md), [model](reports/model_report.md), [reasons](reports/stop_reasons.md), [India](reports/india.md).
- **Data source:** ClinicalTrials.gov, US National Library of Medicine, downloaded 31 December 2026. The records were cleaned and grouped for this project.
- **Licence:** [MIT](LICENSE) for the code and writing. The trial records come from ClinicalTrials.gov and are not covered by it.
