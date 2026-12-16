"""The six real excitation-scatter blanks at new beam energies (tests/reference/mca_scatter_new_energies/,
released by the owner on 2026-12-01): they are exactly the released ones, they load with the reader's blank
readers, their ids are unique (also against the 13 blanks of tests/reference/mca_scatter/), their headers carry
nothing that ties them to a beamtime, and their files agree with the tables beside them. They are a set of their
own: no tool that iterates over tests/reference/mca_scatter/ sees them."""
import csv
import os
import re
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'tools'))
sys.path.insert(0, HERE)
from fitstudies import mca_scatter as ms                  # noqa: E402
from fitstudies import xrf_blanks as xb                   # noqa: E402

DIR = os.path.join(HERE, 'reference', 'mca_scatter_new_energies')
IDS = ['E7.24-a', 'E7.24-b', 'E18.3-a', 'E20-a', 'E20-b', 'E20.25-a']
TABLES = ['blanks.csv', 'scatter_fits.csv', 'quantities.csv']
RELEASE = '2026-12-01'


def _rows(name):
    with open(os.path.join(DIR, name), encoding='utf-8', newline='') as fh:
        return list(csv.DictReader(fh))


MANIFEST = {r['id']: r for r in _rows('blanks.csv')}
FITS = {r['id']: r for r in _rows('scatter_fits.csv')}
QUANT = {(r['example'], r['quantity']): r for r in _rows('quantities.csv')}


def test_the_folder_holds_exactly_the_released_blanks_and_their_tables():
    """Owner, 2026-12-01: "Spectra with no fluorescence can be in the repo"; all six, the two at 7.24 keV with
    their trace lines included. No other spectrum."""
    assert sorted(os.listdir(DIR)) == sorted([i + '.csv' for i in IDS] + TABLES + ['README.md'])
    assert list(MANIFEST) == IDS and list(FITS) == IDS
    assert {k[0] for k in QUANT} == set(IDS)


def test_the_ids_are_unique_and_new():
    for table in (list(MANIFEST), list(FITS)):
        assert len(set(table)) == len(table)
    for i in IDS:
        assert re.fullmatch(r'E\d+(\.\d+)?-[a-z]', i)
    main = {os.path.splitext(f)[0] for f in os.listdir(os.path.join(HERE, 'reference', 'mca_scatter'))}
    assert not main & set(IDS)
    assert len({(k[0], k[1]) for k in QUANT}) == len(_rows('quantities.csv'))


@pytest.mark.parametrize('bid', IDS)
def test_a_blank_loads_and_agrees_with_its_tables(bid):
    path = os.path.join(DIR, bid + '.csv')
    head, e, n = ms.read_fixture(path)
    meta = ms.fixture_meta(head)
    assert set(meta) == {'beam_keV', 'readout', 'kind', 'gain_keV_per_channel', 'real_time_s', 'live_time_s',
                         'energy'}
    e0 = float(meta['beam_keV'])
    assert e0 == float(MANIFEST[bid]['beam_keV']) == float(FITS[bid]['beam_keV'])
    assert meta['readout'] == MANIFEST[bid]['readout'] == FITS[bid]['readout'] == 'B'
    assert meta['kind'] == FITS[bid]['kind']
    assert np.all(n >= 0) and np.all(n == np.round(n))
    # the committed channels hold the fitted region and a few channels at its ends: at least its counts, and
    # within 1 % of them
    assert 0 <= n.sum() / float(QUANT[(bid, 'region_counts')]['value']) - 1 < 0.01
    assert e[0] < float(QUANT[(bid, 'fit_region_lo_keV')]['value']) and e[-1] > e0 + 0.5
    # the reader's blank loader: a straight energy axis whose slope is the header's gain
    b = xb.load_blank(path)
    assert b['id'] == bid and b['beam'] == e0 and b['readout'] == 'B'
    assert b['calib_residual'] < 1e-4
    assert abs(b['calib'][1] - float(meta['gain_keV_per_channel'])) < 1e-6
    # the energy calibration, model-free: the top of the elastic peak (a parabola on the log counts of 7
    # channels) sits below the beam energy by the table's elastic_top_offset_eV
    k = int(np.argmax(np.where(e > e0 - 0.3, n, 0)))
    s = slice(k - 3, k + 4)
    c = np.polyfit(e[s] - e[k], np.log(n[s]), 2)
    top_ev = (e[k] - c[1] / (2 * c[0]) - e0) * 1000
    assert abs(top_ev - float(QUANT[(bid, 'elastic_top_offset_eV')]['value'])) < 0.1, top_ev
    # live and real times: the header's are the table's, or the table says they were not recorded
    real = QUANT[(bid, 'real_time_s')]['value']
    assert meta['real_time_s'].split(' ')[0] == real
    live = QUANT[(bid, 'live_time_s')]['value']
    assert meta['live_time_s'] == live if live else meta['live_time_s'].startswith('not recorded')


@pytest.mark.parametrize('bid', IDS)
def test_a_header_carries_no_path_name_or_source_date(bid):
    with open(os.path.join(DIR, bid + '.csv'), encoding='utf-8') as fh:
        head = ''.join(ln for ln in fh if ln.startswith('#'))
    dates = re.findall(r'(?:19|20)\d\d-?\d\d-?\d\d', head)
    assert set(dates) <= {RELEASE}, dates                       # the release date only
    assert not re.search(r'\d\d:\d\d|#S |scan \d|\.mac\b|vortex|_mca|\.spec\b|\bR\d\d|[A-Za-z]:[\\/]|[\\/]|@|'
                         r'users|home|group|run \d|beamtime', head, re.I)


def test_the_tiers_and_the_clean_flag_agree():
    """Clean: no element line at 5 sigma. E7.24-a holds a trace (all lines below 1e-3 of the elastic),
    E7.24-b a line (one reaches 1e-3); both are not clean."""
    tiers = {i: FITS[i]['tier'] for i in IDS}
    assert tiers == {'E7.24-a': 'trace', 'E7.24-b': 'line', 'E18.3-a': 'clean', 'E20-a': 'clean',
                     'E20-b': 'clean', 'E20.25-a': 'clean'}
    for i in IDS:
        assert (MANIFEST[i]['clean'] == 'True') == (tiers[i] == 'clean')
        assert bool(FITS[i]['lines_in_region']) == (tiers[i] != 'clean')


def test_the_scatter_fits_are_poor_at_18_to_20_kev_as_the_readme_says():
    chi2 = {i: float(QUANT[(i, 'pearson_chi2_per_dof')]['value']) for i in IDS if float(MANIFEST[i]['beam_keV']) > 18}
    assert 6.5 <= min(chi2.values()) and max(chi2.values()) < 89
    assert round(min(chi2.values()), 1) == 6.5 and round(max(chi2.values())) == 89
    assert {i for i in IDS if FITS[i]['fit_ok'] == 'False'} == {'E20-b', 'E20.25-a'}


def test_the_tables_hold_no_identifying_columns():
    for name in TABLES:
        cols = set(_rows(name)[0])
        for bad in ('run', 'scan', 'date', 'time', 'qz', 'file', 'key', 'element', 'monc', 'group', 'folder'):
            assert not any(bad == c or c.startswith(bad + '_') for c in cols), (name, bad)
        with open(os.path.join(DIR, name), encoding='utf-8') as fh:
            text = fh.read()
        assert not re.search(r'(?:19|20)\d\d-\d\d-\d\d|\bR\d\d|[A-Za-z]:[\\/]|vortex|_mca|\.spec\b', text)
