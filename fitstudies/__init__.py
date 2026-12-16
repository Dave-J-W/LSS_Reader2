"""The fit studies' engines: what each measurement study of Fit lines runs, and the shootout's shared parts (#648).

Until 2026-12-15 these were xrf-fitbench's ``engines/``; the owner then moved the fit code and its studies into the
reader ("Everything belongs in reader except large benchmarks", #648), and xrf-fitbench now installs the reader and
imports them from here. The fit code itself is ``lss_core.fitcore``; the synthetic spectra with a known truth are
``tests/synthetic`` (``synthetic.mca``, ``mca_more``, ``mca_widths``, ``xfntr``).

- **The studies:** ``mca_scatter``, ``run_width``, ``sum_fit_choice``, ``scatter_ladder``, ``width_pattern_fit``,
  ``edge_lines_check``, ``mca_fit_gauntlet`` and ``xrf_models`` (with ``xrf_lineshape``, ``xrf_scatter_energy`` and
  ``xrf_walkthrough``), and their figure modules. Each study's page is ``docs/studies/<study>/``; its docstring gives
  the one command that remakes it.
- **The shared parts:** ``xrf_shootout`` (the synthetic conditions, the methods and the scores), ``xrf_blanks`` (the
  public real blanks with lines drawn into them), ``xrf_shootout_figures`` (the house style) and ``private_dir`` (the
  check that keeps a private blank set's runs under ``private/``).

Run them from the repository root, as ``python -m fitstudies.<module> ...``: they read the committed blanks and
tables by paths relative to the working folder (``tests/reference/mca_scatter``, ``docs/studies/...``), so a run's
log names no local folder. The engines of the other fitting codes (PyMca, PyXRF, xraylarch, Sherpa and the rest) are
installed packages, never copied here; the bench's tuned drivers of them stay in xrf-fitbench.

In a checkout ``synthetic`` is the folder ``tests/synthetic``, which no import path names when a study runs as
``python -m``; the package then puts ``tests/`` last on the path. Installed (``pip install``), ``synthetic`` is a
package of its own and nothing is added.
"""
import importlib.util as _util
import os as _os
import sys as _sys

_TESTS = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), 'tests')
if _util.find_spec('synthetic') is None and _os.path.isfile(_os.path.join(_TESTS, 'synthetic', '__init__.py')):
    _sys.path.append(_TESTS)
