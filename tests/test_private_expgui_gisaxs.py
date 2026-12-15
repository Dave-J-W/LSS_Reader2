"""The experiment layout's GISAXS on the owner's real SPEC files: private data, not in the repository (AGENTS.md rule
16; #399 part 5). Skipped where they are absent (CI).

The files are found as parts 3 and 4 find them (``test_private_expgui_gid.spec_files``: walking
``private_data.bu()`` and ``private_data.private()``, the controller may point ``LSS_BU_DIR`` at a large tree).

GISAXS has no routing, so the test picks the scans as a user would, from the headers alone (``gisaxs_sets``): Pilatus
scans at a fixed geometry at a small incidence with WIDE slits, the class of the private GISAXS set of
``docs/studies/gisaxs_gioxs_inventory/summary.md`` (GIXOS's collimating slits are narrow, GISAXS has wide ones):

- every point at one incidence (Qz spread under 1e-4 Å⁻¹), with α from ``MIN_ALPHA_DEG`` to ``MAX_ALPHA_DEG``;
- Det_Th at one value (spread under 1e-3°) under ``MAX_DTH_DEG``, taken as the core takes it: its column, else 2θ
  from H and K;
- S4 and S5 (left + right) each wider than ``MIN_SLIT_MM``;
- frames on disk.

The real set has no background scans, so each such scan is its own series, with no background.

Per file (``expgui.gisaxs.GISAXSModel`` in a temporary output folder), for every candidate scan, up to
``LSS_PRIVATE_EXPGUI_MAX_SERIES`` of them per file (default ``MAX_SERIES`` = 12; 0 for every one). A file with more
candidates is sampled evenly in scan order (``evenly``: the first, the last and those evenly between), so a run is
reproducible:

- reduced at the page's defaults (no band: the map alone), then with bands. There is no Yoneda finder, so the bands
  are set from the map itself, reproducibly and with no threshold: the qy cut's band (a Qz range) is the middle third
  of the map's Qz range, the qz cut's band (a Qxy range) the middle third of its Qxy range. Then:
  - the map's data, error, Qxy and Qz equal ``Experiment.gisaxs`` of the scan, to ``RTOL``;
  - each cut equals ``Experiment.gisaxs_cut`` with the same direction and band;
  - the recipes (the map's and each cut's) remake their arrays through ``lss_core.live.remake`` (on up to
    ``MAX_REMAKES`` series in the run);
  - the map is finite where there are data (inside the hull of the pixels);
- on up to ``MAX_TRACKS`` series in the run, Dynamics' track equals ``Experiment.gisaxs_track`` with the same
  direction, band and time axis;
- on up to ``MAX_WINDOW_SERIES`` series in the run, the main window's Show GISAXS of the same frames (every frame of
  the scan, Sum All ticked when there are several, so that both see the same frames) gives the same ``pilDataBin``,
  ``pilErrorDataBin``, ``pilXbin`` and ``pilYbin`` as ``Experiment.gisaxs``;
- every GISAXS page drawn once in an ``ExperimentWindow`` of its own, freed afterwards; exceptions counted before
  ``sweep.dispose``, which empties the recorder.

Arithmetic is compared to ``RTOL`` = 1e-10 relative (the page, the core and the window on one machine).

An error the page kept is judged by where it was raised (``origin``, as parts 2 to 4): under ``lss_core/`` it counts
as "the core fails too", an honest refusal, unless it is a TypeError, AttributeError or NameError (a defect);
anywhere else, or no error kept, it is a failure. The test fails unless at least one series was compared with the
core and, once one was, at least one with the main window. Failures are kept as (file index, series index, short
reason) and never name a file, a path, a scan number, a date or an element. One summary line of counts is printed at
the end, and no log record is made while it runs (``quiet_logs``). ``LSS_PRIVATE_EXPGUI_MAX_FILES`` caps the files;
``LSS_PRIVATE_EXPGUI_SEED``, when set, shuffles the sorted list with that seed before the cap.
"""
import collections
import os
import random

import numpy as np
import pytest

import sweep
from test_private_expgui_gid import (DEFECTS, PageFailed, _exceptions, _settle, origin, quiet_logs,  # noqa: F401
                                     spec_files)

pytestmark = [pytest.mark.private, pytest.mark.gui]

RTOL = 1e-10
MIN_ALPHA_DEG = 0.01
MAX_ALPHA_DEG = 0.15
MAX_DTH_DEG = 1.0
MIN_SLIT_MM = 0.2              # S4 and S5 (left + right) each wider than this: GISAXS has wide slits
MAX_SERIES = 12                # candidate scans per file (LSS_PRIVATE_EXPGUI_MAX_SERIES; 0: every one)
MAX_REMAKES = 3
MAX_TRACKS = 6
MAX_WINDOW_SERIES = 2


def _same(a, b, rtol=RTOL):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.allclose(a, b, rtol=rtol, atol=0, equal_nan=True)


def _is_gisaxs(exp, s):
    """Whether scan ``s`` is a fixed-geometry Pilatus scan at a small incidence with wide slits and frames."""
    sc = exp.scans[s]
    p, cols = sc.parameters, sc.columns
    try:
        wl = float(p['Wavelength'])
        qz = np.asarray(cols['L'], float)
        if 'Det_Th' in cols:
            dth = np.asarray(cols['Det_Th'], float)
        else:                                      # as the core and the window: 2θ from the scan's H and K
            dth = np.degrees(2.0 * np.arcsin(np.hypot(np.asarray(cols['H'], float), np.asarray(cols['K'], float))
                                             * wl / 4.0 / np.pi))
        s4 = float(p['S4L']) + float(p['S4R'])
        s5 = float(p['S5L']) + float(p['S5R'])
    except (KeyError, TypeError, ValueError):
        return False
    if len(qz) == 0 or np.ptp(qz) > 1e-4 or np.ptp(dth) > 1e-3:
        return False
    alpha = np.degrees(np.arcsin(float(qz[0]) * wl / 4.0 / np.pi))
    if not (MIN_ALPHA_DEG < alpha < MAX_ALPHA_DEG and abs(float(dth[0])) < MAX_DTH_DEG
            and s4 > MIN_SLIT_MM and s5 > MIN_SLIT_MM):
        return False
    try:
        return bool(exp.frame_files(s))
    except Exception:                              # noqa: BLE001 (no frames beside the file: not a candidate)
        return False


def gisaxs_sets(exp):
    """The candidate scans of the file, each its own series (module docstring)."""
    return [s for s in sorted(exp.scans) if _is_gisaxs(exp, s)]


def evenly(scans, cap):
    """At most ``cap`` of ``scans`` (in scan order), evenly spaced: the first, the last and those evenly between;
    all of them when there are no more than ``cap``, or ``cap`` is 0 or less."""
    scans = list(scans)
    if cap <= 0 or len(scans) <= cap:
        return scans
    if cap == 1:
        return scans[:1]
    return [scans[int(round(i * (len(scans) - 1) / (cap - 1)))] for i in range(cap)]


def _thirds(lo, hi):
    """The middle third of [lo, hi]."""
    w = (float(hi) - float(lo)) / 3.0
    return (float(lo) + w, float(hi) - w)


def _bands_of(m):
    """(qy band, qz band) from the map: the middle third of its Qz range and of its Qxy range."""
    qz, qxy = np.asarray(m.qz, float), np.asarray(m.qxy, float)
    return _thirds(np.nanmin(qz), np.nanmax(qz)), _thirds(np.nanmin(qxy), np.nanmax(qxy))


def _reduce(qapp, m, scan, **change):
    m.select([int(scan)])                          # the series first, so that the change reduces this one, and the
    m.change(**change)                             # previous series is not reduced again only to be cancelled
    if not m.reduce() and not m.running:
        raise PageFailed('reduce refused', m.error)
    _settle(qapp, m)
    if m.error is not None:
        raise PageFailed('model error', m.error)
    if m.result is None:
        raise PageFailed('no result')
    if list(m.result.map.scans) != [int(scan)]:
        raise PageFailed('the result is of another series')
    return m.result


def _settled_change(qapp, m, **change):
    """Change the settings (this reduces at once) and wait for the result made with them."""
    m.change(**change)
    _settle(qapp, m)
    if m.error is not None:
        raise PageFailed('model error', m.error)
    if m.result is None or not m.current():
        raise PageFailed('no result for the new settings')
    return m.result


def _map_same(a, b):
    return all(_same(getattr(a, k), getattr(b, k)) for k in ('data', 'error', 'qxy', 'qz'))


def _check(r, exp, scan, st, bands, fails, fi, k, remake, judge):
    """The page's result ``r`` against the core; returns whether the recipes were remade."""
    from expgui import gisaxs as G
    from lss_core import live
    kw = G.map_kwargs(exp, st)
    want = exp.gisaxs([int(scan)], **kw)
    if not _map_same(r.map, want):
        fails.append((fi, k, 'the map differs from Experiment.gisaxs'))
    inside = np.asarray(r.map.inside, bool)
    if not (np.all(np.isfinite(r.map.data[inside])) and np.all(np.isfinite(r.map.error[inside]))):
        fails.append((fi, k, 'the map is not finite where there are data'))
    for d, band, cut, err in (('H', bands[0], r.qy_cut, r.qy_error), ('V', bands[1], r.qz_cut, r.qz_error)):
        if cut is None:
            if err is not None:
                judge(PageFailed('the %s cut failed' % d, err))
            else:
                fails.append((fi, k, 'the %s cut was not made with its band set' % d))
            continue
        c = exp.gisaxs_cut([int(scan)], d, band, **kw)
        if not _same(cut.data, c.data):
            fails.append((fi, k, 'the %s cut differs from Experiment.gisaxs_cut' % d))
        if remake:
            _call, again, _used, _pts = live.remake(cut.recipe, [int(scan)], exp)
            if not _same(again.data, cut.data):
                fails.append((fi, k, 'the %s cut recipe does not remake the cut' % d))
    if remake:
        _call, again, _used, _pts = live.remake(r.map.recipe, [int(scan)], exp)
        if not _map_same(again, r.map):
            fails.append((fi, k, 'the map recipe does not remake the map'))
    return remake


def _rows_of(window, scans):
    return [window.scanRow(int(n)) for n in scans]


def _window_gisaxs(window, qapp, spec, out, scan):
    """The main window's Show GISAXS of every frame of ``scan`` (Sum All ticked when there are several):
    (data, error, Qxy, Qz) of its map."""
    window.prefs['auto_save'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(out)
    qapp.processEvents()
    sweep._select_scans(window, qapp, _rows_of(window, [scan]))
    window.flushPendingSelection()
    sweep._select_images(window, qapp)
    window.flushPendingSelection()
    window.ui.PlotWidget.setCurrentWidget(window.ui.pilatusTab)
    qapp.processEvents()
    if len(window.selectedPilFramesNums) > 1:
        window.ui.gixSumCheckBox.setChecked(True)
    window.ui.pilSpecCheckBox.setChecked(True)
    window.ui.pilPinholeCheckBox.setChecked(True)
    qapp.processEvents()
    i = window.ui.gisaxsComboBox.findText('Show GISAXS')
    window.ui.gisaxsComboBox.setCurrentIndex(i)
    window.ui.gisaxsComboBox.activated.emit(i)
    qapp.processEvents()
    return (np.array(window.pilDataBin, float), np.array(window.pilErrorDataBin, float),
            np.array(window.pilXbin, float), np.array(window.pilYbin, float))


def _draw_pages(qapp, recorder, spec, out, scan, bands, fails, fi, judge):
    """Every GISAXS page, once, in a window of its own, the series ``scan`` on show with both bands set."""
    from expgui import base
    from expgui import gisaxs as G
    from expgui.window import ExperimentWindow
    _exceptions(recorder, fails, fi, 'in the model')
    w = ExperimentWindow(None, spec, 'experiment', out)
    try:
        w.timer.stop()
        w.show()
        m = w.models['gisaxs']
        m.select([int(scan)])
        m.change(qy_band=bands[0], qz_band=bands[1])
        m.reduce()
        for st in G.PAGES:
            w.goto('gisaxs', st)
            qapp.processEvents()
            page = w.pages[('gisaxs', st)]
            _settle(qapp, m)
            _settle(qapp, page if hasattr(page, 'running') else None)     # a page with a worker of its own
            if st == 'compare':
                page.refresh()
            if not page.isVisible():
                fails.append((fi, -1, 'page %s not shown' % st))
        if m.error is not None:
            judge(PageFailed('the window\'s model kept an error', m.error))
        elif m.result is None:
            fails.append((fi, -1, 'the window\'s model has no result'))
    finally:
        base.wait_workers()
        qapp.processEvents()
        _exceptions(recorder, fails, fi, 'while drawing the pages')
        sweep.dispose(w, qapp, recorder)
        _exceptions(recorder, fails, fi, 'while closing the window')


def test_gisaxs_on_the_private_spec_files(qapp, recorder, window, tmp_path, quiet_logs):
    from expgui import gisaxs as G
    from lss_core.experiment import Experiment
    files = spec_files()
    if not files:
        pytest.skip('no private SPEC files found')
    indexed = list(enumerate(files))
    seed = os.environ.get('LSS_PRIVATE_EXPGUI_SEED')
    if seed:
        random.Random(seed).shuffle(indexed)
    cap = os.environ.get('LSS_PRIVATE_EXPGUI_MAX_FILES')
    if cap:
        indexed = indexed[:int(cap)]
    max_series = int(os.environ.get('LSS_PRIVATE_EXPGUI_MAX_SERIES') or MAX_SERIES)
    fails = []
    n = dict(candidates=0, files=0, compared=0, remakes=0, tracks=0, window=0, window_failed=0)
    by_origin = dict(core=collections.Counter(), page=collections.Counter())

    def page_failed(e, k, fi, what):
        if e.error is None:
            by_origin['page']['no exception'] += 1
            fails.append((fi, k, '%s: page failed (%s) with no exception kept' % (what, e)))
            return
        where, module = origin(e.error)
        name = type(e.error).__name__
        by_origin[where][name] += 1
        if where == 'core' and not isinstance(e.error, DEFECTS):
            return
        fails.append((fi, k, '%s: page failed (%s, %s raised in %s%s)'
                      % (what, e, name, module, ', a defect' if isinstance(e.error, DEFECTS) else '')))

    for fi, spec in indexed:
        out = str(tmp_path / ('out%d' % fi))
        try:
            exp = Experiment(spec)
        except Exception as e:                     # noqa: BLE001 (the core cannot open it: not the page's failure)
            by_origin['core'][type(e).__name__] += 1
            continue
        try:
            scans = gisaxs_sets(exp)
        except Exception as e:                     # noqa: BLE001
            fails.append((fi, -1, 'finding the scans raised %s' % type(e).__name__))
            continue
        if not scans:
            continue
        n['candidates'] += 1
        before = n['compared']
        scans = evenly(scans, max_series)
        drawn = None
        try:
            m = G.GISAXSModel()
            m.open(spec, out, [], exp=exp)
            for k, scan in enumerate(scans):
                try:
                    r = _reduce(qapp, m, scan, qy_band=None, qz_band=None)          # the page's defaults: the map alone
                    bands = _bands_of(r.map)
                    r = _settled_change(qapp, m, qy_band=bands[0], qz_band=bands[1])
                except PageFailed as e:
                    page_failed(e, k, fi, 'series')
                    continue
                if _check(r, exp, scan, dict(m.settings), bands, fails, fi, k, n['remakes'] < MAX_REMAKES,
                          lambda e, k=k, fi=fi: page_failed(e, k, fi, 'cut')):
                    n['remakes'] += 1
                n['compared'] += 1
                drawn = drawn or (scan, bands)
                if n['tracks'] < MAX_TRACKS:
                    page = G.DynamicsPage(m)
                    try:
                        d = 'HV'[n['tracks'] % 2]
                        page.directionCombo.setCurrentIndex(max(0, page.directionCombo.findData(d)))
                        page.run()
                        _settle(qapp, page)
                        o = page.result
                        if o is None:
                            page_failed(PageFailed('no track', page.error), k, fi, 'track')
                        else:
                            want = exp.gisaxs_track([int(scan)], o.kw['direction'], o.kw['band'], time=o.kw['time'],
                                                    **G.map_kwargs(exp, dict(o.kw)))
                            t = o.track
                            if not (_same(t.t, want.t) and _same(t.y, want.y) and _same(t.sigma, want.sigma)
                                    and _same(t.position, want.position)):
                                fails.append((fi, k, 'the track differs from Experiment.gisaxs_track'))
                            n['tracks'] += 1
                    except Exception as e:         # noqa: BLE001
                        fails.append((fi, k, 'the track raised %s' % type(e).__name__))
                    finally:
                        page.close()
                        page.deleteLater()
                if n['window'] + n['window_failed'] < MAX_WINDOW_SERIES:
                    _exceptions(recorder, fails, fi, 'in the model')
                    try:
                        data, err, qxy, qz = _window_gisaxs(window, qapp, spec, out + '_mw', scan)
                    except Exception as e:         # noqa: BLE001 (counted, never named)
                        n['window_failed'] += 1
                        fails.append((fi, k, 'the window raised %s' % type(e).__name__))
                    else:
                        want = exp.gisaxs([int(scan)], **G.map_kwargs(exp, dict(m.settings)))
                        for name, a, b in (('data', data, want.data), ('error', err, want.error),
                                           ('Qxy', qxy, want.qxy), ('Qz', qz, want.qz)):
                            if not _same(a, b):
                                fails.append((fi, k, 'the main window\'s GISAXS %s differs from Experiment.gisaxs'
                                              % name))
                        n['window'] += 1
                    _exceptions(recorder, fails, fi, 'in the main window')
            if drawn is not None:
                _draw_pages(qapp, recorder, spec, out + '_w', drawn[0], drawn[1], fails, fi,
                            lambda e, fi=fi: page_failed(e, -1, fi, 'pages'))
        except Exception as e:                     # noqa: BLE001
            fails.append((fi, -1, 'file raised %s' % type(e).__name__))
        _exceptions(recorder, fails, fi, 'in the model')
        n['files'] += n['compared'] > before

    def counts(c):
        return ', '.join('%s %d' % (t, c[t]) for t in sorted(c)) or 'none'
    print('private GISAXS: %d files with a GISAXS scan, %d tested, %d series compared with the core '
          '(%d recipes remade, %d tracks, %d against the window, %d window runs failed); '
          'errors by origin: the core %d (%s), the page %d (%s); %d failures'
          % (n['candidates'], n['files'], n['compared'], n['remakes'], n['tracks'], n['window'], n['window_failed'],
             sum(by_origin['core'].values()), counts(by_origin['core']), sum(by_origin['page'].values()),
             counts(by_origin['page']), len(fails)))
    for fi, k, why in fails:
        print('  file index %d, series index %d: %s' % (fi, k, why))
    if not n['candidates']:
        pytest.skip('none of the %d candidate files has a GISAXS scan' % len(indexed))
    assert fails == []
    assert n['compared'] >= 1, 'files with a GISAXS scan, but no series was compared with the core'
    assert n['window'] >= 1, 'series were compared with the core, but none with the main window\'s Show GISAXS'
