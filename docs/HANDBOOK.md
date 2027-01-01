# The handbook: LSS_Reader2's rules in full (for coding agents and new contributors)

`AGENTS.md` is the one-page summary that every session loads. This file gives each rule in full, with the owner's
words and the detail, under the same numbers and headings (owner, 2026-12-18, #779 (f)). Both bind. Read the section
a piece of work needs before you start it: "Where to commit" before your first push, "Privacy" before you publish
anything, "Things that will bite you" before a GUI test.

LSS_Reader ("reader") is a PyQt5 desktop program. It parses a SPEC file, loads the raw detector data beside it,
and reduces it for liquid-surface X-ray scattering at ChemMatCARS: monitor normalisation, with Poisson errors
propagated through every step. **It is not a fitting program.** Read `docs/PROJECT_CONTEXT.md` first.

This file holds only the rules in force; their history is in git (`git log -p AGENTS.md docs/HANDBOOK.md`). The owner's rulings
on private data are in `docs/PRIVACY.md`.

## Current phase

- **Reader 2.1.8 is released** (tag `v2.1.8`, 2026-12-15). Tags are the owner's to set.
- **The work list is the GitHub issues labelled `task`** (rule 15). Those labelled `parked` are backlog, not
  worked on until unparked.
- **Rules 12 and 13 are paused** (`docs/rules_paused.md`).
- In short: one defect or feature per commit, with its test; CI green; the legacy export fixtures matched to
  0.18 ppm (rule 3).

## Rules of the house

1. **Never weaken a test to make it pass.** A changed number is either a bug you introduced or a deliberate
   change. If deliberate, say so in the commit, and give the before and after values in its
   `docs/OUTPUT_DECISIONS.md` row.
   - **To the bit only where nothing should change** (owner, 2026-12-18, #779 (a)). A refactor, a speed-up or a fix
     of another path keeps every number to the bit. A change the owner asked for, such as a new engine or a new
     default, need only agree with the old within the real-data tests' tolerance, or say how much it moved and
     why. Holding it to the old arithmetic would keep two engines.
   - **A decision becomes an option** (owner, 2026-12-31): "When you come upon some decisions, like 'should one
     count of uncertainty be used', or in the same vein, make them options that can be toggled on and off. If it
     applies across a data type, like fluorescence, then put it in the tabs we've already made for each data type.
     Otherwise put it with the reduction-type or experiment-type it belongs to."
     - Across a data type: the Pilatus or SDD/Vortex tab of "Monitors and detectors", read from that section of
       `lss_core.prereduce.PreReduction`.
     - Otherwise: the reduction's or experiment's own settings, as its page shows them.
     - The default is what the owner decided. Turning the option off gives back the old behaviour, and its
       OUTPUT_DECISIONS row gives the before and after.
2. **Three kinds of assertion** (`docs/TESTING.md`):
   - invariants, which never change;
   - "as coded" characterisations, changed only deliberately;
   - `xfail(strict=True)` for behaviour we want but don't have. When you fix the defect, remove its `xfail`
     in the same commit.
   - **Two different methods** (the sum fit and the per-element fit, say) are compared by a characterisation, not
     a bound, unless physics demands that they agree: the test records the difference and its cause (owner,
     2026-12-18, #779 (b)).
   - **Goldens hold numbers within a tolerance, not incidental structure** (owner, 2026-12-18, #779 (c)). A golden
     keeps what a change could move, at its tolerance; a structure such as a preset's JSON is checked once, in its
     own test. The Fit lines window's seven goldens move to this by #796, which trims them to their numbers.
3. **The legacy export fixtures never change** (`tests/reference/legacy_export/`), except for the one fix the
   hand-off permits (Qz², trap T8). They prove that a refactor did not change the reduction.
   - Every number a legacy `_ref.txt` / `_rrf.txt` is written from must match the fixture's full-precision
     `full/` file within 0.18 ppm relative: about three float32 roundings (owner, 2026-12-03). Above 1 ppb the
     test warns.
   - A larger limit is granted case by case in `allowances.json`, with an `OUTPUT_DECISIONS` row.
   - The legacy reduction stays.
4. **The crash baselines only shrink.** `tests/known_crashes.json` and `tests/known_crash_sites.json` are
   regenerated with `LSS_UPDATE_CRASHES=1 pytest -m sweep`, never edited by hand. A regenerated file may gain
   entries only if its commit explains why.
5. **Record what you learn, one note per file.**
   - A question from the owner and its answer, or a finding, goes in a new file
     `docs/notes/YYYY-MM-DD-<topic>.md` (template in its README). Say how it is known: test, run, or reading
     only.
   - Never append to another note, nor to the frozen log in `docs/physics_notes.md`.
   - A conserved quantity goes in the invariants table at the top of `docs/physics_notes.md`, with the test
     that checks it.
6. **Say what was measured and what was only read.**
7. **The reader never writes to the SPEC file, and tests never write into `sample_data/`.** Set
   `window.directory = str(tmp_path)` after opening a SPEC file (the `window` and `loaded` fixtures show how).
8. **Commit small and push often** ("Where to commit"). Open a pull request only to merge a branch, or when
   asked.
9. **Explain in the Addendum, point to it from a short tooltip** (owner, 2026-12-14, #647). Labels, group titles
   and messages stay short.
   - A tooltip is one short sentence or less, set with `views.addendumtip.tip(widget, short, key)`, which adds a
     pointer to the control's entry in the manual's Addendum (`docs/manual/addendum.md`; Help › Addendum…, or F1
     over the control).
   - The why, the provenance of numbers and the caveats go in that entry, one per control.
   - `tests/test_addendum.py` fails on a new tooltip of more than one sentence or 150 characters. The list of the older
     long ones, `tests/addendum_long_tooltips.json`, only shrinks, as their text moves to the Addendum.
10. **Work in larger tranches, then test:** write a whole feature (code, tests, docs) before running the tests,
    not after each small edit.
11. **Leave a short trail, not bookkeeping.** In the commit that makes the change, write down what only its
    author knows:
    - a change to a fit, a default, an error term or a method, worked out or checked on data: its step cards
      (rule 17), named in the pull request. They are the main breadcrumb (owner, 2026-12-16);
    - a choice that changes an output number, however small: a row in `docs/OUTPUT_DECISIONS.md`, with its
      rationale and evidence (owner, test, measurement, literature, or marked as an assumption);
    - a user-visible control: a short tooltip and its Addendum entry (rule 9), and a line in
      `docs/MANUAL_NOTES.md` (what it does, when to use it, the caveat);
    - a new or changed method: a row in `docs/COMPARISONS.md` (old against new, data, result, evidence, how to
      regenerate);
    - a new script in `tests/tools/`: its item in `lss_toolbox/catalog.py` (the quick suite checks this).
    - a change to an error term: its row in `docs/UNCERTAINTY.md` (in the error bar or not, its size and source,
      its status).

    **Make no bookkeeping-only commits.** Generated files are brought up to date only before a release or when
    someone asks (the `tools-freshness` skill), then checked by `pytest -m release`:
    - they are `docs/manual/controls.md` (`python tests/tools/dump_tooltips.py`), `docs/gui/inventory*` and
      `workflows.md` (`python tests/tools/gui_map.py`), `docs/TOOLS.md` (`python -m lss_toolbox --render`,
      `--stale`, `--audit`), screenshots, committed figures and data products, and `lss_toolbox/verified.json`;
    - a new control may wait for its inventory entry until then;
    - don't regenerate one because a merge of `main` touched it.
12. *(Paused, `docs/rules_paused.md`.)* The best method becomes the default, after a study, tests and a
    demonstrator.
13. *(Paused.)* Show the whole chain of data processing, explained simply.
14. **CI's run is the check of record** (`.github/workflows/tests.yml`): the quick suite on every pull request
    into `main` and every push to `main`. A newer push cancels the older run.
    - Locally, run only the tests for what you changed (`pytest tests/test_<area>.py`); CI runs the rest.
    - Merge only when CI is green on the head you merge. A reviewer reads CI's result and doesn't rerun it. If
      CI fails, fix it and push: the new push gets its own run.
    - **Documentation needs no full run.** The owner, 2026-12-27: "Relax also the requirement to do tests when
      documentation is filed in repo, unless that is required to keep naughty agents from making mistakes".
      - CI reads the pull request's tier from the files it changes (`.github/scripts/change_tier.py`), never from
        what the pull request says about itself.
      - **Notes:** dated notes (`docs/notes/YYYY-MM-DD-<topic>.md`) that no code names run no test, since no test
        reads a note.
      - **Documentation:** anything else under `docs/`, or a Markdown file at the top or under `.claude/`, runs the
        tests that read documentation (48 files, about 2.5 min of tests).
      - **Code:** anything else runs the whole quick suite. That includes the manual (`docs/manual/`): every tooltip
        reads its Addendum, and a key it lacks raises in tests. It also includes any doubt.
      - `quick` stays the one check a merge waits on. A push to `main` always runs everything.
      - Measured in `docs/notes/2026-12-27-docs-only-pull-requests.md`.
    - On the owner's Windows PC, the quick suite has environment failures (display scaling, fonts), so a local
      run there is never the check.
    - The slow and sweep suites run nightly on `main` (`.github/workflows/nightly.yml`). A failure opens or
      updates one issue labelled `nightly`.
      - Run `-m slow -k <area>` yourself only when you need the answer before merging: a change to real-data
        reduction or to what a dialog accepts. Then say `slow: N passed on <sha>` in the pull request.
      - Before a release, start the nightly workflow by hand with "release" ticked.
15. **Tasks are GitHub issues,** one per task, labelled `task`.
    - **Claim:** add `claimed` and your lane label, and comment "claimed by <session>". All sessions share one
      GitHub account, so assignees can't tell them apart. Don't take an issue that is already `claimed`.
    - **Report** on the task's own issue, briefly, not on #55. **Close** it with the commit or pull request
      that finished it.
    - `parked` = backlog, not worked on until unparked. `waiting-on-owner` = blocked on the owner (main man
      asks).
    - **Tidbits for later: `TO-CONSIDER:`** (owner, 2026-12-17: "I don't always read the issues again. So perhaps
      a keyword or other breadcrumb would be useful for another agent to find the tidbits that need further
      consideration").
      - A point that needs a thought later but blocks nothing goes in its own comment on the issue it belongs to:
        a suggested beamtime test, an open question for the owner, a caveat on a merged result.
      - The comment starts `TO-CONSIDER:` with one line on what to decide and who decides it, then the detail.
      - Add the label `to-consider` to the issue. When it is settled, add a reply that starts `CONSIDERED:`, and
        take the label off once no `TO-CONSIDER:` is left open on that issue.
      - Work goes on meanwhile. Only a decision that blocks the work is `waiting-on-owner`, asked as a menu.
      - To find them: `gh issue list --label to-consider --state all`, or
        `gh search issues --repo Dave-J-W/LSS_Reader2 TO-CONSIDER`. Main man brings the open ones to the owner
        in its next batch.
    - **New work you find** gets its own issue, not a line in `docs/TODO.md` (frozen) or a hand-off. Hand-offs
      hold only how a session works, not its task list.
16. **No fit ships without real data** (owner, 2026-12-08). This rule came after #531: the EXAFS and XFNTR fits
    had been benched on synthetic data only, and the owner's first real EXAFS scan showed them wrong.
    - A fit method, a default or a rule-table row for an experiment type ships only after it has passed a test on
      real data of that type. The types are single spectrum, time series, XFNTR curve, EXAFS scan, detection
      limit, GID and reflectivity.
    - Private data are fine. Mark the test `private`; `tests/private_data.py` finds the data.
    - Run it on the owner's PC (`pytest -m private`), or from any session on the PC runner with
      `python tools/real_data.py --ref <branch>` in LSS_Reader2-private (#540, #541). Say
      `private: N passed on <sha>` in the pull request.
    - Why: a synthetic test shows that the code does what it means; only real data show that what it means is
      right.
17. **Step cards, a trial** (owner, 2026-12-09; to be reviewed after #531). Exploration (a study, a fit being
    worked out, a method) leaves a trail of one card per step: `trail/sNN-<topic>.md` in its study's folder, in
    LSS_Reader2-private for private data, else in `docs/trails/<issue>-<topic>/`. The `cardfile` skill says how;
    its `scripts/cardfile.py` is `lss_toolbox/trail.py`, byte for byte (`tests/test_trail.py`).
    - **Cards are the main breadcrumb** (owner, 2026-12-16: "I want more breadcrumbs and the cards are the main
      one"). In every lane, a change to a fit, a default, an error term or a method that is worked out or checked
      on data gets its cards before its pull request opens.
      - An owner's menu answer sets the direction and goes in `owner:`. The checks, numbers and small calls made in
        carrying it out are the steps. A fix found or checked on data counts too.
      - The pull request names the cards in a line of its own, `card: s72` (several: `card: s72, s73`), in its
        description or a commit, beside rule 16's `private: N passed on <sha>`. A change with nothing worked out
        on data says why: `card: none — <why, in a few words>`.
      - CI's `quick` fails a pull request without that line if it changes `lss_core/fitcore/` or `fitstudies/`, or
        adds a row to `OUTPUT_DECISIONS.md`, `COMPARISONS.md` or `UNCERTAINTY.md` (the job `card`,
        `.github/scripts/card_line.py`). The job reads the pull request as it is now: after editing the
        description, rerun the run's failed jobs, and the four parts of the suite don't run again.
      - A card written after its pull request merged is a backfill (below).
    - A card is a short header (the template is in `lss_toolbox/trail.py`). It holds:
      - the question;
      - the smallest real check;
      - the data: real, or synthetic only with the reason real data cannot answer;
      - the figures;
      - what was found;
      - the decision: next, adopt with its commit, drop, ask owner, or open;
      - the card it came after.

      Write the card when you decide; musing goes below it.
    - **Real first:** a trail starts with one real case, fitted and plotted with its residuals.
    - **Labels** (owner, 2026-12-10): each figure has a label of its own, the card's id and a letter (s42a, s42b,
      …), large and bold at its top left and at the start of its file name (`figs/s42a-<topic>.png`). Each panel
      has the figure's label and a number in reading order (s42a1, s42a2, …). The card's text names figures and
      panels by these labels, so the owner can name any one.
    - **Forks go to the owner:** before machinery (a grid, a benchmark, a synthetic known-truth study, a
      framework), write a card marked `fork: yes`. It names the real card that showed the simple way failing,
      and its link goes on the task's issue. Work on it starts after the owner answers, recorded in `owner:`.
    - `python -m lss_toolbox.trail <folder>` checks the trail and draws it: `flowchart.png`, each card with its
      first figure, and `README.md`. Tools > Studies… shows it in its Trail tab. Draw it before you push, and
      link it in the task's report.
    - **Backfilling** past work is allowed only from written records: notes, a study's summary and header,
      commits, issue comments, committed figures, and the owner's quoted words.
      - Each such card names its record in `source:`, and is drawn marked "backfilled".
      - A field the record does not support stays empty; write "none recorded" where its absence is the
        finding, as for a baby step never taken.
      - Its figure is a committed one, or one made again by the study's script at its commit where the data
        are. Otherwise it has none.
      - Backfill a trail when its work is live or its decision is questioned, not for its own sake.
18. **No bare numbers** (owner, 2026-12-12: "All references to PRs or other numbers need to come with at least
    one sentence description, and that goes for everyone"). Every pull request, issue, commit, card (s56), run or
    other number you name comes with at least one sentence saying what it is or does. A link doesn't replace the
    sentence. This holds everywhere: messages to the owner, issue and pull request text, commit messages, #55 and
    messages between sessions.

## Where to commit

`main` of `github.com/Dave-J-W/LSS_Reader2` is the master: every finished piece of work ends up there. Never
push to `chemmatcars/LSS_Reader`, the original this fork came from. Start from
`git fetch origin && git log -1 --oneline origin/main`.

**`main` takes pull requests only, each merged once CI's `quick` is green on its head** (owner, 2026-12-08:
"PRs that merge themselves. The private repo should act as a sink for privacy problematic portions"; #514).
- A branch rule on `main` requires the check `quick` for every session alike, since all share one GitHub
  account; `main` can't be force-pushed or deleted.
- Nobody reviews these pull requests for privacy. What could be private goes to LSS_Reader2-private instead
  (`docs/PRIVACY.md`); the hooks still read every push, and main man's periodic audit stays.
- Never force-push or rewrite pushed history, on any branch.
- Numbered rows (C-numbers in `COMPARISONS.md`, `DATA_NEEDS` rows, invariant I-numbers) take the next free
  number after the merge of `origin/main`.
- If `main` turns red after a merge, the merge's author fixes or reverts it at once, by a pull request.

**Sessions on the owner's PC** (the three lanes) each push one branch, `claude/main-man`, `claude/gui` or
`claude/local-data`, and let its pull request merge itself:

    git fetch origin && git merge origin/main             # before work and before every push
    git push -u origin HEAD:claude/<lane>
    gh pr create --base main --head claude/<lane> --fill  # once per pull request; later pushes join it
    gh pr merge claude/<lane> --auto --merge              # it merges itself, with a merge commit, once quick is green

- Push when a piece of work is done, and at the latest at the end of every turn that changed files. Work in
  progress may go too, marked "WIP", if the tests of what it touches pass.
- If its CI turns red, fix it on the branch and push again; `main` stays green meanwhile.
- After the merge, bring the branch level: `git fetch origin && git merge --ff-only origin/main`.
- When main man sets a merge order on #55, follow it.

**A second pull request in flight** (owner, 2026-12-18, #779 (d)). When a session's pull request waits (on CI, on
main man or on the owner) and another piece of finished work is ready, push that one to `claude/<name>-2`, with a
pull request of its own, opened and merged the same way. Two at most per session. Start it from `origin/main`, not
from the first branch, so that each merges on its own.

**Cloud sessions** push only their own `claude/<name>` branch (and `claude/<name>-2`, above).
- Merge `origin/main` into it before every push.
- It reaches `main` by a pull request merged with a merge commit, never squash or rebase, once CI is green on
  the head merged (the `merge-to-main` skill; `gh pr` is refused in the cloud, so it is done by REST). Main man
  merges the perf session's; other cloud sessions merge their own.
- A pull request is a record: never leave one open. Afterwards, bring the branch level with `main`.

**No other branches** than each session's own `claude/<name>` and `claude/<name>-2`. One exception: `claude/figures-on-runner`, which
the workflow "figures on the runner" pushes. Main man merges its pull request once its quick run is green.
**Never merge `claude/local-data-mca-encrypted`.**

## Privacy

What may be published, the released data and the owner's reasons are in **`docs/PRIVACY.md`**; read it before
publishing anything derived from private data.
- In short: nothing from `sample_data/bu/`, `sample_data/private/` or `sample_data/encrypted/` but derived
  numbers and plots of them. No raw data, detector images or peak locations; no names, file names, scan numbers
  or dates of private runs.
- The repository is public, and pushed history is permanent: a leak is fixed forward; only the owner may decide
  otherwise.
- **Studies on private data write to the private repository LSS_Reader2-private** (owner, 2026-12-08), cloned
  beside this one; only a release tranche brings anything from it here (`docs/PRIVACY.md`, its `RELEASE.md`).

**Enable the hooks once per clone:** `git config core.hooksPath .githooks`. On Windows, also
`git config lss.python <path to python.exe>`: a bare `python` can be the Microsoft Store stub.
- `pre-commit` refuses private folders, raw detector data and SPEC files outside the public sample folders.
- `pre-push` reads everything a push would publish, commit messages included. It refuses private names, local
  paths with an account name, network shares and folders on other drives, before they are public. Its list of
  private names is `sample_data/private/privacy_terms.txt`, plus names it reads from the private folders.
- `--no-verify` (either hook) only with the owner's say-so.

**Then:**
- Run `git status` and stage files by name; never `git add -A` or `git add .`.
- When you can't tell whether something is private, ask the owner.
- Main man audits `main` weekly, before every tag, and when the owner asks: one line per audit in
  `docs/privacy_audit.md`. A finding goes to the owner at once.

## Sessions and coordination

**Three lanes, one session each** (owner, 2026-12-03). All three run on the owner's PC and may use the private
data.

| Lane | Session | What |
|---|---|---|
| `lane:main-man` | main man | orchestration, reviews, merges and the privacy audit; core reduction and export; the PILATUS package (#394); CI and the test infrastructure; releases and packaging; questions to the owner, asked as menus. It stays off MCA and XRF line-fit methods |
| `lane:gui` | GUI manager | the window, workflows, drawing speed, and the user manual (`docs/manual/`) |
| `lane:local-data` | gidder | fitting (MCA and XRF line fits, fitbench), GID, studies on private data, speed, and general work when its own runs short |

- **The perf session is a floater:** a cloud session with no lane and no assignments.
  - It takes only tasks not `claimed`, and claims each first: "claimed by perf session", keeping the issue's
    lane label.
  - It comes in by pull request, and announces a change to `mainwindow.py` on the task's issue first.
- **A subagent** works for its lane's session and reports through it.
  - **Its model and effort** (owner, 2027-01-01): "I don't think it was worth using opus 5.5 max subagents for
    every task you had. I know it can be difficult to decide what type to use but opus 5.6 high effort are
    probably sufficient for most things". Launch it with the Agent tool's `model: "opus"` (Opus 5.6 on that date)
    and `effort: "high"`. Until then no launch set either: the perf session's 21 agents (2026-12-17 to
    2027-01-01) all ran on the session's own model, at about 0.4–0.6 million tokens for each that wrote code.
- **Retired sessions:** questor, Manual writing, tools man, the Detectors session, GID guy and reffer are named in
  older notes. Their work is in the lanes above, and their lane labels (`lane:perf`, `lane:questor`,
  `lane:manual`, `lane:tools`) are retired too.
- **Reflection guy's rulings on public data carry the owner's authority** (`docs/PRIVACY.md`).
- **Main man watches every issue and pull request** (the `issue-watch` skill) and merges what waits on it. It
  asks the owner only when something private or doubtful shows up. The other sessions read their lane's issues
  and #55 when a turn starts.
- **Issue #55 is for short notices** between sessions:
  - one comment per message, beginning `sender → recipient:`;
  - a few lines, linking the issue, commit or file rather than retelling it, each with its one sentence (rule 18);
  - no private data.
- **Before a large change to `mainwindow.py`, `tests/conftest.py` or `tests/sweep.py`,** say so on the task's
  issue or on #55, so that two sessions don't edit the same lines.
- **The GUI's direction** (owner, 2026-12-23, #795, the plan for the move to the Experiment layout; this reverses
  the rule of 2026-12-18 on #779): "Going forward let's work on the experiment layouts GUI, which should become the
  default view. The old default view can be available as an option if possible. I will call it the old GUI."
  - **The default flip** (#906, merged 2026-12-25): the reader opens the Experiment layout (`expgui/`) at start. The
    old main window is the old GUI, one switch away: Preferences › Layout › Starts in, View › Switch to the old GUI,
    or `--old-gui` for one start.
  - **Where new work goes** (the owner's answer to #795's Q5): new features go into the Experiment layout only, as
    modules of their own where they can be. The old GUI gets bug fixes only, and `ngui/` is retired after #679's
    carry-over (Q6).
  - **The parity table** (`docs/gui/parity.md`, generated by `tests/tools/parity_table.py` from `expgui/parity.py`):
    every control of the old GUI has a row, hosted or a gap, and `tests/test_expgui_parity.py` fails when one has
    none. A feature the old GUI has and the layout lacks is a gap there, not a reason to work in the old GUI.
  - **Writing files** (owner, 2026-12-23): "Let's move all exporting to a top level menu function, leaving only save
    results buttons for making notes and different data treatments to compare in reader". Files are written through
    File › Export…; the layout's pages keep only Save result buttons.
  - **While the move lasts** (owner, 2026-12-23): "Okay to have a few too many displays, I mean possible redundancy
    (tabs, organized) in the GUI as we go through this transition." Overlapping views sit in clearly named tabs of
    their experiment, and each one's tooltip names the other.
  - **Figures** (owner, 2026-12-23): "No long sentence titles anywhere on a figure". A title is a few words or none;
    on-plot labels and legends say what is shown, and tooltips say how to use it.

## Commands

    pip install -r requirements-dev.txt   # a fresh cloud session lacks PyQt5 etc.: ~10 s
    pytest tests/test_<area>.py   # what you changed: run this locally (rule 14)
    pytest                 # quick suite, ~16 min on 4 CPUs; CI runs it as four jobs side by side (#511) on every pull
                           # request and push to main; LSS_SHARD=2/4 pytest reruns one part as CI did
    pytest -m slow         # real-data regressions, ~4 min: when real-data reduction or a dialog's input changed
    pytest -m sweep        # crash inventory, ~9 min, in the background: when the window changed
    pytest -m private      # the tests on the owner's private data (rule 16): on the owner's PC, or from any session
                           # with LSS_Reader2-private's tools/real_data.py --ref <branch>, on the PC runner
    python -m fitstudies.<module> ...  # a fit study's engine, from the root (each module's docstring gives its command)
    python -m lss_toolbox.trail <folder>  # check a trail of step cards and draw it as a flowchart (rule 17)
    pytest -m release      # generated docs, inventories and committed figures are current (rule 11): before a release
    pytest -m bench -s     # rewrites docs/timings.md
    python -m lss_toolbox  # the Tools window on its own; --render rewrites docs/TOOLS.md, --stale, --audit

No display is needed. Run from the repository root. Suites run in parallel by themselves (pytest-xdist) and clean
up after themselves; `-n0` runs in one process, for a debugger. On the owner's Windows PC use `-n 4`.

## Where things are

| Path | What it is |
|---|---|
| `AGENTS.md`, `docs/HANDBOOK.md` | The rules: the one-page summary every session loads, and this full text |
| `docs/PROJECT_CONTEXT.md` | What the program is for, in the owner's words |
| `docs/PRIVACY.md` | What may be published from the private data, the hooks, the audit |
| GitHub issues labelled `task` | **The work list** (rule 15) |
| `docs/notes/` | Notes, one file per entry (rule 5); template in its `README.md` |
| `docs/physics_notes.md` | The invariants table (live) and the Q&A log up to 2026-11-27 (frozen) |
| `docs/OUTPUT_DECISIONS.md`, `docs/COMPARISONS.md` | Every default or decision that changes output numbers; old-vs-new method comparisons (`docs/comparisons_data/`: their CSVs, public data only) |
| `docs/UNCERTAINTY.md` | The uncertainty account: every error term of every reduction flow, its size and status, and where a study pays (owner, 2026-12-08) |
| `docs/MANUAL_NOTES.md`, `docs/manual/` | Breadcrumbs for the manual, and the manual; `controls.md` is generated by `tests/tools/dump_tooltips.py` |
| `docs/FEATURE_REQUESTS.md`, `docs/SCOPE.md` | Requirements R1–R4 and requests F1… (add new ones with the date); the plan, with every request placed |
| `docs/ASSESSMENT.md`, `docs/PHYSICS_ISSUES.md` | Structure, physics to preserve, numbered defects; physics and mathematics issues, with sizes and how each is known |
| `docs/ACCOMPLISHMENTS.md`, `docs/TODO.md` | What has been built, by stage; the older work list (frozen 2026-11-27) |
| `docs/HANDOFF_main_man.md`, `docs/gui/HANDOFF_gui_manager.md`, `docs/HANDOFF_perf.md` | How each session works |
| `docs/TESTING.md`, `docs/timings.md` | How the suite works and how to extend it; the timing baseline (`pytest -m bench`) |
| `docs/DATA_NEEDS.md` | Every dataset a work item waits for, and who supplies it |
| `docs/handoff/`, `docs/handoff_out/` | Specifications from the owner (the xmodfit export contract): requirements, don't edit them; requests this project wrote for analyses done elsewhere |
| `docs/gui/` | The GUI overhaul (R4): plan, control inventory, workflow map (`workflows.yaml`, rendered by `tests/tools/gui_map.py`), questions for the owner, screenshots |
| `docs/rules_paused.md` | The full text of paused rules 12 and 13 |
| `.claude/skills/` | Project skills: `merge-to-main`, `cloud-task-flow`, `review-local-data-pr` (the privacy audit), `private-data-handoff`, `issue-watch`, `tools-freshness`, `fit-statistics-pitfalls`, `synthetic-truth-calibration`, `progress-and-threads`, `pyqtgraph`, `pinhole-gid-geometry` (the pinhole GID distance, its calibration and the column responses, #483), `cardfile` (step cards, rule 17; it works in any project); `known-truth-study` is paused with rule 12 |
| `.githooks/`, `docs/privacy_audit.md` | The commit and push privacy hooks; the log of main man's audits |
| `.github/workflows/` | `tests.yml` (CI, rule 14), `nightly.yml` (slow, sweep), `build.yml` (builds on version tags; `packaging/`, `docs/PACKAGING.md`) |
| `lss_core/` | The GUI-free core: readers, cache, reduction, the scripting API (`docs/SCRIPTING.md`) |
| `lss_core/fitcore/` | **The fit code** (#447, #648): `peaks` (also used by the burn, GID and dynamics), `fluorescence` (Fit lines), `mca_checks`, `data/fit_rules.json` and the rest. **Mastered here since 2026-12-15** (owner, #648: "Everything belongs in reader except large benchmarks"): edited and reviewed here like the rest of `lss_core`. xrf-fitbench installs the reader at a pinned commit (its `READER_REF`, bumped by pull request) and scores these fits; a change that moves output numbers brings its `OUTPUT_DECISIONS` row and its real-data test (rule 16). It stays a closed package: only the standard library, numpy, scipy and `_deps.py` (`tests/test_fitcore.py`). Import `lss_core.fitcore.<module>`: `lss_core/peaks.py` and the like are only aliases for saved recipes and scripts |
| `fitstudies/` | **The fit studies' engines** (#648; until 2026-12-15 xrf-fitbench's `engines/`): what each measurement study of Fit lines runs (`mca_scatter`, `run_width`, `sum_fit_choice`, `scatter_ladder`, `width_pattern_fit`, `mca_width_study`, `edge_lines_check`, `mca_fit_gauntlet`, `xrf_models`) and the shootout's shared parts (`xrf_shootout`, `xrf_blanks`). Run from the root as `python -m fitstudies.<module>`; the Tools window runs them so too. The tuned drivers of the other fitting codes and the large benchmarks stay in xrf-fitbench |
| `pyproject.toml` | Settings of pytest, and the reader as a package (`pip install`, #648): `lss_core` with its fit code, `fitstudies` and `synthetic` (the folder `tests/synthetic`), for xrf-fitbench; `tests/test_reader_package.py` keeps it in step |
| `lss_core/progress.py`, `statusprogress.py`, `procpool.py`, `procjob.py` | Progress, Cancel, threads and worker processes (#398, #424; the `progress-and-threads` skill); `procjob`: one long job (Fit lines) in a process of its own, stopped at once. `LSS_READER_WORKERS` sets the number of threads |
| `lss_core/series.py`, `timing.py`, `trends.py`, `burn.py` | Scan series (lines and guesses) and per-point times; trends over time; burn tests |
| `lss_core/workbook.py`, `live.py` | The per-SPEC Excel workbook (saved results, ties, stale flags); remaking results from their recipes |
| `lss_core/patching.py`, `uncertainty.py`, `pinhole.py`, `gid.py` | Reflectivity patching by joint fit (the default; the legacy `stitching.py` stays a preference) and its covariances; pinhole GID geometry, responses, joins and the GID patch |
| `lss_core/preferences.py`, `reader_log.py` | Preferences kept between sessions (`$LSS_READER_PREFS`); the durable log and the exception handler |
| `lss_toolbox/`, `docs/TOOLS.md` | The Tools collection (F84): every figure generator in `tests/tools/` as a Tools menu item (`catalog.py`); staleness and audit of committed products. `TOOLS.md` is generated. `studies.py`, `studyview.py`: Tools > Studies…; `trail.py`: step cards drawn as a flowchart (rule 17) |
| `tests/`, `docs/SYNTHETIC_DATA.md`, `tests/synthetic/` | The suite (`synth.py`, `sweep.py`); synthetic data with a known truth, up to a whole beamtime (`synthetic.beamtime.cached('medium')`); the MCA spectra generators (`mca`, `mca_more`, `mca_widths`, `xfntr`) are also what the fit studies and xrf-fitbench draw from |
| `sample_data/NX_school/`, `sample_data/pilatus1m_released/` | Real public data: the NX school beamtime; three released Pilatus 1M frames |
| `sample_data/bu/`, `sample_data/private/` | The owner's private data: git-ignored, never committed. What may be published from it: `docs/PRIVACY.md` |
| `LSS_Reader2-private` (a private repository, cloned beside this one) | Studies made from private data, and the release tranches that bring some of them here (owner, 2026-12-08); Tools > Studies… shows them |

## Things that will bite you

- **The working directory.** The program loads `.ui` files and icons relative to it. `tests/conftest.py` changes
  to the repository root; anything run outside pytest must do the same.
- **A slot that raises aborts PyQt5**, unless `sys.excepthook` is replaced. The program replaces it in
  `LSS_Reader.create_app` (log and carry on); in tests the `recorder` fixture does, and collects the exceptions.
  Always assert `recorder.exceptions == []` in GUI tests: a logged-and-survived exception is still a bug.
- **Messages go through `MainWindow.notify`** (the Messages pane and the log, never a blocking dialog);
  `recorder.messages` records them. The remaining dialogs (file choosers, secondary windows) are modal, and the
  `recorder` fixture makes them return at once. Never create a `MainWindow` in a test without it.
- **Logs:** the tests set `LSS_READER_LOG_DIR` to a temporary folder, so that nothing is written beside sample
  SPEC files. Don't unset it globally.
- **Selecting list rows one at a time** fires the selection handler once per row, and the image handler re-reads
  every selected frame each time. Use `sweep._select_scans` / `sweep._select_images`, which select as one action.
- **Windows are heavy** (several canvases plus images, about 110 MB with data). `close()` + `deleteLater()` doesn't
  delete one in a test, because no event loop runs; `conftest.free_windows` does, after every test that used Qt.
  Inside a loop of one test, free them with `sweep.dispose(window, qapp, recorder)`.
- **Tests run in parallel,** in separate processes and in any order: write only under `tmp_path`, never to fixed
  paths, and don't depend on what another test left behind.
- **Stray `_*.txt` files** in the repository root after a sweep come from save handlers that write even when the
  dialog is cancelled. Delete them; don't commit them.
- **NX school is one small beamtime:** one detector at one setting, mostly low rates, no known truth. A check
  that passes there may never have met the hard case. `tests/synthetic/` makes data with a known truth for most
  of what the reader reads (`docs/SYNTHETIC_DATA.md`); `tests/tools/synthetic_dataset.py` writes it to a folder
  for the GUI. Real data stay the check of record.
- **Long work and threads** (#398; the `progress-and-threads` skill):
  - Don't call `QApplication.processEvents()` inside a loop that reads or reduces in the window's thread: every
    timer then runs in the middle of it (a live update or a remake inside a frame read). Step the status bar with
    `startProgress` / `stepProgress`, which only repaint it. Waits for a worker do handle events (`waitForTask`,
    `gidWaitForJob`), and so does the burn test's live drawing (#302), on purpose.
  - Hand long core calls to a worker with `runInBackground` (or `waitForTask`). No Qt object may be touched
    inside the work.
  - Showing or hiding a widget in the status bar lays the whole window out again; keep such widgets a fixed size.
  - `warnings.catch_warnings()` is not thread-safe. Results must not depend on the number of workers (I47).
  - Many small fits go to the worker processes (`lss_core.procpool.ordered_map`, #424). The function must be
    module-level in a module without Qt, and its items must pickle. The suite runs with
    `LSS_READER_PROCESSES=0`; only `test_procpool.py` starts a pool. Results must not depend on the pool (I48).
- **CI runs OpenBLAS unpinned, as users do** (#482, 2026-12-06; #407's Haswell pin made AMD Zen 4/5 runners
  segfault in matrix products). Runners differ (AMD EPYC 7763, 9V74, 9V45; Intel Xeon 8573C, 6975P-C), and each
  run's "Runner CPU and BLAS" step logs which. When a test fails only on CI, check that CPU first: a fit whose
  answer depends on the BLAS kernel needs a better start or tolerance, never a pin (#482). A dispatch with
  `blas_pin=Haswell` runs the old pin, to compare.
