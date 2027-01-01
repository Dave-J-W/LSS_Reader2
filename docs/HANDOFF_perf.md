# Hand-off: perf session (updated 2026-12-31; the owner compacts this session's context, so this page carries how it works)

This page holds how the session works. Its task list is on GitHub (HANDBOOK, rule 15: "Hand-offs hold only how a
session works, not its task list"):
- the pre-reduction refactor's umbrella #929, whose state comment of 2026-12-31 13:53 UTC lists every stage, what is
  merged and the owner's open decisions;
- #947, stage 5's follow-ups;
- #935, stage 3's pixel errors;
- the notices on #55.

The pages of 2026-12-12 and before are in `git log -p docs/HANDOFF_perf.md`.

## State and to-dos (2027-01-01, 19:15 UTC: stopped for lack of usage)

**Merged today** (no number in any data file moved in any of them):
- **#961, the black-box audit:**
  - labels follow the badges (#963);
  - settings reach what they say (#964);
  - hidden settings made visible (#966);
  - the sidecar says how a run was made (#967);
  - provenance for backgrounds, tracks and saved results (#968).
- **#960 item 5, the experiments' own formulas:**
  - line cuts, GIXOS, GISAXS, Reflectivity (#970);
  - EXAFS and Fluorescence (#971);
  - GID (#972).

  Invariants I61–I77 and I80–I85 are in `docs/physics_notes.md`. The `derivation-and-provenance` skill says how
  it all fits.

**To do, in order:**
1. **Branch `claude/perf-progress-threads-2` (head 1f6e19f5): three commits from the last formula agent, pushed
   but not reviewed and without a pull request.**
   - What they hold:
     - GID's calibrated distance in `Provenance.results` (version 4; #969 item 24);
     - Alignment's formulas;
     - the Dynamics and burn tests' formulas.
   - Their base is 78cc8713, with attribution lines, and the push guard passed.
   - To do:
     - Review them.
     - Run `tests/test_derivation.py`, `tests/test_provenance.py`, the rule-scanning tests (`merge-to-main` skill)
       and GID's tests.
     - Add the findings of `docs/notes/2027-01-01-last-formulas.md` to #969.
     - Open the pull request and merge on green.
2. **The timeline's formulas** (Spans and steps; Height-scan fits; Dose by spot): the last experiment still
   "formula to come". Then make the tests require every experiment in `DONE`, and report #960 item 5 done.
3. **#969, where the code differs from its words (24 items).**
   - Wording fixes any session can make: items 2 (P12's "slit − 2"), 7–10 and 15–20.
   - A label fix like #963's: item 21 (`level_map`'s "per monitor count").
   - The owner's decisions:
     - the misfit scalings (items 1 and 22, with #799);
     - the background offset 9.5 % short (item 3: legacy code, numbers move);
     - errors not carried or not standard (items 4, 5, 6, 11);
     - the statistic a fit really uses (items 12–14);
     - GID's map variance FF·n (item 23, with #935).
4. **The owner's open decisions:**
   - #961:
     - should the Raw data frames follow the badges?
     - the classic GID page;
     - which experiments take the monitor rule;
     - what the flat field's default follows;
     - where the interim "Experiment options" live;
   - #935: pixel errors;
   - the derivation's GUI, which the owner said will need brainstorming.
5. **Provenance left, each said in its pull request:**
   - a script's own `result.provenance` lacks `error_model` and `monitor_rule`; File › Export… adds them;
   - EXAFS's monitor rule gives notes, not each point left out;
   - the Dynamics pages' error model and monitor rule, and the burn tests' recipes, are not recorded;
   - the old GUI's Export all writes no sidecar;
   - `$LSS_READER_STEP_ERROR` has no control.
6. **Flaky tests, open:** #926 and #965, both timing tests in the old GUI's MCA window.

## The session

- **A floater.** It is a cloud session with no lane (owner, 2026-12-03, `docs/notes/2026-12-03-three-lanes.md`).
  - It takes only tasks that are not `claimed`, and claims each first: labels `claimed` and `lane:perf`, and a comment.
  - It comes in by pull request.
  - The owner gave it the pre-reduction refactor: #929 and its stages, #933 to #938.
- **Branches:**
  - `claude/perf-progress-threads`, in the clone at `/home/user/lss_reader2`;
  - `claude/perf-progress-threads-2`, in a worktree in the scratchpad.

  Each has one pull request in flight at most. Work waiting for a free branch waits on a local branch in a scratch
  worktree, never pushed.
- **Merging:** by REST, pinned to the head CI passed (`merge-to-main`, step 5). Then the branch is fast-forwarded to
  main and pushed. AGENTS.md says main man merges this session's pull requests. On 2026-12-31 the session merged the
  refactor's own (#940 to #955), carrying out the owner's request to implement it.
- **An architectural view** (the owner, 2026-12-13): every to-do becomes a task issue with its lane, and a map issue
  links them. The session keeps the map current; #929 is the refactor's map.
- **Subagents** (encouraged by the owner, 2026-12-31) took the large self-contained pieces, each in its own worktree
  (`.claude/worktrees/agent-*`):
  - stage 3's region-first division;
  - stage 5's no-stale tests and fresh keys;
  - provenance.

  The session reviewed and tested their commits and merged them into its branch before the pull request.

## Rules this work runs under

- **Decisions become options** (the owner, 2026-12-31).
  - One that applies across a data type goes in that type's tab of Monitors and detectors (`expgui/normdialog.py`,
    `expgui/divide.py`). Otherwise it goes with its reduction or experiment.
  - The default is the decided behaviour; off is the old one.
  - Each gets its before and after in `docs/OUTPUT_DECISIONS.md`.
- **Adding a pre-reduction option** touches:
  - its field in its section of `lss_core/prereduce.PreReduction`, and `call_kw` and `describe()`;
  - the dialog's tab;
  - `divide.DEFAULT`, `apply` and `NORM_KEYS`;
  - `tests/test_prereduce_no_stale.py`: a case for every cache key it reaches (the stage-5 note,
    `docs/notes/2026-12-31-prereduce-stage-5-design.md`).
- **A default turned on in a page, not in the core:**
  - `GIDParams` keeps the GID distance options off, so a script, or a recipe saved before, remakes as it did;
  - the page's recipes name them while they are on.
- **The refactor's tolerance:** bit for bit, relaxed to 1e-12 for #929 only.
- **Documentation-only pull requests** run only the tests that read the documents (`change_tier.py`; the owner,
  12-27). Dated notes run none.

## CI and local tests

- **CI** (`.github/workflows/tests.yml`):
  - jobs `changes`, `quick 1/4` to `4/4`, `docs` and `card`, then `quick`; about 25 min;
  - a push cancels the run before it;
  - `gh pr checks` is refused: watch the head's check runs with a background until-loop on
    `gh api repos/Dave-J-W/LSS_Reader2/commits/$sha/check-runs`.
- **`tests/quick_durations.json`** balances CI's four parts. It must name at least 90 % of the test modules
  (`test_test_infrastructure`). After adding test modules, measure it again from a green run (`docs/TESTING.md`):
  1. download the four `quick-junit-*` artifacts with `gh api …/actions/artifacts/<id>/zip` into a new directory;
  2. extract them with Python's `zipfile`;
  3. run `python tests/tools/quick_durations.py <dir>`.
- **Ledger and manual-notes conflicts.** Two pull requests in flight together conflict on rows appended to the end of
  `docs/OUTPUT_DECISIONS.md`'s before-and-after table, and on `docs/MANUAL_NOTES.md` entries. Keep both, main's
  first. Then check that `git diff origin/main -- docs/OUTPUT_DECISIONS.md | grep -c '^+|'` is the pull request's
  own row count.
- **Local runs:**
  - the files of what changed;
  - `-n 3` at most: heavier runs fail GUI tests under load;
  - `-n 0` to reproduce an order-dependent failure in one process;
  - a run rewrites `docs/timings.md`: `git checkout -- docs/timings.md` after it, and never commit it.
- **Three tests fail in this container on a clean main and pass on CI:** `test_expgui_fluo_exafs_bar`'s two drag
  tests, and `test_expgui_refl_strip::test_a_click_on_a_point_picks_it_after_the_margin_moved`.
- **Order leaks met:**
  - a QTest click with Ctrl or Shift held leaves the modifier on for the rest of the process: release it with
    `QTest.keyRelease`;
  - the old window's run median posts its message from a thread: wait for `refRunTask` before reading messages
    (`tests/test_guards_reflectivity.py`).
- **Speed, before and after:** `python tests/tools/bench_compare.py --before <a worktree of the old commit>`. To see
  where the time goes: `python tests/tools/speed_survey.py core|window [--profile]`.

## The container

- **The shell:**
  - `rm` with a variable in its path is refused by a safety check: use literal paths or `"${D:?}"`;
  - extract downloads with Python's `zipfile` into a new directory, and run Python on them with `-I`.
- **LSS_Reader2-private** is cloned at `/home/user/LSS_Reader2-private`.
  - `git fetch origin` does not move `origin/main` there: use `git fetch origin main` and `FETCH_HEAD`.
  - Commits go straight to its `main`, and its guard reads every commit.
- **Private data.** On 2026-12-31 this container's `sample_data/` held `NX_school` and `pilatus1m_released` only.
  - Studies on private data run on the owner's PC: `python tools/real_data.py --ref <branch> -k …` in
    LSS_Reader2-private, then `real_data.job_log(job)`.
  - The log can name private paths: read it, never copy it out.
  - Never write a private name, file, scan number, edge, element or date into this repository, its issues or #55.
- **TeX Live** is in this container (`latexmk`, `pdflatex`).
  - A new container needs it again by apt: `texlive-latex-base`, `-recommended`, `-extra`,
    `texlive-fonts-recommended`, `texlive-science`, `texlive-pictures`, `lmodern`, `latexmk`.
  - If `lmodern.sty` is "not found", run `mktexlsr`.
  - PDFs reach the owner by `SendUserFile` from the scratchpad.
- **Step cards:** the `cardfile` skill, and `python -m lss_toolbox.trail <folder>`.
  - Its `scripts/cardfile.py` stays byte for byte `lss_toolbox/trail.py` (`tests/test_trail.py`).
  - A card adopted from synthetic data needs a real card on its path first ("real first").
- **xrf-fitbench** (private). Since 2026-12-15 the fit code and its studies are mastered in the reader
  (`lss_core/fitcore/`, `fitstudies/`, #648), and fitbench installs the reader at a pinned commit. To work there:
  - attach it with `add_repo` (push);
  - merge by REST, reading `.base.ref` first, since a stacked pull request merges into its parent;
  - check "same numbers" with `scripts/same_numbers.py`;
  - use its own environment (`uv venv`, with lmfit, xraylib, PyMca5, scikit-beam and xraylarch), run with
    `PYTHONWARNINGS=ignore`.

## The owner

- Decisions as buttons or a short menu, and short answers. Asked for a paragraph per open decision, give one each.
- Real data first, and nothing "too fancy".
- Every question and its answer recorded (rule 5); citations welcome.
- Plain figures before dense ones ("I was overwhelmed by the data").
- Worker restarts have twice closed a pending menu unanswered. After a restart, ask again, or put the questions in the
  reply.
- Notices go on #55 (`perf session → …:`); reports go on the task's own issue.
