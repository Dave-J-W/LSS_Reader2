"""The experiment layout's Fluorescence on the owner's real SPEC files: private data, not in the repository
(AGENTS.md rule 16; #399). Skipped where they are absent (CI).

The files are found at run time by walking ``private_data.bu()`` and ``private_data.private()`` (the controller may
point ``LSS_BU_DIR`` at a large tree). A SPEC file is a text file whose first non-empty line starts with ``#F``; only
that line is read. Folders named pilatus, vortex, do_files, images, mca or __pycache__ and hidden ones are not
entered while looking for SPEC files (the spectra in a file's ``mca`` folder are still read, by the core, when a
series is reduced), and a file over 200 MB is left out. The files are sorted, so the indices in a failure report are
stable.

Per file (``expgui.fluo.FluoModel`` in a temporary output folder), the model's series of Fluorescence's kinds
('xfntr', 'energy' and the runs of MCA scans no series took) are split as the page splits them
(``fluo.mode_of``: EXAFS when every scan is an escan, else XFNTR):

- up to 2 XFNTR series reduced with Fit lines over the strongest line ± ``dynamics.LINE_HALF_KEV`` (the test's choice
  of range; the page guesses none): the rows equal ``FluorescenceResult.fit_lines`` with the recipe's settings, NaN
  where the core's are; the recipe remakes them; with per-element results, those equal fitlines' path on the core's
  inputs;
- on up to ``MAX_WINDOW_SERIES`` series in the whole run (the first fitted ones visited, for the cost: with
  ``LSS_PRIVATE_EXPGUI_SEED`` set they are other files'), the main window's Fit lines on the same scans and range
  gives the same rows and, with elements, the same per-element rows (ruling 9 of the plan: the window's per-element
  spectra come from its widgets, the page's from the core);
- up to 2 EXAFS series (the default box, else the strongest line ± 0.275 keV): the rows equal ``Experiment.exafs``;
- up to 2 fluorescence burns ('burn-fluo'): Dynamics' intensities equal ``Experiment.burn_fluorescence``'s;
- every Fluorescence page drawn once in an ``ExperimentWindow`` of its own, freed afterwards, its model's reduction
  judged as the others (an error by where it was raised, below; no result is a failure); exceptions counted before
  ``sweep.dispose``, which empties the recorder.

Fitted numbers (Fit lines' rows, the remake, the per-element rows, the window's rows, the burn's intensities) are
compared to ``RTOL_FIT`` = 1e-6 relative: the page, the core and the window on one machine (a fit's float kernels may
differ by about 1e-7 between paths); arithmetic (the EXAFS rows) to ``RTOL`` = 1e-10.

Where the page fails, the error it kept is judged by where it was raised (``origin``; I1 of part 2's final review:
calling the page's own job again could not tell its own failure from the core's): the innermost frame of this
repository's code in its traceback (for a ``fluo.FitFailed``, in its cause's). Under ``lss_core/`` the case is
counted as "the core fails too", not as a page failure: an honest refusal of the core (an absorber whose factor is
not known, an MCA file missing beside the SPEC file); so is a file ``Experiment`` cannot open. Anywhere else (the
page's own code in ``expgui/``, the window, the views), with no exception, or a TypeError, AttributeError or NameError
even from the core (a defect, never an honest refusal), it is a failure. The counts are printed by origin and by
exception type. A file is tested (accepted) when at least one of its series was compared with the core; with none
accepted the test skips (the XFNTR series compared are counted apart; a sample may have none). Failures are kept
as (file index, series index, short reason) and never name a file, a path, a scan
number, a date or an element (a reason may name a module of this repository). One summary line of counts is printed
at the end, and no log record is made while it runs (``quiet_logs``: the captured log a failure prints could hold an
exception's text, which may carry a SPEC file's path; M13).
The files are drawn from the sorted list shuffled with the fixed seed ``SEED``, until ``MAX_FILES`` (10) of them are
accepted (at least one series compared with the core) or the list runs out, so that ``pytest -m private`` stays
usable (#677: over every file it ran past 25 min, and its xdist worker died, taking the whole private run with it).
A file whose every series the core refuses is drawn past, not tested: a capped sample of refused files tested the
sampler, not the page (main man, 2026-12-24). ``LSS_PRIVATE_EXPGUI_MAX_FILES`` sets how many accepted files are
wanted, ``all`` (or 0) every file, for a run asked for on purpose (the nightly runner); ``LSS_PRIVATE_EXPGUI_SEED``
sets the seed, and set empty keeps the sorted order. With no series accepted the test skips, saying how many the core
refused; it fails only where the page and the core disagree on an accepted series (or the page fails by a defect).
"""
import collections
import logging
import os
import random
import time
import traceback

import numpy as np
import pytest

import private_data
import sweep

pytestmark = [pytest.mark.private, pytest.mark.gui]

PRUNE = {'pilatus', 'vortex', 'do_files', 'images', 'mca', '__pycache__'}
MAX_BYTES = 200 * 1024 * 1024
RTOL = 1e-10                  # arithmetic: the EXAFS rows
RTOL_FIT = 1e-6               # fitted numbers, on one machine (the golden test allows 1e-5 across CI's runners)
MAX_SERIES = 2
MAX_WINDOW_SERIES = 3
MAX_FILES = 10                # accepted files wanted by default (#677); LSS_PRIVATE_EXPGUI_MAX_FILES=all: every one
SEED = '677'                  # the default seed of the shuffle before the cap
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # this repository
DEFECTS = (TypeError, AttributeError, NameError)                        # never an honest refusal, wherever raised


class PageFailed(RuntimeError):
    """The model refused or kept an error; ``error`` is what it kept (None for a refusal)."""

    def __init__(self, why, error=None):
        super().__init__(why)
        self.error = error


@pytest.fixture
def quiet_logs():
    """No log record is made while the test runs (M13 of part 2's final review): pytest prints the captured log of a
    failure, and an exception's text (the window's log.exception, the main window's logs) may carry a SPEC file's
    path."""
    logging.disable(logging.CRITICAL)
    try:
        yield
    finally:
        logging.disable(logging.NOTSET)


def cause(err):
    """The exception that failed: ``err``, or for a ``fluo.FitFailed`` (Fit lines' words around Fit lines' own
    exception) the exception it was raised from."""
    from expgui import fluo as F
    seen = set()
    while isinstance(err, F.FitFailed) and err.__cause__ is not None and id(err) not in seen:
        seen.add(id(err))
        err = err.__cause__
    return err


def origin(err):
    """(where, module) ``err`` was raised (its ``cause``): the innermost frame of this repository's code in its
    traceback (library and standard-library frames skipped: a numpy error is the caller's); where is 'core' when that
    module is under ``lss_core/``, else 'page' (``expgui/``, the window, the views: the code under test). An error
    with no traceback of this repository is 'page' (nothing shows that the core made it)."""
    last = None
    for frame, _line in traceback.walk_tb(cause(err).__traceback__):
        path = os.path.normcase(os.path.abspath(frame.f_code.co_filename))
        root = os.path.normcase(ROOT)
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


def _settle(qapp, busy=None, t=600):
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


def _same(a, b, rtol=RTOL):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.allclose(a, b, rtol=rtol, atol=0, equal_nan=True)


def _exceptions(recorder, fails, fi, where):
    """Count the exceptions the recorder caught as one failure (type names only), then empty it; called before every
    ``sweep.dispose``, which empties it too (I2 of part 1's final review)."""
    if recorder.exceptions:
        names = sorted({t.__name__ for t, _v, _tb in recorder.exceptions})
        fails.append((fi, -1, '%d exception%s %s (%s)' % (len(recorder.exceptions),
                                                         '' if len(recorder.exceptions) == 1 else 's', where,
                                                         ', '.join(names))))
        recorder.exceptions.clear()


def _range_ev(exp, scans, channels=None):
    """'lo:hi' eV around the strongest line of ``scans`` (lss_core.dynamics.strongest_line), or None (also where the
    core cannot find one: it raised)."""
    from lss_core import dynamics
    try:
        e = dynamics.strongest_line(exp, scans, channels)
    except Exception:                          # noqa: BLE001 (the core's own search failed: no range known)
        return None
    if e is None:
        return None
    return '%g:%g' % ((e - dynamics.LINE_HALF_KEV) * 1000.0, (e + dynamics.LINE_HALF_KEV) * 1000.0)


def _reduce(qapp, m, scans, **settings):
    """The model's result of ``scans`` with ``settings`` added to its own; PageFailed where it refused or kept an
    error."""
    m.select(list(scans))
    m.settings.update(settings)
    if not m.reduce():
        raise PageFailed('reduce refused', m.error)
    _settle(qapp, m)
    if m.error is not None:
        raise PageFailed('model error', m.error)
    if m.result is None:
        raise PageFailed('no result')
    return m.result


def _check_xfntr(m, exp, k, fails, fi):
    """The page's XFNTR result against the core: its rows, its recipe's remake, its per-element rows."""
    from expgui import fluo as F
    from lss_core import fitlines, live, mcaelements_store
    r = m.result
    if r.outcome is None or r.outcome.empty:
        return
    kw = F.fluo_kwargs(m.made_settings)
    ref = exp.fluorescence(r.scans, **kw)
    keys = fitlines.FIT_LINES_KEYS + ('pileup',)                  # #421: the correction the page made, if any
    ref.fit_lines(**{kk: v for kk, v in r.outcome.lines_fit.items() if kk in keys})
    if not _same(r.flu.rows, ref.rows, RTOL_FIT):
        fails.append((fi, k, 'XFNTR rows differ from fit_lines'))
    _call, res, _used, _pts = live.remake(r.recipe, r.scans, exp)
    if not _same(res.rows, r.flu.rows, RTOL_FIT):
        fails.append((fi, k, 'the recipe does not remake the rows'))
    if r.elements is not None:
        flu = exp.fluorescence(r.scans, elements=True, **kw)
        inputs = fitlines.elements_inputs(flu)
        if inputs is None:
            fails.append((fi, k, 'per-element rows on the page, none from the core'))
            return
        spectra, dt = inputs
        eo = fitlines.elements_options(r.plan, dt, fitlines.pars_beams(r.pars))     # #642: the beams, as the page
        d = fitlines.elements_rows(fitlines.run_elements(spectra, r.plan.data, eo, r.flu.lines),
                                   list(range(len(r.pars))), r.pars, pileup=r.plan.pileup)[1]   # #421
        if d is None or not _same(mcaelements_store.long_rows(r.elements)[0], mcaelements_store.long_rows(d)[0],
                                  RTOL_FIT):
            fails.append((fi, k, 'per-element rows differ'))


def _window_rows(window, qapp, spec, out, scans, rng):
    """The main window's Fit lines on ``scans`` (every spectrum) over ``rng``: (rows, per-element long rows or
    None)."""
    from lss_core import mcaelements_store
    os.makedirs(out, exist_ok=True)
    window.prefs['auto_save'] = False
    window.prefs['save_asks_note'] = False
    window.openSpecFile(fname=spec)
    window.directory = out
    qapp.processEvents()
    window.ui.PlotWidget.setCurrentWidget(window.ui.mcaTab)
    lw = window.ui.scanListWidget
    rows = []
    for k in range(lw.count()):
        words = lw.item(k).text().replace('#S', ' ').split()
        if words and words[0].isdigit() and int(words[0]) in scans:
            rows.append(k)
    sweep._select_scans(window, qapp, rows)
    sweep._select_images(window, qapp, None)
    window.mcaIntData = []                     # nothing of an earlier file's fit can be read as this one's
    window.mcaElementsData = None
    window.ui.mcaRanLineEdit.setText(rng)
    window.mcaFitLines()
    qapp.processEvents()
    d = getattr(window, 'mcaElementsData', None)
    return window.mcaIntData, (mcaelements_store.long_rows(d)[0] if d is not None else None)


def _draw_pages(qapp, recorder, spec, out, scans, settings, fails, fi, judge):
    """Every Fluorescence page, once, in a window of its own; its model's reduction of ``scans`` with ``settings``
    judged (``judge``, a PageFailed: an error by its origin; no result is a failure)."""
    from expgui import base
    from expgui import fluo as F
    from expgui.window import ExperimentWindow
    _exceptions(recorder, fails, fi, 'in the model')
    w = ExperimentWindow(None, spec, 'experiment', out)
    try:
        w.timer.stop()
        w.show()
        m = w.models['fluorescence']
        if scans:
            m.select(list(scans))
            m.settings.update(settings)
            m.reduce()
        _settle(qapp, m)
        if scans:
            if m.error is not None:
                judge(PageFailed('the window\'s model kept an error', m.error))
            elif m.result is None:
                fails.append((fi, -1, 'the window\'s model has no result'))
        for st in F.PAGES:
            w.goto('fluorescence', st)
            qapp.processEvents()
            page = w.pages[('fluorescence', st)]
            if st == 'reduce':
                for k in range(page.tabs.count()):
                    page.tabs.setCurrentIndex(k)
                    qapp.processEvents()
            if st == 'compare':
                page.refresh()
            if not page.isVisible():
                fails.append((fi, -1, 'page %s not shown' % st))
        _settle(qapp, m)
    finally:
        base.wait_workers()
        qapp.processEvents()
        _exceptions(recorder, fails, fi, 'while drawing the pages')     # before dispose, which empties the list
        sweep.dispose(w, qapp, recorder)
        _exceptions(recorder, fails, fi, 'while closing the window')


def test_fluorescence_on_the_private_spec_files(qapp, recorder, window, tmp_path, quiet_logs):
    from expgui import fluo as F
    from expgui.window import session_from_spec
    from lss_core import exafs as ex
    from lss_core import mcaelements_store
    from lss_core.experiment import Experiment
    files = spec_files()
    if not files:
        pytest.skip('no private SPEC files found')
    indexed = list(enumerate(files))
    seed = os.environ.get('LSS_PRIVATE_EXPGUI_SEED', SEED)
    if seed:
        random.Random(seed).shuffle(indexed)
    cap = os.environ.get('LSS_PRIVATE_EXPGUI_MAX_FILES', '').strip().lower() or str(MAX_FILES)
    wanted = int(cap) if cap != 'all' and int(cap) > 0 else None     # accepted files wanted; None: every file
    fails = []
    n = dict(drawn=0, candidates=0, files=0, compared=0, xfntr=0, xfntr_compared=0, empty=0, no_range=0, elements=0,
             window=0, exafs=0, burn=0)
    by_origin = dict(core=collections.Counter(), page=collections.Counter())   # exception type names, by origin

    def page_failed(e, k, fi, what):
        """The page failed (``e``, a PageFailed): the error it kept is judged by its ``origin``. Raised in the core
        (``lss_core/``), and not a defect (``DEFECTS``): "the core fails too", counted by type. Raised in the page's
        own code or anywhere else in this repository, a defect wherever raised, or no error kept: a failure."""
        if e.error is None:
            by_origin['page']['no exception'] += 1
            fails.append((fi, k, '%s: page failed (%s) with no exception kept' % (what, e)))
            return
        where, module = origin(e.error)
        err = cause(e.error)
        name = type(err).__name__
        by_origin[where][name] += 1
        if where == 'core' and not isinstance(err, DEFECTS):
            return
        fails.append((fi, k, '%s: page failed (%s, %s raised in %s%s)'
                      % (what, e, name, module, ', a defect' if isinstance(err, DEFECTS) else '')))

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
            m = F.FluoModel()
            m.open(spec, out, routed, exp=exp)
            mine = [list(s['scans']) for s in m.series if s['kind'] in ('xfntr', 'energy', F.MCA) and s['scans']]
            modes = [F.mode_of(exp, scans) for scans in mine]
            xfntr = [s for s, md in zip(mine, modes) if md == 'xfntr'][:MAX_SERIES]
            energy = [s for s, md in zip(mine, modes) if md == 'exafs'][:MAX_SERIES]
            burns = [list(s['scans']) for s in m.series if s['kind'] == 'burn-fluo' and s['scans']][:MAX_SERIES]
            if not (xfntr or energy or burns):
                continue
            n['candidates'] += 1
            drawn = None
            for k, scans in enumerate(xfntr):
                rng = _range_ev(exp, scans)
                if rng is None:
                    n['no_range'] += 1
                    continue
                try:
                    _reduce(qapp, m, scans, range_ev=rng)
                except PageFailed as e:
                    page_failed(e, k, fi, 'XFNTR')
                    continue
                except Exception as e:             # noqa: BLE001 (counted, never named)
                    fails.append((fi, k, 'XFNTR raised %s' % type(e).__name__))
                    continue
                fitted = m.result.outcome is not None and not m.result.outcome.empty
                try:
                    n['xfntr'] += 1
                    n['empty'] += not fitted
                    n['elements'] += m.result.elements is not None
                    _check_xfntr(m, exp, k, fails, fi)
                    n['compared'] += fitted        # an empty outcome has no rows to compare (_check_xfntr)
                    n['xfntr_compared'] += fitted
                    drawn = drawn or (scans, dict(range_ev=rng))
                except Exception as e:             # noqa: BLE001
                    fails.append((fi, k, 'XFNTR check raised %s' % type(e).__name__))
                    continue
                _exceptions(recorder, fails, fi, 'in the model')    # before the window's, so each is named right
                if n['window'] < MAX_WINDOW_SERIES and fitted:
                    try:
                        rows, el = _window_rows(window, qapp, spec, str(tmp_path / ('w%d_%d' % (fi, k))), scans, rng)
                        n['window'] += 1
                        if not _same(rows, m.result.flu.rows, RTOL_FIT):
                            fails.append((fi, k, 'the window\'s rows differ from the page\'s'))
                        if (el is None) != (m.result.elements is None) or (
                                el is not None and not _same(el, mcaelements_store.long_rows(m.result.elements)[0],
                                                             RTOL_FIT)):
                            fails.append((fi, k, 'the window\'s per-element rows differ from the page\'s'))
                    except Exception as e:         # noqa: BLE001
                        fails.append((fi, k, 'the window raised %s' % type(e).__name__))
                    _exceptions(recorder, fails, fi, 'in the main window')
            for k, scans in enumerate(energy):
                try:
                    box = ex.default_box(exp, scans)
                except ValueError:
                    rng = _range_ev(exp, scans)
                    if rng is None:
                        n['no_range'] += 1
                        continue
                    lo, hi = (float(t) / 1000.0 for t in rng.split(':'))
                    box = ((lo + hi) / 2 - ex.DEFAULT_BOX_HALF_KEV, (lo + hi) / 2 + ex.DEFAULT_BOX_HALF_KEV)
                except Exception as e:             # noqa: BLE001
                    fails.append((fi, k, 'EXAFS default box raised %s' % type(e).__name__))
                    continue
                box = tuple(float(v) for v in box)
                try:
                    r = _reduce(qapp, m, scans, exafs_window=box)
                except PageFailed as e:
                    page_failed(e, k, fi, 'EXAFS')
                    continue
                except Exception as e:             # noqa: BLE001
                    fails.append((fi, k, 'EXAFS raised %s' % type(e).__name__))
                    continue
                try:
                    n['exafs'] += 1
                    st = m.made_settings
                    want = exp.exafs(scans, window=box, fitted=bool(st.get('exafs_fit')), channels=st['channels'],
                                     monitor=st['monitor'], monitor_gain=st['monitor_gain'],
                                     absorbers=st['absorbers'], errors=st['errors'])
                    if r.exafs is None or not _same(r.exafs.rows, want.rows, RTOL):
                        fails.append((fi, k, 'EXAFS rows differ'))
                    n['compared'] += 1
                    drawn = drawn or (scans, dict(exafs_window=box))
                except Exception as e:             # noqa: BLE001
                    fails.append((fi, k, 'EXAFS check raised %s' % type(e).__name__))
            for k, scans in enumerate(burns):
                page = None
                try:
                    page = F.DynamicsPage(m)
                    page.choose_series(scans)
                    _settle(qapp, page)
                    kw = page.kwargs()
                    if page.result is None:
                        page_failed(PageFailed('no burn result', page.error), k, fi, 'burn')
                        continue
                    want = exp.burn_fluorescence(scans, **kw)
                    n['burn'] += 1
                    if not _same(page.result.values['intensity'][0], want.values['intensity'][0], RTOL_FIT):
                        fails.append((fi, k, 'burn intensities differ'))
                    n['compared'] += 1
                except Exception as e:             # noqa: BLE001
                    fails.append((fi, k, 'burn raised %s' % type(e).__name__))
                finally:
                    if page is not None:
                        page.close()
                        page.deleteLater()
            scans, settings = drawn or ((xfntr or energy or burns)[0], {})
            _draw_pages(qapp, recorder, spec, out + '_w', scans, settings, fails, fi,
                        lambda e, fi=fi: page_failed(e, -1, fi, 'pages'))
        except Exception as e:                     # noqa: BLE001
            fails.append((fi, -1, 'file raised %s' % type(e).__name__))
        _exceptions(recorder, fails, fi, 'in the model')
        n['files'] += n['compared'] > before       # tested: at least one series compared with the core
    def counts(c):
        return ', '.join('%s %d' % (t, c[t]) for t in sorted(c)) or 'none'
    refused = sum(by_origin['core'].values()) + n['no_range']        # what the core refused (or found no line in)
    print('private Fluorescence: %d files drawn of %d, %d refused by the core; ' % (n['drawn'], len(indexed), refused)
          + '%d files with a fluorescence series, %d tested, %d series compared with the core; '
          '%d XFNTR series (%d compared, %d with no line fitted, %d with elements, %d against the window), %d EXAFS, '
          '%d burns, %d with no range found; errors by origin: the core %d (%s), the page %d (%s); %d failures'
          % (n['candidates'], n['files'], n['compared'], n['xfntr'], n['xfntr_compared'], n['empty'], n['elements'],
             n['window'], n['exafs'], n['burn'], n['no_range'], sum(by_origin['core'].values()),
             counts(by_origin['core']), sum(by_origin['page'].values()), counts(by_origin['page']), len(fails)))
    for fi, k, why in fails:
        print('  file index %d, series index %d: %s' % (fi, k, why))
    assert fails == []
    if not n['candidates']:
        pytest.skip('none of the %d files drawn has a fluorescence series' % n['drawn'])
    if not n['compared']:
        pytest.skip('no series the core accepts in the %d files drawn: %d refused (no range found %d; the core\'s '
                    'errors: %s)' % (n['drawn'], refused, n['no_range'], counts(by_origin['core'])))
