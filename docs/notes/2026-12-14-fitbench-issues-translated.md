# Fitbench's open issues, sorted between the reader and the benchmark

- **Date, who:** 2026-12-14, perf session, asked by the owner: "check the open fitbench issues for translation to the
  other repos". This follows the owner's decision of the same day: the reader becomes the fit code's home, and
  xrf-fitbench keeps only the large benchmarks (#648, the switch; `2026-12-14-fit-code-to-the-reader.md`).
- **Answer:** of xrf-fitbench's 11 open issues, seven moved to the reader as six tasks, and four stay in
  xrf-fitbench as benchmark work. None needed LSS_Reader2-private: the moved tasks hold derived numbers only.

| xrf-fitbench issue | where now | why |
|---|---|---|
| #45, two-line `fit_series` takes thousands of iterations | reader #650 | a defect of the fit code; #635 (neighbours' lines in the window) makes multi-line fits common |
| #44, the width test refuses raw counts below about 2048 channels | reader #651 | a defect of the fit code, shown to users by #458's caveat |
| #38 and #22, error estimation and the detection limit's error | reader #652 | knowledge and a decision; the owner's request of 6 December for an explainer |
| #37, can a detection limit be determined at all | reader #653, parked | a backlog feature of the fit code |
| #34, a `+fallback` method at an unscored width | reader #654, parked with #488 | the recommender's behaviour; the bench run that settles it stays in xrf-fitbench |
| #21, the rule table with no partner blank | reader #655, parked with #488 | the rule table lives with the fit code |
| #30, a PyMca tail setting to bench | stays | a bench run. Its knowledge, PyMca's bounded tail parameters, goes to the reader's engine notes (#648, item 7) |
| #20, stage `types` on one's own blanks | stays | the benchmark's own tooling |
| #15, the bench's mirrors of the reader's fit | stays | benchmark maintenance, checked against the reader's fitcore after the switch |
| #13, the series prior's second review | stays, parked | the benchmark's method; porting it is #357 |

In this table, #650–#655, #635, #458, #488, #648 and #357 are LSS_Reader2 issues; the first column's numbers are
xrf-fitbench's.

- **Moved issues** were closed in xrf-fitbench as duplicates, each with a comment linking its reader task. The four
  that stay have a comment saying why.
- **From now on,** new issues about the fit code go to the reader, even before the switch. Until the switch their
  code changes are still made in xrf-fitbench's `fitcore` and synced.
- **How it is known:** the 11 issues read in full with their comments, through the GitHub API; the open pull
  requests and branches checked for work on them. No fix for #44 or #45 is open; #44's fix branch named on
  8 December no longer exists.
- **Numbers that changed:** none.
