"""fitcore: the reader's fit code, mastered here (the owner, 2026-12-04, xrf-fitbench#14).

The MCA and XRF line fits that LSS_Reader2 ships (peaks, fluorescence, xrf_conditions, xrf_lines, mca_checks,
xrf_pymca, confidence, and the rule table data/fit_rules.json) are written, tested and changed here. LSS_Reader2
vendors this package as ``lss_core.fitcore``: its ``tests/tools/sync_fitcore.py`` copies the files as they are at
a commit of this repository and pins them, so a fit change is made here and reaches the reader by a sync.
``fitcore/README.md`` gives the rules.
"""
