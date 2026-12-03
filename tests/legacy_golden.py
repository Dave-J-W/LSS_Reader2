"""Rule 3's check of the legacy reflectivity export fixtures, to 0.18 ppm (owner, 2026-12-03).

Until 2026-12-03 every file had to equal its fixture byte for byte. Owner, 2026-12-03: "Let's use 1 ppm as a
global threshold, with special increased allowances on a case by case basis. Anything below 1 ppm is
acceptable, anything below 1 ppb is great"; "1 ppm check is enough for now, noting that better is preferred"
(``docs/notes/2026-12-03-legacy-export-1ppm.md``). The legacy reduction stays. Then, the same day: "can we
tweak that to basically allow float32 results, provided there is no accumulated float32 error? So 0.18ppm
becomes the threshold?": 0.18 ppm is three float32 roundings (3 × 2⁻²⁴ = 0.179 ppm), so a result taken
through float32 a few times passes, and one whose float32 error accumulated (a long sum added one by one,
0.35 ppm measured) does not.

What is compared:

* **the numbers each file was written from**, before printing: the files hold five significant digits
  (``%.4e``, a step of 10 to 100 ppm), too coarse for 0.18 ppm. ``capture`` records every ``np.savetxt`` of a
  test, and ``compare`` holds those numbers against ``full/<fixture>.txt``, the same reduction at full
  precision (``%.17g``). Each element's relative difference must be at most 0.18 ppm (``LIMIT``), or the case's
  allowance in ``allowances.json``; above 1 ppb (``PPB``) it passes with a warning, because better is
  preferred. Each ``full/`` file is checked every run to print to its fixture's bytes exactly, so it cannot
  drift from the fixture written by the unmodified code;
* **the printed file**: byte for byte the fixture, or each field differing by at most one unit of its last
  digit (a rounding flip of a change already within the limit above).

Regenerate (rule 1: only for a deliberate, recorded change):
``LSS_UPDATE_GOLDEN=1`` rewrites fixtures and their ``full/`` files; ``LSS_UPDATE_GOLDEN=full`` writes only
the ``full/`` files, and only where the printed file still equals its fixture byte for byte.
"""
import json
import math
import os
import warnings

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOLDEN = os.path.join(ROOT, 'tests', 'reference', 'legacy_export')
FULL = os.path.join(GOLDEN, 'full')
ALLOWANCES = os.path.join(GOLDEN, 'allowances.json')
FLOAT32_ROUNDING = 2.0 ** -24   # 5.96e-8: the largest relative error of one rounding to float32
LIMIT = 0.18e-6     # the limit (owner, 2026-12-03): about three float32 roundings, no accumulation
PPB = 1e-9          # "great": below it, no warning
FULL_FMT = '%.17g'  # enough digits to give a float64 back exactly
UPDATE = os.environ.get('LSS_UPDATE_GOLDEN', '')


class LegacyDifference(UserWarning):
    """A legacy export within its limit but above 1 ppb: acceptable, better preferred."""


def allowance(name):
    """The relative limit of fixture ``name`` (``<case>_<kind>``): 0.18 ppm, or its entry in allowances.json."""
    with open(ALLOWANCES, encoding='utf-8') as f:
        entry = json.load(f)['allowances'].get(name)
    return LIMIT if entry is None else float(entry['rel'])


def capture(monkeypatch):
    """{absolute path: float64 copy of the array} for every ``np.savetxt`` to a path during the test."""
    seen = {}
    original = np.savetxt

    def recording(fname, X, *args, **kwargs):
        if isinstance(fname, (str, os.PathLike)):
            seen[os.path.abspath(os.fspath(fname))] = np.array(X, float, copy=True)
        return original(fname, X, *args, **kwargs)

    monkeypatch.setattr(np, 'savetxt', recording)
    return seen


def _fields(data):
    return [line.split('\t') for line in data.decode('ascii').splitlines()]


def _print_like_fixture(values):
    return ''.join('\t'.join('%.4e' % v for v in row) + '\n' for row in np.atleast_2d(values)).encode('ascii')


def _last_digit_unit(text):
    v = float(text)
    return 0.0 if v == 0 else 10.0 ** (math.floor(math.log10(abs(v))) - 4)


def relative_difference(values, reference):
    """The largest |values - reference| / |reference| over all elements (0 where both are 0)."""
    a, b = np.asarray(values, float), np.asarray(reference, float)
    d = np.abs(a - b)
    with np.errstate(divide='ignore', invalid='ignore'):
        r = np.where(d == 0, 0.0, d / np.abs(b))
    return float(np.max(r)) if r.size else 0.0


def compare(name, path, seen, fixture=None):
    """Hold the file written at ``path`` (and the numbers it was written from, ``seen``) against fixture
    ``fixture`` (default ``name``; another case's where the two must agree). ``name``'s allowance applies."""
    fixture = fixture or name
    golden = os.path.join(GOLDEN, fixture + '.txt')
    full = os.path.join(FULL, fixture + '.txt')
    produced = None
    if os.path.exists(path):
        with open(path, 'rb') as f:
            produced = f.read()
    values = seen.get(os.path.abspath(path))
    if UPDATE == '1' and fixture == name:
        os.makedirs(FULL, exist_ok=True)
        for p in (golden, full):
            if produced is None and os.path.exists(p):
                os.remove(p)
        if produced is not None:
            with open(golden, 'wb') as f:
                f.write(produced)
            np.savetxt(full, values, fmt=FULL_FMT, delimiter='\t')
        return
    if not os.path.exists(golden):
        assert produced is None, '%s: file written but none expected' % name
        return
    with open(golden, 'rb') as f:
        expected = f.read()
    assert produced is not None, '%s: no file written' % name
    assert values is not None, '%s: not written through np.savetxt, so its numbers were not seen' % name
    if UPDATE == 'full' and fixture == name:
        assert produced == expected, '%s: full/ is written only from a byte-identical file' % name
        os.makedirs(FULL, exist_ok=True)
        np.savetxt(full, values, fmt=FULL_FMT, delimiter='\t')
        return
    assert os.path.exists(full), '%s: no full/%s.txt (LSS_UPDATE_GOLDEN=full writes it)' % (name, fixture)
    reference = np.atleast_2d(np.loadtxt(full, delimiter='\t'))
    assert _print_like_fixture(reference).splitlines() == expected.splitlines(),         'full/%s.txt no longer prints to its fixture' % fixture      # lines: a Windows checkout has CRLF
    values = np.atleast_2d(values)
    assert values.shape == reference.shape, '%s: shape %s, fixture %s' % (name, values.shape, reference.shape)
    rel, limit = relative_difference(values, reference), allowance(name)
    if rel > limit:
        pytest.fail('%s differs from its fixture by %.3g ppm; rule 3 allows %.3g ppm (a deliberate case: '
                    'tests/reference/legacy_export/allowances.json and an OUTPUT_DECISIONS row)'
                    % (name, rel * 1e6, limit * 1e6))
    if rel > PPB:
        warnings.warn('%s differs from its fixture by %.3g ppb: within %.3g ppm, better is preferred'
                      % (name, rel * 1e9, limit * 1e6), LegacyDifference)
    if produced != expected:
        got, want = _fields(produced), _fields(expected)
        assert [len(r) for r in got] == [len(r) for r in want], '%s: the printed layout changed' % name
        for i, (rg, rw) in enumerate(zip(got, want)):
            for j, (g, w) in enumerate(zip(rg, rw)):
                if g != w:
                    assert len(g) == len(w) and abs(float(g) - float(w)) <= _last_digit_unit(w) * (1 + 1e-9), \
                        '%s row %d column %d: %s, fixture %s (more than a last-digit flip)' % (name, i, j, g, w)
