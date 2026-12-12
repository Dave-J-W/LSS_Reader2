# Hand-off: perf session (updated 2026-12-12; the owner compacts this session's context, so this page carries it)

A cloud session, and a **floater** (owner, 2026-12-03, `docs/notes/2026-12-03-three-lanes.md`):
- it has no lane and no assignments;
- it takes only tasks that are not `claimed`, and claims each first ("claimed by perf session");
- it keeps the task's lane label and comes in by pull request.

Its branches:
- `claude/perf-progress-threads` here. Main man merges its pull requests.
- `claude/fitbench-speed` in `Dave-J-W/xrf-fitbench`. There this session may merge, by REST (owner, 2026-12-03).

Read `AGENTS.md` first. Rules 16 (no fit ships without real data) and 17 (step cards, a trial; figure labels
s42a, s42a1 since 2026-12-10) are the newest.

## State at the compaction of 2026-12-12

- **Pull requests:**
  - [#547](https://github.com/Dave-J-W/LSS_Reader2/pull/547) is open. It holds:
    - the `cardfile` skill (synced on 12-12 with main's figure labels, 93c7c24d);
    - this hand-off;
    - the fitbench note of 12-09;
    - the monitor note of 12-12.
  - Its `quick` run was green on 41eecacc. Every later push restarts it. Main man merges it; on 12-12 this session
    asked on #55 for the merge.
- **2.1.5 is still held on #531** (gidder).
  - The owner's way, fitting the sum free and then each element, is in code for the owner to test:
    `fit_elements`, xrf-fitbench #51 and the reader's #572.
  - The line-shape and scatter work continues in the private trail (cards up to s58 on 12-12), under #565, #566
    and #567.
  - #533 (XFNTR) comes after.
- **The PC runner works** (#540 and #541 closed on 12-09). #542 (gidder) is open. #543 is closed.
- **Paused:** the daily check-in. Coordination is main man's (#516).

## What was done since 12-09, and what waits on the owner

1. **Fitbench's six questions** (owner, 12-09).
   - Answered in `docs/notes/2026-12-09-fitbench-six-questions.md` (in #547). Its "Status on 2026-12-12" list says
     which candidate issues the lanes have already taken.
   - Six agents' reports and a real-data trial are in LSS_Reader2-private, `studies/fitbench_review/`.
   - **Waiting on the owner.** The menu was closed unanswered twice by worker restarts, so ask again:
     - fitbench's future: keep `fitcore` and archive the benchmark on a tag (recommended);
     - whether to pursue the niche claim: fits against the window sum on the real EXAFS scans.
2. **The #531 trail as a chronological report** (owner, 12-12: a narrative in LaTeX, the cards split into single
   figures, hindsight on every conclusion).
   - It is in LSS_Reader2-private, `studies/exafs_fit_lines/report/`:
     - `chrono.pdf`, 80 pages: eight chapters by phase, "Across the trail", a brainstorm, and a card index;
     - `parts/*.tex`;
     - `build_figs.py`, `figspec.py` and `panelfind.py`, which cut the cards' figures into panels and rows;
     - a `README.md` on how to revise it.
   - **Waiting on the owner** (menu closed unanswered). The scope of the final version, built from simple to
     complex:
     - two reductions (the low-rate science scans and the high-rate calibration scans) or one;
     - which open threads to settle first;
     - figures remade in one style, or kept as cut from the cards;
     - whether to tell gidder and main man about the loose ends below.
3. **Loose ends the report found** (no issues filed yet):
   - #548's title says the escape is "about 1.6 times" Reed's fraction. The trail later measured about 1.3 (1.08
     to 1.54 per scan).
   - The empty-point failure (trail s05) is still in fitcore's `_poisson_step`: `k` is 0 for a spectrum with no
     counts. The reader works around it in `exafs.fitted`.
   - **Dead time.** The files' factor implies 5 to 9 ns per element; the literature gives 66 to 82 ns for this
     processor. The files record no input count rate (their "all events" field is 0). A beamline test would settle
     it: record the input rate in the macro, and take a flux series through calibrated foils.
   - **Unidentified:**
     - a second line in one set's box;
     - a peak \~184 eV above the main line;
     - a monochromator glitch at one energy;
     - the cause of one monitor drift.
   - **Not tried:**
     - FEFF amplitudes on the known compounds, after a self-absorption correction;
     - the Xspress3's resolution grades;
     - PyMca's sum peaks on whole spectra (the reader's cache cuts the spectra short).
4. **The monitor-rule explainer** (owner, 12-12: "I was overwhelmed by the data").
   - LSS_Reader2-private, `studies/monitor_rule/explainer.pdf`: 7 pages of cartoons. It names nothing private, so it
     can be published if the owner wishes.
   - The public note is `docs/notes/2026-12-12-monitor-rule-every-technique.md` (in #547).

## Next: the monitor rule for every technique (this session's task, from 2026-12-12)

The owner's answers to the explainer's questions, 12-12:
1. "doesn't matter the order, as long as complete": every technique.
2. "monc/monp should always be used too".
3. Glitch energies flagged across scans: "if possible yes, but not if too complicated to set up".
4. "level 2 as default, with global preference settable (thresholds, thresholds used)".
5. "yes, file the task. You can handle this one": the perf session does it. File the issue (lane: main man, core
   reduction), claim it, then work.

Starting points:
- **The rule now.** `lss_core/exafs.py`: `local_deviation`, `witness_drift`, `MonitorDoubt`, `MONC_LEVELS`,
  `monitor_doubt` and `_witness` (#559). Its tests are in `tests/test_exafs.py`. Nothing in the window uses the
  levels yet.
- **Checks to fold in:**
  - `lss_core/monitor.py` (the gain);
  - `lss_core/joinchecks.py` (P29: monc at slit changes);
  - `lss_core/reflectivity.py` (`MONITOR_TOLERANCE`, `monitor_change`);
  - P30 (burns per monc).
- **Preferences:** add the monitor-doubt keys to `lss_core/preferences.py` `DEFAULTS`: the level, the thresholds,
  and which tests are used.
- **Witnesses per technique** (the note's table): the scatter peak in the MCA for EXAFS, XFNTR, single spectra and
  time series; a background box on the area detector for reflectivity, GID and GISAXS; monc/monp wherever monp is
  recorded.
- **Constraints:**
  - The legacy export fixtures never change (rule 3), so the legacy reduction stays out of it.
  - A number that changes elsewhere needs an `OUTPUT_DECISIONS` row with before and after (rule 1).
  - One real-data test per technique (rule 16; private tests, on the PC runner).
  - Say so on the task's issue before changing `mainwindow.py`. The window is gui man's lane; agree the control
    there.
- **To settle in the issue:**
  - **Which witness decides.** monc/monp cannot tell a beam moving on the slits (dividing by monc is right) from
    monc misreading (wrong); the detector witness can. Proposed: the detector witness decides where it exists,
    monc/monp decides where it does not, and both are reported. That keeps the EXAFS behaviour the owner chose on
    12-09.
  - **A witness-alone test,** for a detector that falls while monc stays level: the sample or the beam moved.

## Fitbench, for the next questions

- **Where:**
  - `Dave-J-W/xrf-fitbench` (private), cloned at `/home/user/xrf-fitbench`. In a new container, attach it with
    `add_repo` (push access) and clone it.
  - Its `main` is `94833cf` (2026-12-10, `fit_elements`, #50 to #52).
  - The reader's `fitcore` pin is in `lss_core/fitcore/PINNED.md`. The owner (2026-12-03): fitbench is where every
    fit option of the reader originates.
- **The review of 2026-12-09:** see the note above.
  - Keep `fitcore`; the benchmark (about 40k lines) measured synthetic data.
  - Its engines were set up unfairly. PyMca's tails were bounded (fitbench #30); a fair PyMca setup came only at the
    trail's s57.
  - Its scatter model is the best one the trail found (s54 to s58).
- **The series fit:** `peaks.fit_series` holds the sum's centre and width, fits each point's background alone, and
  reports a centre error of 0.0 (`fitcore/peaks.py:660`).
- **Open there:** pull request #46, and issues #45, #44, #38, #37, #34, #30, #22, #21, #20, #15 and #13.
- **How fitbench is worked:**
  - It merges by REST: `gh api -X PUT …/pulls/N/merge -f merge_method=merge -f sha=<the full head sha>`. Read
    `.base.ref` first, since a stacked pull request merges into its parent. Branches cannot be deleted from here.
  - "Same numbers" checks: `scripts/same_numbers.py` (`dump` a worktree of `main` and the branch, then `compare`).
  - The fitting environment is kept apart from the reader's:

        uv venv <scratch>/fbenv --python 3.12
        uv pip install --python <scratch>/fbenv/bin/python numpy scipy matplotlib pytest pytest-xdist lmfit \
            xraylib PyMca5 scikit-beam xraylarch "six>=1.16"

    Run it with `PYTHONWARNINGS=ignore`.

## How this session works

- **Commits** are small and staged by name. Merge `origin/main` before every push, and push before a turn ends: a
  stop hook checks.
- **Pull requests:** by REST (`gh api …/pulls`; `gh pr` and GraphQL are refused). A push to an open pull request's
  branch restarts its CI.
  - Before pushing more, check whether the pull request has merged: work pushed after a merge needs a new pull
    request.
- **LSS_Reader2-private** is cloned at `/home/user/lss_reader2-private`.
  - `git fetch origin` does not move `origin/main` there: use `git fetch origin main` and `FETCH_HEAD`.
  - Commits go straight to its `main`, and its guard reads every commit.
- **Private data in this container:** it holds the private `bu` set, but not the seven-element energy scans.
  - `pytest -m private` runs here.
  - Never write a private name, file, scan number, edge, element or date into this repository, its issues or #55.
- **Real-data tests from any session:** `python tools/real_data.py --ref <branch>` in LSS_Reader2-private.
- **Step cards:** the `cardfile` skill, and `python -m lss_toolbox.trail <folder>`. Its `scripts/cardfile.py` must
  stay byte for byte `lss_toolbox/trail.py` (`tests/test_trail.py`). A merge of `main` that changes `trail.py`
  needs the copy synced.
- **LaTeX reports.**
  - TeX Live was installed in this container by apt (`texlive-latex-base`, `-recommended`, `-extra`,
    `texlive-fonts-recommended`, `texlive-science`, `texlive-pictures`, `lmodern`, `latexmk`). A new container needs
    it again.
  - If `lmodern.sty` is "not found", run `mktexlsr`.
  - PDFs reach the owner by `SendUserFile` from the scratchpad: the app cannot open the private clone.
- **Menus.** Worker restarts have twice closed a pending menu (AskUserQuestion) unanswered. After a restart, ask
  again, or put the questions in the reply.
- **The owner's preferences:**
  - decisions asked as menus, and short answers;
  - real data first, and nothing "too fancy";
  - every question and its answer recorded as a note (rule 5), with citations welcome;
  - plain figures before dense ones ("I was overwhelmed by the data").
- **Notices** go on #55 (`perf session → …:`); reports go on the task's own issue.
- **Local tests:** the files of the area changed. CI is the check of record.
- **Before and after (the reader):** `python tests/tools/bench_compare.py --before <a worktree of the old commit>`.
  To see where the time goes: `python tests/tools/speed_survey.py core|window [--profile]`.
- **Earlier work, 2026-12-03 to 12-09:**
  - the worker-process pool (#424, #426) and the SPEC reader's speed (#414);
  - Tools staleness (#436), the introspection memo (#416), and the push guard (#481);
  - rules 16 and 17 and the step-card tool (#544).

  Their notes carry those dates. The old pages of this hand-off are in `git log -p docs/HANDOFF_perf.md`.
