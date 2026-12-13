"""The experiment layout's GIXOS & diffuse on the owner's real SPEC files: private data, not in the repository
(AGENTS.md rule 16; #399 part 4). Skipped where they are absent (CI).

The files are found as part 3's private test finds them (``test_private_expgui_gid.spec_files``: walking
``private_data.bu()`` and ``private_data.private()``, the controller may point ``LSS_BU_DIR`` at a large tree).

GIXOS has no routing (the owner, question G3: "you select the scans in the selector"), so the test picks the scans as
a user would, from the headers alone (``off_specular_sets``): Pilatus scans at a fixed geometry below the critical
angle with a narrow detector collimation, the class of the private off-specular set of
``docs/studies/gisaxs_gioxs_inventory/summary.md``:

- every point at one incidence (Qz spread under 1e-4 Å⁻¹), with α below ``MAX_ALPHA_DEG``;
- Det_Th at one value under ``MAX_DTH_DEG`` (its column; else the header's motor position; else 2θ from H and K);
- S4 and S5 (left + right) each under ``MAX_SLIT_MM``;
- frames on disk.

Scans of one detector-side geometry (wavelength, Det_Th and the slits, rounded) form a set. In a set, a scan whose
Sample_H is ``LOWERED_MM`` or more below the set's median is a background (the sample lowered, often with no incidence
recorded); the others with α above ``MIN_ALPHA_DEG`` are the sample scans. A set needs both.

Per file (``expgui.gixos.GIXOSModel`` in a temporary output folder):

- every sample scan (``MAX_SERIES``: None; a number caps them per file), each reduced as one series with the
  background scan nearest to it in scan number, at the page's defaults:
  - the profiles equal ``Experiment.gioxs`` with the same background and settings;
  - the cut equals ``Experiment.cut`` with the same arguments;
  - both recipes remake their arrays (on up to ``MAX_REMAKES`` series in the run);
  - the profiles are finite where there are data;
- on the first series of a file, the band moved by one column and reduced again, its time kept (the plan's ruling on
  a frame keep: added only if this is slow on real data);
- on up to ``MAX_TRACKS`` series in the run, Dynamics' track equals ``Experiment.diffuse_track``;
- on up to ``MAX_WINDOW_SERIES`` series in the run, the main window's GIOXS (``pilGioxsRun``) of the same frames, with
  every frame of the background scan in its Background list, all frames in one group and one point averaged, gives the
  same profiles and background profile;
- every GIXOS page drawn once in an ``ExperimentWindow`` of its own, freed afterwards; exceptions counted before
  ``sweep.dispose``, which empties the recorder.

Arithmetic is compared to ``RTOL`` = 1e-10 relative (the page, the core and the window on one machine).

An error the page kept is judged by where it was raised (``origin``, as parts 2 and 3): under ``lss_core/`` it counts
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
import time

import numpy as np
import pytest

import sweep
from test_private_expgui_gid import (DEFECTS, PageFailed, _exceptions, _settle, origin, quiet_logs,  # noqa: F401
                                     spec_files)

pytestmark = [pytest.mark.private, pytest.mark.gui]

RTOL = 1e-10
MAX_ALPHA_DEG = 0.15
MIN_ALPHA_DEG = 0.01          # a sample scan has an incidence; a background (the sample lowered) may have none
MAX_DTH_DEG = 1.0
MAX_SLIT_MM = 0.2
LOWERED_MM = 1.0
MAX_SERIES = None              # every sample scan of a set (the owner: "test on private data to cover more cases")
MAX_REMAKES = 3
MAX_TRACKS = 12
MAX_WINDOW_SERIES = 2


def _same(a, b, rtol=RTOL):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.allclose(a, b, rtol=rtol, atol=0, equal_nan=True)


def _geometry(exp, s):
    """(key, α in degrees, Sample_H) of scan ``s`` when it is a fixed-geometry scan with a narrow collimation and
    frames, at an incidence from 0 up to ``MAX_ALPHA_DEG`` (a background with the sample lowered has none), else
    None; the key is the detector side's geometry (wavelength, Det_Th and the slits, rounded)."""
    sc = exp.scans[s]
    p, cols = sc.parameters, sc.columns
    try:
        wl = float(p['Wavelength'])
        qz = np.asarray(cols['L'], float)
        if 'Det_Th' in cols:
            dth = np.asarray(cols['Det_Th'], float)
        elif 'Det_Th' in p:                        # a fixed-geometry scan: Det_Th in the header's motor positions
            dth = np.full(len(qz), float(p['Det_Th']))
        else:                                      # as the core and the window: 2θ from the scan's H and K
            dth = np.degrees(2.0 * np.arcsin(np.hypot(np.asarray(cols['H'], float), np.asarray(cols['K'], float))
                                             * wl / 4.0 / np.pi))
        s4 = float(p['S4L']) + float(p['S4R'])
        s5 = float(p['S5L']) + float(p['S5R'])
        sh = float(p['Sample_H'])
    except (KeyError, TypeError, ValueError):
        return None
    if len(qz) == 0 or np.ptp(qz) > 1e-4 or np.ptp(dth) > 1e-3:
        return None
    alpha = np.degrees(np.arcsin(float(qz[0]) * wl / 4.0 / np.pi))
    if not (-1e-3 < alpha < MAX_ALPHA_DEG and abs(float(dth[0])) < MAX_DTH_DEG and s4 < MAX_SLIT_MM and s5 < MAX_SLIT_MM):
        return None
    try:
        if not exp.frame_files(s):
            return None
    except Exception:                              # noqa: BLE001 (no frames beside the file: not a candidate)
        return None
    return (round(wl, 4), round(float(dth[0]), 3), round(s4, 3), round(s5, 3)), alpha, sh


def off_specular_sets(exp):
    """[(sample scans, background scans)] of the file, one per geometry with both (module docstring)."""
    groups = collections.defaultdict(list)
    for s in sorted(exp.scans):
        g = _geometry(exp, s)
        if g is not None:
            groups[g[0]].append((s, g[1], g[2]))
    out = []
    for members in groups.values():
        med = float(np.median([h for _s, _a, h in members]))
        bg = [s for s, _a, h in members if h <= med - LOWERED_MM]
        sample = [s for s, a, h in members if h > med - LOWERED_MM and a > MIN_ALPHA_DEG]
        if bg and sample:
            out.append((sample, bg))
    return out


def _cut(x):
    """The (N, 3) array of a summed cut: a CutResult's one cut, or a remade result's ``cut_data``."""
    return np.asarray(x.cuts[0] if hasattr(x, 'cuts') else x.cut_data, float)


def _nearest(s, bgs):
    return min(bgs, key=lambda b: (abs(b - s), b))


def _reduce(qapp, m, scans, background):
    m.change(background=(int(background),))
    m.select([int(scans)])
    # another background reduces at once (the model follows its settings): reduce() then finds that run in flight and
    # queues one more, which is not a refusal
    if not m.reduce() and not m.running:
        raise PageFailed('reduce refused', m.error)
    _settle(qapp, m)
    if m.error is not None:
        raise PageFailed('model error', m.error)
    if m.result is None:
        raise PageFailed('no result')
    if list(m.result.scans) != [int(scans)] or sorted(int(b) for b in (m.result.background or {})) != [int(background)]:
        raise PageFailed('the result is of another series or background')
    return m.result


def _check(r, exp, k, fails, fi, remake):
    """The page's result ``r`` against the core; returns whether the recipes were remade."""
    from expgui import gixos as G
    from lss_core import live
    g = r.gioxs
    bg = G.background_points(exp, r.background)
    want = exp.gioxs(r.scans, background=bg, band=g.band, aveframe=g.aveframe, avepoint=g.avepoint)
    if len(want.profiles) != len(g.profiles) or not all(
            _same(a[1], b[1]) for a, b in zip(g.profiles, want.profiles)):
        fails.append((fi, k, 'the profiles differ from Experiment.gioxs'))
    if (want.background is None) != (g.background is None) or (
            g.background is not None and not _same(g.background, want.background)):
        fails.append((fi, k, 'the background profile differs from Experiment.gioxs'))
    if not all(np.all(np.isfinite(p[:, 0])) and np.any(np.isfinite(p[:, 1])) for _l, p in g.profiles):
        fails.append((fi, k, 'a profile is not finite'))
    if r.cut is not None:
        d, rng, axes = r.cut_args
        c = exp.cut(r.scans, d, rng, axes=axes, summed=True, background=bg)
        if not _same(_cut(r.cut), _cut(c)):
            fails.append((fi, k, 'the cut differs from Experiment.cut'))
    elif r.cut_error is not None:
        where, _module = origin(r.cut_error)
        if where != 'core' or isinstance(r.cut_error, DEFECTS):
            fails.append((fi, k, 'the cut failed (%s, raised in %s)' % (type(r.cut_error).__name__, where)))
    if remake:
        _call, again, _used, _pts = live.remake(r.gioxs_recipe, r.scans, exp)
        if len(again.profiles) != len(g.profiles) or not all(
                _same(a[1], b[1]) for a, b in zip(g.profiles, again.profiles)):
            fails.append((fi, k, 'the GIOXS recipe does not remake the profiles'))
        if r.cut_recipe:
            _call, againc, _used, _pts = live.remake(r.cut_recipe, r.scans, exp)
            if not _same(_cut(againc), _cut(r.cut)):
                fails.append((fi, k, 'the cut recipe does not remake the cut'))
    return remake


def _rows_of(window, scans):
    return [window.scanRow(int(n)) for n in scans]


def _window_gioxs(window, qapp, spec, out, scan, background):
    """The main window's GIOXS of ``scan``'s frames against every frame of ``background`` (all frames one group, one
    point): (profiles, background profile)."""
    window.prefs['auto_save'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(out)
    qapp.processEvents()
    sweep._select_scans(window, qapp, _rows_of(window, [background]))
    window.flushPendingSelection()
    sweep._select_images(window, qapp)
    qapp.processEvents()
    window.addBGImagestoList()
    sweep._select_scans(window, qapp, _rows_of(window, [scan]))
    window.flushPendingSelection()
    sweep._select_images(window, qapp)
    qapp.processEvents()
    window.ui.backgroundListWidget.selectAll()
    qapp.processEvents()
    window.gioxsDisplay()
    qapp.processEvents()
    window.uipdgioxs.frameLineEdit.setText(str(len(window.selectedPilFramesNums)))
    window.uipdgioxs.pointLineEdit.setText('1')
    window.pilGioxsRun()
    qapp.processEvents()
    data = [np.array(window.gioxsdata[k], float) for k in sorted(window.gioxsdata)]
    bg = np.array(window.gioxsbgdata, float)
    try:
        window.pilGioxsClose()
    except Exception:                              # noqa: BLE001
        pass
    return data, bg


def _draw_pages(qapp, recorder, spec, out, scan, background, fails, fi, judge):
    """Every GIXOS page, once, in a window of its own, the series ``scan`` with ``background`` on show."""
    from expgui import base
    from expgui import gixos as G
    from expgui.window import ExperimentWindow
    _exceptions(recorder, fails, fi, 'in the model')
    w = ExperimentWindow(None, spec, 'experiment', out)
    try:
        w.timer.stop()
        w.show()
        m = w.models['gixos']
        m.change(background=(int(background),))
        m.select([int(scan)])
        m.reduce()
        for st in G.PAGES:
            w.goto('gixos', st)
            qapp.processEvents()
            page = w.pages[('gixos', st)]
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


def test_gixos_on_the_private_spec_files(qapp, recorder, window, tmp_path, quiet_logs):
    from expgui import gixos as G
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
    fails = []
    n = dict(candidates=0, files=0, compared=0, remakes=0, tracks=0, window=0, window_failed=0, band_moves=0)
    band_times = []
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
            sets = off_specular_sets(exp)
        except Exception as e:                     # noqa: BLE001
            fails.append((fi, -1, 'finding the sets raised %s' % type(e).__name__))
            continue
        if not sets:
            continue
        n['candidates'] += 1
        before = n['compared']
        series = [(s, _nearest(s, bgs)) for sample, bgs in sets for s in sample][:MAX_SERIES]
        try:
            m = G.GIXOSModel()
            m.open(spec, out, [], exp=exp)
            for k, (scan, bg) in enumerate(series):
                try:
                    r = _reduce(qapp, m, scan, bg)
                except PageFailed as e:
                    page_failed(e, k, fi, 'series')
                    continue
                if _check(r, exp, k, fails, fi, n['remakes'] < MAX_REMAKES):
                    n['remakes'] += 1
                n['compared'] += 1
                if k == 0:
                    lo, hi = r.gioxs.band
                    t0 = time.time()
                    m.change(band=(float(lo) + 1, float(hi) + 1))
                    m.reduce()
                    _settle(qapp, m)
                    band_times.append(time.time() - t0)
                    n['band_moves'] += 1
                    if m.error is not None:
                        page_failed(PageFailed('the moved band failed', m.error), k, fi, 'band')
                    m.change(band=None)
                if n['tracks'] < MAX_TRACKS:
                    page = G.DynamicsPage(m)
                    try:
                        page.run()
                        _settle(qapp, page)
                        o = page.result
                        if o is None:
                            page_failed(PageFailed('no track', page.error), k, fi, 'track')
                        else:
                            want = exp.diffuse_track([int(scan)], o.kw.get('band'),
                                                     background=G.background_points(exp, o.kw.get('background')),
                                                     direction=o.kw['direction'], time=o.kw['time'])
                            if not (_same(o.track.t, want.t) and _same(o.track.y, want.y)
                                    and _same(o.track.sigma, want.sigma)):
                                fails.append((fi, k, 'the track differs from Experiment.diffuse_track'))
                            n['tracks'] += 1
                    except Exception as e:         # noqa: BLE001
                        fails.append((fi, k, 'the track raised %s' % type(e).__name__))
                    finally:
                        page.close()
                        page.deleteLater()
                if n['window'] + n['window_failed'] < MAX_WINDOW_SERIES:
                    _exceptions(recorder, fails, fi, 'in the model')
                    try:
                        data, bgp = _window_gioxs(window, qapp, spec, out + '_mw', scan, bg)
                    except Exception as e:         # noqa: BLE001 (counted, never named)
                        n['window_failed'] += 1
                        fails.append((fi, k, 'the window raised %s' % type(e).__name__))
                    else:
                        g = r.gioxs
                        if len(data) != len(g.profiles) or not all(
                                _same(a, b[1]) for a, b in zip(data, g.profiles)):
                            fails.append((fi, k, 'the main window\'s GIOXS profiles differ from the page\'s'))
                        if g.background is None or not _same(bgp, g.background):
                            fails.append((fi, k, 'the main window\'s background profile differs from the page\'s'))
                        n['window'] += 1
                    _exceptions(recorder, fails, fi, 'in the main window')
            if series:
                _draw_pages(qapp, recorder, spec, out + '_w', series[0][0], series[0][1], fails, fi,
                            lambda e, fi=fi: page_failed(e, -1, fi, 'pages'))
        except Exception as e:                     # noqa: BLE001
            fails.append((fi, -1, 'file raised %s' % type(e).__name__))
        _exceptions(recorder, fails, fi, 'in the model')
        n['files'] += n['compared'] > before

    def counts(c):
        return ', '.join('%s %d' % (t, c[t]) for t in sorted(c)) or 'none'
    print('private GIXOS: %d files with an off-specular set, %d tested, %d series compared with the core '
          '(%d recipes remade, %d tracks, %d against the window, %d window runs failed); band moved %d times, '
          '%s; errors by origin: the core %d (%s), the page %d (%s); %d failures'
          % (n['candidates'], n['files'], n['compared'], n['remakes'], n['tracks'], n['window'], n['window_failed'],
             n['band_moves'], ('%.1f s median' % float(np.median(band_times))) if band_times else 'no time',
             sum(by_origin['core'].values()), counts(by_origin['core']), sum(by_origin['page'].values()),
             counts(by_origin['page']), len(fails)))
    for fi, k, why in fails:
        print('  file index %d, series index %d: %s' % (fi, k, why))
    if not n['candidates']:
        pytest.skip('none of the %d candidate files has an off-specular set' % len(indexed))
    assert fails == []
    assert n['compared'] >= 1, 'files with an off-specular set, but no series was compared with the core'
    assert n['window'] >= 1, 'series were compared with the core, but none with the main window\'s GIOXS'
