# Leakage audit

The API returns the latest version of each record, so a field can hold a value that was not
there at registration. "Can change" means a sponsor can edit it later. How often that really
happens has not been measured: that needs the record history.

## Used in the model

| Feature | What it is | Can change? | Decision |
|---|---|---|---|
| Phase | Trial phase | Yes, rarely expected | Keep |
| Sponsor class | Industry, NIH, other and so on | Yes, if the sponsor changes | Keep |
| Has collaborators | Any partner organisation listed | Yes, partners can be added | Keep, with caveat |
| Cancer type | Keyword group from conditions and title | Yes, wording can be edited | Keep |
| Intervention types | Drug, biological, device and so on, and how many | Yes | Keep |
| Number of arms | Treatment groups listed | Yes, arms can be added or dropped | Keep, with caveat. Blank for 5.5% of withdrawn and 1.4% of completed trials, so blanks take the middle training value and are not flagged |
| Allocation, masking, intervention model, primary purpose | Trial design | Yes, rarely expected | Keep. Blanks take the most common training value |
| Number of entry criteria, text length | Size of the eligibility section | Yes, amended during trials | Keep, with caveat. A leading driver, and longer trials have more time to be amended, so it is the first field to check in record history |
| Age limits | Minimum, maximum, and whether a maximum exists | Yes | Keep. Blank means no limit |
| Sex | Who can join | Yes, rarely expected | Keep |

## Tested, then left out

| Feature | Risk | Decision |
|---|---|---|
| Start year | Known at registration, but recent years over-represent stopped trials because unfinished ones are missing | Left out: gain below the 0.01 rule |
| Registered after start | Start dates get edited, and withdrawn trials often keep a planned date | Left out: gain below the 0.01 rule |
| Sponsor history and competition | They use other trials' outcomes and end dates, so each counts only from the day it was known. Withdrawn trials count from their last update, because their end dates are often only planned | Left out: did not help on the test years |

## Banned

| Field | Why |
|---|---|
| Overall status, why stopped | They are the outcome |
| Completion and last-update dates | Set by the outcome |
| Results and adverse events | Exist only after the trial |
| Enrolment | Usually the final count. Median 60 in completed, 15 in terminated, 0 in withdrawn trials |
| Sites and countries | Edited later. Countries are blank for 37.6% of withdrawn and 2.3% of completed trials |
| Start date format | From 2017, 93.3% of month-only trials stopped early, against 34.3% with a full date |

## Safeguards

- The feature code reads only a fixed list of columns. Risky columns start with `post_`.
- A test blanks every other column, including the target, and confirms the features do not change.
- All preprocessing is fitted on 2008-2015 only.
- Test ROC-AUC is 0.563, far below the 0.85 warning level. This rules out strong leakage, not small amounts.
