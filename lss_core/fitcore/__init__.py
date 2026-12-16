"""fitcore: the reader's fit code, written, tested and changed here (#648, the owner, 2026-12-15).

The MCA and XRF line fits that LSS_Reader2 ships (peaks, fluorescence, elements, scatter, presets, xrf_conditions,
xrf_lines, mca_checks, xrf_pymca, confidence, and the rule table data/fit_rules.json). From 2026-12-04 (#447,
xrf-fitbench#14) to #648 xrf-fitbench mastered them and the reader held a pinned copy; now the reader is their one
home, and xrf-fitbench installs the reader and imports them. ``README.md`` beside this file gives the rules.
"""
