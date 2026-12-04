# This morning's private checks (#450), read: what holds, what broke, what is left

- **Date, who:** 2026-12-04, perf session. Asked by the owner: "Take a look at the results from the short run this
  morning". The run was gidder's: #450's four checks (13:06–13:35 UTC), then three more private grids (to 14:06 UTC,
  on xrf-fitbench#18).
- **Answer:**
  - **The speed work holds on real data.**
    - #442 and #445: 133 of 134 SPEC files and all 1,761 readable refresh cuts are identical bit for bit. The
      parse is 1.58 × faster (42.1 s → 26.7 s).
    - #424: all 56 burns that run are identical bit for bit on the pool (I48). They run 2.1 × faster in all, and a
      median 2.8 × per burn.
  - **Three reader failures, none a regression** (each the same at 20205f7). Main man fixed all three that morning,
    from #450, while #452 and #453 were being filed (both closed):
    - a header-only scan, and a file read mid-header, made the file unreadable: 11537ca (#452);
    - a 3-point burn crashed with `IndexError` in the reflectivity finish: b57d3d2 and 318e66f (#453). The cause
      was a beam-off burn whose empty frames have zero counting errors, which made a NaN group mean, not an empty
      curve as #453 first said.
  - **The reader's option is honest and never refuses on both fresh private sets:** coverage 0.51–0.71,
    |pull SD − 1| ≤ 0.14.
  - **"The reader's own fits refuse on bare 10 keV water" describes the bench's mirrors** of the reader of
    2026-12-02, without #407's fallback (xrf-fitbench#15). The reader's Fit lines now never refuses: the
    option's rows, which run `fit_line_series`, show 0 failures.
  - **The bench's detection pick (xrf-fitbench#18) holds where a partner blank exists.** Its threshold is 26.2
    photons on the fresh private blanks, against 24.1 on the public held-out half.
  - **Without a partner blank, its fallbacks' areas are biased by −15 to −19 %.**
    - The public bench never had a blank without one, so the rule table never saw this case.
    - xrf-fitbench#19's scales widened those fallbacks' errors (coverage 0.005 → 0.415), but no scale removes a
      bias.
    - The detection pick is the bench's only. The reader's window asks for a time series, a single spectrum or
      an XFNTR curve, never a detection limit.
  - **Public power at 100 photons on real blanks:**
    - the template 0.588;
    - the fallbacks 0.51–0.53;
    - the Bayesian fit with the detector's width 0.37 (0.06 on the synthetic conditions).

    By the rule's own criterion the fallbacks are the right no-template picks. The Bayesian fit is the honest
    area estimator on fresh real lines, with less power. Deciding between them needs power measured on the private
    blanks.
  - **The pick before #18, `xeray:win=2/wt=0`, is biased by 0.46 and 1.93 at 10 keV Cu K and Zn K.** That
    supports #18's change.
  - **Gidder's study of the same runs** is `docs/studies/real_blank_checks/` (5416972, figures F1 and F2, released
    by the owner). Its "the reader's gated options give no number on 10–100 % of bare fits" is about the bench's
    mirrors too, not the reader's Fit lines (xrf-fitbench#15).
- **How it is known:**
  - Read: gidder's posts (#450; xrf-fitbench#18 and #15). They hold derived numbers only.
  - Measured here: the public power, from the committed `types_blanks*/detect/detect_scores.csv` in xrf-fitbench;
    `reflectivity.finish` on an empty array raises the `IndexError` (run).
  - Posted: xrf-fitbench#18, comment of 2026-12-04.
- **Filed for the other sessions** (the owner, the same day: "Write up your recommendations and issues for other
  agents to handle"; announced on #55):
  - for main man (`lane:main-man`):
    - #452 (the SPEC reader) and #453 (the 3-point burn), already fixed by main man as they were filed (closed);
    - a triage of the nightly failure on #454 (`slow`: `test_error_budget`; `sweep`: a `BadZipFile` at Save that
      depends on timing, with this session's #414 part 2 among the suspects);
  - for the supervisor and gidder:
    - xrf-fitbench#20, first: stage `types` with `--blank-dir`, so that power can be measured on the private
      blanks, with a partner and without;
    - xrf-fitbench#21: the rule table where no blank is stated (fallbacks that can run, decided by power);
    - xrf-fitbench#22: a decision on what the detection limit's error is for;
    - xrf-fitbench#15: the mirrors;
  - for gidder: the `p1p2p3` drift, as a data point on #441;
  - #450 closed.
- **Numbers that changed:** none.
