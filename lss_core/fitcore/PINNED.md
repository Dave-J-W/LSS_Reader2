# lss_core/fitcore: xrf-fitbench's fitcore, vendored

**Do not edit these files here.** The fit code is mastered in xrf-fitbench's `fitcore/` (the owner, 2026-12-04;
xrf-fitbench#14, #447, `docs/notes/2026-12-04-fit-code-moves-to-fitbench.md`). A fit change is made and tested
there, merged, then brought here with `python tests/tools/sync_fitcore.py <xrf-fitbench checkout> --rev <commit>`,
which copies the files as they are at that commit and rewrites this page. `tests/test_fitcore_pin.py` fails when a
file here differs from its blob below, or is here without being listed.

The reader's own files here, never synced: `_deps.py` (what fitcore takes from `lss_core.errors`, `absorbers` and
`progress`) and this page.

xrf-fitbench commit: `8c64d7fc2b985c6f240d6b83b0450d0f86483dc0`

Synced: 2026-12-03

| file here | file in xrf-fitbench | git blob |
|---|---|---|
| `lss_core/fitcore/README.md` | `fitcore/README.md` | `f62a5d773a981b69ccb8ed0dfb2f01a3bc26395f` |
| `lss_core/fitcore/__init__.py` | `fitcore/__init__.py` | `9a86d4fb6acc434aa4be007205330716115dcb74` |
| `lss_core/fitcore/confidence.py` | `fitcore/confidence.py` | `fdff7d962fdb76e9b4224cb5819050ea6e433752` |
| `lss_core/fitcore/data/fit_rules.json` | `fitcore/data/fit_rules.json` | `529ca2d7a2d7d35e065d1551894f299c7a95bf0e` |
| `lss_core/fitcore/fluorescence.py` | `fitcore/fluorescence.py` | `082f239bfeb5f5339f163a170862ac0a2b5a3c6a` |
| `lss_core/fitcore/mca_checks.py` | `fitcore/mca_checks.py` | `a0b65967708d542e246c64daf29beab027fe4b9e` |
| `lss_core/fitcore/peaks.py` | `fitcore/peaks.py` | `ce00361074809d979ea48d68e5660bf40b7dcc25` |
| `lss_core/fitcore/xrf_conditions.py` | `fitcore/xrf_conditions.py` | `caa9524c13a88837c4f0c75082cccd8de6e79c57` |
| `lss_core/fitcore/xrf_lines.py` | `fitcore/xrf_lines.py` | `4710200a7c43141f9caf25f76ea90facf613557a` |
| `lss_core/fitcore/xrf_pymca.py` | `fitcore/xrf_pymca.py` | `263df136d6108077bd2381b032bfc85845e6669e` |
