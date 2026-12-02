# Fitbench phase 7: the split into its own repository, and contributions. Implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:dispatching-parallel-agents. Tasks 1 and 3 run in
> parallel; task 2 (the controller) runs after task 1; task 4 runs after task 2.

**Goal:** fitbench lives in its own private repository, `Dave-J-W/xrf-fitbench` (created empty on 2026-12-01, the
owner: "Yes, create it"):
- with its history;
- runnable on its own;
- with a contribution path: a manifest, checks, and a runner that remakes results and proposes them as a pull
  request.

LSS_Reader2 keeps staging, unchanged, until main man has merged the open fitbench PRs (#271–#275, #293). Thinning it
to wrappers is a later step.

**Spec:** `docs/superpowers/specs/2026-11-29-xrf-fitbench-design.md`, sections 8 (repository, contributing data,
runner, private data) and 9 (the split).

## Decisions (controller, 2026-12-01)

- **The dependency runs one way.** The bench uses the reader's fits as one of its engines. The reader uses only the
  shipped rule table (`lss_core/data/fit_rules.json`), never fitbench's code.
- **The reader modules the bench needs** (`lss_core/fluorescence.py`, `peaks.py`, `errors.py`, `xrf_conditions.py`
  and whatever they import) go into the new repository as a **pinned copy**, under `reader_core/`:
  - with their history, carried by the extraction;
  - with a `PINNED.md` naming the LSS_Reader2 commit they came from;
  - with a test that the copy is unchanged since then;
  - LSS_Reader2 stays their master. A sync script refreshes the copy and the pin.
- **Synthetic generators and the tools** keep their history and are moved to plain paths: `synthetic/` and
  `engines/` (the `tests/tools/xrf_*` tools).
- **Public data only:** the clean real blanks (`tests/reference/mca_scatter/`) and their derived tables. Every
  commit of the extracted history passes the private-name scan (`scan_tree.py`) before anything is pushed.
- **Contributions are private first** (owner): collaborators with access, the data never committed. A contribution
  is a manifest that points to data held by the contributor; the runner reads the data where it is.

## Global constraints

- no local, account or interpreter paths in any committed file;
- the scan gate on every commit of the new repository's history, and on every later push;
- read no private data;
- never push to LSS_Reader2's `main`; no force-push without the owner's go. The new repository is empty, so its
  first push is not a force;
- one review round of fixes, the second review to the backlog, then the backlog fixed.

---

### Task 1: The new layout, proven runnable (agent)

**Work in a scratch clone of LSS_Reader2, never in a worktree, and push nothing.**

1. **List the closure** of what the bench needs, from `fitbench/` and its tests:
   - code: fitbench, the `tests/tools` it runs, `tests/synthetic` modules, the `lss_core` modules and everything
     they import;
   - data: the committed blanks, tables and results under `docs/studies/fitbench/` and the older study folders
     the runs read;
   - docs: the spec, the plans, the backlog, the fitbench notes;
   - tests: `tests/test_fitbench*`, `test_xrf_*`, and the conftest pieces they need.
   - Write it as a path map, old path → new path, in a committed form: `fitbench/split/paths.txt`, one rename per line in
     `git filter-repo --paths-from-file` syntax.
2. **The layout:**
   - `fitbench/`;
   - `engines/` (the tools);
   - `synthetic/`;
   - `reader_core/` (the pinned reader modules, imported as `reader_core` everywhere in the new repository);
   - `data/`;
   - `docs/`;
   - `tests/`;
   - a `pyproject.toml` (name `xrf-fitbench`, Python ≥ 3.11, numpy and scipy required, and the engines'
     packages as optional extras: `pymca`, `skbeam`, `larch`, `sherpa`);
   - a `README.md` saying what it is, how to run the quick tests, and that the data are private-first.
3. **Imports:** the tools import `lss_core`, `synthetic` and each other through `sys.path` tricks. Rewrite them, in
   the new layout only, as package imports.
   - The import rewrite is done by a script, `fitbench/split/rewrite.py`, run after the extraction, so the history keeps
     the old files and one commit makes the move.
   - `fitbench.ROOT` and every path constant follow the new layout.
4. **Prove it:**
   - in the scratch clone, run the extraction with a locally installed `git-filter-repo` (a pip download into the
     scratchpad, never into the reader's environment), then the rewrite;
   - run `pytest tests -q -n 4` in the reader venv (numpy and scipy only, engine tests skip);
   - run one small grid command in the fitting environment.
   - Report what failed and what was needed.
5. **Deliver:** `fitbench/split/paths.txt`, `fitbench/split/rewrite.py`, `fitbench/split/README.md` (how the split is made, step by step),
   the `pyproject.toml` and `README.md` templates, and a list of anything that could not move cleanly.

### Task 2: The extraction and first push (controller, after task 1)

- [ ] Run task 1's procedure from LSS_Reader2's latest fitbench branch tip.
- [ ] Scan every commit of the new history with `scan_tree.py`; stop at any hit.
- [ ] Check the committer identity (the noreply address) on every commit.
- [ ] Push `main` to `Dave-J-W/xrf-fitbench`.
- [ ] Record the LSS_Reader2 commit the split was made from, in `PINNED.md` and in a note in LSS_Reader2.

### Task 3: Contributions: the manifest and its checks (agent, in parallel with task 1)

**Files:** in the LSS_Reader2 worktree (they move with the split), create `fitbench/contrib.py`,
`tests/test_fitbench_contrib.py` and `docs/fitbench/CONTRIBUTING.md`.

1. **A contribution manifest** (YAML or JSON; choose JSON for the standard library) describing:
   - the contributor (a handle, not a name or e-mail);
   - the data kind: real spectra with a stated line, blanks, a standard, a series;
   - the detector, beam, readout and calibration;
   - for each file: its relative path in the contributor's own data folder, its SHA-256, and its truth or
     reference if any;
   - the licence or access terms;
   - whether derived numbers may be published.
2. **`fitbench.contrib.check(manifest, data_root)`** validates the manifest's form, the files' hashes and formats
   (the reader's MCA reader where the files are MCA), and the stated metadata's plausibility (energies, counts).
   It refuses any path outside `data_root` and any manifest field that holds a path or name of the contributor's
   machine.
3. **The registry:** a checked manifest becomes a data source in `fitbench/sources.py` via
   `fitbench.contrib.register`, without its data entering the repository.
4. **CONTRIBUTING.md:** how to write a manifest, run the check, and open a pull request with only the manifest.
5. **Tests:** a valid manifest passes; a wrong hash, a path outside the root, a machine path in a field and a
   missing field each fail with a plain reason.

### Task 4: The runner (agent, after task 2, in the new repository)

1. **CI on every pull request:** a GitHub Actions workflow running the quick tests (numpy and scipy only) and
   `fitbench.contrib.check` on any new manifest. Hosted runners only: a private repository's free minutes suffice
   for the quick tests.
2. **The full runner:** a workflow for a self-hosted runner, labelled `fitbench`. It is not registered by us: that
   needs the owner's go, since it installs a service on a machine. The workflow:
   - remakes the results a new manifest or a code change touches (`fitbench.runner` and the grid commands);
   - commits them to a branch;
   - opens a results pull request with the changed pages.
   - `docs/RUNNER.md` explains how the owner would register the runner, and what it can read (the contributor
     data folder only).
3. **Tests** for the workflow's helper script (which runs to remake) on fixtures.
