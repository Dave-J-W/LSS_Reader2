# The split: fitbench out of LSS_Reader2, into its own repository

Phase 7, task 1 (`docs/superpowers/plans/2026-12-01-fitbench-phase7-split.md`). These files make the new
repository from LSS_Reader2 with its history. Nothing here is run in a worktree, and nothing is pushed by it.

The split was made from `split/` at the root (commit `b285207`); the folder moved to `fitbench/split/` afterwards
(#324). It now lies inside the `fitbench/` closure of `paths.txt`, so a rerun from a later commit would carry it
into the new repository, where the rewrite would treat it as bench code (not tried): delete `fitbench/split/`
from the extracted clone before step 3.

| file | what it is |
|---|---|
| `paths.txt` | the closure, for `git filter-repo --paths-from-file`: what is kept (old names), then the renames |
| `rewrite.py` | the import and path rewrite, run once after the extraction; one commit |
| `pyproject.toml`, `README_repo.md` | the new repository's `pyproject.toml` and `README.md` (copied by `rewrite.py`) |
| `conftest.py` | the new `tests/conftest.py` (the reader's Qt fixtures stay behind) |
| `PINNED.md` | the template of `reader_core/PINNED.md`: the LSS_Reader2 commit and each pinned file's git blob |
| `sync_reader_core.py` | becomes `scripts/sync_reader_core.py`: refreshes `reader_core/` from an LSS_Reader2 checkout |
| `test_reader_core_pin.py` | becomes `tests/test_reader_core_pin.py`: the copy is unchanged unless synced |

## The layout

| new | from LSS_Reader2 |
|---|---|
| `fitbench/` | `fitbench/` |
| `engines/` | `tests/tools/xrf_*.py`, `mca_scatter.py`, `mca_fit_gauntlet.py` |
| `synthetic/` | `tests/synthetic/{__init__,mca,mca_more,xfntr,xrr}.py` and `data/`, `tests/synth.py` |
| `reader_core/` | `lss_core/{__init__,absorbers,errors,fluorescence,peaks,xrf_conditions}.py`, `lss_core/data/fit_rules.json` (pinned) |
| `data/mca_scatter/` | `tests/reference/mca_scatter/` (the clean real blanks) |
| `docs/` | the study folders the runs read and write (`docs/studies/{fitbench,xrf_shootout,xrf_models,mca_scatter,mca_fit}`, `docs/comparisons_data/mca_fit_gauntlet`), the spec, the fitbench plans (the backlog among them), the fitbench notes and two notes the code names, `docs/fitbench/`, `docs/SYNTHETIC_DATA.md` |
| `tests/` | `tests/test_fitbench*.py`, `tests/test_xrf_*.py` (not `test_xrf_pymca`, `test_xrf_lines`), `tests/test_mca_scatter.py` |
| `scripts/` | new: `sync_reader_core.py` |

The study results keep their paths under `docs/studies/`: they are the record, and their pages link to their
figures by relative paths.

## The procedure

You need: a clone of LSS_Reader2 at the commit to split (the latest fitbench branch tip), Python 3.11+, and
`git-filter-repo`, downloaded, never installed into an environment:

    pip download --no-deps git-filter-repo -d <scratch>/dl
    python -I -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" \
        <scratch>/dl/git_filter_repo-*.whl <scratch>/gfr

1. **A fresh single-branch clone** (filter-repo refuses a used clone, and every ref it sees is rewritten, so
   only the one branch is cloned):

       git clone --no-local --single-branch --no-tags --branch <branch> <LSS_Reader2 clone> <scratch>/xrf-fitbench
       cd <scratch>/xrf-fitbench
       git rev-parse HEAD            # the LSS_Reader2 commit: <SHA>

2. **The extraction** (seconds; it also removes the `origin` remote):

       python -I <scratch>/gfr/git_filter_repo.py --paths-from-file <this folder>/paths.txt

3. **The rewrite**, one commit (it stops, naming the site, if a hand edit no longer matches):

       python <this folder>/rewrite.py . --lss <LSS_Reader2 clone> --lss-rev <SHA>
       git branch -m main

   It prints a count per rule. The commit takes the committer identity of the last extracted commit (it refuses
   one that is not a `users.noreply.github.com` address), never this machine's git identity.

4. **The checks**:

       pytest tests -q -n 4                     # numpy and scipy only: the engine tests skip
       python -m engines.xrf_tune --out <scratch>/out --stage tune --conditions smooth \
           --libraries xeray,pymca --tune-replicates 2       # in the fitting environment
       python <scan_tree.py> HEAD .             # and on every commit: git rev-list --all

5. **Then task 2**: the identity check on every commit, the push to `Dave-J-W/xrf-fitbench`, and the LSS_Reader2
   commit recorded (it is already in `reader_core/PINNED.md` and in the rewrite commit's message).

The same inputs give the same tree: two runs from one commit gave one tree id.

## What the rewrite does

- **Imports** in `fitbench/`, `engines/`, `synthetic/`, `tests/` (never in `reader_core/`):
  - `import xrf_shootout as xs` becomes `from engines import xrf_shootout as xs`;
  - `from lss_core import ...` becomes `from reader_core import ...`;
  - `import synth` in `synthetic/xfntr.py` becomes `from . import synth`.
- **`sys.path` insertions** of the repository's own folders are removed: loops, `if ... not in sys.path`, single
  lines, and a test's `monkeypatch.syspath_prepend`. A private bundle's own loader (`sys.path.insert(0, folder)`)
  stays. The packages are then found from the root:
  - by pytest (`pythonpath = ["."]`);
  - by `pip install -e .`;
  - by `python -m engines.<tool>`;
  - by the runner, which puts the root on `PYTHONPATH` for the tools it starts.
- **Paths**:
  - `tests/tools/` becomes `engines/`, `tests/synthetic` becomes `synthetic`, `tests/synth.py` becomes
    `synthetic/synth.py`, `tests/reference/mca_scatter` becomes `data/mca_scatter`, and `lss_core` becomes
    `reader_core`, also in their `os.path.join` and `Path /` forms;
  - the tools' roots computed from their own file are one folder shallower;
  - `fitbench.runner.IMPORT_ROOTS` is the root alone; `MODULE_DATA` is `synthetic/data`.
  - The same path words are rewritten in the committed results and pages under `docs/studies/` and
    `docs/comparisons_data/`. The spec, plans and notes are left as written: they describe LSS_Reader2.
- **Commit ids**: the LSS_Reader2 commits named in the code and the record become the new history's ids, by
  filter-repo's commit-map. These are a run's `changed_since` and a baseline's commit (32 tokens at
  `2e65c5b`). Without this a test skips, and the runner cannot order its baselines.
- **Hand edits** (`EDITS` in `rewrite.py`), each required to match:
  - the module names the code looks up by string (`engines.xrf_tune`, `engines.xrf_template_source`);
  - the test that reads the tools' import graph, which now sees `from engines import x`;
  - the blanks' folder in `test_mca_scatter.py`;
  - Pillow, imported only if present (only the older writers' image functions need it).
- **New files**:
  - `engines/__init__.py`, `.gitignore` (`.fitbench_cache/`, `sample_data/`);
  - the templates here;
  - `reader_core/PINNED.md`, written by the sync script from `--lss-rev`.
- **A last check**: no `tests/tools`, `lss_core` or root `sys.path` insertion is left in the code, and no file
  holds this machine's home folder, the repository's path or the interpreter's.

## The pin

- `reader_core/PINNED.md` names the LSS_Reader2 commit and, per file, the git blob id: the id LSS_Reader2 has for
  that file at that commit, so `git rev-parse <commit>:lss_core/<file>` can confirm it.
- `tests/test_reader_core_pin.py` fails:
  - when a file differs from its blob;
  - when a file is here that is not listed;
  - when a pinned module imports, at its top, a module that is not pinned.
- To change a pinned file: change it in LSS_Reader2, then run
  `python scripts/sync_reader_core.py <LSS_Reader2 checkout> [--rev <commit>]`. It copies from the commit with
  `git show`, never from a dirty working tree, and rewrites the page. `--check` lists what differs;
  `--add lss_core/<file>` pins one more file.

## What stays behind, on purpose

| left out | why |
|---|---|
| the rest of `lss_core/` (31 modules), the GUI, `lss_toolbox/` | the bench does not import them. `fluorescence.py` imports `.experiment` lazily, which pulls in most of `lss_core`, but only when no line energy is given; the bench always gives one (see below) |
| `tests/conftest.py` | the reader's Qt fixtures; the bench gets its own |
| `test_xrf_pymca.py`, `test_xrf_lines.py`, `test_peaks.py`, `test_fluorescence_*.py` | the reader's tests: they import the reader's GUI driver, `lss_core.experiment`, `preferences` or `xrf_lines`, and LSS_Reader2 is the master of what they test |
| the other `tests/synthetic` modules and tools | not imported by the bench |
| `sample_data/` | never: private. The private runs (the real series, the private probes) still name `sample_data/private/...` and say they are not here, as before |
| the other study folders, `docs/HANDOFF_xrf_studies.md`, the owner's PyMca notes | the reader's, or sessions' working notes |
| the root `README.md`, `pyproject.toml`, `AGENTS.md`, CI | the reader's; the new ones are the templates here (CI is task 4) |

## What did not move cleanly

- **The reader's rule table is made by the bench and pinned.** `python -m fitbench rules` writes
  `reader_core/data/fit_rules.json` (it was `lss_core/data/fit_rules.json`). A rerun that changes it fails the
  pin. This is on purpose: the table must go into LSS_Reader2 and be synced back.
- **The lazy `.experiment` import** in `reader_core/fluorescence.py` (`fit_line_series_recommended`, used only
  when no line is given) would fail here. The bench's reader option always passes the line (`centres`), so it
  is never reached. The sync script names it as a note.
- **The record names LSS_Reader2 in prose.** The spec, plans and notes keep `tests/tools/...` and LSS_Reader2
  commit ids; the pages under `docs/studies/` were rewritten to the new paths and ids. A prose mention of an
  unpinned reader module there now reads `reader_core.<module>`.
- **Top-level package names.** `engines` and `synthetic` are generic names for an installed distribution;
  `fitbench.engines` or an `xrf_fitbench` namespace would be safer before a public release.
- **Commit identities in the history** (for task 2's check): the extracted commits keep LSS_Reader2's identities.
  - Authors use the account's noreply address or the Claude noreply address.
  - Committers are the noreply address, GitHub's web-merge address (`noreply@github.com`) and the Claude address.
  - None is a personal address, but not every one is the account's noreply address.
