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

## The monitor rule for every technique (#601): built 2026-12-12

Done on #547's branch: `lss_core/monitordoubt.py`, EXAFS ported, `monitor_doubt=` on the other reductions, the
Preferences group, the records (`OUTPUT_DECISIONS` 2026-12-12, C138, the note
`docs/notes/2026-12-12-monitor-doubt-every-technique.md`) and the private trail `studies/monitor_rule/trail/`. What is
left, and for whom, is on #601: the window and the Experiment layout to pass the preference (gui man); a detector
witness for GID; a better one for reflectivity near the critical edge. #602 (gidder): #559's drift on the wider set.

How it was measured, for the next such task: the private files in the cloud container (`sample_data/bu`, `private`)
hold no beam-on energy scans; the EXAFS numbers came from the PC runner, a private test that reports its counts in a
warning (`tools/real_data.py --ref <branch> -k ...`, then `real_data.job_log(job)` to read them). The log can name
private paths: read it, never copy it out.

## Fitbench, for the next questions

- **Where:**
  - `Dave-J-W/xrf-fitbench` (private), cloned at `/home/user/xrf-fitbench`. In a new container, attach it with
    `add_repo` (push access) and clone it.
  - Its `main` is `94833cf` (2026-12-10, `fit_elements`, #50 to #52).
  - Since 2026-12-15 the fit code and its studies are mastered in the reader (`lss_core/fitcore/`, `fitstudies/`;
    #648), and xrf-fitbench installs the reader at a pinned commit. Until then fitbench was where every fit option of
    the reader originated (owner, 2026-12-03).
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

- **An architectural view** (the owner, 2026-12-13: "keep a more architectural view of the proceedings, so write up
  all the to-dos as task issues"). Every to-do becomes a task issue of its own, with its lane, and a map issue links
  them (#610, the map of the #531 report's final version; #633, the fitting architecture). The session builds less
  itself and keeps the map current.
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
