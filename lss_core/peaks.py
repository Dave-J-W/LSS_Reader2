"""Moved to ``lss_core.fitcore.peaks`` (#447): the fit code is vendored from xrf-fitbench.

This name is kept so that saved workbook recipes and users' scripts that import ``lss_core.peaks`` still run. It is
the vendored module itself, not a copy (``tests/test_fitcore_pin.py``). The reader's own code imports
``lss_core.fitcore.peaks``.
"""
import sys

from .fitcore import peaks as _module

sys.modules[__name__] = _module
