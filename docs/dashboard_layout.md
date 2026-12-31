# Dashboard layout

Power BI pages and the one-page site are built. The site runs only on this computer and is not online. Every number comes from the files in `reports/` and `data/processed/`.

## Power BI report: five pages

| Page | Question | Main visuals | Slicers |
|---|---|---|---|
| 1. Overview | How often do trials stop early, and where? | Cards: finished trials, stopped early, share. Share by phase, sponsor and cancer type. Start-year lines for finished and for all registered trials | Phase, sponsor, cancer type, start year |
| 2. Why they stop | What reasons do sponsors give? | Reasons ranked. Industry against universities. Table of the sponsors' own words | Reason, phase, sponsor, terminated or withdrawn |
| 3. Risk model | Can registration details predict it? | Results against the baseline with intervals. Calibration. Main drivers. Riskiest 10% against all trials | None, because the test results are fixed |
| 4. India | Do trials with Indian sites differ? | Four site groups with intervals and trial counts. Phase and sponsor mix. Warning that only 38 India-only trials have finished | None, because the groups are too small to cut further |
| 5. Method and limits | Can I trust this? | How the cohort was built, leakage rules, limits, data date | None |

**Data model:** one trial table (one row per trial), a trial-to-reason table because a trial can have
several reasons, small lookup tables for phase, sponsor and cancer type, and separate tables for
model and India results.

**Measures:** finished trials, stopped early, share stopped early, lower and upper 95% limits, share of
registered trials. The intervals recalculate when a slicer changes. Shares are hidden when a selection has
fewer than 30 trials.

## Vercel site: one page

1. The question and the one-line answer
2. Three numbers: trials studied, share stopped early, share citing slow recruitment
3. Chart: stated reasons
4. Chart: share stopped early by phase
5. Risk model: what it can and cannot do, against the baseline
6. India: short note with the sample-size warning
7. Method, limits, and links to the code and Power BI screenshots

Plain static files with no server, database or tracking. It is tested locally first and goes online only
after approval.

## Rules for both

- Always "stopped early", never "failed"
- "Associated with", never "caused by"
- Intervals or trial counts next to every comparison
- A visible note: not a medical tool
