"""The per-element MCA fits (#570) on the owner's real seven-element scans: private data, not in the repository
(AGENTS.md rule 16). Skipped where they are absent (CI).

The scans are those ``tests/test_real_fit_elements.py`` uses: the list ``<private>/exafs/elements.json``
(``tests/private_data.py``), entries {"spec": the SPEC file, absolute or relative to the list's folder, "scan": its
number, "window": [lo, hi] keV, the line's box}. Nothing here names them; the tests refer to the list's entries by
index. Per listed scan:

- ``lss_core.mcaelements.read`` of the scan's MCA file: its sum is ``combine_channels``' bit for bit (same dtype,
  ``np.array_equal``), every dead-time factor lies in [1, 1.1], all events (``#@DCT`` b) are not recorded (NaN), and
  the rate is finite where an element is present;
- the reader's path (``lss_core.mcaelements_fit.fit_elements``, which runs fitbench's ``fit_elements``) on three points
  spread over the scan where the sum's line stands, its inputs built as the window builds them (``series_of``; the
  options with the dead-time factors, ``mainwindow.mcaElementsDtFactors``), converted by the store: the combined I
  within 1 % of fitbench's free sum (``total_I``) at each point (gidder: 0.02 % on three real spectra), every
  element's I finite with dI > 0.

And the window on the first listed scan: Fit lines with the preference ``mca_elements`` on gives seven elements, the
combined within 1 % of the free sum where the line stands, and ``mcaIntData`` bit for bit as with it off; then the
MCA tab's "Element checks" sub-tab (#570 meta tabs) draws both its pages with no exception, and the series they draw
(``lss_core.mcameta.element_checks``) are finite wherever an element has a value.
"""
import copy
import functools
import json
import os

import numpy as np
import pytest

import private_data
import sweep

LIST = private_data.private('exafs', 'elements.json')


def _scans():
    if not os.path.isfile(LIST):
        return []
    with open(LIST, encoding='utf-8') as f:
        rows = json.load(f)
    return [dict(r, spec=r['spec'] if os.path.isabs(r['spec']) else os.path.join(os.path.dirname(LIST), r['spec']))
            for r in rows]


SCANS = _scans()
INDICES = list(range(len(SCANS)))
NO_LIST = 'the private seven-element scans are not listed here'


def _mca_path(spec, scan):
    """The scan's MCA file, where ``Experiment`` reads it (``mca_folder`` 'vortex' beside the SPEC file)."""
    return os.path.join(os.path.dirname(spec), 'vortex', '%s_%d_mca' % (os.path.basename(spec), int(scan)))


def _entry(k):
    s = SCANS[k]
    if not os.path.isfile(s['spec']):
        pytest.skip("this scan's SPEC file is not here")
    path = _mca_path(s['spec'], s['scan'])
    if not os.path.isfile(path):
        pytest.skip("this scan's MCA file is not here")
    return s, path


@functools.lru_cache(maxsize=None)
def _read(k):
    """(ElementSpectra, the parser's (Data, Par) blocks) of entry k's MCA file: the whole file, as the window reads it
    and gives it to ``combine_channels``."""
    from lss_core import mcaelements
    from lss_core.mcafiles import read_mca
    _s, path = _entry(k)
    data, par = read_mca(path)
    return mcaelements.read(path), [(data[j], par[j]) for j in range(data['NumOfScans'])]


def _line_points(es, window, first):
    """Three points spread over the scan where the sum's line stands: the sum's counts in the window over a straight
    background from the window's two ends, at least 20 times the counting error of the window's counts."""
    lo, hi = min(window), max(window)
    from lss_core.fitcore import fluorescence
    summed = es.sum()
    C = summed.shape[1]
    stands = []
    for p in range(summed.shape[0]):
        if not np.all(np.isfinite(summed[p])) or not es.present[p].any():
            continue
        i = int(np.flatnonzero(es.present[p])[0])          # the sum takes the first present element's calibration
        con, lin, qua = fluorescence.kev_calibration(tuple(es.calib[p, i]))
        ch = np.arange(first, first + C)
        x = con + lin * ch + qua * ch ** 2
        y = summed[p, (x >= lo) & (x <= hi)]
        if len(y) < 10:
            continue
        n = max(len(y) // 10, 2)
        bg = 0.5 * (y[:n].mean() + y[-n:].mean())
        if y.sum() - bg * len(y) > 20 * np.sqrt(max(y.sum(), 1.0)):
            stands.append(p)
    assert len(stands) >= 3, 'the line stands at %d points only' % len(stands)
    return sorted({stands[int(round(t))] for t in np.linspace(0, len(stands) - 1, 3)})


@pytest.mark.private
@pytest.mark.skipif(not SCANS, reason=NO_LIST)
@pytest.mark.parametrize('k', INDICES, ids=['elements%d' % k for k in INDICES])
def test_the_sum_is_combine_channels_to_the_bit(k):
    from lss_core.fitcore.fluorescence import combine_channels
    es, blocks = _read(k)
    assert len(es.elements) == 7
    want = np.asarray([d['Vortex'] for d, _ in combine_channels(blocks, None)])
    got = es.sum()
    keep = es.present.any(axis=1)
    assert got.dtype == want.dtype
    assert got[keep].shape == want.shape and np.array_equal(got[keep], want)


@pytest.mark.private
@pytest.mark.skipif(not SCANS, reason=NO_LIST)
@pytest.mark.parametrize('k', INDICES, ids=['elements%d' % k for k in INDICES])
def test_the_files_dead_time_events_and_rates(k):
    es, _ = _read(k)
    f = es.dt_factor[es.present]
    assert f.size and np.all(f >= 1.0) and np.all(f <= 1.1), (np.nanmin(f), np.nanmax(f))
    assert np.all(np.isnan(es.all_events_cps))              # the files write 0: not recorded
    assert np.all(np.isfinite(es.rate()[es.present]))


@pytest.mark.private
@pytest.mark.slow
@pytest.mark.skipif(not SCANS, reason=NO_LIST)
@pytest.mark.parametrize('k', INDICES, ids=['elements%d' % k for k in INDICES])
def test_the_readers_fit_on_three_points_where_the_line_stands(k):
    from lss_core import mcaelements_fit, mcaelements_store
    from lss_core.fitcore import fluorescence, peaks
    s, _path = _entry(k)
    es, blocks = _read(k)
    window = tuple(float(v) for v in s['window'])
    first = fluorescence.first_channel(blocks[0][1])
    picks = _line_points(es, window, first)
    assert len(picks) == 3
    ser = mcaelements_fit.series_of(es, None, normalise='Monc', first_channel=first)
    kept = list(ser['points'])
    pos = [kept.index(p) for p in picks]
    total = [ser['total'][j] for j in pos]
    each = {e: [ser['each'][e][j] for j in pos] for e in ser['each']}
    # the window's dead-time factors (mainwindow.mcaElementsDtFactors): f where present, NaN where absent
    dt = {e: [float(es.dt_factor[p, es.elements.index(e)]) if es.present[p, es.elements.index(e)] else float('nan')
              for p in picks] for e in each}
    beam = float(es.energy[picks[0]])
    # the window's options (mainwindow.mcaFitLines): its Fit options with the Range, its line options' defaults
    options = dict(options=peaks.FitOptions(x_range=window), noise_kev=0.12, noise_set=False,
                   beam_kev=beam if np.isfinite(beam) and beam > 0 else None, dt_factors=dt, poisson=True,
                   detector_width=None, strip_escapes=True)
    fit = mcaelements_fit.fit_elements(each, total, options)
    d = mcaelements_store.build(fit, [p + 1 for p in picks], es.q[picks], es.energy[picks])
    assert len(d.elements) == 7
    assert np.all(np.isfinite(d.total_I)) and np.all(d.total_dI > 0)
    rel = d.combined_I / d.total_I - 1
    assert np.all(np.abs(rel) < 0.01), rel
    for e in d.elements:
        assert np.all(np.isfinite(d.each[e]['I'])) and np.all(d.each[e]['dI'] > 0), (e, d.each[e]['I'])


def _first_in_window(window, qapp, tmp_path):
    """The window with the first listed scan's SPEC file open (results under ``tmp_path``), and ``fit_lines(on)``:
    select the scan and all its spectra, type the listed box as the Range, press Fit lines with the preference
    ``mca_elements`` ``on``; it returns the rows (``mcaIntData``) as text."""
    s = SCANS[0]
    if not os.path.isfile(s['spec']):
        pytest.skip("this scan's SPEC file is not here")
    w = window
    w.prefs['auto_save'] = False
    w.prefs['save_asks_note'] = False
    w.openSpecFile(fname=s['spec'])
    w.directory = str(tmp_path)
    qapp.processEvents()
    lw = w.ui.scanListWidget
    rows = [r for r in range(lw.count()) if int(lw.item(r).text().split()[1]) == int(s['scan'])]
    assert len(rows) == 1
    lo, hi = (float(v) for v in s['window'])

    def fit_lines(on):
        w.setPreference('mca_elements', on)
        qapp.processEvents()
        sweep._select_scans(w, qapp, rows)
        sweep._select_images(w, qapp, None)
        k = w.mcaTabScale()                                  # the Range is typed in the tab's unit (eV)
        w.ui.mcaRanLineEdit.setText('%r:%r' % (lo * k, hi * k))
        w.mcaFitLinesPushButton.click()
        qapp.processEvents()
        return repr([list(r) for r in w.mcaIntData])
    return w, fit_lines


@pytest.mark.gui
@pytest.mark.slow
@pytest.mark.private
@pytest.mark.skipif(not SCANS, reason=NO_LIST)
def test_the_window_on_the_first_listed_scan(window, qapp, recorder, tmp_path):
    w, fit_lines = _first_in_window(window, qapp, tmp_path)
    # The fits themselves first, without the pile-up correction (#421, the high-rate correction, on by default for
    # the seven-element Xspress3X's files), which scales the elements and the sum by different factors (below).
    w.mcaSetPileup(mode=False)
    off = fit_lines(False)
    assert getattr(w, 'mcaElementsData', None) is None
    on = fit_lines(True)
    assert on == off                                         # the sum bit for bit
    raw = w.mcaElementsData
    assert raw is not None and len(raw.elements) == 7 and len(raw.frame) == len(w.mcaIntData)
    strong = np.isfinite(raw.total_I) & np.isfinite(raw.total_dI) & (raw.total_I > 20 * raw.total_dI)
    assert strong.sum() >= 3
    rel = raw.combined_I[strong] / raw.total_I[strong] - 1
    assert np.all(np.abs(rel) < 0.01), (np.min(rel), np.max(rel))
    # With the correction (the default): each element's line times its own factor, fitbench's free fit of the sum
    # times the sum's factor (the elements' factors weighted by their rates), the fits otherwise unchanged
    # (lss_core.pileup.correct_elements_fit). The combined and the sum then differ by more than the fits do on a
    # busy scan, since the rates' weights are not the line's; that gap is the sum factor's, reported on #421.
    w.mcaSetPileup(mode='auto')
    fit_lines(True)
    d, corr = w.mcaElementsData, w.mcaLinePileup
    assert d is not None and corr is not None
    P = len(d.frame)
    col = {e: j for j, e in enumerate(corr.elements)}
    for e in d.elements:
        F = corr.factor[:P, col[e]] if e in col else np.ones(P)
        np.testing.assert_allclose(d.each[e]['I'], raw.each[e]['I'] * F, rtol=1e-9, equal_nan=True)
    np.testing.assert_allclose(d.total_I, raw.total_I * corr.sum_factor[:P], rtol=1e-9, equal_nan=True)
    assert recorder.exceptions == []


@pytest.mark.gui
@pytest.mark.slow
@pytest.mark.private
@pytest.mark.skipif(not SCANS, reason=NO_LIST)
def test_the_element_checks_pages_on_the_first_listed_scan(window, qapp, recorder, tmp_path):
    """#570 meta tabs: after Fit lines with the per-element fits on, both "Element checks" pages draw on the real
    scan, and the series they draw (``lss_core.mcameta.element_checks``) are finite wherever an element has a
    value: its centre less the sum's free centre, its FWHM and its reduced chi2; the result is not one that asks
    for Fit lines again (``missing``)."""
    from PyQt5.QtWidgets import QComboBox
    from lss_core import mcameta
    from views import mcameta as MV
    w, fit_lines = _first_in_window(window, qapp, tmp_path)
    fit_lines(True)
    d = w.mcaElementsData
    assert d is not None and len(d.elements) == 7
    tabs = w.mcaSubTabs
    names = [tabs.tabText(i) for i in range(tabs.count())]
    i = names.index(MV.NAME)
    assert tabs.isTabVisible(i)
    tabs.setCurrentIndex(i)
    qapp.processEvents()
    picker = w.findChild(QComboBox, 'mcaMetaPagePicker0')
    assert picker is not None and picker.count() == len(MV.ELEMENT_CHECKS)
    for k, page in enumerate(MV.ELEMENT_CHECKS):
        picker.setCurrentIndex(k)
        qapp.processEvents()
        e = w.mcaCheckShown()
        assert e is not None and e['layout'] is page
        texts = [t.get_text() for ax in e['canvas'].figure.axes for t in ax.texts]
        assert not {MV.NONE_YET, MV.MISSING, MV.mcacheck.AGAIN} & set(texts), texts    # drawn, not waiting
        assert d.method in ' '.join(e['canvas'].figure._suptitle.get_text().split())
    meta = mcameta.element_checks(w.mcaElementsData, w.mcaIntData)
    assert meta['missing'] is False
    for el in d.elements:
        has = np.isfinite(np.asarray(d.each[el]['I'], float))
        assert has.any(), el
        for key in ('offset_ev', 'fwhm_ev', 'chi2'):
            v = np.asarray(meta[key][el], float)
            assert np.all(np.isfinite(v[has])), (el, key, int(np.sum(~np.isfinite(v[has]))))
    assert recorder.exceptions == []


def _three_points(k):
    """Entry k's three points where the line stands, as the reader's fit gets them: (each, total, dt, beams, window)."""
    from lss_core import mcaelements_fit
    from lss_core.fitcore import fluorescence
    s, _path = _entry(k)
    es, blocks = _read(k)
    window = tuple(float(v) for v in s['window'])
    first = fluorescence.first_channel(blocks[0][1])
    picks = _line_points(es, window, first)
    ser = mcaelements_fit.series_of(es, None, normalise='Monc', first_channel=first)
    kept = list(ser['points'])
    pos = [kept.index(p) for p in picks]
    total = [ser['total'][j] for j in pos]
    each = {e: [ser['each'][e][j] for j in pos] for e in ser['each']}
    dt = {e: [float(es.dt_factor[p, es.elements.index(e)]) if es.present[p, es.elements.index(e)] else float('nan')
              for p in picks] for e in each}
    beams = [float(es.energy[p]) if es.energy[p] > 0 else float('nan') for p in picks]
    return each, total, dt, beams, window


def _fit_with(k, extra):
    from lss_core import mcaelements_fit
    from lss_core.fitcore import peaks
    each, total, dt, beams, window = _three_points(k)
    options = dict(options=peaks.FitOptions(x_range=window), noise_kev=0.12, noise_set=False, dt_factors=dt,
                   poisson=True, detector_width=None, strip_escapes=True, beams=beams, **extra)
    return mcaelements_fit.fit_elements(each, total, options)


def _edited():
    """A user-shaped preset: the default with its tail free and only the elastic scatter held (#636: parts the reader
    fits since fitcore.presets, #649, the sync that brought it)."""
    import copy
    from lss_core import mcapresets
    p = copy.deepcopy(mcapresets.built_in(mcapresets.DEFAULT))
    p['meta'].update(kind='user', name='tail free, elastic only', id='')
    p['line']['tail']['held'] = False
    p['background']['scatter']['compton'] = False
    return p


@pytest.mark.private
@pytest.mark.slow
@pytest.mark.skipif(not SCANS, reason=NO_LIST)
@pytest.mark.parametrize('k', INDICES, ids=['elements%d' % k for k in INDICES])
def test_every_preset_fits_the_real_scans_and_the_default_is_bit_for_bit(k):
    """#636 on fitcore.presets (rule 16, no fit ships without real data): every built-in preset, and one with the tail
    free and only the elastic scatter held, fits every element at three real points with a finite I and dI > 0, and
    never refuses; the default preset's areas, with #773's tail law taken out, equal, bit for bit, those of the options
    the reader gave before presets (the tail with the scatter held, #640's default); with it (the default since the
    owner's answer of 2026-12-19) the tail's length is pulled toward each element's law, and the areas move."""
    from lss_core import mcapresets
    presets = [mcapresets.built_in(q['meta']['id']) for q in mcapresets.BUILT_IN] + [_edited()]
    for p in presets:
        fit = _fit_with(k, {'preset': mcapresets.validate(p)[0]})
        assert not getattr(fit, 'failed', ''), (p['meta']['name'], fit.failed)
        assert len(fit.each) == 7, p['meta']['name']
        for e, r in fit.each.items():
            I, dI = np.asarray(r['I'], float), np.asarray(r['dI'], float)
            assert np.all(np.isfinite(I)) and np.all(dI > 0), (p['meta']['name'], e, I, dI)
    old = _fit_with(k, {'shape': 'tail', 'scatter': 'model'})
    held = copy.deepcopy(mcapresets.built_in(mcapresets.DEFAULT))
    held['line'].update(free_length=False, pull_length_ev=0.0, pull_target='held')      # #773's law taken out
    new = _fit_with(k, {'preset': mcapresets.validate(held)[0]})
    for e in old.each:
        assert np.array_equal(np.asarray(old.each[e]['I'], float), np.asarray(new.each[e]['I'], float)), e
        assert np.array_equal(np.asarray(old.each[e]['dI'], float), np.asarray(new.each[e]['dI'], float)), e
    law = _fit_with(k, {'preset': mcapresets.validate(mcapresets.built_in(mcapresets.DEFAULT))[0]})
    assert any(not np.array_equal(np.asarray(old.each[e]['I'], float), np.asarray(law.each[e]['I'], float))
               for e in old.each)
