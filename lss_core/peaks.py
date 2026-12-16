"""Moved to ``lss_core.fitcore.peaks`` (#447).

This name is kept so that saved workbook recipes and users' scripts that import ``lss_core.peaks`` still run. It is
fitcore's module itself, not a copy (``tests/test_fitcore_aliases.py``). The reader's own code imports
``lss_core.fitcore.peaks``.
"""
import sys

from .fitcore import peaks as _module

sys.modules[__name__] = _module
