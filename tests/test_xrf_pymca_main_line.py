"""PyMca beside the reader's fit reports the reader's quantity on any detector (#352, 2026-12-04).

On a private XFNTR series PyMca 'each' read a steady fraction of the reader, well below 1: its group area is the
whole family (Kα1, Kα2, Kβ), the reader's one line (the Kα doublet), and its 15-channel strip, tuned on 10 eV
channels, was a third of the line's width on that detector's finer channels. Here a Cu K spectrum with a known
number of photons is drawn at 10 eV and at 5 eV channels: the strip is now as wide in keV on both, and the area is
the main line's."""
import math

import numpy as np
import pytest

pytest.importorskip('PyMca5')

from lss_core.fitcore import xrf_pymca as P  # noqa: E402

PHOTONS = 2.0e5                   # Cu K photons in the spectrum (the whole family)
LINES = ((8.0478, 0.5828), (8.0279, 0.2991), (8.9053, 0.1180))      # Kα1, Kα2, Kβ at PyMca's ratios
MAIN = 0.5828 + 0.2991            # the Kα doublet's share
FWHM = 0.16                       # keV at Cu Kα
BACKGROUND = 2.0e4                # counts per keV, flat


def _spectrum(gain, seed):
    e = gain * np.arange(1, int(round(12.0 / gain)) + 1)
    s = FWHM / 2.3548
    lam = BACKGROUND * gain + sum(PHOTONS * r * gain * np.exp(-0.5 * ((e - c) / s) ** 2) / (s * math.sqrt(2 * math.pi))
                                  for c, r in LINES)
    y = np.random.default_rng(seed).poisson(lam).astype(float)
    return np.column_stack([e, y, np.sqrt(np.maximum(y, 1.0))])


def _area(gain, **kw):
    data = [_spectrum(gain, [352, k]) for k in range(3)]
    fits, notes = P.fit_series(data, (6.55, 10.6), 10.0, 'Cu K', mode='each', **kw)
    return np.median([f[0] for f in fits]), notes


def test_the_area_is_the_main_lines_and_the_strip_is_as_wide_in_kev_on_any_detector():
    coarse, notes_c = _area(0.010)
    fine, notes_f = _area(0.005)
    assert 'SNIP 15 channels (0.150 keV)' in notes_c[0] and 'SNIP 30 channels (0.150 keV)' in notes_f[0]
    assert "the main line's area" in notes_c[0]
    # the same photons, the same area: measured 2.5 % apart (SNIP is not exactly the same filter at twice the
    # channels), 0.97 and 0.99 of the Kα doublet's photons
    assert fine == pytest.approx(coarse, rel=0.04)
    assert coarse == pytest.approx(PHOTONS * MAIN, rel=0.05) and fine == pytest.approx(PHOTONS * MAIN, rel=0.05)
    # before: 15 channels whatever the gain, on 5 eV channels half as wide in keV, took more of the line
    old_fine, _ = _area(0.005, snip=15)
    assert old_fine < 0.9 * fine


def test_family_is_the_main_line_over_its_share():
    main, _ = _area(0.010)
    family, notes = _area(0.010, lines='family')
    assert "the whole family's area" in notes[0]
    assert main / family == pytest.approx(MAIN, abs=0.01)
    with pytest.raises(ValueError):
        _area(0.010, lines='Kb')


def test_the_strip_in_channels_follows_the_gain():
    assert P.snip_channels(0.010) == P.SNIP == 15
    assert P.snip_channels(0.00486) == 31 and P.snip_channels(0.020) == 8
    # a half rounds up, whatever the rounding noise of a gain read from an energy axis
    assert P.snip_channels(0.020 * (1 + 1e-14)) == P.snip_channels(0.020 * (1 - 1e-14)) == 8
    assert P.snip_channels(0.3) == 1 and P.snip_channels(0.0075) == 20


def test_the_saved_header_names_the_strip_and_the_area_used(tmp_path):
    """fit_spectra returns the strip it used, and _flu_pymca.txt's header says it (it said SNIP 15 whatever the
    strip): 8 channels of 20 eV are 0.160 keV, the nearest to SNIP_KEV."""
    from lss_core.fitcore import fluorescence as fluo
    data = [_spectrum(0.020, [352, 9, k]) for k in range(3)]
    res = P.fit_spectra(data, [10.0] * 3, centre_kev=8.05, mode='each')
    assert res['group'] == 'Cu K' and res['lines'] == 'main' and res['snip'] == 8
    assert res['snip_kev'] == pytest.approx(0.160, abs=1e-9)
    assert P.fit_spectra(data, [10.0] * 3, centre_kev=8.05, snip=15, lines='family', mode='each')['snip'] == 15
    rows = [[k + 1, 0.01 * (k + 1), 10.0, 0.0, 0.0] for k in range(3)]
    fluo.save_flu_pymca(str(tmp_path / 'run'), rows, res, 'test')
    head = open(str(tmp_path / 'run_flu_pymca.txt'), encoding='utf-8').readline()
    assert "Cu K, SNIP 8 channels (0.160 keV), the main line's area" in head, head
