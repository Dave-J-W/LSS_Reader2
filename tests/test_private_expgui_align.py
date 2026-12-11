"""The experiment layout's Alignment & beam on the owner's real SPEC files: private data, not in the repository
(AGENTS.md rule 16; #399). Skipped where they are absent (CI).

The files are found at run time by walking ``private_data.bu()`` and ``private_data.private()`` (the controller may
point ``LSS_BU_DIR`` at a large tree). A SPEC file is a text file whose first non-empty line starts with ``#F``; only
that line is read. Folders named pilatus, vortex, do_files, images, mca or __pycache__ and hidden ones are not
entered, and a file over 200 MB is left out. The files are sorted, so the indices in a failure report are stable.

Per file (``expgui.align.AlignModel`` in a temporary output folder):

- up to 3 alignment or height scans, from the model's own series list, reduced: the curves and fits equal
  ``Experiment.curve(..., fit=True)`` in x, y, err, the fit's kind and its centre, to 1e-12 relative;
- when the file has 2 or more height scans at different incidences, the model's g_l2 equals
  ``alignment.fit_g_l2`` on the same angles and centres (the files that did are counted);
- every Alignment page is drawn once in an ``ExperimentWindow`` of its own, freed afterwards.

Failures are kept as (file index, scan index, short reason) and never name a file, a path, a scan number or a date.
One summary line is printed at the end. ``LSS_PRIVATE_EXPGUI_MAX_FILES`` caps the files (default: every one);
``LSS_PRIVATE_EXPGUI_SEED``, when set, shuffles the sorted list with that seed before the cap, so a capped run
samples across the tree.
"""
import os
import random
import time

import numpy as np
import pytest

import private_data
import sweep

pytestmark = [pytest.mark.private, pytest.mark.gui]

PRUNE = {'pilatus', 'vortex', 'do_files', 'images', 'mca', '__pycache__'}
MAX_BYTES = 200 * 1024 * 1024
RTOL = 1e-12
MAX_SCANS = 3
MAX_ANGLES = 4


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


def _settle(qapp, model=None, t=120):
    from expgui import base
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        base.wait_workers(200)
        qapp.processEvents()
        if (model is None or not model.running) and not base._LIVE:
            break
    qapp.processEvents()


def _reduce(qapp, model, scans):
    model.select(list(scans))
    if not model.reduce():
        raise RuntimeError('reduce refused')
    _settle(qapp, model)
    if model.error is not None:
        raise RuntimeError('model error')


def _same(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.allclose(a, b, rtol=RTOL, atol=0, equal_nan=True)


def _centre(fit):
    return fit.peaks[0].centre if fit is not None and fit.peaks else None


def _check_scan(model, exp, n, k, fails, fi):
    """The model's curve and fit of scan ``n`` against the core's."""
    r = model.result
    if n in r.failed:
        try:
            from expgui import align as A
            x, y, mon = A.columns_for(exp.scans[n], model.settings)
            exp.curve(n, x, y, **A.curve_kwargs(model.settings))
        except Exception:                      # noqa: BLE001 (the core fails too: the page said so)
            return
        fails.append((fi, k, 'page failed where the core did not'))
        return
    x, y, mon = r.columns[n]
    from expgui import align as A
    want = exp.curve(n, x, y, **A.curve_kwargs(model.settings))
    got = r.curves[n]
    for a in ('x', 'y', 'err'):
        if not _same(getattr(got, a), getattr(want, a)):
            fails.append((fi, k, 'curve %s differs' % a))
            return
    f, wf = r.fits.get(n), want.fit
    if getattr(f, 'kind', '') != getattr(wf, 'kind', ''):
        fails.append((fi, k, 'fit kind differs'))
        return
    c, wc = _centre(f), _centre(wf)
    if (c is None) != (wc is None) or (c is not None and not _same(c, wc)):
        fails.append((fi, k, 'fit centre differs'))


def _g_l2_scans(m):
    """Height scans of the file at different incidences: ([scan], [incidence deg])."""
    from lss_core import alignment
    from lss_core.fitcore import peaks
    seen, scans, alphas = set(), [], []
    for s in m.series:
        for n in s['scans']:
            sc = m.exp.scans.get(int(n))
            if sc is None or not peaks.is_height_scan(sc.command):
                continue
            try:
                a = alignment.incidence_deg(sc.parameters)
            except (KeyError, TypeError, IndexError, ValueError):
                continue
            if not np.isfinite(a) or round(a, 6) in seen:
                continue
            seen.add(round(a, 6))
            scans.append(int(n))
            alphas.append(a)
    return scans[:MAX_ANGLES], alphas[:MAX_ANGLES]


def _check_g_l2(qapp, m, exp, fails, fi):
    """True when the file had two or more height scans at different incidences and the g_l2 path was checked."""
    from expgui import align as A
    from lss_core import alignment
    scans, alphas = _g_l2_scans(m)
    if len(scans) < 2:
        return False
    _reduce(qapp, m, scans)
    used, alpha, centres, g_l2, _g3, _left = m.geometry_inputs()
    if len(set(round(a, 6) for a in alpha)) < 2:
        return False                           # too few fitted centres at different angles to fit
    ref_c, ref_g = [], []
    for n in used:
        x, y, _mon = m.result.columns[n]
        f = exp.curve(n, x, y, **A.curve_kwargs(m.settings)).fit
        ref_c.append(float(format(f.peaks[0].centre, '.3f')))
        ref_g.append(exp.scans[n].parameters.get('g_l2'))
    if not _same(centres, ref_c):
        fails.append((fi, -1, 'g_l2 centres differ'))
        return True
    if any(v is None for v in ref_g):
        return False
    try:
        want = alignment.fit_g_l2(alpha, ref_c, ref_g)
    except ValueError:
        want = None
    try:
        got = m.geometry('g_l2')
    except ValueError:
        got = None
    if (want is None) != (got is None):
        fails.append((fi, -1, 'g_l2 fit and the core disagree on refusing'))
    elif want is not None and not (_same(got.offset, want.offset) and _same(got.length, want.length)):
        fails.append((fi, -1, 'g_l2 differs'))
    return True


def _exceptions(recorder, fails, fi, where):
    """Count the exceptions the recorder caught since it was last emptied as one failure (their type names only,
    never a message: it could name a file), then empty it. ``sweep.dispose`` empties it too, so this is called
    before every dispose (I2 of the final review: counted after it, a page that raised was reported as 0
    failures)."""
    if recorder.exceptions:
        names = sorted({t.__name__ for t, _v, _tb in recorder.exceptions})     # (type, value, traceback)
        fails.append((fi, -1, '%d exception%s %s (%s)' % (len(recorder.exceptions),
                                                         '' if len(recorder.exceptions) == 1 else 's', where,
                                                         ', '.join(names))))
        recorder.exceptions.clear()


def _draw_pages(qapp, recorder, spec, out, series_scans, fails, fi):
    """Every Alignment page, once, in a window of its own."""
    from expgui import align as A
    from expgui import base
    from expgui.window import ExperimentWindow
    _exceptions(recorder, fails, fi, 'in the model')
    w = ExperimentWindow(None, spec, 'experiment', out)
    try:
        w.timer.stop()
        w.show()
        m = w.models['alignment']
        if series_scans:
            m.select(list(series_scans))
            m.reduce()
        _settle(qapp, m)
        for st in A.PAGES:
            w.goto('alignment', st)
            qapp.processEvents()
            page = w.pages[('alignment', st)]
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


def test_alignment_on_the_private_spec_files(qapp, recorder, tmp_path):
    from expgui import align as A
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
    fails, tested, scans_done, g_l2_files = [], 0, 0, 0
    for fi, spec in indexed:
        out = str(tmp_path / ('out%d' % fi))
        try:
            m = A.AlignModel()
            m.open(spec, out, [])
            picked = []
            for s in m.series:
                if s['kind'] in A.KINDS and s['scans'] and int(s['scans'][0]) not in picked:
                    picked.append(int(s['scans'][0]))
                if len(picked) == MAX_SCANS:
                    break
            if not picked:
                continue
            tested += 1
            exp = Experiment(spec)
            _reduce(qapp, m, picked)
            scans_done += len(picked)
            for k, n in enumerate(picked):
                try:
                    _check_scan(m, exp, n, k, fails, fi)
                except Exception as e:             # noqa: BLE001 (counted, never named)
                    fails.append((fi, k, 'check raised %s' % type(e).__name__))
            try:
                if _check_g_l2(qapp, m, exp, fails, fi):
                    g_l2_files += 1
            except Exception as e:                 # noqa: BLE001
                fails.append((fi, -1, 'g_l2 check raised %s' % type(e).__name__))
            _draw_pages(qapp, recorder, spec, out + '_w', picked, fails, fi)
        except Exception as e:                     # noqa: BLE001
            fails.append((fi, -1, 'file raised %s' % type(e).__name__))
        _exceptions(recorder, fails, fi, 'in the model')
    print('private Alignment: %d files tested, %d scans, %d with g_l2, %d failures'
          % (tested, scans_done, g_l2_files, len(fails)))
    for fi, n, why in fails:
        print('  file index %d, scan index %d: %s' % (fi, n, why))
    if not tested:
        pytest.skip('none of the %d candidate files has an alignment scan' % len(indexed))
    assert tested >= 1
    assert fails == []
