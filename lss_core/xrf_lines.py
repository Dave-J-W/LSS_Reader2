"""Moved to ``lss_core.fitcore.xrf_lines`` (#447).

This name is kept so that saved workbook recipes and users' scripts that import ``lss_core.xrf_lines`` still run. It is
fitcore's module itself, not a copy (``tests/test_fitcore_aliases.py``). The reader's own code imports
``lss_core.fitcore.xrf_lines``.
"""
import sys

from .fitcore import xrf_lines as _module

sys.modules[__name__] = _module
