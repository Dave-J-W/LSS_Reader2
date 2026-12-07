# Is the project bogged down in minutiae? What works and what doesn't in AGENTS.md and churn, and fitbench

- **Date, who:** 2026-12-06, perf session. The owner asked: "What do you think is working well in the repo and
  isnt in terms of agents.md and churn? And is the project bogged down in minutiae? It feels like fitbench is
  this black hole of effort. I do appreciate the recent gid uncertainty work".
- **Answer, in short:**
  - The guards work.
  - The process around them has grown faster than the code, and part of the effort goes into records about the
    work.
  - Fitbench is the largest sink, because nothing says when it is done.
  - The GID uncertainty work is the pattern to copy.
- **Working well:**
  - **The hard guards:**
    - rule 3's legacy fixtures (0.18 ppm) and rule 1;
    - CI on every push, and the nightly that opens its own issue. #454 went red on 12-04, was triaged the same
      day, was fixed on 12-05, and the nightly of 12-06 confirmed it.
  - **Tasks as issues with claims (rule 15):** 194 issues opened since 11-27, 150 closed.
  - **Freezing old logs works.** In the 13 days before 11-27 against the 9 days after:
    - `physics_notes.md`: 250 commits → 7;
    - `TODO.md`: 229 → 0;
    - `docs/manual/controls.md`: 84 → 4.
  - **Two releases in ten days:** v2.0.0 (11-26) and v2.1.0 (12-05).
- **Not working well:**
  - **AGENTS.md has outgrown its job.** It went from 817 words (11-15) to 4,511, in 87 commits, and mixes rules
    with history and dated rulings. It now contradicts itself and its skills:
    - "Where to commit" has a cloud session merge its own pull request at once. The perf bullet has main man
      merge them.
    - The `merge-to-main` skill still asks for a physics_notes entry, a TODO line and an ACCOMPLISHMENTS line,
      all frozen or dropped on 11-27, and it names tools man, who is retired. `cloud-task-flow` says the
      opposite.
    - The push order of 12-06 ("one at a time; DM main man before pushing") is only on #55.
    - The privacy rules matter most, yet they are one table cell of 365 words of dated exceptions.
  - **Privacy is checked after the push.** Since 12-02 the PC sessions push to `main`, and the periodic audit
    reads what landed.
    - The audit of 12-05 had five findings (`docs/privacy_audit.md`). All are in public history (forward fixes
      only).
    - v2.1.0 was tagged without its pre-tag audit.
    - `.githooks/` has only the pre-commit guard, which checks folders and file types. Running the audit's
      private-name scan as a pre-push hook would catch such findings before they are public.
  - **Coordination costs:**
    - 518 of the 1,831 commits since 11-14 are merges (28 %);
    - #55 has 244 comments;
    - pushes are negotiated by DM;
    - `mainwindow.py` (15,940 lines, 266 commits since 11-20) is where sessions collide.
  - **The trail still churns.**
    - After the 11-27 slimming, `MANUAL_NOTES.md` went from 9.6 to 13.2 commits a day, and `OUTPUT_DECISIONS.md`
      from 6.6 to 10.3.
    - There are about 240 OUTPUT_DECISIONS rows, 122 COMPARISONS rows, and 155 notes in eleven days. Rule 11's
      "however small" drives it.
- **Minutiae: partly.**
  - 30 % of the 1,313 non-merge commits since 11-14 touch only docs.
  - The repository holds more lines of Markdown (77 k) than of application code: 51 k in `lss_core`,
    `mainwindow.py`, `views`, `ngui` and `expgui`.
  - Much of it is real product (the studies, the manual), but the records about the work now rival the work.
  - This session is part of it: 23 commits to its hand-off in nine days, and #481 is a docs pull request about a
    docs pull request.
- **Fitbench: the owner's sense is right.**
  - **Size:**
    - xrf-fitbench holds 3.4 MB of Python, about 1.4 × the reader's `lss_core` and `mainwindow.py` together.
    - It has 345 commits (121 from 12-01 to 12-06) and 23 pull requests.
    - Its batches run for hours (xrf-fitbench#32: 6 h 23 min).
    - Here, 17 % of commits since 11-14 touched XRF, MCA or fitbench, as do 42 of the 194 issues since 11-27.
    - There are also 73 k words of fitbench plans in `docs/superpowers/` and a frozen copy in `fitbench/`.
  - **What reader users got:**
    - Fit lines stopped refusing (#407).
    - Its decisions stopped depending on the build (#441: 7 → 0).
    - The detector's width is measured from the run (#459).
    - The width error has a column.

    These are real, but small next to the effort.
  - **Its main product, the recommender, is off by default** (`mca_fit_recommended: False`). PROJECT_CONTEXT says
    the reader is not a fitting platform. The fitting it has stays and may improve (F22).
  - **Why it does not converge:**
    - It benchmarks its own rule table: each fit change means rerunning the grids, rebuilding the table and
      ranking again (one cell: 1st of 16 → 3rd of 18).
    - The moves expose new weak spots: xrf-fitbench#31 and #34, opened on 12-05 and 12-06.
    - Since #447, each change is also synced into the reader: five syncs since 12-03.
    - Its own `check-quick` has been red since fitcore moved (xrf-fitbench#15).
    - No finish line is tied to a decision a reader user makes.
  - **A finish line:**
    1. Choose Fit lines' default by one comparison on the public and private blanks, then stop.
    2. Turn the recommender on, or take it out of the reader.
    3. Freeze the rule table, and sync fitcore only at releases.
    4. Park the rest. That includes this session's xrf-fitbench#20 and #21: the window never asks for a detection
       limit.
- **The GID uncertainty work is the pattern** (#466 and #467, after #245 and #263):
  - **#466:** a background frame made the GID map wrong by ×4.5e-5, and its error by ×0.0067.
    - The fix carries the background's variance. Without a background, nothing changes bit for bit.
    - The known truth gives a pull spread of 1.0007 over 54,054 cells × 20 draws; with σ_B left out, 1.42.
  - **#467:** the same frames were patched on Windows but refused on Linux. It was fixed in a day, and the
    synthetic map's mean went from −7…9,700 × the truth to −0.4 % ± 1.1 %.
  - **Why it works:** one defect, on the core contract (Poisson errors through every step), a known-truth test
    and a finish line. Fitbench's grid work has none of the three.
- **If three things change:**
  1. The privacy scan runs before the push.
  2. AGENTS.md shrinks to a page of rules in force. Rulings and history go to notes, and the skills point to it
     instead of restating it.
  3. Fitbench gets the finish line above.
- **How it is known:**
  - Measured with git and the GitHub REST API on `main` at d1e3146: commit, merge and file counts, words and
    lines, and issue counts.
  - Read: AGENTS.md, the skills, the issues and pull requests named, and the privacy audit log.
  - The judgements are this session's.
- **Numbers that changed:** none.
