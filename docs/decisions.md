# Decisions

| Decision | Why |
|---|---|
| Free tools and data only | Project rule: no paid services, APIs or hosting. |
| Download every status, then filter | Needed to report how many trials were excluded per start year. |
| Download by start year and check the total | Each year, and the sum of years, must match the API's own count. |
| Stop if the registry updates mid-download | All records then come from one version of the registry. |
| Month-only dates become the 1st of the month | Gives every trial a start year. The format itself is banned as a feature because it reveals the outcome from 2017 on. |
| "Registered after start" is true only when certain | With a month-only start date, registering in that same month counts as not late. |
| Risky columns start with `post_` | Makes them easy to block when the feature table is built. |
| Keep the cohort as defined | Non-cancer trials stay in for now. The main results will be repeated without likely ones. |
| Cancer type comes from keywords in the conditions, then the title | Simple and easy to inspect. Trials naming several organs get their own group. |
| Show start year two ways | Finished trials alone overstate the rise, because recent unfinished trials are missing. |
| Feature choices will use 2008-2015 only | Exploration shows outcomes for the test years too, so those numbers must not guide the model. |
| Selection rules were fixed before seeing any score | Written at the top of `src/train.py`. Stops the rules bending to fit the results. |
| Start year and "registered after start" left out | Each added less than 0.01 PR-AUC on validation, and both carry leakage risk. |
| Boosted trees chosen | Beat logistic regression by at least 0.01 PR-AUC on validation. They tied on the test set, but the choice was not revisited. |
| Final model fitted on 2008-2015 only | The split was fixed before any modelling. |
| No "was missing" flags | Blanks are more common in withdrawn trials and could hint at the outcome. |
| scikit-learn's boosted trees and permutation importance | Avoids adding LightGBM and SHAP. |
| `src.evaluate` refuses a second model choice | Keeps the test years from being used to pick a model. |
| Stop reasons grouped with keyword rules | They agree well with the draft labels, so embeddings were not needed. |
| 200 labels drafted before the rules, rules built on other reasons | Keeps the check fair. The rules were not changed after scoring. AI drafted the labels. One person then reviewed all 200 and agreed with all. |
| "Sponsor decided to stop" counts as a business decision only when no other reason is given | The underlying reason is more useful than who made the decision. |
| Vague text such as "trial not initiated" counts as not stated | It says what happened, not why. |
| Power BI report plus a small Vercel site, instead of Streamlit | Results are already calculated, so no Python server is needed. Power BI suits analyst roles, and a web link is easy to share. Both use the same saved files. |
| Compare India by single-country and multinational trials | A multinational trial stopping may have little to do with India. |
| Trials with no country listed are kept apart | Most stopped early, many before listing a site, so adding them to "No Indian site" would be unfair. |

## Power BI report instead of Streamlit

- **Choice:** a Power BI report as the main dashboard, plus a small static page later. Both are free. The report is saved as text files (a Power BI Project), written by `src/build_powerbi.py`.
- **Intervals recalculate:** the 95% limits use the same Wilson formula as the Python reports, so they stay right under any filter. Shares are hidden below 30 trials.
- **Clicking filters, not highlights:** Power BI's default keeps the unfiltered labels on the bars after a click, which would show the wrong number.
- **Chart titles stay neutral:** a title that states a finding could be untrue once a filter is applied.
- **Look:** colours and box style follow a template I like. None of its content was copied.
- **Clicking a reason keeps the full group as the denominator:** shares stay "of all stopped trials", not "of trials with this reason".
- **People's names hidden:** four stated reasons name a person, so `src/clean.py` replaces the names before anything is saved.
- **India-only gap shown with its caveats:** its interval excludes zero, but it rests on 38 finished trials and a third of registered ones have unknown status.
- **Each query holds its own file path:** a shared folder setting made one refresh stop with a "cyclic reference" error. If the project folder moves, run `src.build_powerbi` again to update the paths.

## One-page site

- **Plain HTML and CSS, no scripts:** nothing to install or pay for, no tracking, and the charts are real tables that screen readers can read.
- **Written by `src/build_site.py`:** every result is filled in from the saved files, and tests read the finished page back to compare.
- **Two report pictures only:** the overview and reasons pages. They are screenshots, so they must be taken again if the data changes.
- **No code link yet:** the code is not online, so the page does not promise one.
- **Local only:** it goes online only after approval.

## Reproducing the results

- **Checked on 31 December 2026:** every README command was run in a clean copy using the saved download. All reports, tables and charts came out identical. The Power BI files differed only in their folder paths.

## What is published

- **Raw download left out:** it is large and holds investigators' names and contact details, which this project does not need.
- **Cleaned tables included:** every result can be rebuilt from them. They keep two counts from the entry criteria instead of the full text, and leave out sponsor names.
- **Power BI files left out:** they store full folder paths from the computer that built them. `src.build_powerbi` writes them again in seconds.

## Checking the labels by hand

- **A local review page** (`src/review_page.py`) saves answers beside the AI drafts and never changes the drafts, so both can be compared.
- **The draft can be hidden** until asked for, so it does not sway the reviewer.

## Interactive website

- **100 real trials open the page**, drawn like a swimmer plot. They are a random sample with the same mix of outcomes as the full data (`src/site_sample.py`). Percentages always come from the full data.
- **Line lengths use actual end dates.** Finished trials without one could not be picked. Withdrawn trials have no length, since nobody had joined.
- **The clock puts every trial on the same start day**, so it shows time since each trial began, not calendar dates.
- **The dots show all 16,109 finished trials.** They are drawn from saved group counts, so a dot has no name attached.
- **The game uses 40 random pairs of test trials**, one stopped and one completed (`src/site_game.py`). ROC-AUC is the share of such pairs the model ranks correctly, so the game shows what 0.563 feels like. A first random draw had the model right on 29 of 40, which flattered it. The set now holds 23 it gets right and 17 it gets wrong, matching the full test data.
- **Dark mode follows the device** until the visitor chooses. Its colours were checked separately for colour blindness.
- **No libraries or outside files.** Plain SVG and JavaScript, so it stays free and loads nothing from other sites. Tables hold the same main numbers without JavaScript.
- **Groups under 30 trials show no share**, as in the rest of the project.

## Follow-up: sponsor history and competition

- **Tried because the first model lacked information**, not because of its settings. Rules were written into `src/followup.py` before any score was seen.
- **Not adopted.** It passed the 0.01 rule on 2016-2017 but scored lower on 2018-2020. See `reports/followup.md`.
- **No second try on the same test years.** Keeping only the feature that held up would mean choosing on the test data.
