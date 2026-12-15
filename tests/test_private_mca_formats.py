"""Older MCA formats read right (#658), on real files: private data, not in the repository (AGENTS.md rule 16).

The files are listed in ``<private>/mca_formats/formats.json`` (``tests/private_data.py``): entries {"file": a file in
that folder, "kind": its format, "wavelength_A": its SPEC scan's ``#W`` or null, "beam": which source part 3's beam
check must take, "energy" or "wavelength" (test_the_beam_energy_is_where_the_scatter_peak_is)}. The kinds:

- ``dct3``: the earlier one-channel Xspress3 set-ups, whose ``#@DCT`` line is three numbers and no flag. The third is
  a dead-time percentage or fraction (0 in some files), not a factor: the factor is 1, the rates are the counts over
  the count time, and none is infinite or 60 times too high.
- ``dct8``: a later one-channel set-up whose ``#@DCT`` line holds eight numbers. No number is read from it.
- ``dante4``: a four-element Dante, each point's elements written as consecutive blocks of one ``Point:`` with their
  own ``#@CALIB`` and no ``#@CHANNEL``. Four elements are read, the window's sum (combine_channels) has one spectrum
  per point, and the elements' calibrations are said to differ.
- ``beam``: files for part 3 alone, of scans at one energy whose file writes a stale ``#Energy`` (no scatter peak
  there, or a line below the beam), and of an energy scan whose wavelength is the energy before the scan (a partial
  copy, cut before its last block).
"""
import json
import os

import numpy as np
import pytest

import private_data
from lss_core import fitlines
from lss_core import mcaelements as E
from lss_core.absorbers import energy_kev
from lss_core.fitcore.fluorescence import combine_channels
from lss_core.mcafiles import read_mca

LIST = private_data.private('mca_formats', 'formats.json')


def _entries(kind):
    if not os.path.isfile(LIST):
        return []
    with open(LIST, encoding='utf-8') as fh:
        return [e for e in json.load(fh) if e.get('kind') == kind]


def _path(entry):
    p = os.path.join(os.path.dirname(LIST), entry['file'])
    if not os.path.isfile(p):
        pytest.skip('this file is not here')
    return p


NO_LIST = 'the private files of older MCA formats are not listed here'


@pytest.mark.private
@pytest.mark.skipif(not _entries('dct3'), reason=NO_LIST)
@pytest.mark.parametrize('k', range(len(_entries('dct3'))))
def test_a_dct_line_with_no_flag_gives_no_factor(k):
    es = E.read(_path(_entries('dct3')[k]))
    assert es.elements == (1,) and (es.dtc == '').all()
    assert (es.dt_factor == 1.0).all()
    assert (np.char.count(es.dct_raw.astype(str), ' ') == 2).all()      # three numbers, kept as written
    assert np.isfinite(es.good_events_cps).all()
    rate = es.rate()
    assert np.isfinite(rate).all() and np.array_equal(rate, es.counts.sum(axis=2) / es.ctime)


@pytest.mark.private
@pytest.mark.skipif(not _entries('dct8'), reason=NO_LIST)
@pytest.mark.parametrize('k', range(len(_entries('dct8'))))
def test_an_eight_number_dct_line_gives_no_number(k):
    es = E.read(_path(_entries('dct8')[k]))
    assert (es.dt_factor == 1.0).all() and (es.dtc == '').all()
    assert np.isnan(es.good_events_cps).all() and np.isnan(es.all_events_cps).all()
    assert (np.char.count(es.dct_raw.astype(str), ' ') == 7).all()
    assert np.isfinite(es.rate()).all()


@pytest.mark.private
@pytest.mark.skipif(not _entries('dante4'), reason=NO_LIST)
@pytest.mark.parametrize('k', range(len(_entries('dante4'))))
def test_a_four_element_dante_reads_four_elements(k):
    path = _path(_entries('dante4')[k])
    data, par = read_mca(path)
    blocks = data['NumOfScans']
    assert blocks % 4 == 0
    es = E.read(path)
    assert es.elements == (1, 2, 3, 4) and es.counts.shape[:2] == (blocks // 4, 4) and es.present.all()
    assert es.calib_differs()[1:].all()
    spectra = combine_channels([(data[j], par[j]) for j in range(blocks)], None)
    assert len(spectra) == blocks // 4 and all(q.get('CalibMismatch') for _, q in spectra)
    assert np.array_equal(es.sum(), np.asarray([d['Vortex'] for d, _ in spectra]))


def _with_beam():
    if not os.path.isfile(LIST):
        return []
    with open(LIST, encoding='utf-8') as fh:
        return [e for e in json.load(fh) if e.get('beam') in ('energy', 'wavelength') and e.get('wavelength_A')]


@pytest.mark.private
@pytest.mark.skipif(not _with_beam(), reason=NO_LIST)
@pytest.mark.parametrize('k', range(len(_with_beam())))
def test_the_beam_energy_is_where_the_scatter_peak_is(k):
    """Part 3: each listed file's beam, as the window and the layout take it (fitlines.pars_beams, beam_energy and,
    for a multi-element file, elements_beams), is the source its entry names: "wavelength" where the file's #Energy
    is stale and the scatter peak sits at the scan's wavelength (no peak at the #Energy, or a line below the beam
    there); "energy" where the two agree, where the #Energy moves over an energy scan (its wavelength the energy before
    the scan), or where no scatter peak is seen at either (a source alone: the #Energy kept)."""
    e = _with_beam()[k]
    path = _path(e)
    data, par = read_mca(path)
    spectra = combine_channels([(data[j], par[j]) for j in range(data['NumOfScans'])], None)
    pars = [q for _d, q in spectra]
    datas = [d for d, _q in spectra]
    P = len(pars)
    wl = e['wavelength_A']
    energies = [float(q['Energy']) for q in pars]
    want = [energy_kev(wl)] * P if e['beam'] == 'wavelength' else energies
    np.testing.assert_allclose(fitlines.pars_beams(pars, [wl] * P, datas, [1] * P), want)
    moving = fitlines.energy_moves(energies)
    assert moving == (e['beam'] == 'energy' and max(energies) - min(energies) > fitlines.BEAM_MOVES_KEV)
    kev, words = fitlines.beam_energy(energies, [(1, wl)] * P,
                                      lambda i: [fitlines.spectrum_part(datas[i], pars[i])], [moving] * P)
    assert kev == pytest.approx(want[0]) and (('scatter peak is there' in words) == (e['beam'] == 'wavelength'))
    if E.is_multi_element(path):
        es = E.read(path)
        np.testing.assert_allclose(fitlines.elements_beams([(es, p) for p in range(P)], [wl] * P), want)
