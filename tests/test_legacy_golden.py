"""The 0.18 ppm check of rule 3 (owner, 2026-12-03; ``tests/legacy_golden.py``) on its own fixture: it fails
above the limit, warns between 1 ppb and the limit, says nothing below 1 ppb, takes a printed last-digit flip,
and honours an allowance."""
import json
import os
import warnings

import numpy as np
import pytest

import legacy_golden as lg

CASE = 'plain_ref'


def _written(tmp_path, factor, monkeypatch, row=7, col=1):
    """plain_ref's numbers with one element times ``factor``, written as the window does; (path, seen)."""
    v = np.loadtxt(os.path.join(lg.FULL, CASE + '.txt'), delimiter='\t')
    v[row, col] *= factor
    seen = lg.capture(monkeypatch)
    path = str(tmp_path / 'x_ref.txt')
    np.savetxt(path, v, fmt='%.4e\t%.4e\t%.4e')
    return path, seen


def test_the_limit_is_three_float32_roundings_and_one_ppb_is_silent(tmp_path, monkeypatch):
    assert (lg.LIMIT, lg.PPB) == (0.18e-6, 1e-9) and lg.allowance(CASE) == 0.18e-6
    assert 3 * lg.FLOAT32_ROUNDING < lg.LIMIT < 4 * lg.FLOAT32_ROUNDING
    path, seen = _written(tmp_path, 1 + 3.5e-7, monkeypatch)       # accumulated float32 error (0.35 ppm measured)
    with pytest.raises(pytest.fail.Exception, match='0.35 ppm; rule 3 allows 0.18 ppm'):
        lg.compare(CASE, path, seen)
    v = np.loadtxt(lg.os.path.join(lg.FULL, CASE + '.txt'), delimiter='\t')
    once = float(np.float32(v[7, 1] * 1.0000001))                 # a float32 result: rounded once
    path, seen = _written(tmp_path, once / v[7, 1], monkeypatch)
    with pytest.warns(lg.LegacyDifference, match='ppb: within 0.18 ppm, better is preferred'):
        lg.compare(CASE, path, seen)
    path, seen = _written(tmp_path, 1 + 5e-10, monkeypatch)
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        lg.compare(CASE, path, seen)


def test_a_last_digit_flip_within_the_limit_passes_and_more_does_not(tmp_path, monkeypatch):
    """A value on a rounding boundary: under the limit moves its last printed digit by one, and that passes."""
    v = np.loadtxt(os.path.join(lg.FULL, CASE + '.txt'), delimiter='\t')
    ref = os.path.join(lg.FULL, CASE + '.txt')
    seen = lg.capture(monkeypatch)
    path = str(tmp_path / 'x_ref.txt')
    np.savetxt(path, v, fmt='%.4e\t%.4e\t%.4e')
    with open(path) as f:
        line = f.read().splitlines()[7].split('\t')
    field = line[1]
    nudged = float(field) + 1e-4 * 10 ** int(field.split('e')[1])     # one unit of the last digit
    assert '%.4e' % nudged != field
    seen[os.path.abspath(path)][7, 1] = v[7, 1] * (1 + 1e-7)          # the numbers moved 0.1 ppm only
    with open(path) as f:
        text = f.read().replace(field, '%.4e' % nudged, 1)
    with open(path, 'w') as f:
        f.write(text)
    with pytest.warns(lg.LegacyDifference):
        lg.compare(CASE, path, seen)
    with open(path) as f:
        text = f.read().replace('%.4e' % nudged, '%.4e' % (nudged + 2e-4 * 10 ** int(field.split('e')[1])), 1)
    with open(path, 'w') as f:
        f.write(text)
    with pytest.raises(AssertionError, match='more than a last-digit flip'):
        with pytest.warns(lg.LegacyDifference):
            lg.compare(CASE, path, seen)
    assert os.path.exists(ref)


def test_an_allowance_raises_the_limit_for_its_case_only(tmp_path, monkeypatch):
    allow = tmp_path / 'allowances.json'
    allow.write_text(json.dumps({'allowances': {CASE: {'rel': 5e-6, 'reason': 'test', 'decision': '-',
                                                       'date': '2026-12-03'}}}))
    monkeypatch.setattr(lg, 'ALLOWANCES', str(allow))
    assert lg.allowance(CASE) == 5e-6 and lg.allowance('plain_rrf') == 0.18e-6
    path, seen = _written(tmp_path, 1 + 3e-6, monkeypatch)
    with pytest.warns(lg.LegacyDifference, match='within 5 ppm'):
        lg.compare(CASE, path, seen)


def test_every_fixture_has_its_full_precision_numbers():
    names = sorted(f[:-4] for f in os.listdir(lg.GOLDEN) if f.endswith(('_ref.txt', '_rrf.txt')))
    assert names and names == sorted(f[:-4] for f in os.listdir(lg.FULL))
    with open(lg.ALLOWANCES, encoding='utf-8') as f:
        for name, entry in json.load(f)['allowances'].items():      # each with its reason and decision
            assert name in names and entry['rel'] > lg.LIMIT and entry['reason'] and entry['decision']
