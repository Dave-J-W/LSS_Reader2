# lss_core/fitcore: xrf-fitbench's fitcore, vendored

**Do not edit these files here.** The fit code is mastered in xrf-fitbench's `fitcore/` (the owner, 2026-12-04;
xrf-fitbench#14, #447, `docs/notes/2026-12-04-fit-code-moves-to-fitbench.md`). A fit change is made and tested
there, merged, then brought here with `python tests/tools/sync_fitcore.py <xrf-fitbench checkout> --rev <commit>`,
which copies the files as they are at that commit and rewrites this page. `tests/test_fitcore_pin.py` fails when a
file here differs from its blob below, or is here without being listed.

The reader's own files here, never synced: `_deps.py` (what fitcore takes from `lss_core.errors`, `absorbers` and
`progress`) and this page.

xrf-fitbench commit: `6a7bdd94f5cdb89326fc3b828e014638fa7f0795`

Synced: 2026-12-04

| file here | file in xrf-fitbench | git blob |
|---|---|---|
| `lss_core/fitcore/README.md` | `fitcore/README.md` | `baae91fbcd27d77789c8770ad7dc930c67b40e2e` |
| `lss_core/fitcore/__init__.py` | `fitcore/__init__.py` | `9a86d4fb6acc434aa4be007205330716115dcb74` |
| `lss_core/fitcore/confidence.py` | `fitcore/confidence.py` | `fdff7d962fdb76e9b4224cb5819050ea6e433752` |
| `lss_core/fitcore/data/family_lines.json` | `fitcore/data/family_lines.json` | `1dc3bf980939837b3622cbc2471502d541ef1770` |
| `lss_core/fitcore/data/fit_rules.json` | `fitcore/data/fit_rules.json` | `b010f1714d0cb514eca3df807f55effe67f2502b` |
| `lss_core/fitcore/fluorescence.py` | `fitcore/fluorescence.py` | `faed5ec1a973bbcb495c70aa39547afdc84d5853` |
| `lss_core/fitcore/mca_checks.py` | `fitcore/mca_checks.py` | `3e7404716f8df84849bf9f733fafd1043c31ca36` |
| `lss_core/fitcore/peaks.py` | `fitcore/peaks.py` | `ce00361074809d979ea48d68e5660bf40b7dcc25` |
| `lss_core/fitcore/xrf_conditions.py` | `fitcore/xrf_conditions.py` | `caa9524c13a88837c4f0c75082cccd8de6e79c57` |
| `lss_core/fitcore/xrf_lines.py` | `fitcore/xrf_lines.py` | `4710200a7c43141f9caf25f76ea90facf613557a` |
| `lss_core/fitcore/xrf_pymca.py` | `fitcore/xrf_pymca.py` | `84bd29acff125311d5682f09c8271f40459779db` |
