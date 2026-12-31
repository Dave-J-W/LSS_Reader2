"""The experiment layout's GID on the owner's real SPEC files: private data, not in the repository (AGENTS.md rule
16; #399 part 3). Skipped where they are absent (CI).

The files are found at run time by walking ``private_data.bu()`` and ``private_data.private()`` (the controller may
point ``LSS_BU_DIR`` at a large tree). A SPEC file is a text file whose first non-empty line starts with ``#F``; only
that line is read. Folders named pilatus, vortex, do_files, images, mca or __pycache__ and hidden ones are not
entered while looking for SPEC files (a series' frames are still read, by the core, when it is reduced), and a file
over 200 MB is left out. The files are sorted, so the indices in a failure report are stable.

Per file (``expgui.gid.GIDModel`` in a temporary output folder, the series as ``session_from_spec`` routes them):

- up to ``MAX_SERIES`` GID series ('gid') reduced with the page's defaults: the map equals ``Experiment.gid`` with the
  settings it was made with, and so do the Qxy cut over the page's band, the peak table (``GIDResult.fit_cut``,
  ``cut_distance_errors``, ``gidpeaks.peak_rows``) and the rod; the cut and every x are finite where the map has
  data, and each peak with a positive centre has a finite d; on up to ``MAX_REMAKES`` series in the whole run the cut's
  recipe remakes the cut;
- on up to ``MAX_WINDOW_SERIES`` series in the whole run, the main window's GID Patch of the same scans with the
  same Response and Distance gives the same map, when its effective settings are the page's (otherwise counted as
  "settings differ", not compared: the window's worksheet may hold other settings);
- up to ``MAX_BURNS`` GID burns ('burn-gid'): Dynamics' run equals ``Experiment.dynamics`` (the peaks' centres) and its
  burn test ``Experiment.burn`` (the summary);
- Raw data's frames (``Experiment.gid_views``) of the series on show are read, and every GID page drawn once in an
  ``ExperimentWindow`` of its own, freed afterwards; exceptions counted before ``sweep.dispose``, which empties the
  recorder.

Fitted numbers (the map's patch, the peaks, the window's map, the run's centres) are compared to ``RTOL_FIT`` = 1e-6
relative (the page, the core and the window on one machine); the Qxy cut and the rod of one map, which are
arithmetic on it, to ``RTOL`` = 1e-10.

A window patch that gives no map in time, or raises, is a failure. When maps were compared but no window comparison
(a map equal to the page's, with the page's settings) was made, as when every window had other settings, a warning
says so (main man, 2026-12-24: only a disagreement fails).

Where the page fails, the error it kept is judged by where it was raised (``origin``, as part 2's private test):
the innermost frame of this repository's code in its traceback. Under ``lss_core/`` the case is counted as "the core
fails too", not as a page failure (an honest refusal: frames missing beside the SPEC file, a level with too few
frames); so is a file ``Experiment`` cannot open. Anywhere else (``expgui/``, the window, the views), with no
exception, or a TypeError, AttributeError or NameError even from the core (a defect), it is a failure. A file is
tested (accepted) when at least one of its series was compared with the core; with none accepted the test skips.
Failures are kept as (file index, series index, short reason) and never name a file,
a path, a scan number, a date or an element (a reason may name a module of this repository). One summary line of
counts is printed at the end, and no log record is made while it runs (``quiet_logs``).
``LSS_PRIVATE_EXPGUI_MAX_FILES`` sets how many accepted files are wanted (at least one series compared with the core;
default: every file): files are drawn from the sorted list, shuffled by ``LSS_PRIVATE_EXPGUI_SEED`` when it is set,
until that many are accepted or the list runs out. A file whose every series the core refuses (no frames beside the
SPEC file, a run with no pilatus at all) is drawn past, not tested: a capped sample of refused files tested the
sampler, not the page (main man, 2026-12-24). With no series accepted the test skips, saying how many the core
refused; it fails only where the page and the core disagree on an accepted series (or the page fails by a defect). A
part left untested (no map accepted beside a burn, no window comparison with the page's settings) is said in a
warning and the summary line, not failed.
"""
import collections
import dataclasses
import logging
import os
import random
import time
import traceback
import warnings

import numpy as np
import pytest

import private_data
import sweep
from lss_core.prereduce import PreReduction

pytestmark = [pytest.mark.private, pytest.mark.gui]

PRUNE = {'pilatus', 'vortex', 'do_files', 'images', 'mca', '__pycache__'}
MAX_BYTES = 200 * 1024 * 1024
RTOL = 1e-10                  # arithmetic on one map: the cut and the rod
RTOL_FIT = 1e-6               # fitted numbers, on one machine
NO_MAP = object()             # _window_map's "the window's GID Patch gave no map" (a failure, not a settings mismatch)
MAX_SERIES = 1                # a map takes 2 to 30 s, three times per series (the page, the core, a remake)
MAX_BURNS = 2
MAX_REMAKES = 3
MAX_WINDOW_SERIES = 2
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # this repository
DEFECTS = (TypeError, AttributeError, NameError)                        # never an honest refusal, wherever raised


class PageFailed(RuntimeError):
    """The model or page refused or kept an error; ``error`` is what it kept (None for a refusal)."""

    def __init__(self, why, error=None):
        super().__init__(why)
        self.error = error


@pytest.fixture
def quiet_logs():
    """No log record is made while the test runs: pytest prints the captured log of a failure, and an exception's
    text may carry a SPEC file's path."""
    logging.disable(logging.CRITICAL)
    try:
        yield
    finally:
        logging.disable(logging.NOTSET)


def origin(err):
    """(where, module) ``err`` was raised: the innermost frame of this repository's code in its traceback (library
    frames skipped); 'core' when that module is under ``lss_core/``, else 'page'. No frame of this repository:
    'page'."""
    last = None
    root = os.path.normcase(ROOT)
    for frame, _line in traceback.walk_tb(err.__traceback__):
        path = os.path.normcase(os.path.abspath(frame.f_code.co_filename))
        if path.startswith(root + os.sep) and 'site-packages' not in path:
            last = os.path.relpath(path, root).replace(os.sep, '/')
    if last is None:
        return 'page', 'no frame of this repository'
    return ('core' if last.startswith('lss_core/') else 'page'), last


def spec_files():
    """The sorted SPEC files under the private sets (first non-empty line starts with ``#F``)."""
    found = []
    for top in (private_data.bu(), private_data.private()):
        if not os.path.isdir(top):
            continue
        for root, dirs, files in os.walk(top):
            dirs[:] = [d for d in dirs if d.lower() not in PRUNE and not d.startswith('.')]
            for name in files:
                path = os.path.join(root, name)
                try:
                    if os.path.getsize(path) > MAX_BYTES:
                        continue
                    with open(path, 'r', errors='ignore') as fh:
                        for line in fh:
                            if line.strip():
                                if line.startswith('#F'):
                                    found.append(path)
                                break
                except OSError:
                    continue
    return sorted(set(found))


def _settle(qapp, busy=None, t=900):
    """Handle events until ``busy`` (a model or a page with ``running``) and every worker are done, at most ``t`` s."""
    from expgui import base
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        base.wait_workers(200)
        qapp.processEvents()
        if (busy is None or not busy.running) and not base._LIVE:
            break
    qapp.processEvents()


def _same(a, b, rtol=RTOL_FIT):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.allclose(a, b, rtol=rtol, atol=0, equal_nan=True)


def _exceptions(recorder, fails, fi, where):
    """Count the exceptions the recorder caught as one failure (type names only), then empty it; called before every
    ``sweep.dispose``, which empties it too."""
    if recorder.exceptions:
        names = sorted({t.__name__ for t, _v, _tb in recorder.exceptions})
        fails.append((fi, -1, '%d exception%s %s (%s)' % (len(recorder.exceptions),
                                                         '' if len(recorder.exceptions) == 1 else 's', where,
                                                         ', '.join(names))))
        recorder.exceptions.clear()


def _reduce(qapp, m, scans):
    m.select(list(scans))
    if not m.reduce():
        raise PageFailed('reduce refused', m.error)
    _settle(qapp, m)
    if m.error is not None:
        raise PageFailed('model error', m.error)
    if m.result is None:
        raise PageFailed('no result')
    return m.result


def _peak_numbers(rows):
    return [[p.centre, p.centre_err_total, p.fwhm, p.area, p.d, p.d_err, p.coherence] for p in rows]


def _wants_relax(e):
    """The page's map refused by the core because its rows share no Qxy range, which Relax fills (the core's message
    says so): the series is accepted with Relax on, so the test reduces it again that way instead of drawing past.
    Such a map is not compared with the main window's: its Relax patch gave no map in 900 s on these files."""
    err = e.error
    return err is not None and type(err).__name__ == 'GIDError' and 'Relax' in str(err) and origin(err)[0] == 'core'


def _check_map(r, st, exp, k, fails, fi, remake):
    """The page's result ``r`` (made with ``st``) against the core; returns whether the recipe was remade."""
    from lss_core import gidpeaks, live
    from expgui import divide as D
    res = exp.gid(r.scans, params=dict(response=st['response'], distance=st['distance'],
                                       **D.pre(st.get('divide')).gid_params()),     # #921: the absorbers and the gain
                  axes='Q', relax=bool(st.get('relax')), monitor_doubt=st.get('monitor_doubt'),  # #621: the page's
                  divide_by=D.divide_by(st.get('divide')))
    if not _same(r.gid.data, res.data):
        fails.append((fi, k, 'the map differs from Experiment.gid'))
    if not _same(r.cut, res.cut('Q H', r.band), RTOL):
        fails.append((fi, k, 'the Qxy cut differs from GIDResult.cut'))
    fits = res.fit_cut('Q H', r.band, r.fit_options)
    want = gidpeaks.peak_rows(fits, res.cut_distance_errors('Q H', r.band, fits))
    if len(want) != len(r.peaks) or not _same(_peak_numbers(r.peaks), _peak_numbers(want)):
        fails.append((fi, k, 'the peak table differs from fit_cut'))
    if not _same(r.rod, res.cut('Q V', r.rod_band), RTOL):
        fails.append((fi, k, 'the rod differs from GIDResult.cut'))
    if not np.all(np.isfinite(r.cut[:, 0])) or not np.any(np.isfinite(r.cut[:, 1])):
        fails.append((fi, k, 'the Qxy cut is not finite'))
    if any(p.centre > 0 and not (np.isfinite(p.d) and np.isfinite(p.coherence)) for p in r.peaks):
        fails.append((fi, k, 'a peak\'s d or coherence length is not finite'))
    if remake:
        _call, again, _used, _pts = live.remake(r.cut_recipe, r.scans, exp)
        if not _same(again.cut_data, r.cut, RTOL):
            fails.append((fi, k, 'the recipe does not remake the cut'))
    return remake


def _rows_of(window, scans):
    lw = window.ui.scanListWidget
    out = []
    for k in range(lw.count()):
        words = lw.item(k).text().replace('#S', ' ').split()
        if words and words[0].isdigit() and int(words[0]) in scans:
            out.append(k)
    return out


def _window_map(window, qapp, spec, out, r, st, exp=None):
    """The main window's GID Patch of ``r.scans`` with the page's Response and Distance: its map; None when its
    effective settings are not the page's (``settings differ``, the only case that is not a failure); ``NO_MAP`` when
    the patch gave no map in time (a failure). #921: the window takes the page's normalisation (its worksheet's
    Normalise box) and gain setting; its own frames carry no gain (only Experiment.gid sets it), so with the gain on
    its map is multiplied by the series' gain where every scan shares one (``exp``), and is not compared otherwise."""
    window.prefs['auto_save'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(out)
    qapp.processEvents()
    sweep._select_scans(window, qapp, _rows_of(window, r.scans))
    sweep._select_images(window, qapp, None)
    window.gidParams = dataclasses.replace(window.gidParams, response=st['response'], distance=st['distance'],
                                           normalise=r.gid.params.normalise, gain=r.gid.params.gain)
    window.pilGIDRelax = 1 if st.get('relax') else 0
    if window.gidEffectiveParams() != r.gid.params:
        return None
    scale = 1.0
    if r.gid.params.gain and r.gid.params.normalise != 'photons':
        gains = {round(float(exp._scan_gain(int(n), PreReduction())), 12) for n in r.scans} if exp is not None else set()
        if len(gains) != 1:
            return None                                  # one gain per scan: the window applies none
        scale = gains.pop()
    window.pilGIDData = None
    window.gidPatchPushButton.click()
    end = time.time() + 900
    while getattr(window, 'pilGIDData', None) is None and time.time() < end:
        qapp.processEvents()
        time.sleep(0.05)
    got = getattr(window, 'pilGIDData', None)
    return NO_MAP if got is None else (got if scale == 1.0 else np.asarray(got, float) * scale)


def _draw_pages(qapp, recorder, spec, out, scans, fails, fi, judge):
    """Every GID page, once, in a window of its own; its model's reduction of ``scans`` judged (``judge``)."""
    from expgui import base
    from expgui import gid as G
    from expgui.window import ExperimentWindow
    _exceptions(recorder, fails, fi, 'in the model')
    w = ExperimentWindow(None, spec, 'experiment', out)
    try:
        w.timer.stop()
        w.show()
        m = w.models['gid']
        if scans:
            m.select(list(scans))
        for st in G.PAGES:
            w.goto('gid', st)
            qapp.processEvents()
            page = w.pages[('gid', st)]
            _settle(qapp, m)
            if st == 'raw':
                _settle(qapp, page)
                if scans and page.views is None:
                    judge(PageFailed('Raw data read no frames', page.views_error))
            if st == 'compare':
                page.refresh()
            if not page.isVisible():
                fails.append((fi, -1, 'page %s not shown' % st))
        if scans:
            if m.error is not None:
                judge(PageFailed('the window\'s model kept an error', m.error))
            elif m.result is None:
                fails.append((fi, -1, 'the window\'s model has no result'))
    finally:
        base.wait_workers()
        qapp.processEvents()
        _exceptions(recorder, fails, fi, 'while drawing the pages')     # before dispose, which empties the list
        sweep.dispose(w, qapp, recorder)
        _exceptions(recorder, fails, fi, 'while closing the window')


def test_gid_on_the_private_spec_files(qapp, recorder, window, tmp_path, quiet_logs):
    from expgui import gid as G
    from expgui.window import session_from_spec
    from lss_core.experiment import Experiment
    from lss_core.fitcore import peaks
    files = spec_files()
    if not files:
        pytest.skip('no private SPEC files found')
    indexed = list(enumerate(files))
    seed = os.environ.get('LSS_PRIVATE_EXPGUI_SEED')
    if seed:
        random.Random(seed).shuffle(indexed)
    cap = (os.environ.get('LSS_PRIVATE_EXPGUI_MAX_FILES') or '').strip().lower()
    wanted = int(cap) if cap and cap != 'all' and int(cap) > 0 else None    # accepted files wanted; None: every file
    fails = []
    n = dict(drawn=0, relaxed=0, window_relaxed=0, candidates=0, files=0, compared=0, maps=0, maps_compared=0,
             map_files=0, peaks=0, window_failed=0, remakes=0, window=0, settings_differ=0, burns=0)
    by_origin = dict(core=collections.Counter(), page=collections.Counter())

    def page_failed(e, k, fi, what):
        """The page failed (``e``, a PageFailed): judged by its error's ``origin`` (a refusal of the core: counted;
        the page's own code, a defect, or no error kept: a failure)."""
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
        if wanted is not None and n['files'] >= wanted:    # enough accepted files: the rest are not drawn
            break
        n['drawn'] += 1
        out = str(tmp_path / ('out%d' % fi))
        try:
            exp = Experiment(spec)
        except Exception as e:                     # noqa: BLE001 (the core cannot open it: not the page's failure)
            by_origin['core'][type(e).__name__] += 1
            continue
        before = n['compared']
        try:
            routed = session_from_spec(spec, exp)
            m = G.GIDModel()
            m.open(spec, out, routed, exp=exp)
            maps = [s['scans'] for s in m.series][:MAX_SERIES]
            burns = [s['scans'] for s in m.burns][:MAX_BURNS]
            if not (maps or burns):
                continue
            n['candidates'] += 1
            n['map_files'] += bool(maps)
            for k, scans in enumerate(maps):
                try:
                    try:
                        r = _reduce(qapp, m, scans)
                    except PageFailed as e:
                        if not _wants_relax(e) or m.settings.get('relax'):
                            raise
                        by_origin['core'][type(e.error).__name__] += 1   # the refusal at the default, counted
                        m.settings['relax'] = True       # the core's own advice: Relax fills the corners
                        n['relaxed'] += 1
                        r = _reduce(qapp, m, scans)
                except PageFailed as e:
                    page_failed(e, k, fi, 'map')
                    continue
                n['maps'] += 1
                n['peaks'] += len(r.peaks)
                st = dict(m.made_settings)
                if _check_map(r, st, exp, k, fails, fi, n['remakes'] < MAX_REMAKES):
                    n['remakes'] += 1
                n['compared'] += 1
                n['maps_compared'] += 1
                if st.get('relax'):              # the old window's Relax patch gave no map to compare in 900 s
                    n['window_relaxed'] += 1
                elif n['window'] + n['settings_differ'] + n['window_failed'] < MAX_WINDOW_SERIES:
                    _exceptions(recorder, fails, fi, 'in the model')       # before the window's, so each is named right
                    try:
                        got = _window_map(window, qapp, spec, out + '_mw', r, st, exp)
                    except Exception as e:         # noqa: BLE001 (counted, never named)
                        n['window_failed'] += 1
                        fails.append((fi, k, 'the window raised %s' % type(e).__name__))
                    else:
                        if got is None:
                            n['settings_differ'] += 1
                        elif got is NO_MAP:
                            n['window_failed'] += 1
                            fails.append((fi, k, 'the window\'s GID Patch gave no map'))
                        else:
                            n['window'] += 1
                            if not _same(got, r.gid.data):
                                fails.append((fi, k, 'the main window\'s map differs from the page\'s'))
                    _exceptions(recorder, fails, fi, 'in the main window')
            for k, scans in enumerate(burns):
                page = G.DynamicsPage(m)
                try:
                    page.choose_series(scans)
                    _settle(qapp, page)
                    o = page.result
                    if o is None:
                        page_failed(PageFailed('no run result', page.error), k, fi, 'burn')
                        continue
                    for what, err in (('run', o.run_error), ('burn test', o.burn_error)):
                        if err is not None:
                            page_failed(PageFailed('%s failed' % what, err), k, fi, what)
                    if o.run is not None:
                        want = exp.dynamics(scans, fit=peaks.FitOptions(shape=page.tab.shape()), dose='photons')
                        if len(want.tracks) != len(o.run.tracks) or not all(
                                _same(a.centre, b.centre) for a, b in zip(o.run.tracks, want.tracks)):
                            fails.append((fi, k, 'the run\'s peaks differ from Experiment.dynamics'))
                    if o.burn is not None and o.burn.summary() != exp.burn(int(scans[0]), **o.burn_kw).summary():
                        fails.append((fi, k, 'the burn test differs from Experiment.burn'))
                    if o.run is not None or o.burn is not None:
                        n['burns'] += 1
                        n['compared'] += 1
                except Exception as e:             # noqa: BLE001
                    fails.append((fi, k, 'burn raised %s' % type(e).__name__))
                finally:
                    page.close()
                    page.deleteLater()
            _draw_pages(qapp, recorder, spec, out + '_w', maps[0] if maps else None, fails, fi,
                        lambda e, fi=fi: page_failed(e, -1, fi, 'pages'))
        except Exception as e:                     # noqa: BLE001
            fails.append((fi, -1, 'file raised %s' % type(e).__name__))
        _exceptions(recorder, fails, fi, 'in the model')
        n['files'] += n['compared'] > before       # tested: at least one series compared with the core

    def counts(c):
        return ', '.join('%s %d' % (t, c[t]) for t in sorted(c)) or 'none'
    refused = sum(by_origin['core'].values())                         # what the core refused
    print('private GID: %d files drawn of %d, %d refused by the core, %d maps made again with Relax (not against the '
          'window); ' % (n['drawn'], len(indexed), refused, n['relaxed'])
          + '%d files with a GID series or burn, %d tested, %d series compared with the core; %d maps '
          '(%d compared with the core, %d peaks, %d recipes remade, %d against the window, %d with other window '
          'settings, %d window runs failed), %d burns; errors by origin: the core %d (%s), the page %d (%s); '
          '%d failures'
          % (n['candidates'], n['files'], n['compared'], n['maps'], n['maps_compared'], n['peaks'], n['remakes'],
             n['window'], n['settings_differ'], n['window_failed'], n['burns'], sum(by_origin['core'].values()),
             counts(by_origin['core']), sum(by_origin['page'].values()), counts(by_origin['page']), len(fails)))
    for fi, k, why in fails:
        print('  file index %d, series index %d: %s' % (fi, k, why))
    assert fails == []                                 # a disagreement, or the page failing by a defect
    if not n['candidates']:
        pytest.skip('none of the %d files drawn has a GID series or burn' % n['drawn'])
    if not n['compared']:
        pytest.skip('no series the core accepts in the %d files drawn: %d refused (%s)'
                    % (n['drawn'], refused, counts(by_origin['core'])))
    # parts left untested are said, not failed: a burn alone does not stand for the maps, and a window timeout or
    # raise is already a failure above, so what is left is a sample with no map accepted or no window comparison
    if n['map_files'] and not n['maps_compared']:
        warnings.warn('private GID: files with a GID series, but the core accepted no map in the sample')
    elif n['maps_compared'] and not n['window']:
        warnings.warn('private GID: maps were compared, but no main-window GID Patch with the page\'s settings '
                      '(%d had other settings)' % n['settings_differ'])
