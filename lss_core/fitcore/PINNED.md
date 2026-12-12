# lss_core/fitcore: xrf-fitbench's fitcore, vendored

**Do not edit these files here.** The fit code is mastered in xrf-fitbench's `fitcore/` (the owner, 2026-12-04;
xrf-fitbench#14, #447, `docs/notes/2026-12-04-fit-code-moves-to-fitbench.md`). A fit change is made and tested
there, merged, then brought here with `python tests/tools/sync_fitcore.py <xrf-fitbench checkout> --rev <commit>`,
which copies the files as they are at that commit and rewrites this page. `tests/test_fitcore_pin.py` fails when a
file here differs from its blob below, or is here without being listed.

The reader's own files here, never synced: `_deps.py` (what fitcore takes from `lss_core.errors`, `absorbers` and
`progress`) and this page.

xrf-fitbench commit: `2847bf5575b981bd3736767dcab62774f06363e4`

Synced: 2026-12-10

| file here | file in xrf-fitbench | git blob |
|---|---|---|
| `lss_core/fitcore/README.md` | `fitcore/README.md` | `0a947f59ee4f9546a54fc49f2ad40e0bf37ecd0c` |
| `lss_core/fitcore/__init__.py` | `fitcore/__init__.py` | `9a86d4fb6acc434aa4be007205330716115dcb74` |
| `lss_core/fitcore/confidence.py` | `fitcore/confidence.py` | `fdff7d962fdb76e9b4224cb5819050ea6e433752` |
| `lss_core/fitcore/data/family_lines.json` | `fitcore/data/family_lines.json` | `1dc3bf980939837b3622cbc2471502d541ef1770` |
| `lss_core/fitcore/data/fit_rules.json` | `fitcore/data/fit_rules.json` | `8423b03e60cd809da7a00e9d916ae8f023269496` |
| `lss_core/fitcore/elements.py` | `fitcore/elements.py` | `26934231c5c4120391d989d7b6f73e2a44cf82da` |
| `lss_core/fitcore/fluorescence.py` | `fitcore/fluorescence.py` | `478216eed33cb686f7db10f1959456937c72ad53` |
| `lss_core/fitcore/mca_checks.py` | `fitcore/mca_checks.py` | `3e7404716f8df84849bf9f733fafd1043c31ca36` |
| `lss_core/fitcore/peaks.py` | `fitcore/peaks.py` | `723a8de313ea2f8fda91e9c8671e1d2a57129884` |
| `lss_core/fitcore/xrf_conditions.py` | `fitcore/xrf_conditions.py` | `caa9524c13a88837c4f0c75082cccd8de6e79c57` |
| `lss_core/fitcore/xrf_lines.py` | `fitcore/xrf_lines.py` | `4710200a7c43141f9caf25f76ea90facf613557a` |
| `lss_core/fitcore/xrf_pymca.py` | `fitcore/xrf_pymca.py` | `84bd29acff125311d5682f09c8271f40459779db` |
