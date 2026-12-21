# MCA live display (#743) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** While Fit lines runs, every display fills in point by point instead of only at the end, as the owner
answered on #743 (the issue on drawing Fit lines' results as they come, and not freezing) in comment 7879611371 on
2026-12-20:
- (a) all the displays: the result pane (Spectra sub-tab), the Elements sub-tab, the Fit check with its 1/2/4 panels,
  and the 'Element checks' sub-tab;
- (b) a display switched to mid-run catches up at once and goes on live;
- (e) after Stop, what was drawn stays, marked "stopped at k of n — not saved", and nothing is written;
- (f) Combined fills in point by point.

**Architecture:**
- **The point is made in the job.** Each job (`procjob.fit_line_series`, `procjob.fit_elements_job`) builds, per
  point, a picklable `fitlines.LivePoint` with the sum's row, each element's and Combined's (I, dI) and the fits to
  draw. It emits it as `('point', k, LivePoint)` through `progress.emit`, beside today's `('xeray', k, fit)` and
  `('fit', k, fit)`, which stay. The builder (`fitlines.LiveRows`) uses the landing's own rules and code, so the live
  point equals the landed point to the bit (that equality is the test of the payload).
- **The live state lives apart from the results.** `views/mcalive.py` (new, GUI-free) holds `LiveState`: the run's
  points so far, the Fit check's fits, `stopped`, and the result pane's `dirty` flag. It also holds `PaneLive`, the
  result pane's artists, moved in place. The window keeps it in `self.mcaLiveShow`. It never assigns `mcaIntData`,
  `mcaElementsData`, `mcaLineFits`, `mcaXeRayFits`, `mcaMainResult`, `mcaFitCurves`, `mcaLinesFit`, the previews'
  caches or `mcaCheckCache`. `self.mcaLive` stays today's run flag (a dict, the sum stage only), so its three readers
  (`mcaCheckChangedLater`, `mcaPartnerCurrent`, `mcaCheckState`) keep today's behaviour.
- **Only the display on show is drawn,** in `on_partial` on the window's thread. The others are marked dirty and
  caught up when shown: the sub-tab pages by `mcaCheckRefresh` (their entries' own `dirty`), the result pane by
  `mcaLivePaneCatchUp` at the top of `mcaCheckRefresh`.
  - The result pane and the Fit check's (b) and (c) are updated in place or blitted.
  - The Elements page and Element checks are drawn whole at most once a second, with the newest point.
- **The landing replaces the live drawing with the results, as today.** The recommended fit keeps today's path.

**Tech Stack:** Python 3, PyQt5, matplotlib (Qt5Agg / Agg), numpy, pytest + pytest-xdist; the reader's `window`,
`qapp` and `recorder` fixtures; `views/heartbeat.py` for the measurements.

**Spec:** the owner's answers on #743 (comment 7879611371). Read that comment, and this plan's "Not in this plan"
section, before starting.

## Global Constraints

- Never open, list or read anything under `sample_data/` (except `sample_data/NX_school`), `Y:\`, `Z:\`, `T:\`, a
  network drive, or a folder named `private`. Don't run `tests/test_private_*`.
- Never write a local file path or an account name into any committed file. Refer to the interpreter as
  `git config lss.python`: run `"$(git config lss.python)" -m pytest …`.
- Never weaken a test (rule 1). One defect or feature per commit. Stage files by name (never `git add -A`). Edit
  Python with the file tools, or with scripts written to files (never heredoc-patched). Check pytest's exit code
  (`echo "exit $?"` after each run).
- Commits end with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Every number named in a commit message gets a sentence saying what it is (rule 18), e.g. "#743 (drawing Fit
  lines' results as they come)".
- Don't change `lss_core/fitcore/` (gidder's lane). This plan needs no change there: `model.fit_sum` already takes
  `on_point`, and `model.fit_rest` takes `on_point` too.
- Tests: `-n 2 -p no:cacheprovider`. Run GUI tests with `LSS_TEST_SCREEN=portrait` once per task. GUI tests use the
  `window`, `qapp` and `recorder` fixtures and end with `assert recorder.exceptions == []`.
- The MCA tab fingerprint is regenerated only where a task changes a control or a text of the tab, with
  `LSS_UPDATE_MCA_TAB=1 "$(git config lss.python)" -m pytest tests/test_gui_mca_tab_fingerprint.py -n0 -p no:cacheprovider`
  and the reason in the commit.
- Before the first change to `mainwindow.py`, say so on #743 (AGENTS.md "Sessions and coordination").
- Pull requests carry `card: none — GUI display; no number changes (the live points equal the landed ones to the
  bit)` (AGENTS.md rule 17).

## Not in this plan (waiting on rulings; hooks only, no code)

- **(d) the recommended fit stays as today:** nothing live, one draw at the end.
  - The hook: `Plan.engine_kwargs(live=True)` passes `live` (and `pileup`) only when not recommended, and
    `mcaFitLines` calls `mcaLiveStart` only then. A later live pass would emit `('point', …)` from
    `procjob.fit_line_series_recommended` and reuse `LiveState` unchanged.
- **(c) which element panel (b) shows: today's behaviour stays.**
  - The live elements reach only the Elements layout (`mcaCheckState`'s override is limited to
    `mcacheck.ELEMENTS`). Panel (b)'s element (`mcaCheckElement`, its `elements_at`) is untouched.
  - Under 'two-models', before the first element point, the Elements page still follows the live pick with the
    last run's elements (the inventory's quirk), as today.
- **What a Stop in the per-element stage writes:** the sum stays saved as today (`mcaMainNotWritten(both,'stopped')`,
  `ELEMENTS_STOPPED`, the automatic save of the sum). Only the drawing rule (e) is added (`mcaLiveStopped`).
- **Bringing the Fit check forward at the press stays** (`mcaShowFitCheck(later=True)`, untouched).

## Where the code bends the brief (argued, not dropped)

1. **The pile-up correction of the elements is applied on arrays of the series' length in the job.**
   `fitlines.LiveRows` keeps the points so far and calls `pileup.correct_elements_fit` on them. Combined's corrected
   I is `np.nansum` over the elements along axis 0 of an (E, P) array, and numpy adds a lone column in another order
   than a column of a wider array. A per-point formula is therefore not bit-equal; the same call on the same shape
   is. This was checked on the seven-element synthetic file, both models, with and without pile-up.
2. **Combined's uncorrected (I, dI) moves into a shared helper, `mcaelements_fit.combined_at`.** `from_fitcore`
   calls it per point, and so does the live builder, so the two cannot drift. This is reader-side code, not
   `fitcore/`, and the golden tests guard the move.
3. **`dirty` per display:** `LiveState.dirty` holds the result pane's flag only. The sub-tab pages keep using their
   entries' own `dirty`, which `mcaCheckRefresh` already catches up on a switch. Two flags for one page would drift.
4. **The stopped drawing also goes when the rows on show are made anew** (Sum All, a merge), or when its spectra
   leave the selection (`mcaLiveShown`), besides the next Fit lines and a file opened. Otherwise the pane would show a
   stopped run's points beside another sum's list.
5. **The count of (e) is taken when Stop is pressed** (`mcaFitAction`). Points already in the pipe are not drawn
   after it. The status bar's Cancel, which bypasses `mcaFitAction`, takes the count when the job ends.
6. **The `('fit', k, …)` item stays beside the point** (the brief). Under 'per-element' the sum's FitResult
   therefore travels twice in a process (a few hundred bytes a point).
7. **Not live, said in the manual:**
   - the result list (it keeps the last run's rows until the landing);
   - the Ratio panel under the result pane;
   - PyMca beside.

## File structure

| File | Responsibility | Task |
|---|---|---|
| `lss_core/mcaelements_fit.py` (modify) | `combined_at` (shared by `from_fitcore` and the live builder); `fit_rest(on_point=…)` | 1 |
| `lss_core/fitlines.py` (modify) | `LivePoint`, `LiveRows`; `Plan.engine_kwargs(live=True)` passes `pileup`; `STOPPED_AT` | 1, 2 |
| `lss_core/procjob.py` (modify) | `fit_line_series` emits `('point', k, LivePoint)`; `fit_elements_job(live, pileup)` | 1 |
| `views/mcalive.py` (create) | `LiveState`, `PaneLive`, `update_points`, `pane_series`, `axes_of`, the words | 2, 4 |
| `mainwindow.py` (modify) | the `mcaLive*` methods, `mcaCheckState`, `updateMcaIntPlot`, `mcaFitLines`, `mcaFitElementsAfterSum`, the Fit check's header label, `mcaCheckPick(also=)`, `mcaCheckPanelsSource`, `mcaMetaState` | 2, 3, 4 |
| `mcacheck.py` (modify) | (b)'s title says the stopped mark; the Elements page's live words | 2, 4 |
| `views/fitpreviews.py` (modify) | `McaCheckPanels.live_fits`; "no fit yet" while live | 3 |
| `views/mcameta.py` (modify) | the pages' title says the live words | 4 |
| `docs/manual/addendum.md` (modify) | entry `mca.check-live` (the header label); the Fit check card | 2, 5 |
| `docs/manual/08_fluorescence.md`, `docs/MANUAL_NOTES.md`, `docs/notes/2026-12-20-live-display.md` | the docs, the heartbeat note | 5 |
| tests (create) | `tests/test_fit_lines_live_points.py`, `tests/test_mcalive.py`, `tests/test_gui_mca_live_display.py` | 1–4 |
| tests (modify) | `tests/test_gui_mca_live_fits.py` (batches read by kind; the stopped test replaced), `tests/reference/mca_tab.json` (regenerated) | 1, 2 |

---

### Task 1: the point made in the job, and its bit-equality

**Files:**
- Modify: `lss_core/mcaelements_fit.py` (`from_fitcore`, new `combined_at`, `fit_rest`)
- Modify: `lss_core/fitlines.py` (`Plan.engine_kwargs`; new `LivePoint`, `LiveRows` after `failure_text`)
- Modify: `lss_core/procjob.py` (`fit_line_series`, `fit_elements_job`, the module docstring)
- Modify: `tests/test_gui_mca_live_fits.py` (`test_fit_lines_draws_each_fit_as_it_comes_then_the_result`)
- Test: `tests/test_fit_lines_live_points.py`

**Interfaces:**
- Produces:
  - `mcaelements_fit.combined_at(I, dI, st, area_err, c) -> (comb_I, comb_dI, cost)`;
  - `mcaelements_fit.fit_rest(spectra, total, options, both, po=None, progress=None, on_point=None)`;
  - `fitlines.LivePoint` (dataclass: `k`, `stage`, `fit`, `sum`, `each`, `combined`, `results`, `words`,
    `free_sum`, `total`, `cost`);
  - `fitlines.LiveRows(data, spectra=None, pileup=None)` with `.on_xeray(k, fit)`, `.sum_point(k, fit)` and
    `.engine_point(k, pf, stage)`, and the attribute `.elements`;
  - `procjob.fit_line_series(progress, data, options, live=False, po=None, spectra=None, element_options=None,
    pileup=None, **kwargs)`: with `po` and `live` it emits `('xeray', k, XeRayFit)`, `('fit', k, FitResult)` and
    `('point', k, LivePoint)`;
  - `procjob.fit_elements_job(…, live=False, pileup=None)`: with `live` it emits `('point', k, LivePoint)` (stage
    'elements', under 'two-models');
  - `Plan.engine_kwargs(live=True)` adds `pileup=self.pileup` when it is live (never for the recommender).
- Consumes: `elements.PointFit` (`total`, `each`, `flags`, `combined`); `model.fit_sum(on_fit, on_point,
  on_xeray)`; `model.fit_rest(on_point)`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_fit_lines_live_points.py
"""#743 (drawing Fit lines' results as they come): each point of Fit lines as its job makes it (fitlines.LivePoint,
emitted by procjob's two jobs with ``live``) is the landed result's point to the bit. That is the sum's row of
``fitlines.outcome``, each element's and Combined's row of ``fitlines.elements_rows``' ElementsData, and the main
rows where Combined is the main result. It is tested under 'two-models' (the elements in the second job) and
'per-element' (in the first), with the pile-up correction and without, in a thread and in a process. Synthetic data
only (test_fitlines_window's seven-element file)."""
import dataclasses
import pickle

import numpy as np
import pytest

from lss_core import fitlines, mcapresets, procjob
from lss_core import progress as pg
from lss_core.experiment import Experiment


def _plan(tmp_path, model, pileup=True):
    """The window's plan of the seven-element file under ``model``, Combined asked as the main result; with
    ``pileup`` the default correction (the file is the seven-element Xspress3X's), else none."""
    from test_fitlines_window import _elements_spec
    exp = Experiment(_elements_spec(tmp_path))
    scans = sorted(exp.scans)
    flu = exp.fluorescence(scans, elements=True)
    pars = [p for _s, _n, _d, p in exp.spectra(scans)]
    lo = fitlines.line_options({})
    pu = fitlines.pileup_for_result(flu, lo)[0] if pileup else None
    assert (pu is not None) == pileup
    pre = mcapresets.built_in(mcapresets.DEFAULT)
    pre['fit'] = {'model': model, 'main': 'combined'}
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='4600:5400', line_opts=lo, pileup=pu,
                      preset=pre, elements_extra=mcapresets.to_legacy(pre)[2])
    spectra, dt = fitlines.elements_inputs(flu)
    eo = fitlines.elements_options(p, dt, fitlines.pars_beams(pars))
    return p, spectra, eo, pars


def _points(partials):
    """{k: LivePoint} of a job's partials, each point once."""
    got = {}
    for item in partials:
        if item[0] == 'point':
            assert item[1] not in got and item[2].k == item[1]
            got[item[1]] = item[2]
    return got


def _in_thread(fn, args, kwargs):
    prog = pg.Progress()
    return fn(prog, *args, **kwargs), list(prog.partials)


def _in_process(fn, args, kwargs):
    t = procjob.ProcessTask(fn, args, kwargs, label='Fit lines', track=False)
    return t.get(300), list(t.partials)


def _both_jobs(p, spectra, eo, run):
    """The window's two jobs, live, through ``run(fn, args, kwargs) -> (result, partials)``."""
    kw = p.engine_kwargs(live=True, spectra=spectra, element_options=eo)
    assert kw['live'] and kw['pileup'] is p.pileup
    both, first = run(procjob.fit_line_series, (p.data, p.options), kw)
    rest, second = run(procjob.fit_elements_job, (spectra, p.data, eo),
                       dict(sum_result=both, po=kw['po'], named=True, live=True, pileup=p.pileup))
    return both, _points(first), rest, _points(second)


def _check(p, spectra, eo, pars, both, first, rest, second, model):
    n = len(pars)
    frames = list(range(n))
    out = fitlines.outcome(p, both, frames, pars, [1])
    plain = procjob.fit_line_series(pg.Progress(), p.data, p.options,
                                    **p.engine_kwargs(spectra=spectra, element_options=eo))
    want = np.asarray(fitlines.outcome(p, plain, frames, pars, [1]).rows, float)
    assert np.array_equal(np.asarray(out.rows, float), want, equal_nan=True)   # the result does not depend on live
    assert sorted(first) == frames                       # every point of the sum, once
    for k, row in enumerate(out.rows):
        assert first[k].stage == 'sum' and first[k].fit is both['each'][k] or first[k].fit is not None
        assert np.array_equal(np.array(first[k].sum, float), np.array(row[3:7], float), equal_nan=True), k
    efit = fitlines.take_main(both, rest)
    edata = fitlines.elements_rows(efit, frames, pars, pileup=p.pileup)[1]
    els = second if model == 'two-models' else first     # the job that fitted the elements
    other = first if model == 'two-models' else second
    assert sorted(els) == frames and all(other[k].each is None for k in other)
    if model != 'two-models':
        assert second == {}                              # the second job fits nothing more there
    for k in frames:
        lp = els[k]
        assert sorted(lp.each) == list(edata.elements)
        for e in edata.elements:
            assert np.array_equal(np.array(lp.each[e], float),
                                  np.array([edata.each[e]['I'][k], edata.each[e]['dI'][k]], float),
                                  equal_nan=True), (k, e)
        assert np.array_equal(np.array(lp.combined, float), np.array([edata.combined_I[k], edata.combined_dI[k]]),
                              equal_nan=True), k
        assert np.array_equal(np.array(lp.total, float), np.array([edata.total_I[k], edata.total_dI[k]]),
                              equal_nan=True), k
    assert both['main'] == 'combined'                    # asked, and seven elements fitted
    main = fitlines.main_rows(out.rows, edata)
    for k in frames:
        assert np.array_equal(np.array(main[k][3:5], float), np.array(els[k].combined, float), equal_nan=True), k


@pytest.mark.parametrize('pileup', [True, False], ids=['pile-up', 'no pile-up'])
@pytest.mark.parametrize('model', ['two-models', 'per-element'])
def test_each_live_point_is_the_landed_point_to_the_bit(tmp_path, model, pileup):
    p, spectra, eo, pars = _plan(tmp_path, model, pileup)
    both, first, rest, second = _both_jobs(p, spectra, eo, _in_thread)
    _check(p, spectra, eo, pars, both, first, rest, second, model)


@pytest.fixture
def no_spare():
    procjob.stop()
    yield
    procjob.stop()


@pytest.mark.parametrize('model', ['two-models', 'per-element'])
def test_in_a_process_the_points_are_the_threads(tmp_path, model, no_spare):
    """The same jobs in processes of their own (worker processes on): the points pickle, and are the same numbers."""
    p, spectra, eo, pars = _plan(tmp_path, model, True)
    both, first, rest, second = _both_jobs(p, spectra, eo, _in_process)
    _check(p, spectra, eo, pars, both, first, rest, second, model)
    _b, tfirst, _r, tsecond = _both_jobs(p, spectra, eo, _in_thread)
    for mine, theirs in ((first, tfirst), (second, tsecond)):
        assert sorted(mine) == sorted(theirs)
        for k in mine:
            a, b = mine[k], theirs[k]
            assert (a.sum is None) == (b.sum is None)
            assert a.sum is None or np.array_equal(np.array(a.sum), np.array(b.sum), equal_nan=True)
            assert a.combined is None or np.array_equal(np.array(a.combined), np.array(b.combined), equal_nan=True)


def test_a_live_point_pickles_with_its_fits(tmp_path):
    p, spectra, eo, _pars = _plan(tmp_path, 'per-element', True)
    _both, first, _rest, _second = _both_jobs(p, spectra, eo, _in_thread)
    lp = first[0]
    again = pickle.loads(pickle.dumps(lp))
    assert again.k == 0 and again.sum == lp.sum and again.combined == lp.combined
    assert sorted(again.results) == sorted(lp.results) and again.fit.peaks[0].area == lp.fit.peaks[0].area


def test_the_recommended_fit_gets_no_live_and_no_pileup(tmp_path):
    """(d), waiting on its ruling: the method chosen from the conditions stays as today, nothing live."""
    p, spectra, eo, _pars = _plan(tmp_path, 'two-models', True)
    rec = dataclasses.replace(p, recommended=True)
    kw = rec.engine_kwargs(live=True, spectra=spectra, element_options=eo)
    assert kw['live'] is False and 'pileup' not in kw
    assert 'pileup' not in p.engine_kwargs(live=False)
```

Correct one line before running: the first assertion in `_check`'s row loop must be plain. Write it as
`assert first[k].stage == 'sum' and first[k].fit is not None`.

In `tests/test_gui_mca_live_fits.py`, `test_fit_lines_draws_each_fit_as_it_comes_then_the_result`, read the batches
by kind. Since this task, each `('fit', k, …)` is followed by its `('point', k, …)`. The test's conditions on the
same fits are unchanged, so it is not weakened. Replace:

```python
    kinds = {k for s in shown for k in s[0]}
    assert kinds == {'xeray', 'fit'}
    assert all('fitting...' in s[2] for s in shown)
    xr = [s for s in shown if s[0] and s[0][-1] == 'xeray']
    assert any("XeRay's fit (the reader's to come)" in s[3] for s in xr)
    rd = [s for s in shown if s[0] and s[0][-1] == 'fit']
```

with:

```python
    kinds = {k for s in shown for k in s[0]}
    assert {'xeray', 'fit'} <= kinds <= {'xeray', 'fit', 'point'}       # #743: each reader's fit with its point
    assert all('fitting...' in s[2] for s in shown)
    xr = [s for s in shown if s[0] and s[0][-1] == 'xeray']
    assert any("XeRay's fit (the reader's to come)" in s[3] for s in xr)
    rd = [s for s in shown if 'fit' in s[0]]
```

- [ ] **Step 2: Run them to verify they fail**

Run: `"$(git config lss.python)" -m pytest tests/test_fit_lines_live_points.py -n 2 -p no:cacheprovider -q; echo "exit $?"`

Expected: FAIL. The window's `engine_kwargs(live=True)` has no `'pileup'` key, and `fit_elements_job` takes no `live`.

- [ ] **Step 3: Implement**

In `lss_core/mcaelements_fit.py`, add before `from_fitcore`:

```python
def combined_at(I, dI, st, area_err, c):
    """Combined's (I, dI) and the summing cost at one point, by ``from_fitcore``'s rules (its docstring): ``I``,
    ``dI``, ``st`` and ``area_err`` are the elements' intensities, their errors, their channel widths and their lines'
    area errors there ((E,) in element order, NaN where an element has no fit); ``c`` is the fit code's combined row
    there (``ElementsFit.combined[k]``). (nan, nan, nan) where no element has a value. Shared with
    ``fitlines.LiveRows`` (#743), so that a point drawn live is the landed point, to the bit."""
    nan = float('nan')
    ok = np.isfinite(I)
    if not ok.any():
        return nan, nan, nan
    comb_I = float(np.sum(I[ok]))
    var = float(np.sum(dI[ok] ** 2))
    bg = float(c.get('bg_err', 0.0) or 0.0)
    if bg > 0:
        a_err = area_err[ok]
        stat2 = max(float(c.get('area_err', 0.0)) ** 2 - bg ** 2, 0.0)
        tot2 = float(np.sum(a_err ** 2))
        var = var * (min(stat2 / tot2, 1.0) if tot2 > 0 else 1.0) + (bg / float(np.mean(st[ok]))) ** 2
    cost = (float(c['excess_total']) - float(c['excess_elements'])
            if 'excess_total' in c and 'excess_elements' in c else nan)
    return comb_I, float(np.sqrt(var)), cost
```

In `from_fitcore`, keep each line's area error and call the helper. Replace
`dI, st = I.copy(), I.copy()` with
`dI, st, A = I.copy(), I.copy(), I.copy()        # A: each line's area error (combined_at's share of bg_err)`.

After `I[i, k], dI[i, k], st[i, k] = pk.area / step_e[k], pk.area_err / step_e[k], step_e[k]` add
`A[i, k] = pk.area_err`.

Then replace the whole loop from `comb_I, comb_dI, cost = nan.copy(), nan.copy(), nan.copy()` down to
`cost[k] = float(c['excess_total']) - float(c['excess_elements'])` with:

```python
    comb_I, comb_dI, cost = nan.copy(), nan.copy(), nan.copy()
    for k in range(P):
        c = fc.combined[k] if k < len(fc.combined) else {}
        comb_I[k], comb_dI[k], cost[k] = combined_at(I[:, k], dI[:, k], st[:, k], A[:, k], c)
```

`I[ok, k]` and `I[:, k][ok]` are the same one-dimensional array, and so are the others, so `np.sum` and `np.mean`
give the same numbers. The golden tests in Step 4 confirm it.

In `fit_rest`, add `on_point=None` to the signature. Add to its docstring: "``on_point(k, PointFit)``: the engine's
point k as it is made, under 'two-models' where the engine runs here (#743's live display; the result does not
depend on it)". Pass it on in the 'two-models' branch:

```python
                both = model.fit_rest(dict(tres, elements=None), po, lists, list(total), elements_options=eo,
                                      progress=st, on_point=on_point)
```

In `lss_core/fitlines.py`, `Plan.engine_kwargs`, after the `kw = dict(...)` statement add:

```python
        if kw['live']:          # #743: each point's LivePoint corrected as the landing corrects it (procjob)
            kw['pileup'] = self.pileup
```

After `failure_text`, add:

```python
# ---- the live display's points (#743, the owner's answers of 2026-12-20: every display fills in point by point) ----

@dataclasses.dataclass
class LivePoint:
    """One point of a Fit lines run as its job makes it (#743), sent to the window as ``('point', k, LivePoint)``
    (``procjob.fit_line_series`` and ``procjob.fit_elements_job`` with ``live``). It pickles: a job in a process of
    its own sends it. Its numbers are the landed result's at point k, to the bit
    (``tests/test_fit_lines_live_points.py``):
    - ``sum`` is row k of ``outcome``'s rows;
    - ``each``, ``combined`` and ``total`` are row k of ``elements_rows``' ElementsData;
    - both carry the plan's pile-up correction.
    It shows progress only: nothing is saved from it."""
    k: int
    stage: str                      # 'sum' (the first job) or 'elements' (the second, under 'two-models')
    fit: object = None              # the sum's FitResult at k (Fit lines' own; the engine's sum under the other models)
    sum: tuple = None               # (I, dI, I_xeray, dI_xeray) of row k as outcome makes it; None in the elements stage
    each: dict = None               # {element: (I, dI)} at k as elements_rows makes them; None: no element in this job
    combined: tuple = None          # Combined's (I, dI) at k, likewise
    results: dict = None            # {element: its FitResult at k, or None where absent}, for drawing
    words: dict = None              # {element: [the fit code's words at k]}, as from_fitcore's flags[e]['words'][k]
    free_sum: object = None         # the engine's free fit of the sum at k (ElementsFit.total_results[k])
    total: tuple = None             # (I, dI) of that free fit over the sum's channel width, pile-up applied
    cost: float = float('nan')      # the summing cost at k (from_fitcore's)


class LiveRows:
    """Makes each point's ``LivePoint`` in the job (#743), by the landing's rules:
    - the sum's row as ``outcome`` makes it: line ``j`` 0 over the channel width ``step``, XeRay's beside, each
      times the spectrum's pile-up factor (``pileup.correct_rows``);
    - the elements as ``mcaelements_fit.from_fitcore`` makes them: each over its own channel width, Combined by
      ``mcaelements_fit.combined_at``;
    - then each element times its own pile-up factor (``pileup.correct_elements_fit``).

    It keeps the elements' numbers of the points so far. The correction then runs on arrays of the series' length, as
    the landing's does, and its sum over the elements adds in the same order (numpy adds a lone column in another
    order).

    ``data``: the sum's spectra (the plan's). ``spectra``: {element: [spectrum per point]} where this job fits the
    elements, else None. ``pileup``: the plan's correction, or None."""

    def __init__(self, data, spectra=None, pileup=None):
        from . import mcaelements_fit
        x = np.asarray(data[0], float)[:, 0]
        self.step = float(np.median(np.abs(np.diff(x))))     # fit_line_series' and model._sum_of's 'step'
        self.P = len(data)
        self.pileup = pileup
        self.xeray = [None] * self.P
        self.elements, lists = mcaelements_fit._lists_of(spectra or {}, self.P)
        self.steps = {e: np.array([mcaelements_fit._step(d) for d in lst]) for e, lst in zip(self.elements, lists)}
        E = len(self.elements)
        self._I = np.full((E, self.P), np.nan)
        self._dI, self._st, self._aerr = self._I.copy(), self._I.copy(), self._I.copy()
        self._cI = np.full(self.P, np.nan)
        self._cdI = self._cI.copy()

    def on_xeray(self, k, fit):
        """XeRay's fit of spectrum k, made before its line fit (both models fit every XeRay first)."""
        self.xeray[k] = fit

    def sum_values(self, k, fit):
        """(I, dI, I_xeray, dI_xeray) of row k as ``outcome`` makes it from the sum's fit ``fit`` at k."""
        nan = float('nan')
        ok = fit is not None and bool(getattr(fit, 'peaks', None))
        fi, fe = (fit.peaks[0].area / self.step, fit.peaks[0].area_err / self.step) if ok else (nan, nan)
        f = self.xeray[k]
        xi, xe = (f.area, f.area_err) if f is not None and f.ok else (nan, nan)
        vals = [fi, fe, xi, xe]
        if self.pileup is not None:          # pileup.correct_rows: each intensity times the spectrum's sum factor
            fac = float(self.pileup.sum_factor[k])
            vals = [float(v) * fac for v in vals]
        return tuple(float(v) for v in vals)

    def sum_point(self, k, fit):
        """The LivePoint of the sum alone at k ('two-models', or no elements given)."""
        return LivePoint(k, 'sum', fit=fit, sum=self.sum_values(k, fit))

    def engine_point(self, k, pf, stage):
        """The LivePoint of the engine's point k (``elements.PointFit`` ``pf``): its elements and Combined, and with
        ``stage`` 'sum' (the engine fitted the sum too: 'per-element', 'fit-lines') the sum's row."""
        from . import mcaelements_fit
        from . import pileup as pileup_mod
        nan = float('nan')
        results, words = {}, {}
        for i, e in enumerate(self.elements):
            r = pf.each[i] if i < len(pf.each) else None
            results[e] = r
            fl = pf.flags[i] if i < len(pf.flags) else None
            w = list(fl) if fl is not None else []
            if r is None and 'absent' not in w:
                w = ['absent'] + w
            words[e] = w
            if r is None or not r.peaks:
                continue
            pk = r.peaks[0]
            s = self.steps[e][k]
            self._I[i, k], self._dI[i, k], self._st[i, k], self._aerr[i, k] = (pk.area / s, pk.area_err / s, s,
                                                                                 pk.area_err)
        c = pf.combined if pf.combined is not None else {}
        self._cI[k], self._cdI[k], cost = mcaelements_fit.combined_at(self._I[:, k], self._dI[:, k], self._st[:, k],
                                                                       self._aerr[:, k], c)
        t = pf.total
        tI, tdI = ((t.peaks[0].area / self.step, t.peaks[0].area_err / self.step)
                   if t is not None and getattr(t, 'peaks', None) else (nan, nan))
        each = {e: (float(self._I[i, k]), float(self._dI[i, k])) for i, e in enumerate(self.elements)}
        comb = (float(self._cI[k]), float(self._cdI[k]))
        if self.pileup is not None:
            part = mcaelements_fit.ElementsFit(
                '', None, {e: dict(I=self._I[i], dI=self._dI[i]) for i, e in enumerate(self.elements)},
                dict(I=self._cI, dI=self._cdI), {e: {} for e in self.elements})
            fixed = pileup_mod.correct_elements_fit(part, self.pileup)
            each = {e: (float(fixed.each[e]['I'][k]), float(fixed.each[e]['dI'][k])) for e in self.elements}
            comb = (float(fixed.combined['I'][k]), float(fixed.combined['dI'][k]))
            fac = float(self.pileup.sum_factor[k])
            tI, tdI = float(tI) * fac, float(tdI) * fac
        return LivePoint(k, stage, fit=t if stage == 'sum' else None,
                         sum=self.sum_values(k, t) if stage == 'sum' else None, each=each, combined=comb,
                         results=results, words=words, free_sum=t, total=(float(tI), float(tdI)), cost=float(cost))
```

In `lss_core/procjob.py`, replace `fit_line_series`'s signature and its `po` branch:

```python
def fit_line_series(progress, data, options, live=False, po=None, spectra=None, element_options=None, pileup=None,
                    **kwargs):
    """``fluorescence.fit_line_series(data, options, progress=progress, **kwargs)``: the MCA tab's Fit lines.
    ``live``: each fit emitted as it is made (``progress.emit``; the module's docstring).

    With ``po`` (the one entry's options, ``fitlines.Plan.engine_options``; #739 step 9): the first half of the one
    entry instead, ``fitcore.model.fit_sum`` (``mcaelements_fit.fit_sum``), as the window and the Experiment layout
    run Fit lines since; ``kwargs`` are then its keywords (``fitlines.Plan.engine_kwargs``), ``spectra`` and
    ``element_options`` the elements and the window's options for them, used where the preset's model fits the
    elements in this half. ``options`` is the plan's (``po``'s sum options are the same). ``live`` emits the same
    two kinds through the entry's ``on_xeray`` and ``on_fit``. It also emits ``('point', k, fitlines.LivePoint)``
    for each point (#743), made with the plan's pile-up correction ``pileup`` (not passed to the fit)."""
    if po is not None:
        from . import mcaelements_fit
        if live:
            from . import fitlines
            first = po.fit.get('model', 'two-models') != 'two-models' and element_options is not None
            rows = fitlines.LiveRows(data, spectra if first else None, pileup)

            def on_xeray(k, fit):
                rows.on_xeray(k, fit)
                progress.emit(('xeray', k, fit))

            def on_fit(k, fit):
                progress.emit(('fit', k, fit))
                if not rows.elements:            # the sum alone at this point: its row now
                    progress.emit(('point', k, rows.sum_point(k, fit)))
            kwargs['on_xeray'] = on_xeray
            kwargs['on_fit'] = on_fit
            if rows.elements:                    # 'per-element', 'fit-lines': the engine's point, elements and all
                kwargs['on_point'] = lambda k, pf: progress.emit(('point', k, rows.engine_point(k, pf, 'sum')))
        return mcaelements_fit.fit_sum(data, po, spectra, element_options, progress=progress, **kwargs)
```

Leave the `po is None` path (scripts) as it is.

Replace `fit_elements_job`'s signature and body after its docstring. Add to the docstring: "``live`` (the window's
Fit lines, #743): each point of the elements' fit emitted as it is made, ``('point', k, fitlines.LivePoint)``,
corrected with ``pileup``, the plan's correction (under 'two-models', where the engine runs here; under the other
models the first job emitted them)".

```python
def fit_elements_job(progress, spectra, total, options, sum_result=None, po=None, named=False, live=False,
                     pileup=None):
    ...
    from . import mcaelements_fit
    if sum_result is None:
        return mcaelements_fit.fit_elements(spectra, total, options, progress=progress)
    on_point = None
    if live:
        from . import fitlines
        rows = fitlines.LiveRows(total, spectra, pileup)
        on_point = lambda k, pf: progress.emit(('point', k, rows.engine_point(k, pf, 'elements')))  # noqa: E731
    out = mcaelements_fit.fit_rest(spectra, total, options, sum_result, po, progress=progress, on_point=on_point)
    return out if named else out['elements']
```

In the module docstring, after the paragraph on `live=True`, add: "With ``po`` and ``live`` each point also goes out
as ``('point', k, fitlines.LivePoint)`` (#743: every display fills in point by point), and ``fit_elements_job``
takes ``live`` too."

Until Task 2 the window ignores the `'point'` items (`mcaLiveFits` skips any kind it does not know).

- [ ] **Step 4: Run**

Run: `"$(git config lss.python)" -m pytest tests/test_fit_lines_live_points.py tests/test_mcaelements_fit.py tests/test_procjob.py tests/test_model_fit.py tests/test_fitpreview_engine.py tests/test_fit_lines_beams_gate.py tests/test_pileup.py tests/test_pileup_correction.py -n 2 -p no:cacheprovider -q; echo "exit $?"`

Expected: PASS, exit 0.

Then: `LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_gui_mca_live_fits.py tests/test_gui_mca_one_entry.py tests/test_fitlines_window.py tests/test_gid_script_window.py tests/test_gui_mca_elements.py -n 2 -p no:cacheprovider -q; echo "exit $?"`

Expected: PASS, exit 0. The goldens are unchanged: `from_fitcore`'s numbers did not move.

- [ ] **Step 5: Commit**

```bash
git add lss_core/mcaelements_fit.py lss_core/fitlines.py lss_core/procjob.py tests/test_fit_lines_live_points.py tests/test_gui_mca_live_fits.py
git commit -m "Fit lines' jobs emit each point as it is made, equal to the landed rows to the bit (#743)" -m "#743 is the issue on drawing Fit lines' results as they come; the owner's answers of 2026-12-20 ask every display to fill in point by point. procjob's two jobs now emit ('point', k, fitlines.LivePoint) beside XeRay's and the reader's fits, built by fitlines.LiveRows with the landing's rules and code: Combined through mcaelements_fit.combined_at (moved out of from_fitcore, no number moves), and the pile-up correction on arrays of the series' length, so that the sum over the elements adds in the same order. tests/test_fit_lines_live_points.py holds every point to the landed rows to the bit, under two models, with and without pile-up, in a thread and in a process. test_gui_mca_live_fits reads its batches by kind, since each reader's fit is now followed by its point; its conditions on the fits are unchanged." -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: the window's live state, the result pane filling in, and Stop's mark (e)

**Files:**
- Create: `views/mcalive.py`
- Modify: `lss_core/fitlines.py` (`STOPPED_AT` beside `STOPPED`)
- Modify: `mainwindow.py`:
  - rewrite `mcaLiveStart`, `mcaLiveFits`, `mcaLiveEnd`;
  - new `mcaLiveShown`, `mcaLiveRunning`, `mcaLiveOnShow`, `mcaLiveDraw`, `mcaLiveCheckDraw`, `mcaLivePaneDraw`,
    `mcaLivePaneCatchUp`, `mcaLivePaneRestore`, `mcaLiveStopped`, `mcaLiveClear`, `mcaLiveLandSum`,
    `mcaLiveLabelRefresh`, `mcaLiveCheckState`;
  - edit `mcaFitAction`, `mcaFitLines`, `mcaFitElementsAfterSum`, `mcaCheckState`, `updateMcaIntPlot`,
    `mcaCheckRefresh`, `makeMcaCheckPage`, `openSpecFileNamed`.
- Modify: `mcacheck.py` (`_panel_fit`'s title)
- Modify: `docs/manual/addendum.md` (new entry `mca.check-live`)
- Modify: `tests/test_gui_mca_live_fits.py` (the stopped test replaced; the failure path kept as its own test)
- Modify: `tests/reference/mca_tab.json` (regenerated: the Fit check's header gains a label)
- Test: `tests/test_mcalive.py`, `tests/test_gui_mca_live_display.py`

**Interfaces:**
- Consumes: Task 1's `('point', k, LivePoint)` items; `fitlines.X_LABELS`; `views.plot.points` / `legend`.
- Produces:
  - `views.mcalive`: `STOPPED_MARK`, `ELEMENTS_WORDS`, `RUNNING_SUM`, `RUNNING_ELEMENTS`, `FULL_EVERY_S`,
    `axes_of(nums, pars)`, `update_points(cont, x, y, yerr=None)`, `pane_series(show, rows, on, view)`;
  - `PaneLive` (`attached(ax, keys)`, `build(ax, x, series)`, `update(x, series)`);
  - `LiveState(nums, elements=(), axes=None, rows_then=None)`:
    - methods `take(items) -> (fit ks, point ks)`, `count()`, `stop()`, `land_sum(rows)`, `owns_pane()`,
      `has_elements()`, `note()`, `rows()`, `shown_fits()`, `wait_for_full(display, now)`,
      `drew_full(display, now)`;
    - attributes `nums n stage elements axes rows_then fits reader last sum got_sum each combined total cost results
      words free_sum got_el stopped dirty pane_drawn full_at net`;
  - `fitlines.STOPPED_AT` (a format: stopped count, n);
  - the window methods named above; the label `self.mcaCheckLiveLabel` (object name `mcaCheckLiveLabel`, Addendum
    key `mca.check-live`).

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_mcalive.py
"""views.mcalive (#743, drawing Fit lines' results as they come): the live display's state and the result pane's
live artists, without a window."""
import numpy as np
import pytest
from matplotlib.figure import Figure

from lss_core import fitlines
from views import mcalive


class _Fit:
    """A stand-in for a fit: the live state only keeps it."""


def _point(k, I=1.0):
    return ('point', k, fitlines.LivePoint(k, 'sum', sum=(I, 0.1 * I, 2.0 * I, 0.2 * I)))


def test_the_state_takes_xeray_then_the_readers_fit_then_the_point():
    s = mcalive.LiveState([4, 5, 6], axes=([5, 6, 7], [0.01, 0.02, 0.03], [10.0, 10.0, 10.0]))
    x, f = _Fit(), _Fit()
    assert s.take([('xeray', 1, x), ('bad',), ('fit', 99, None)]) == ([1], [])
    assert s.fits[1] is x and s.last == 1 and not s.reader[1]
    assert s.take([('fit', 1, f), ('xeray', 1, x), _point(1)]) == ([1], [1])
    assert s.fits[1] is f and s.reader[1]                    # XeRay's never replaces the reader's
    assert s.count() == 1 and s.note() == mcalive.RUNNING_SUM % (1, 3)
    r = s.rows()
    assert r.shape == (3, 7) and np.array_equal(r[1], [6, 0.02, 10.0, 1.0, 0.1, 2.0, 0.2])
    assert np.isnan(r[[0, 2], 3:]).all() and np.array_equal(r[:, 0], [5, 6, 7])


def test_stop_keeps_the_count_drawn_marks_it_and_takes_nothing_more():
    s = mcalive.LiveState([1, 2, 3, 4])
    s.take([('fit', 0, _Fit()), _point(0), ('xeray', 2, _Fit()), _point(2)])
    s.stop()
    assert s.take([_point(3)]) == ([], []) and s.count() == 2
    assert s.stopped == 2 and s.note() == mcalive.STOPPED_MARK % (2, 4)
    s.stop()
    assert s.stopped == 2                                     # a second Stop keeps the first count
    assert [f is not None for f in s.shown_fits()] == [True, False, False, False]   # the reader's fits alone


def test_after_the_sums_landing_the_state_is_in_the_elements_stage():
    rows = [[1.0]]
    s = mcalive.LiveState([1, 2], elements=(3, 1))
    assert s.elements == [1, 3] and s.owns_pane() and not s.has_elements()
    s.land_sum(rows)
    assert s.stage == 'elements' and not s.owns_pane() and s.rows_then is rows
    assert s.note() == mcalive.RUNNING_ELEMENTS % (0, 2)
    s.stop()
    assert s.note() == mcalive.ELEMENTS_WORDS + mcalive.STOPPED_MARK % (0, 2)


def test_the_throttle_allows_one_full_draw_per_full_every_s(monkeypatch):
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 1.0)
    s = mcalive.LiveState([1])
    assert s.wait_for_full('elements', 10.0) == 0.0
    s.drew_full('elements', 10.0)
    assert s.wait_for_full('elements', 10.4) == pytest.approx(0.6)
    assert s.wait_for_full('meta', 10.4) == 0.0 and s.wait_for_full('elements', 11.0) == 0.0


def test_the_panes_artists_are_made_once_then_moved_in_place():
    ax = Figure().add_subplot()
    s = mcalive.LiveState([1, 2, 3])
    pane = mcalive.PaneLive()
    rows = s.rows()
    series = mcalive.pane_series(s, rows, False, {})
    assert [k for k, *_ in series] == ['sum', 'xeray']
    pane.build(ax, rows[:, 0], series)
    made = list(ax.containers)
    assert len(made) == 2 and pane.attached(ax, ['sum', 'xeray']) and not pane.attached(ax, ['sum'])
    s.take([_point(1, 5.0)])
    rows = s.rows()
    pane.update(rows[:, 0], mcalive.pane_series(s, rows, False, {}))
    assert len(ax.containers) == 2 and all(a is b for a, b in zip(ax.containers, made))   # moved, not made again
    y = np.asarray(made[0].lines[0].get_ydata(), float)
    assert np.isnan(y[0]) and y[1] == 5.0
    assert np.allclose(made[0].lines[2][0].get_segments()[1], [[2.0, 4.5], [2.0, 5.5]])
    ax.clear()
    assert not pane.attached(ax, ['sum', 'xeray'])           # a cleared pane is drawn anew
```

```python
# tests/test_gui_mca_live_display.py
"""#743 (drawing Fit lines' results as they come), the owner's answers of 2026-12-20 (comment 7879611371): while Fit
lines runs, the displays fill in point by point from the jobs' points (fitlines.LivePoint):
- (a) the result pane, the Fit check with its 1/2/4 panels, the Elements sub-tab and Element checks;
- (b) a display switched to mid-run catches up at once;
- (e) after Stop, what was drawn stays, marked, and nothing is written (tests/test_gui_mca_live_fits.py);
- (f) Combined fills in point by point.
The live display never touches the results. Synthetic data only (the XFNTR series and test_fitlines_window's
seven-element file)."""
import threading

import numpy as np
import pytest

import test_gui_mca_one_entry as one
from lss_core import procjob
from lss_core import progress as pg
from views import mcalive

pytestmark = pytest.mark.gui


def _job_items(w, qapp, monkeypatch):
    """Fit lines once in the window (its jobs' arguments kept), then each job again here, live, in this thread:
    (the spectra's numbers, the elements, the sum job's items, the elements job's items or [])."""
    plan, seen = one._window_fit(w, qapp, monkeypatch)
    out = []
    for name, a, k, _res in seen:
        kw = {x: v for x, v in k.items() if x not in ('process', 'on_partial')}
        kw.update(live=True, pileup=plan.pileup)
        prog = pg.Progress()
        getattr(procjob, name)(prog, *a, **kw)
        out.append(list(prog.partials))
    els = sorted(seen[1][1][0]) if len(seen) > 1 else []
    return list(w.mcaLineFits[2]), els, out[0], (out[1] if len(out) > 1 else [])


def _pane(w, label):
    """The y data of the result pane's curve ``label``, or None."""
    ax = w.ui.mcaIntPlotMplWidget.canvas.ax
    c = next((c for c in ax.containers if c.get_label() == label), None)
    return None if c is None else np.asarray(c.lines[0].get_ydata(), float)


def _results(w):
    """What the live display must never assign: the results, the fits kept, the previews' and the Fit check's caches."""
    names = ('mcaIntData', 'mcaElementsData', 'mcaLineFits', 'mcaXeRayFits', 'mcaMainResult', 'mcaFitCurves',
             'mcaLinesFit')
    prev = getattr(getattr(w, 'mcaFitSetup', None), 'previews', None)
    return (tuple(id(getattr(w, n, None)) for n in names) + (id(getattr(prev, '_fitted', None)),)
            + (tuple(sorted(map(str, w.mcaCheckCache))),))


def _slowed(monkeypatch, drawn):
    """Each spectrum's line fit takes a moment and then waits until the window has drawn a point. What is left when
    the job ends is not handed over (the window shows the result instead)."""
    from lss_core.fitcore import fluorescence as fl
    real = fl.fit_line_series

    def slowed(*a, on_fit=None, **k):
        def call(i, f):
            on_fit(i, f)
            threading.Event().wait(0.03)         # the recorder fixture makes time.sleep a no-op
            drawn.wait(10.0)
        return real(*a, on_fit=None if on_fit is None else call, **k)
    monkeypatch.setattr(fl, 'fit_line_series', slowed)


def test_the_pane_fills_in_from_the_points_and_the_results_are_untouched(window, qapp, tmp_path, recorder,
                                                                         monkeypatch):
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    nums, _els, items, _ = _job_items(w, qapp, monkeypatch)
    kept = _results(w)
    w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)
    w.mcaCheckTimer.stop()
    w.mcaLiveStart(nums)
    w.mcaCheckSettle()
    calls = []
    real = w.updateMcaIntPlot
    monkeypatch.setattr(w, 'updateMcaIntPlot', lambda *a, **k: (calls.append(1), real(*a, **k))[1])
    n = len(nums)
    for j in range(0, len(items), 3):
        w.mcaLiveFits(items[j:j + 3])
        got = sum(1 for i in items[:j + 3] if i[0] == 'point')
        y = _pane(w, "#0 reader's fit")
        if got:
            assert y is not None and int(np.isfinite(y).sum()) == got
            assert w.ui.mcaIntPlotMplWidget.canvas.ax.get_title() == mcalive.RUNNING_SUM % (got, n)
    assert calls == []                      # never through updateMcaIntPlot (it reads the results, redraws the Fit check)
    assert _results(w) == kept
    assert np.array_equal(w.mcaLiveShow.rows(), np.asarray(w.mcaIntData, float), equal_nan=True)   # all in: the landed
    w.mcaLiveEnd(redraw=True)               # no mark: the failure path; the pane shows the results again
    assert w.mcaLiveShow is None and w.ui.mcaIntPlotMplWidget.canvas.ax.get_title() == ''
    assert np.array_equal(_pane(w, "#0 reader's fit"), np.asarray(w.mcaIntData, float)[:, 3])
    assert recorder.exceptions == []


def test_the_pane_switched_to_mid_run_catches_up_and_goes_on_live(window, qapp, tmp_path, recorder, monkeypatch):
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    monkeypatch.setattr(w, 'PARTIAL_EVERY_S', 0.0)
    drawn = threading.Event()
    _slowed(monkeypatch, drawn)
    seen, landed = [], []
    draw = w.mcaLiveFits

    def watch(items):
        draw(items)
        if any(i[0] == 'point' for i in items):
            if w.mcaSubTabs.currentWidget() is not w.mcaPlotSplitter:
                w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)     # (b): caught up at once
            y = _pane(w, "#0 reader's fit")
            seen.append((int(np.isfinite(y).sum()), int(w.mcaLiveShow.got_sum.sum())))
            drawn.set()
    monkeypatch.setattr(w, 'mcaLiveFits', watch)
    land = w.mcaLiveLandSum

    def keep(elements_next):
        s = w.mcaLiveShow
        landed.append((s.rows().copy(), s.got_sum.copy()))
        return land(elements_next)
    monkeypatch.setattr(w, 'mcaLiveLandSum', keep)
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()
    qapp.processEvents()
    assert seen and all(a == b for a, b in seen)             # every point taken is drawn, at every batch
    rows, got = landed[0]
    want = np.asarray(w.mcaIntData, float)
    assert got.any() and np.array_equal(rows[got], want[got])     # each live row is the landed row, to the bit
    assert w.mcaLiveShow is None and w.ui.mcaIntPlotMplWidget.canvas.ax.get_title() == ''
    assert np.array_equal(_pane(w, "#0 reader's fit"), want[:, 3])    # the landing drew the results
    assert recorder.exceptions == []
```

In `tests/test_gui_mca_live_fits.py`, replace `test_a_stopped_fit_shows_the_last_runs_fits_again` with the two tests
below. The owner's (e) reverses what it asserted. The failure path it also exercised (`mcaLiveEnd(redraw=True)`
with no Stop marked) keeps today's behaviour and keeps its assertions.

```python
@pytest.mark.gui
def test_a_stopped_fit_keeps_what_was_drawn_marked_and_writes_nothing(xf, qapp, recorder, monkeypatch):
    """#743 (e), the owner's answer of 2026-12-20, reverses what this test asserted before (Stop put the last run's
    fits back). What was drawn stays, marked "stopped at k of n — not saved", in the result pane's title, the Fit
    check's header and its (b), until the next Fit lines or another file. The results and the workbook are as they
    were."""
    from views import mcalive
    w = xf
    w.prefs['auto_save'] = True
    monkeypatch.setattr(w, 'PARTIAL_EVERY_S', 0.0)
    real = fl.fit_line_series
    drawn = threading.Event()

    def slowed(*a, on_fit=None, **k):
        def call(i, f):
            on_fit(i, f)
            _pause(0.03)
            drawn.wait(10.0)            # the next point only after the window drew one and Stop was pressed
        return real(*a, on_fit=None if on_fit is None else call, **k)
    monkeypatch.setattr(fl, 'fit_line_series', slowed)
    draw = w.mcaLiveFits

    def watch(items):
        draw(items)
        if any(i[0] == 'point' for i in items) and not drawn.is_set():
            w.mcaFitAction()                                 # Stop fitting
            drawn.set()
    monkeypatch.setattr(w, 'mcaLiveFits', watch)
    before = w.mcaIntData
    saved = []
    w.saveToWorkbook = lambda kind, items, **k: saved.append(kind) or []
    try:
        w.mcaFitLinesPushButton.click()
        w.mcaCheckSettle()
        qapp.processEvents()
        w.flushAutoSave()
    finally:
        del w.saveToWorkbook
    show = w.mcaLiveShow
    n = len(synth.XF_QZ)
    assert show is not None and 1 <= show.stopped < n
    mark = mcalive.STOPPED_MARK % (show.stopped, n)
    assert w.mcaIntData is before and getattr(w, 'mcaLineFits', None) is None     # nothing landed
    assert 'fluorescence' not in saved                                            # and nothing written
    assert any(m.startswith('Fit lines: stopped at %d of %d' % (show.stopped, n)) for m in recorder.messages)
    e = w.mcaCheckPages[0]
    assert w.mcaCheckLiveLabel.text() == mark and e['state'].get('stopped') == mark
    assert mark in e['axes']['b'].get_title()
    w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)                 # the pane, caught up on its show
    ax = w.ui.mcaIntPlotMplWidget.canvas.ax
    assert ax.get_title() == mark
    y = np.asarray(next(c for c in ax.containers if c.get_label() == "#0 reader's fit").lines[0].get_ydata(), float)
    assert int(np.isfinite(y).sum()) == show.stopped
    w.openSpecFile(fname=w.specFileName)                             # a file opened (the same again): the mark goes
    assert w.mcaLiveShow is None and w.mcaCheckLiveLabel.text() == ''
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_failed_fit_shows_the_last_runs_fits_again(xf, qapp, recorder):
    """``mcaLiveEnd(redraw=True)`` with no Stop marked is Fit lines' failure path: the live drawing is dropped and the
    Fit check shows the last run's fits, as before #743 (e)."""
    w = xf
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()                                           # #743 step 3: the Fit check's redraw, made now
    qapp.processEvents()
    before = w.mcaCheckPages[0]['state']['fits']
    w.mcaLiveStart(list(w.mcaFitsCurrent()['nums']))
    w.mcaCheckSettle()                                           # #743 step 3: the live start's redraw, made now
    e = w.mcaCheckPages[0]
    assert e['state']['live'] and all(f is None for f in e['state']['fits'])
    assert e['state']['partner_why'] == 'Fit lines is running'
    w.mcaLiveFits([('xeray', 1, w.mcaXeRayFits[0][1]), ('bad',), ('fit', 99, None)])
    assert w.mcaCheckPicked == 1 and 'fitting...' in e['axes']['b'].get_title()
    w.mcaLiveEnd(redraw=True)                                    # failed: no result, no mark
    qapp.processEvents()
    assert w.mcaLive is None and w.mcaLiveShow is None and not e['state'].get('live')
    assert [f.peaks[0].area for f in e['state']['fits']] == [f.peaks[0].area for f in before]
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run them to verify they fail**

Run: `"$(git config lss.python)" -m pytest tests/test_mcalive.py tests/test_gui_mca_live_display.py tests/test_gui_mca_live_fits.py -n 2 -p no:cacheprovider -q; echo "exit $?"`

Expected: FAIL. There is no module `views.mcalive`, and no `mcaLiveShow`, `mcaPlotSplitter` pane drawing,
`mcaCheckLiveLabel` or `STOPPED_AT`.

- [ ] **Step 3: Implement**

`views/mcalive.py`:

```python
"""The live display of a Fit lines run (#743, drawing Fit lines' results as they come; the owner's answers of
2026-12-20, comment 7879611371): what the window draws while the fits come in, point by point, kept apart from the
results.

``LiveState`` holds one run's points as its jobs send them: ``fitlines.LivePoint``, and the Fit check's own fits
(XeRay's, then the reader's). It holds:
- the sum's rows so far (NaN where a point is not fitted yet) and its fits;
- the elements' and Combined's rows and fits;
- whether Stop came (``stopped``: the count drawn then).

It never holds or writes a result. The window's results (``mcaIntData``, ``mcaElementsData``, the fits kept, the
previews', the caches) are untouched until the run lands, and what a stopped run drew is never saved. GUI-free
(numpy, matplotlib artists and lss_core), so its tests need no window. ``PaneLive`` keeps the result pane's live
artists and moves them in place."""
import numpy as np

from lss_core import plotstyle as S

STOPPED_MARK = 'stopped at %d of %d — not saved'          # the owner's (e): k fitted of n when Stop came
ELEMENTS_WORDS = 'per-element fits '                       # before the mark, where Stop came in the elements' stage
RUNNING_SUM = 'Fit lines: %d of %d fitted'
RUNNING_ELEMENTS = 'per-element fits: %d of %d'
FULL_EVERY_S = 1.0      # s: a display drawn whole (the Elements page, Element checks) at most this often while live


def axes_of(nums, pars):
    """(frames, Qz, energies) of spectra ``nums`` with header parameters ``pars``, as ``fitlines.outcome`` makes a
    row's first three columns."""
    nan = float('nan')
    frames = [n + 1 for n in nums]
    qz = [p['Q'][2] if isinstance(p, dict) and 'Q' in p else nan for p in pars]
    energy = [p.get('Energy', 10.0) if isinstance(p, dict) else 10.0 for p in pars]
    return frames, qz, energy


class LiveState:
    """One Fit lines run's live display (module docs). ``nums``: the spectra fitted; ``elements``: the detector
    elements whose fits may come (the per-element fits'); ``axes``: ``axes_of(nums, pars)``; ``rows_then``: the
    result rows on show at the start (``mcaIntData``), so the window can tell when the rows were made anew."""

    def __init__(self, nums, elements=(), axes=None, rows_then=None):
        nan = np.nan
        self.nums = list(nums)
        self.n = n = len(self.nums)
        self.stage = 'sum'
        self.elements = sorted(int(e) for e in elements)
        self.axes = axes if axes is not None else (list(range(1, n + 1)), [nan] * n, [10.0] * n)
        self.rows_then = rows_then
        self.fits = [None] * n              # the Fit check's: XeRay's until the reader's comes
        self.reader = [False] * n
        self.last = None
        self.sum = np.full((n, 4), nan)     # I, dI, I_xeray, dI_xeray
        self.got_sum = np.zeros(n, bool)
        self.each = {e: np.full((n, 2), nan) for e in self.elements}
        self.combined = np.full((n, 2), nan)
        self.total = np.full((n, 2), nan)
        self.cost = np.full(n, nan)
        self.results = {e: [None] * n for e in self.elements}
        self.words = {e: [[] for _ in range(n)] for e in self.elements}
        self.free_sum = [None] * n
        self.got_el = np.zeros(n, bool)
        self.stopped = None
        self.dirty = {'pane': True}         # the sub-tab pages keep their own (the window's page entries)
        self.pane_drawn = False
        self.full_at = {}                   # display -> when it was last drawn whole (the throttle)
        self.net = None                     # the Fit check's window sums, made once a reader's fit gives the window

    def take(self, items):
        """Take a batch of the jobs' items: ('xeray' | 'fit', k, fit), ('point', k, LivePoint). Returns (the ks whose
        Fit check fit changed, the ks with a new point). Anything else is skipped; nothing after Stop."""
        fits, points = set(), set()
        if self.stopped is not None:
            return [], []
        for item in items:
            try:
                kind, k, obj = item
            except (TypeError, ValueError):
                continue
            if not (isinstance(k, int) and 0 <= k < self.n):
                continue
            if kind == 'fit':
                self.fits[k] = obj
                self.reader[k] = True
                fits.add(k)
            elif kind == 'xeray' and not self.reader[k]:
                self.fits[k] = obj
                fits.add(k)
            elif kind == 'point' and obj is not None:
                self._point(obj)
                points.add(k)
            else:
                continue
            self.last = k
        return sorted(fits), sorted(points)

    def _point(self, lp):
        k = lp.k
        if lp.sum is not None:
            self.sum[k] = lp.sum
            self.got_sum[k] = True
        if lp.fit is not None and not self.reader[k]:
            self.fits[k] = lp.fit
            self.reader[k] = True
        if lp.each is not None:
            for e, v in lp.each.items():
                if e in self.each:
                    self.each[e][k] = v
            for e, r in (lp.results or {}).items():
                if e in self.results:
                    self.results[e][k] = r
            for e, w in (lp.words or {}).items():
                if e in self.words:
                    self.words[e][k] = list(w)
            self.combined[k] = lp.combined
            if lp.total is not None:
                self.total[k] = lp.total
            self.cost[k] = lp.cost
            self.free_sum[k] = lp.free_sum
            self.got_el[k] = True

    def count(self):
        """The points of the stage under way taken so far."""
        return int(self.got_el.sum()) if self.stage == 'elements' else int(self.got_sum.sum())

    def stop(self):
        """Stop came: the count drawn is kept (a second Stop keeps the first)."""
        if self.stopped is None:
            self.stopped = self.count()

    def land_sum(self, rows):
        """The sum landed as ``rows`` (the new ``mcaIntData``): the elements' stage follows; the sum is drawn as
        results from now on."""
        self.stage = 'elements'
        self.rows_then = rows
        self.dirty['pane'] = True
        self.full_at = {}

    def owns_pane(self):
        """True in the sum's stage: the result pane shows these rows in place of the results."""
        return self.stage == 'sum'

    def has_elements(self):
        return bool(self.got_el.any())

    def note(self):
        """What the displays say: how far it has got, or the stopped mark."""
        if self.stopped is not None:
            return (ELEMENTS_WORDS if self.stage == 'elements' else '') + STOPPED_MARK % (self.stopped, self.n)
        return (RUNNING_ELEMENTS if self.stage == 'elements' else RUNNING_SUM) % (self.count(), self.n)

    def rows(self):
        """(n, 7): [frame, qz, energy, I, dI, I_xeray, dI_xeray] as ``fitlines.outcome`` makes the rows, NaN where a
        point is not fitted yet."""
        f, q, en = (np.asarray(a, float) for a in self.axes)
        return np.column_stack([f, q, en, self.sum])

    def shown_fits(self):
        """The Fit check's fits after Stop: the reader's alone (XeRay's stood in only while it ran)."""
        return [f if r else None for f, r in zip(self.fits, self.reader)]

    def wait_for_full(self, display, now):
        """Seconds until ``display`` may be drawn whole again (0: now), at most once every ``FULL_EVERY_S``."""
        last = self.full_at.get(display)
        if last is None or now - last >= FULL_EVERY_S:
            return 0.0
        return FULL_EVERY_S - (now - last)

    def drew_full(self, display, now):
        self.full_at[display] = now


def update_points(cont, x, y, yerr=None):
    """An ErrorbarContainer drawn by ``views.plot.points``, moved to new values in place (#743: a live draw sets the
    data of the artists it has, and makes none). Its line's data, and where it has bars their segments (NaN where a
    point has no value yet: matplotlib draws nothing there)."""
    line, _caps, bars = cont.lines
    x, y = np.asarray(x, float), np.asarray(y, float)
    if line is not None:
        line.set_data(x, y)
    if bars and yerr is not None:
        s = np.asarray(yerr, float)
        s = np.where(np.isfinite(s), s, 0.0)
        bars[0].set_segments([[(a, b - c), (a, b + c)] for a, b, c in zip(x, y, s)])


def pane_series(show, rows, on, view):
    """The result pane's live curves: [(key, y, dy or None, views.plot.points' keywords)]. In the sum's stage:
    the reader's fit and XeRay, as updateMcaIntPlot draws rows (its Sum switch: ``view['show_sum']`` with the
    per-element views ``on``)."""
    out = []
    if show.owns_pane() and (not on or view.get('show_sum', True)):
        out.append(('sum', rows[:, 3], rows[:, 4], dict(k=0, label="#0 reader's fit", fmt='o')))
        out.append(('xeray', rows[:, 5], rows[:, 6], dict(k=1, label='#0 XeRay', fmt='s', mfc='none')))
    return out


class PaneLive:
    """The result pane's live artists (#743): made once (``build``), then moved in place (``update``); made again
    when the pane was cleared meanwhile or the curves asked differ (``attached``)."""

    def __init__(self):
        self.ax = None
        self.parts = {}

    def attached(self, ax, keys):
        return (self.ax is ax and bool(self.parts) and list(self.parts) == list(keys)
                and all(any(c is d for d in ax.containers) for c in self.parts.values()))

    def build(self, ax, x, series):
        from views import plot as V
        for c in self.parts.values():         # the last ones, where still in these axes (the elements over the sum)
            if self.ax is ax and any(c is d for d in ax.containers):
                c.remove()
        self.ax, self.parts = ax, {}
        for key, y, dy, style in series:
            self.parts[key] = V.points(ax, x, y, dy, **style)

    def update(self, x, series):
        for key, y, dy, _style in series:
            update_points(self.parts[key], x, y, dy)
```

`lss_core/fitlines.py`, after `STOPPED = …`:

```python
STOPPED_AT = ('Fit lines: stopped at %d of %d; what was drawn stays, marked "not saved", and the results are as they '
              'were.')        # #743 (e): the live display after Stop (the window's; the Experiment layout says STOPPED)
```

`mainwindow.py`:

1. `mcaFitAction`, the Stop branch:

```python
        task=(getattr(self,'backgroundTasks',None) or {}).get('Fit lines')
        if task is not None and not task.done:
            show=self.mcaLiveRunning()
            if show is not None:
                show.stop()         # #743 (e): the points drawn when Stop came are what stays; later ones are not drawn
            task.cancel()
            return
```

2. `mcaFitLines`:
   - The live start, recommended or not:

```python
            if not plan.recommended:
                with heartbeat.section('Fit lines: live start (Fit check redrawn)'):
                    # each fit drawn as it comes (owner, 2026-12-08); every display point by point (#743)
                    self.mcaLiveStart(nums,elements=sorted(spectra) if spectra else ())
            else:
                self.mcaLiveClear(redraw=True,pages=False)     # #743 (e): a stopped run's drawing gives way
```

   - Its `except progressmod.Cancelled:` block (the first one, in `mcaFitLines`):

```python
        except progressmod.Cancelled:
            show=self.mcaLiveStopped()      # #743 (e): what was drawn stays, marked; nothing is written
            self.notify(fitlines.STOPPED if show is None else fitlines.STOPPED_AT % (show.stopped,show.n),
                        title='Fit lines',level='info')
            return
```

   - `if out.empty:` gains `self.mcaLiveClear(redraw=True)` as its first line.
   - Right after `self.mcaIntData=out.rows` add
     `self.mcaLiveLandSum(eplan is not None)     # #743: from now on these rows are drawn as results`.

3. `mcaFitElementsAfterSum` (until Task 4 makes its stage live):
   - add `self.mcaLiveClear()` as the first line of its `except progressmod.Cancelled:` and of its `except
     (procjob.JobFailed,)+fitlines.FAILURES as e:`;
   - add it before `self.mcaMainNotWritten(both,'dropped')` and before `self.mcaMainNotWritten(both,'failed')` in
     `if edata is None:`;
   - and right after that `if edata is None:` block (before the `'Fit lines, elements: main result'` section), add
     `self.mcaLiveClear()        # #743: the elements' results replace their live drawing`.

4. Replace `mcaLiveStart`, `mcaLiveFits` and `mcaLiveEnd` with:

```python
    def mcaLiveStart(self,nums,elements=()):
        """Fit lines starts: its live display (#743, views.mcalive.LiveState, ``mcaLiveShow``) fills in point by
        point, apart from the results. Panel (b) shows each spectrum's fit as it comes in (mcaLiveFits): XeRay's
        first, then the reader's in its place. The last run's fits, results and ratios are not shown meanwhile, as
        they are about to be replaced. ``mcaLive`` is the sum stage's run flag, as before. The page is redrawn in a
        later pass of the event loop (#743 step 3, mcaCheckLater). ``elements``: the detector elements whose fits may
        come."""
        from views import mcalive
        pars=[self.mcaPar.get(n,{}) for n in nums]
        show=self.mcaLiveShow=mcalive.LiveState(nums,elements,axes=mcalive.axes_of(nums,pars),
                                                rows_then=getattr(self,'mcaIntData',None))
        self.mcaLive=dict(nums=list(nums),fits=show.fits,reader=show.reader,last=None)
        self.mcaLiveLabelRefresh()
        self.mcaPartnerDrop()               # #743: the last run's partner areas, if still computing, are not used
        self.mcaPartnerHeld=None
        for e in getattr(self,'mcaCheckPages',[]):
            e['dirty']=True
        if getattr(self,'mcaCheckTimer',None) is not None:
            self.mcaCheckTimer.stop()
        self.mcaCheckPicked=0
        # #743 step 3: redrawn in a pass of its own, after the rest of Fit lines' first turn; it replaces any redraw
        # still to come (the page brought forward, the last run's), and is dropped if this run ends first
        live=self.mcaLive
        self.mcaCheckLaterDrop()
        self.mcaCheckLater(lambda:self.mcaCheckForwardRefresh() if getattr(self,'mcaLive',None) is live else None)

    @heartbeat.timed('Fit lines: live fits (each as it comes)')
    def mcaLiveFits(self,items):
        """``items``: what Fit lines' jobs emit (lss_core.procjob, live): ('xeray', k, fit), then ('fit', k, fit) (the
        reader's, which replaces XeRay's) and ('point', k, fitlines.LivePoint) (#743: the point's rows and the
        elements' fits), also through the one entry (#739 step 9). They go into the live display; only the display on
        show is drawn (mcaLiveDraw), and the others are marked and caught up when shown. Nothing after Stop."""
        show=self.mcaLiveRunning()
        if show is None:
            return
        fits,points=show.take(items)
        live=getattr(self,'mcaLive',None)
        if live is not None:
            live['last']=show.last
        if fits or points:
            self.mcaLiveDraw(show,fits,points)

    def mcaLiveEnd(self,redraw=False):
        """Fit lines' sum stage ended. ``redraw``: it gave no result. If Stop came (mcaLiveStopped marked the live
        display, #743 (e)), what was drawn stays, marked, and the Fit check shows it. If it failed (no mark), the
        live drawing is dropped and the Fit check shows the last run's fits again. After a result, mcaFitLines
        lands it (mcaLiveLandSum) and redraws the Fit check with it."""
        if getattr(self,'mcaLive',None) is None:
            return
        self.mcaLive=None
        self.mcaPartnerDrop()               # #743: nothing asked before the run ended is used after it
        self.mcaCheckLaterDrop()            # #743 step 3: nor the live start's redraw, if it is still to come
        if redraw:
            show=getattr(self,'mcaLiveShow',None)
            if show is not None and show.stopped is None:
                self.mcaLiveClear(redraw=True,pages=False)     # failed: the result pane as it was
            self.mcaCheckForwardNow()       # brought forward, if that was still to come, and drawn as it was
            self.mcaCheckChanged()
        else:
            for e in getattr(self,'mcaCheckPages',[]):
                e['dirty']=True
            if getattr(self,'mcaCheckForward',False):           # still to come: brought forward with the result
                self.mcaCheckLater(self.mcaCheckForwardRefresh)

    def mcaLiveShown(self):
        """#743: the live display (views.mcalive.LiveState) while it is the one to draw, else None. It is the one to
        draw while the result rows on show are those it began with or landed (``rows_then``). A stopped one is also
        dropped once its spectra leave the selection. The next Fit lines and a file opened drop it outright
        (mcaLiveClear)."""
        show=getattr(self,'mcaLiveShow',None)
        if show is None or getattr(self,'mcaIntData',None) is not show.rows_then:
            return None
        if show.stopped is not None and not set(show.nums)<=set(getattr(self,'selectedMcaScanNums',None) or []):
            return None
        return show

    def mcaLiveRunning(self):
        """The live display while its run goes on (not stopped), else None."""
        show=self.mcaLiveShown()
        return show if show is not None and show.stopped is None else None

    def mcaLiveOnShow(self):
        """#743: which live display is on show: 'pane' (the Spectra sub-tab: the result pane under the spectra),
        'check' (the Fit check), 'elements' (the Elements sub-tab), 'meta' (Element checks), or None (another tab or
        sub-tab)."""
        import mcacheck
        tabs=getattr(self,'mcaSubTabs',None)
        if tabs is None or self.ui.PlotWidget.currentWidget() is not self.ui.mcaTab:
            return None
        if tabs.currentWidget() is getattr(self,'mcaPlotSplitter',None):
            return 'pane'
        e=self.mcaCheckShown()
        if e is None:
            return None
        if e is getattr(self,'mcaMetaPage',None):
            return 'meta'
        if e['layout'] is mcacheck.FIT_CHECK:
            return 'check'
        if e['layout'] is mcacheck.ELEMENTS:
            return 'elements'
        return None

    def mcaLiveDraw(self,show,fits,points):
        """#743 (a), (b): after a batch of the jobs' items, only the display on show is drawn; the others are marked
        and drawn when shown (mcaCheckRefresh, mcaLivePaneCatchUp)."""
        import mcacheck
        if show.stage=='sum':
            self.mcaCheckForwardNow()       # #743 step 3: a fit came before the live start's redraw: on show now
        shown=self.mcaCheckShown()
        for p in getattr(self,'mcaCheckPages',[]):
            if p is not shown and p['layout'] is mcacheck.FIT_CHECK and show.stage=='sum':
                p['dirty']=True
        if points:
            show.dirty['pane']=True
        where=self.mcaLiveOnShow()
        if where=='pane' and points and show.owns_pane():
            self.mcaLivePaneDraw(show)
        elif where in ('check','elements') and show.stage=='sum':
            self.mcaLiveCheckDraw(show,fits,points)

    def mcaLiveCheckDraw(self,show,fits,points):
        """#743: a page with a spectrum box on show during Fit lines' sum: the newest fit in (b), alone and blitted,
        its spectrum picked (#743 step 2, as a step of Play)."""
        e=self.mcaCheckShown()
        if show.last is None or e is None or e.get('pick') is None or e.get('pages'):
            return                          # the meta pages (#570) draw no live fits: no redraw per batch
        if not (e.get('state') or {}).get('live'):
            e['dirty']=True                 # shown since the start: built from the live fits now
        self.mcaCheckPick(e,show.last,now=True)     # #743 step 2: (b) alone, blitted, as a step of Play

    @heartbeat.timed('Fit lines: live, result pane')
    def mcaLivePaneDraw(self,show,full=False,draw=True):
        """#743: the result pane from the live display (while it is on show, or from updateMcaIntPlot). In Fit lines'
        sum stage its rows so far replace the results' (views.mcalive.pane_series); the title says how far it has
        got, or the stopped mark. The artists are made once and then moved in place (views.mcalive.PaneLive). It
        never goes through updateMcaIntPlot, which reads the results and redraws the Fit check too. ``full``: the
        axes made anew (a switch to the pane, a Stop)."""
        import mplwidget
        from views import mcalive
        canvas=self.ui.mcaIntPlotMplWidget.canvas
        ax=canvas.ax
        idx=min(max(self.ui.mcaXAxisComboBox.currentIndex(),0),2)
        rows=show.rows()
        x=rows[:,idx]
        on=self.mcaElementsViewOn()
        series=mcalive.pane_series(show,rows,on,self.mcaElementsView if on else {})
        keys=[s[0] for s in series]
        pane=getattr(self,'mcaLivePane',None)
        if pane is None:
            pane=self.mcaLivePane=mcalive.PaneLive()
        if show.owns_pane() and (full or not pane.attached(ax,keys)):
            canvas.lower_axes(False)
            ax.clear()
            mplwidget.skip_fixed_ranges(ax)
            ax.set_ylabel('Integral Intensity')
            ax.set_xlabel(fitlines.X_LABELS[idx])
            pane.build(ax,x,series)
            V.legend(ax,loc=2)
        elif not pane.attached(ax,keys):
            pane.build(ax,x,series)
            V.legend(ax,loc=2)
        else:
            pane.update(x,series)
        ax.set_title(show.note(),fontsize='small')
        ax.relim()
        ax.autoscale_view()
        show.dirty['pane']=False
        show.pane_drawn=True
        if draw:
            canvas.draw_idle()

    def mcaLivePaneCatchUp(self):
        """#743 (b), at the top of mcaCheckRefresh (every sub-tab or tab switch): the result pane drawn from the live
        display if it is on show and points came while it was hidden. It also keeps the Fit check's header mark
        current."""
        self.mcaLiveLabelRefresh()
        show=self.mcaLiveShown()
        if show is not None and show.dirty.get('pane') and (show.owns_pane() or show.has_elements()) \
                and self.mcaLiveOnShow()=='pane':
            self.mcaLivePaneDraw(show,full=True)

    def mcaLivePaneRestore(self):
        """#743: the result pane drawn from the results again (the live display dropped), the Fit check held: with no
        rows yet, the pane emptied (updateMcaIntPlot would say there is nothing to draw)."""
        rows=getattr(self,'mcaIntData',None)
        if rows is not None and len(rows):
            with self.mcaCheckHolding():
                self.updateMcaIntPlot()
            return
        canvas=self.ui.mcaIntPlotMplWidget.canvas
        canvas.lower_axes(False)
        canvas.ax.clear()
        canvas.draw_idle()

    def mcaLiveStopped(self):
        """#743 (e), the owner's answer: Stop came. What was drawn stays, marked "stopped at k of n — not saved", until
        the next Fit lines, another file or new rows (mcaLiveShown). The mark is in the result pane's title, the Fit
        check's header and its (b), and the Elements and Element checks pages. Nothing is written: the results are
        untouched. Returns the live display, or None where there was none (the recommended fit draws nothing
        live)."""
        show=self.mcaLiveShown()
        if show is None:
            return None
        show.stop()
        show.dirty['pane']=True
        for e in getattr(self,'mcaCheckPages',[]):
            e['dirty']=True
        t=getattr(self,'mcaLiveTimer',None)
        if t is not None:
            t.stop()
        self.mcaLiveLabelRefresh()
        where=self.mcaLiveOnShow()
        if where=='pane' and (show.owns_pane() or show.has_elements()):
            self.mcaLivePaneDraw(show,full=True)
        elif where is not None and not show.owns_pane():
            self.mcaCheckRefresh()          # the elements' stage: no mcaLiveEnd follows to redraw the page on show
        return show

    def mcaLiveClear(self,redraw=False,pages=True):
        """#743: the live display dropped (its run landed or failed, or it gives way to a new run or another file):
        the results are drawn as they are. ``redraw``: the result pane redrawn now if the live display drew on it,
        and with ``pages`` the sub-tab on show (every page is marked to be redrawn)."""
        show=getattr(self,'mcaLiveShow',None)
        self.mcaLiveShow=None
        t=getattr(self,'mcaLiveTimer',None)
        if t is not None:
            t.stop()
        self.mcaLiveLabelRefresh()
        if show is None:
            return
        for e in getattr(self,'mcaCheckPages',[]):
            e['dirty']=True
        if not redraw:
            return
        if show.pane_drawn:
            self.mcaLivePaneRestore()
        if pages:
            self.mcaCheckRefresh()

    def mcaLiveLandSum(self,elements_next):
        """#743: Fit lines' sum landed. Its rows are drawn as results from now on. The live display stays for the
        elements' stage that follows (``elements_next``; under 'per-element' it already holds their points), else
        it is dropped. Called once ``mcaIntData`` holds the new rows, before they are drawn."""
        show=getattr(self,'mcaLiveShow',None)
        if show is None:
            return
        if not elements_next:
            self.mcaLiveClear()
            return
        show.land_sum(self.mcaIntData)

    def mcaLiveLabelRefresh(self):
        """#743 (e): the Fit check's header says the stopped mark while a run stopped in its sum stage is on show,
        else nothing."""
        lab=getattr(self,'mcaCheckLiveLabel',None)
        if lab is None:
            return
        show=self.mcaLiveShown()
        text=show.note() if show is not None and show.stopped is not None and show.owns_pane() else ''
        if lab.text()!=text:
            lab.setText(text)

    def mcaLiveCheckState(self,st,show,running):
        """#743: the Fit check's state from the live display: its fits so far (while running, XeRay's until the
        reader's comes; after Stop, the reader's alone), with (b) saying "fitting..." or the stopped mark, and no
        partner."""
        note=show.note()
        if running:
            st.update(fits=show.fits,live=True,partner_why='Fit lines is running')
        else:
            st.update(fits=show.shown_fits(),live=False,stopped=note,partner_why=note)
        return st
```

5. `mcaCheckState`: replace its lines from `live=getattr(self,'mcaLive',None)` down to `return st` of the live
   branch with:

```python
        live=getattr(self,'mcaLive',None)      # Fit lines running: its fits so far, not the last run's
        show=None if live else self.mcaLiveShown()
        stopped=show if show is not None and show.stopped is not None and show.owns_pane() else None    # #743 (e)
        cur=None if (live or stopped is not None) else self.mcaFitsCurrent()
        nums=live['nums'] if live else stopped.nums if stopped is not None else cur['nums'] if cur else [
            n for n in (getattr(self,'selectedMcaScanNums',None) or []) if n in (getattr(self,'nomMcaData',None) or {})]
        if not nums:
            return None
        lf=getattr(self,'mcaLinesFit',None) or {}
        strip=fitlines.check_strip(lf,self.mcaLineOptions().get('strip_escape',True))   # as the fit saw them (#366)
        try:
            qc=float(self.ui.refQcLineEdit.text())
        except (ValueError,AttributeError):
            qc=None
        st=fitlines.check_base([self.mcaKeV(n) for n in nums],nums,[self.mcaPar[n]['Q'][2] for n in nums],
                               [getattr(self,'mcaScanOf',{}).get(n) for n in nums],k=self.mcaTabScale(),
                               beam_kev=self.mcaBeamEnergy()[0],qc=qc,strip=strip)
        spectra=st['spectra']
        on=self.mcaElementsViewOn()
        st.update(elements_at=(lambda i,nums=nums,strip=strip:self.mcaElementsPoint(nums[i],strip)) if on else None,
                  elements_stale=(lambda i,nums=nums:(self.mcaElementsStale(nums[i]) or '') if 0<=i<len(nums) else '')
                  if on else None,
                  method=self.mcaElementsMethodText(),b_element=getattr(self,'mcaCheckElement',None),nums=nums,
                  picked=self.mcaCheckPicked,elements_off=self.mcaElementsTabsOn() and not on)   # says so (#738)
        if live:
            run=getattr(self,'mcaLiveShow',None)
            if run is None:
                st.update(fits=live['fits'],live=True,partner_why='Fit lines is running')
                return st
            return self.mcaLiveCheckState(st,run,True)
        if stopped is not None:
            return self.mcaLiveCheckState(st,stopped,False)
```

   The rest of `mcaCheckState` (from `half=…` on) stays.

6. `updateMcaIntPlot`, first lines of the body (before `import mplwidget`):

```python
        show=self.mcaLiveShown() if getattr(self,'mcaLiveShow',None) is not None else None
        if show is not None and show.owns_pane():       # #743: Fit lines' sum, running or stopped: its live rows
            self.mcaLivePaneDraw(show,full=True,draw=False)
            self.ui.mcaIntPlotMplWidget.canvas.draw()
            if getattr(self,'mcaCheckPages',None):
                self.mcaCheckChanged()      # #354: the result panel follows the integrals
            return
```

7. `mcaCheckRefresh`: first line of the body, before `if getattr(self,'mcaCheckHeld',0):`:

```python
        self.mcaLivePaneCatchUp()          # #743 (b): the result pane caught up on its show; the header's mark current
```

8. `makeMcaCheckPage`: after the block that adds `play` and `half` to the row (`if layout.controls: row.addWidget(play);
   row.addWidget(half)`), add:

```python
        if layout is mcacheck.FIT_CHECK:          # #743 (e): the stopped mark, in the page's header
            live_label=QLabel(page)
            live_label.setObjectName('mcaCheckLiveLabel')
            addendumtip.tip(live_label,'Where Fit lines was stopped; what it drew is not saved.','mca.check-live')
            row.addWidget(live_label)
            self.mcaCheckLiveLabel=live_label
```

9. `openSpecFileNamed`: first line inside `if self.specFileName!='':`, before the `clearAll` section:

```python
            self.mcaLiveClear()                # #743 (e): a stopped run's drawing and its mark go with the file
```

`mcacheck.py`, `_panel_fit`: replace its title line with

```python
    state = st.get('stopped') or ('fitting...' if st.get('live') else 'as fitted')     # #743 (e): the stopped mark
    ax.set_title('(b) spectrum %d of %d, %s' % (i + 1, len(fits), state), fontsize='small')
```

`docs/manual/addendum.md`: after the `mca.check-play` entry, add:

```markdown
<a id="mca.check-live"></a>
### Stopped mark (MCA Fit check)
<!-- key: mca.check-live; controls: mcaCheckLiveLabel -->
*Main window › MCA tab › Fit check sub-tab, the row of controls at the top*

While Fit lines runs, the result pane, the Fit check, Elements and Element checks fill in spectrum by spectrum (#743). After **Stop fitting**, what was drawn stays, and this label says "stopped at k of n — not saved": k spectra of n were fitted when Stop came. The same words are in the result pane's title and in panel (b)'s, and on the Elements and Element checks pages. Nothing of a stopped run is saved: the list, the results, the workbook and the exports are as they were. The mark goes when Fit lines runs again, another file is opened, or new rows are made (Sum All, a merge). A Fit lines that fails puts the plots back as they were.
```

- [ ] **Step 4: Run**

Run: `"$(git config lss.python)" -m pytest tests/test_mcalive.py -n 2 -p no:cacheprovider -q; echo "exit $?"`. Expected: PASS.

Then: `LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_gui_mca_live_display.py tests/test_gui_mca_live_fits.py tests/test_gui_mca_check_later.py tests/test_gui_mca_check_blit.py tests/test_gui_mca_fit_check.py tests/test_gui_mca_results_pane.py tests/test_gui_mca_partner_worker.py tests/test_gui_mca_meta.py tests/test_gui_mca_compare.py tests/test_gui_mca_elements.py tests/test_gui_mca_one_entry.py tests/test_gui_mca_result_list_once.py tests/test_gui_heartbeat.py tests/test_mca_check_panels.py tests/test_fitlines_window.py tests/test_gid_script_window.py tests/test_addendum.py -n 2 -p no:cacheprovider -q; echo "exit $?"`

Expected: PASS, except `tests/test_gui_mca_tab_fingerprint.py`, which is not in this list. Then regenerate the
fingerprint, since the Fit check's header gained a label:

`LSS_UPDATE_MCA_TAB=1 "$(git config lss.python)" -m pytest tests/test_gui_mca_tab_fingerprint.py -n0 -p no:cacheprovider -q; echo "exit $?"`

Check by `git diff tests/reference/mca_tab.json` that the only change is the new label (kind label, empty text, its
tooltip and key `mca.check-live`) in the Fit check page's row. Then run the fingerprint test without the variable and
expect PASS.

- [ ] **Step 5: Commit**

```bash
git add views/mcalive.py lss_core/fitlines.py mainwindow.py mcacheck.py docs/manual/addendum.md tests/test_mcalive.py tests/test_gui_mca_live_display.py tests/test_gui_mca_live_fits.py tests/reference/mca_tab.json
git commit -m "Fit lines: the result pane fills in point by point; Stop keeps what was drawn, marked (#743)" -m "#743 is the issue on drawing Fit lines' results as they come; the owner's answers of 2026-12-20 ask for (a) every display live, (b) a display switched to catching up at once, and (e) Stop keeping what was drawn, marked \"stopped at k of n — not saved\", with nothing written. The live display (views/mcalive.py, mcaLiveShow) is kept apart from the results and drawn only where it is on show. test_gui_mca_live_fits' test of a stopped fit asserted that Stop put the last run's fits back. The owner's (e) reverses that, so it is replaced by a test of the new behaviour (an owner-ordered change, not a weakened test, rule 1). The failure path it also exercised keeps its assertions as its own test. The MCA tab fingerprint is regenerated: the Fit check's header gains the stopped mark's label." -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: the Fit check live: panel (c)'s rows and the extra panels' fits

**Files:**
- Modify: `mainwindow.py`: `mcaCheckPick` (keyword `also`), `mcaLiveCheckDraw`, `mcaLiveCheckState`,
  `mcaCheckPanelsSource`, new `mcaLiveRowsInto`
- Modify: `views/fitpreviews.py`: `McaCheckPanels._draw` (the words for a missing fit), new
  `McaCheckPanels.live_fits`
- Test: `tests/test_gui_mca_live_display.py` (two tests added)

**Interfaces:**
- Consumes: Task 2's `LiveState` (`rows`, `got_sum`, `fits`, `reader`, `net`), `mcaLiveCheckDraw`.
- Produces:
  - `MainWindow.mcaCheckPick(e, i, stop=True, now=False, also=())`;
  - `MainWindow.mcaLiveRowsInto(st, show)`;
  - `McaCheckPanels.live_fits(fits, changed)`.

- [ ] **Step 1: Write the failing tests** (append to `tests/test_gui_mca_live_display.py`)

```python
def test_the_fit_checks_result_panel_fills_in_blitted_as_a_whole_draw_shows_it(window, qapp, tmp_path, recorder,
                                                                              monkeypatch):
    import test_gui_mca_check_blit as blit
    w = blit._open(window, qapp, tmp_path, 'xf')
    nums, _els, items, _ = _job_items(w, qapp, monkeypatch)
    e = w.mcaCheckPages[0]
    w.mcaSubTabs.setCurrentWidget(e['page'])
    w.mcaCheckTimer.stop()
    w.mcaLiveStart(nums)
    w.mcaCheckSettle()
    blit._as_whole(qapp, e, 'Fit lines started')
    for j in range(0, len(items), 3):
        w.mcaLiveFits(items[j:j + 3])
        assert not e['canvas']._draw_pending                  # drawn at once
        blit._as_whole(qapp, e, 'live %s' % [i[:2] for i in items[j:j + 3]])
        got = sum(1 for i in items[:j + 3] if i[0] == 'point')
        if got:
            assert int(np.isfinite(e['state']['rows']['y']).sum()) == got
    assert np.array_equal(e['state']['rows']['y'], w.mcaLiveShow.rows()[:, 3], equal_nan=True)
    assert np.array_equal(e['state']['rows']['y'], np.asarray(w.mcaIntData, float)[:, 3])   # all in: the landed rows
    w.mcaLiveEnd(redraw=True)
    assert recorder.exceptions == []


def test_the_extra_panels_show_each_fit_as_it_comes(window, qapp, tmp_path, recorder, monkeypatch):
    from lss_core import fitpreview as F
    from test_gui_mca_fit_check import _open
    w = _open(window, qapp, tmp_path)
    nums, _els, items, _ = _job_items(w, qapp, monkeypatch)
    e = w.mcaCheckPages[0]
    w.mcaSubTabs.setCurrentWidget(e['page'])
    e['panels'].panelButtons[4].click()
    w.mcaCheckTimer.stop()
    w.mcaLiveStart(nums)
    w.mcaCheckSettle()
    qapp.processEvents()
    assert e['panels'].points() == [0, 3, 5]
    panels = e['panels'].panel_widgets()
    assert all(pn.text_of('state') == F.NO_FIT_YET for pn in panels)          # nothing fitted yet
    w.mcaLiveFits([i for i in items if i[1] == 0])                               # spectrum 1: XeRay's, the reader's, its point
    qapp.processEvents()
    assert len(panels[0].model_line.get_data()[0])                               # its fit, drawn
    assert all(pn.text_of('state') == F.NO_FIT_YET for pn in panels[1:])
    w.mcaLiveFits([i for i in items if i[1] != 0])
    qapp.processEvents()
    assert all(len(pn.model_line.get_data()[0]) for pn in panels)
    w.mcaLiveEnd(redraw=True)
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run them to verify they fail**

Run: `LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_gui_mca_live_display.py -n 2 -p no:cacheprovider -q -k "result_panel or extra_panels"; echo "exit $?"`

Expected: FAIL. `e['state']` has no `'rows'` while live, and the extra panels say "no fit yet" all along.

- [ ] **Step 3: Implement**

`mainwindow.py`:

1. `mcaCheckPick`:
   - Change the signature to `def mcaCheckPick(self,e,i,stop=True,now=False,also=()):`.
   - Add to the docstring: "``also``: more panels drawn with (b) and blitted with it (#743: Fit lines' live (c))".
   - Replace
     `part=[e['axes'][n] for n in getattr(e['layout'],'part_axes',()) if n in e['axes']] if now else []` with:

```python
        names=tuple(getattr(e['layout'],'part_axes',()))+tuple(also)
        part=[e['axes'][n] for n in names if n in e['axes']] if now else []
```

   - After `e['layout'].draw(e['axes'],st,part='b')`, inside the same heartbeat section, add:

```python
            for name in also:
                e['layout'].draw(e['axes'],st,part=name)
```

2. `mcaLiveCheckDraw` becomes:

```python
    def mcaLiveCheckDraw(self,show,fits,points):
        """#743: a page with a spectrum box on show during Fit lines' sum: the newest fit in (b), its spectrum picked,
        and on the Fit check its result so far in (c), both blitted (#743 step 2, as a step of Play). The extra panels
        of 1 / 2 / 4 draw the fits that came at their points."""
        import mcacheck
        e=self.mcaCheckShown()
        if show.last is None or e is None or e.get('pick') is None or e.get('pages'):
            return                          # the meta pages (#570) draw no live fits: no redraw per batch
        if not (e.get('state') or {}).get('live'):
            e['dirty']=True                 # shown since the start: built from the live fits now
        whole=e['dirty'] or not e.get('state')
        also=()
        if points and not whole and e['layout'] is mcacheck.FIT_CHECK:
            with heartbeat.section('Fit lines: live, Fit check (c) rows'):
                self.mcaLiveRowsInto(e['state'],show)
            also=('c',)
        self.mcaCheckPick(e,show.last,now=True,also=also)     # #743 step 2: (b), and (c), blitted
        panels=e.get('panels')
        if panels is not None and fits and not whole:          # a whole draw refreshed them (mcaCheckRefresh)
            with heartbeat.section('Fit lines: live, Fit check extra panels'):
                panels.live_fits(show.fits,fits)
```

3. New method, after `mcaLiveCheckDraw`:

```python
    def mcaLiveRowsInto(self,st,show):
        """#743: the Fit check's (c) from the live display, in fitlines.check_fits' columns: Fit lines' rows so far
        (NaN where a spectrum is not fitted yet), XeRay's beside, and the window sum less side bands in the first
        reader's fit's window (made once). Nothing before the first point."""
        if not show.got_sum.any():
            return st
        rows=show.rows()
        if show.net is None:
            f=next((g for g,r in zip(show.fits,show.reader) if r and getattr(g,'window',None)),None)
            if f is not None:
                show.net=np.array([fluorescence.window_net(d,*f.window)[0] for d in st['spectra']])
        st['rows']=dict(y=rows[:,3],dy=rows[:,4],xeray=rows[:,5],net=show.net)
        fitlines.check_x(st,rows,self.ui.mcaXAxisComboBox.currentIndex())
        return st
```

4. `mcaLiveCheckState` gains, before `return st`:

```python
        st['j']=0                           # the line first in each fit (fitcore's engine result; the extra panels)
        self.mcaLiveRowsInto(st,show)
```

5. `mcaCheckPanelsSource`: replace

```python
        fits=[] if st.get('live') else st.get('fits') or []
        stale=not fits and not st.get('live') and getattr(self,'mcaLineFits',None) is not None
        return s,st['spectra'],fits,st.get('j'),(getattr(self,'specFileName',None),tuple(nums)),\
            fitpreview.FIT_STALE if stale else None
```

with

```python
        live=bool(st.get('live'))
        fits=st.get('fits') or []           # #743: while Fit lines runs, its fits so far (None: not fitted yet)
        stale=not fits and not live and getattr(self,'mcaLineFits',None) is not None
        why=fitpreview.FIT_STALE if stale else fitpreview.NO_FIT_YET if live else None
        return s,st['spectra'],fits,st.get('j'),(getattr(self,'specFileName',None),tuple(nums)),why
```

   Update the docstring's "(never a refit; none while Fit lines runs)" to "(never a refit; while Fit lines runs, its
   fits so far, #743)".

`views/fitpreviews.py`, `McaCheckPanels`:
- In `_draw`, replace `missing = F.NO_FIT_HERE if self._fits else self._why or F.NO_FIT_YET` with
  `missing = self._why or (F.NO_FIT_HERE if self._fits else F.NO_FIT_YET)`. This is the same words for every case
  before: `why` is given only with no fits. While live, the window gives `NO_FIT_YET`.
- Add after `jog`:

```python
    def live_fits(self, fits, changed):
        """#743: Fit lines' fits so far (None where a spectrum is not fitted yet; XeRay's, which has no model, until
        the reader's comes), redrawn only in the extra panels whose point is among ``changed``."""
        if self._n == 1 or not self._points or not self._spectra:
            return
        self._fits = list(fits or [])
        self._j = 0
        self._why = F.NO_FIT_YET
        ks = set(changed)
        idx = [i for i, (_r, k) in enumerate(self._points) if k in ks]
        if idx:
            self._draw(idx)
```

- Add to the class docstring, after "A point missing from a list of fits says ``fitpreview.NO_FIT_HERE``": "While
  Fit lines runs (#743) the window hands it the fits so far with ``why`` ``fitpreview.NO_FIT_YET``, and
  ``live_fits`` redraws only the panels whose point got a fit."

- [ ] **Step 4: Run**

Run: `LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_gui_mca_live_display.py tests/test_gui_mca_live_fits.py tests/test_gui_mca_check_blit.py tests/test_gui_mca_check_later.py tests/test_gui_mca_fit_check.py tests/test_mca_check_panels.py tests/test_fitpreview_views.py tests/test_gui_mca_tab_fingerprint.py tests/test_fitlines_window.py tests/test_gid_script_window.py tests/test_gui_mca_one_entry.py -n 2 -p no:cacheprovider -q; echo "exit $?"`

Expected: PASS, exit 0. The fingerprint is unchanged: no text or control changed.

- [ ] **Step 5: Commit**

```bash
git add mainwindow.py views/fitpreviews.py tests/test_gui_mca_live_display.py
git commit -m "Fit check: the result panel and the extra panels fill in while Fit lines runs (#743)" -m "#743 is the issue on drawing Fit lines' results as they come; the owner's answers of 2026-12-20 put the Fit check with its 1/2/4 panels among the displays that fill in point by point. Panel (c) takes the live rows and is blitted with (b), and the extra panels redraw only where a fit came. The test checks each live picture against a whole draw, and the rows against the landed ones." -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: the elements live: Combined in the result pane, the Elements sub-tab and Element checks

**Files:**
- Modify: `views/mcalive.py` (`pane_series`: Combined and the elements; `LiveState.elements_data`)
- Modify: `mainwindow.py`:
  - `mcaLiveDraw`, new `mcaLiveFull` and `mcaLiveCatchUp`, new `mcaLiveElementsAt`;
  - `mcaCheckState` (the Elements override), `mcaMetaState`, `updateMcaIntPlot` (the overlay);
  - `mcaFitElementsAfterSum` (the live job, Stop's mark).
- Modify: `mcacheck.py` (`draw_elements`: the live words; new `LIVE_NOT_YET`)
- Modify: `views/mcameta.py` (`_title`: the live words)
- Test: `tests/test_mcalive.py` (one test added), `tests/test_gui_mca_live_display.py` (five tests added)

**Interfaces:**
- Consumes: Task 1's elements points (`each`, `combined`, `results`, `words`, `free_sum`, `total`, `cost`);
  `procjob.fit_elements_job(live, pileup)`; Task 2's state and window methods.
- Produces:
  - `LiveState.elements_data() -> mcaelements_store.ElementsData` (the live points, `method` the note);
  - `MainWindow.mcaLiveFull(show, where)`, `MainWindow.mcaLiveCatchUp()`,
    `MainWindow.mcaLiveElementsAt(show, nums, strip)`;
  - `mcacheck.LIVE_NOT_YET`;
  - the states' key `live_note` (the Elements page, Element checks).

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_mcalive.py`:

```python
def test_the_elements_data_of_the_points_so_far():
    from lss_core.fitcore import peaks

    def fit(centre, fwhm=0.2):
        return peaks.FitResult([peaks.Peak(centre, 10.0, fwhm, area=2.0, area_err=0.1)], np.zeros(1), 0.0, 1.0, 1.2,
                               (4.0, 6.0), 50, True)
    s = mcalive.LiveState([7, 8], elements=(1, 2), axes=([8, 9], [0.01, 0.02], [10.0, 10.0]))
    lp = fitlines.LivePoint(1, 'elements', each={1: (3.0, 0.3), 2: (4.0, 0.4)}, combined=(7.0, 0.5),
                            results={1: fit(5.01), 2: fit(4.99)}, words={1: ['pulled: x (y)'], 2: []},
                            free_sum=fit(5.0), total=(6.9, 0.45), cost=0.2)
    s.take([('point', 1, lp)])
    d = s.elements_data()
    assert d.elements == (1, 2) and np.array_equal(d.frame, [8, 9])
    assert np.isnan(d.combined_I[0]) and d.combined_I[1] == 7.0 and d.total_I[1] == 6.9
    assert d.each[1]['I'][1] == 3.0 and d.each[1]['flag'].tolist() == [1, 0]
    assert d.each[1]['centre_offset'][1] == pytest.approx(0.01) and d.each[2]['summing_cost'][1] == 0.2
    assert d.each[1]['words'][1] == ['pulled: x (y)'] and d.total_results[1] is lp.free_sum
    assert d.method == mcalive.RUNNING_SUM % (0, 2)          # the sum's stage: no sum row taken yet
```

Before writing it, check `peaks.Peak`'s constructor (`grep -n "class Peak" -A 15 lss_core/fitcore/peaks.py`) and
adapt the `fit()` helper's keywords to it. The assertions must not change.

Append to `tests/test_gui_mca_live_display.py`:

```python
def _elements(window, qapp, tmp_path, monkeypatch, model='two-models'):
    """The seven-element file, Combined asked as the main result under ``model``, fitted once (its jobs' items kept):
    (the window, nums, elements, the sum job's items, the elements job's items)."""
    import copy
    from test_fitlines_window import _open_elements
    w = _open_elements(window, qapp, tmp_path)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    p = copy.deepcopy(w.mcaPreset)
    p['fit'] = {'model': model, 'main': 'combined'}
    w.mcaPresetApply(p)
    nums, els, first, second = _job_items(w, qapp, monkeypatch)
    return w, nums, els, first, second


def _start(w, nums, elements, stage):
    """A new run's live display, as mcaFitLines leaves it: in the sum's stage, or after the sum landed."""
    w.mcaCheckTimer.stop()
    w.mcaLiveStart(nums, elements)
    w.mcaCheckSettle()
    if stage == 'elements':
        w.mcaLiveEnd()
        w.forgetMcaElements()               # the sum's landing forgets the last run's elements
        w.mcaLiveLandSum(True)
        w.updateMcaInt()                    # and draws its rows


def _same(a, b):
    return np.array_equal(np.asarray(a, float), np.asarray(b, float), equal_nan=True)


def test_the_elements_page_fills_in_at_most_once_a_second_with_the_newest_point(window, qapp, tmp_path, recorder,
                                                                               monkeypatch):
    w, nums, els, _first, second = _elements(window, qapp, tmp_path, monkeypatch)
    e = w.mcaElementsPage
    w.mcaSubTabs.setCurrentWidget(e['page'])
    _start(w, nums, els, 'elements')
    kept = _results(w)
    drawn = []
    real = e['layout'].draw
    monkeypatch.setattr(e['layout'], 'draw',
                        lambda axes, st, part=None: (drawn.append(int(w.mcaLiveShow.got_el.sum())),
                                                     real(axes, st, part))[1])
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 1000.0)      # the second batch comes within "a second"
    pts = [i for i in second if i[0] == 'point']
    w.mcaLiveFits(pts[:1])
    w.mcaLiveFits(pts[1:])
    assert drawn == [1] and w.mcaLiveTimer.isActive()        # drawn once; the newest is left to the timer
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 0.0)
    w.mcaLiveCatchUp()                                         # the timer's end
    assert drawn == [1, len(pts)] and w.mcaCheckPicked == pts[-1][1]   # with the newest point
    at = e['state']['elements_at']
    for _kind, k, lp in pts:
        got = at(k)
        assert got is not None and _same(got['combined']['I'], lp.combined[0])
        assert all(_same(got['each'][el]['I'], lp.each[el][0]) for el in got['each'])
    assert mcalive.RUNNING_ELEMENTS % (len(pts), len(nums)) in e['canvas'].figure.get_suptitle()
    assert _results(w) == kept
    assert recorder.exceptions == []


def test_element_checks_and_the_pane_fill_in_and_catch_up_on_a_switch(window, qapp, tmp_path, recorder, monkeypatch):
    w, nums, els, _first, second = _elements(window, qapp, tmp_path, monkeypatch)
    _start(w, nums, els, 'elements')
    pts = [i for i in second if i[0] == 'point']
    w.mcaSubTabs.setCurrentWidget(w.mcaCheckPages[0]['page'])  # the Fit check: nothing of the elements is drawn there
    w.mcaLiveFits(pts[:2])
    assert w.mcaMetaPage['dirty'] and w.mcaElementsPage['dirty'] and w.mcaLiveShow.dirty['pane']
    w.mcaSubTabs.setCurrentWidget(w.mcaMetaPage['page'])       # (b): caught up at once
    st = w.mcaMetaPage['state']
    assert st['live_note'] == mcalive.RUNNING_ELEMENTS % (2, len(nums))
    loss = st['meta']['loss_elements']
    assert np.isfinite(loss[:2]).all() and not np.isfinite(loss[2:]).any()
    w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)
    assert int(np.isfinite(_pane(w, 'combined')).sum()) == 2  # (f) Combined, point by point
    assert _pane(w, "#0 reader's fit") is not None             # over the sum's rows, as landed
    w.mcaLiveFits(pts[2:])                                     # on show: drawn in place
    assert _same(_pane(w, 'combined'), w.mcaLiveShow.combined[:, 0]) and np.isfinite(_pane(w, 'combined')).all()
    w.mcaSubTabs.setCurrentWidget(w.mcaElementsPage['page'])
    assert w.mcaElementsPage['state']['elements_at'](len(nums) - 1) is not None
    assert recorder.exceptions == []


def test_a_stop_in_the_elements_stage_keeps_their_points_marked(window, qapp, tmp_path, recorder, monkeypatch):
    w, nums, els, _first, second = _elements(window, qapp, tmp_path, monkeypatch)
    _start(w, nums, els, 'elements')
    e = w.mcaElementsPage
    w.mcaSubTabs.setCurrentWidget(e['page'])
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 0.0)
    pts = [i for i in second if i[0] == 'point']
    w.mcaLiveFits(pts[:2])
    kept = _results(w)
    show = w.mcaLiveStopped()
    mark = mcalive.ELEMENTS_WORDS + mcalive.STOPPED_MARK % (2, len(nums))
    assert show.stopped == 2 and show.note() == mark
    assert mark in e['canvas'].figure.get_suptitle()
    w.mcaLiveFits(pts[2:])                                     # after Stop nothing more is taken
    assert int(show.got_el.sum()) == 2
    assert w.mcaCheckLiveLabel.text() == ''                    # the sum landed: the Fit check shows the result
    w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)
    assert w.ui.mcaIntPlotMplWidget.canvas.ax.get_title() == mark
    assert _results(w) == kept
    assert recorder.exceptions == []


def test_under_per_element_the_elements_and_combined_come_with_the_sum(window, qapp, tmp_path, recorder,
                                                                      monkeypatch):
    w, nums, els, first, second = _elements(window, qapp, tmp_path, monkeypatch, model='per-element')
    assert not any(i[0] == 'point' for i in second)            # the second job fits nothing more there
    _start(w, nums, els, 'sum')
    w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)
    w.mcaLiveFits(first)
    for label in ("#0 reader's fit", 'combined'):
        assert np.isfinite(_pane(w, label)).all()
    w.mcaSubTabs.setCurrentWidget(w.mcaElementsPage['page'])
    at = w.mcaElementsPage['state']['elements_at'](0)
    assert at is not None and _same(at['combined']['I'], w.mcaLiveShow.combined[0, 0])
    w.mcaLiveEnd(redraw=True)
    assert recorder.exceptions == []


def test_fit_lines_draws_the_elements_as_they_come_then_the_result(window, qapp, tmp_path, recorder, monkeypatch):
    from lss_core.fitcore import elements as E
    from test_fitlines_window import _open_elements
    w = _open_elements(window, qapp, tmp_path)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    monkeypatch.setattr(w, 'PARTIAL_EVERY_S', 0.0)
    monkeypatch.setattr(w, 'mcaShowFitCheck', lambda later=False: None)    # the Elements page stays on show
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 0.0)
    w.mcaSubTabs.setCurrentWidget(w.mcaElementsPage['page'])
    drawn = threading.Event()
    real = E.fit_elements

    def slowed(spectra, total, options=None, *a, on_point=None, **k):
        if not spectra or on_point is None:                    # Fit lines' own sum: as it is
            return real(spectra, total, options, *a, on_point=on_point, **k)

        def call(i, pf):
            on_point(i, pf)
            threading.Event().wait(0.03)
            drawn.wait(10.0)
        return real(spectra, total, options, *a, on_point=call, **k)
    monkeypatch.setattr(E, 'fit_elements', slowed)
    seen, cleared = [], []
    draw = w.mcaLiveFits

    def watch(items):
        draw(items)
        show = w.mcaLiveShow
        if show is not None and show.stage == 'elements' and any(i[0] == 'point' for i in items):
            seen.append(int(show.got_el.sum()))
            drawn.set()
    monkeypatch.setattr(w, 'mcaLiveFits', watch)
    clear = w.mcaLiveClear

    def keep(*a, **k):
        s = w.mcaLiveShow
        if s is not None:
            cleared.append((s.combined.copy(), s.got_el.copy()))
        return clear(*a, **k)
    monkeypatch.setattr(w, 'mcaLiveClear', keep)
    w.mcaFitLines()
    w.mcaCheckSettle()
    qapp.processEvents()
    assert seen and w.mcaElementsData is not None and w.mcaLiveShow is None
    comb, got = cleared[-1]
    d = w.mcaElementsData
    want = np.column_stack([d.combined_I, d.combined_dI])
    assert got.any() and np.array_equal(comb[got], want[got])  # each live point is the landed one, to the bit
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run them to verify they fail**

Run: `LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_mcalive.py tests/test_gui_mca_live_display.py -n 2 -p no:cacheprovider -q; echo "exit $?"`

Expected: FAIL. There is no `LiveState.elements_data`, `mcaLiveTimer`, `mcaLiveCatchUp` or `live_note`, and the
elements' job is not live.

- [ ] **Step 3: Implement**

`views/mcalive.py`:
- In `pane_series`, before `return out`:

```python
    if on and show.has_elements():          # (f): Combined, and with Elements on each element, point by point
        if view.get('show_combined', True):
            out.append(('combined', show.combined[:, 0], show.combined[:, 1],
                        dict(k=0, label='combined', fmt='D', mfc='none')))
        if view.get('show_elements', False):
            for e in show.elements:
                out.append(('element %d' % e, show.each[e][:, 0], None,
                            dict(colour_=S.ELEMENT_COLOURS[e - 1], joined=True, markers=False, lw=S.CURVE_LW,
                                 label='element %d' % e)))
```

- Change `pane_series`' docstring's last sentence to add: "and Combined and the elements as drawMcaElementsInt draws
  them, where their points have come".
- Add to `LiveState`:

```python
    def elements_data(self):
        """The elements' points so far as an ``mcaelements_store.ElementsData`` (NaN where a point is not fitted yet),
        so that the Elements page (``fitlines.elements_point``) and Element checks (``mcameta.element_checks``) draw
        them as they draw a result. Its ``method`` is ``note()``; it is never kept, saved or exported."""
        from lss_core.mcaelements_store import ElementsData
        nan = np.nan

        def peak(r, what):
            return float(getattr(r.peaks[0], what)) if r is not None and getattr(r, 'peaks', None) else nan

        def chi2(r):
            return float(r.chi2_dof) if r is not None and getattr(r, 'peaks', None) else nan
        sc = np.array([peak(f, 'centre') for f in self.free_sum], float)
        each = {}
        for e in self.elements:
            res = self.results[e]
            centre = np.array([peak(r, 'centre') for r in res], float)
            I = self.each[e][:, 0].copy()
            each[e] = dict(I=I, dI=self.each[e][:, 1].copy(), flag=(~np.isfinite(I)).astype(int), results=list(res),
                           centre_offset=centre - sc, summing_cost=self.cost.copy(),
                           words=[list(w) for w in self.words[e]], centre=centre,
                           fwhm=np.array([peak(r, 'fwhm') for r in res], float),
                           chi2_dof=np.array([chi2(r) for r in res], float))
        f, q, en = (np.asarray(a, float) for a in self.axes)
        return ElementsData(method=self.note(), elements=tuple(self.elements), frame=f, q=q, energy=en,
                            combined_I=self.combined[:, 0].copy(), combined_dI=self.combined[:, 1].copy(), each=each,
                            notes={e: [] for e in self.elements}, total_results=list(self.free_sum),
                            total_I=self.total[:, 0].copy(), total_dI=self.total[:, 1].copy(),
                            total_centre=sc, total_fwhm=np.array([peak(t, 'fwhm') for t in self.free_sum], float),
                            total_chi2=np.array([chi2(t) for t in self.free_sum], float))
```

`mainwindow.py`:

1. `mcaLiveDraw` becomes:

```python
    def mcaLiveDraw(self,show,fits,points):
        """#743 (a), (b): after a batch of the jobs' items, only the display on show is drawn; the others are marked
        and drawn when shown (mcaCheckRefresh, mcaLivePaneCatchUp). The Elements page and Element checks are drawn
        whole at most once a second (mcaLiveFull)."""
        import mcacheck
        if show.stage=='sum':
            self.mcaCheckForwardNow()       # #743 step 3: a fit came before the live start's redraw: on show now
        el=bool(points) and bool(show.got_el[list(points)].any())
        meta=getattr(self,'mcaMetaPage',None)
        shown=self.mcaCheckShown()
        for p in getattr(self,'mcaCheckPages',[]):
            if p is shown:
                continue
            if (p['layout'] is mcacheck.FIT_CHECK and show.stage=='sum') or \
                    (el and (p['layout'] is mcacheck.ELEMENTS or p is meta)):
                p['dirty']=True
        if points:
            show.dirty['pane']=True
        where=self.mcaLiveOnShow()
        if where=='pane' and points and (show.owns_pane() or el):
            self.mcaLivePaneDraw(show)
        elif where in ('elements','meta') and el:
            self.mcaLiveFull(show,where)
        elif where in ('check','elements') and show.stage=='sum':
            self.mcaLiveCheckDraw(show,fits,points)
```

2. New methods, after `mcaLiveCheckDraw`:

```python
    def mcaLiveFull(self,show,where):
        """#743: the Elements page or Element checks on show drawn whole from the live display, at its newest point.
        This happens at most once every views.mcalive.FULL_EVERY_S (1 s), because each is a full draw of many panels.
        A batch within that time is drawn by a single-shot timer at its end (mcaLiveCatchUp), so the newest point is
        never left undrawn."""
        e=self.mcaCheckShown()
        if e is None:
            return
        e['dirty']=True
        if e.get('pick') is not None and show.last is not None:
            self.mcaCheckPicked=int(show.last)      # the newest point (mcaCheckRefresh sets the spin box)
        now=time.monotonic()
        wait=show.wait_for_full(where,now)
        if wait<=0:
            show.drew_full(where,now)
            with heartbeat.section('Fit lines: live, %s drawn whole' % ('Elements page' if where=='elements' else
                                                                       'Element checks')):
                self.mcaCheckRefresh()
            return
        t=getattr(self,'mcaLiveTimer',None)
        if t is None:
            t=self.mcaLiveTimer=QTimer(self)
            t.setSingleShot(True)
            t.timeout.connect(self.mcaLiveCatchUp)
        if not t.isActive():
            t.start(max(1,int(round(1000.0*wait))))

    def mcaLiveCatchUp(self):
        """#743: the throttle's timer (mcaLiveFull) ran out: the Elements page or Element checks on show drawn with
        the newest point."""
        show=self.mcaLiveShown()
        where=self.mcaLiveOnShow()
        if show is not None and where in ('elements','meta'):
            self.mcaLiveFull(show,where)

    def mcaLiveElementsAt(self,show,nums,strip):
        """#743: the Elements page's ``elements_at`` from the live display: spectrum i's elements as fitted so far
        (fitlines.elements_point on views.mcalive.LiveState.elements_data), None where they are not fitted yet."""
        d=show.elements_data()
        ents=getattr(self,'mcaElementSpectra',None) or {}

        def at(i):
            if not 0<=i<len(nums) or not show.got_el[i]:
                return None
            ent=ents.get(nums[i])
            if ent is None:
                return None
            series={el:v[0] for el,v in self.mcaElementsSeries([nums[i]],[ent],list(d.elements)).items()
                    if v[0] is not None}
            return fitlines.elements_point(d,nums[i],series,strip)
        return at
```

3. `mcaCheckState`: right after the `st.update(elements_at=…, …, elements_off=…)` statement, add:

```python
        import mcacheck
        lv=self.mcaLiveShown()
        if on and lv is not None and lv.has_elements() and (e is None or e['layout'] is mcacheck.ELEMENTS):
            # #743: the Elements page from the live display; panel (b)'s element stays as it was (ruling (c) waits)
            note=lv.note()
            st.update(elements_at=self.mcaLiveElementsAt(lv,nums,strip),elements_stale=lambda i:'',method=note,
                      live_note=note)
```

4. `mcaMetaState`: before `d=self.mcaElementsPaired() if on else None`, add:

```python
        lv=self.mcaLiveShown()
        if on and lv is not None and lv.has_elements():      # #743: the elements' points so far
            d=lv.elements_data()
            rows=lv.rows() if lv.owns_pane() else getattr(self,'mcaIntData',None)
            try:
                rows=np.asarray(rows,float)
            except (TypeError,ValueError):
                rows=None
            meta=mcameta.element_checks(d,rows)
            xkey,xlabel=metaview.x_axis(meta,xkey)
            note=lv.note()
            return dict(meta=meta,xkey=xkey,xlabel=xlabel,method=note,why='',live_note=note,elements_off=False)
```

5. `updateMcaIntPlot`: just before `leg=V.legend(self.ui.mcaIntPlotMplWidget.canvas.ax,loc=2)`, add:

```python
        if show is not None and not show.owns_pane() and show.has_elements():
            self.mcaLivePaneDraw(show,full=True,draw=False)     # #743: the elements' points so far, over the sum
```

6. `mcaFitElementsAfterSum`:
   - Before its `try:`, add `show=self.mcaLiveRunning()      # #743: the elements' stage drawn live (not the recommender's)`.
   - Make the job live:

```python
            efit=self.runInBackground('Fit lines',procjob.fit_elements_job,spectra,data,options,sum_result=both,
                                      po=po,named=True,process=True,
                                      on_partial=self.mcaLiveFits if show is not None else None,
                                      live=show is not None,pileup=pileup if show is not None else None)
```

   - In `except progressmod.Cancelled:`, replace Task 2's `self.mcaLiveClear()` with
     `self.mcaLiveStopped()        # #743 (e): the elements drawn stay, marked; the sum stays saved, as before`.
   - In `except (procjob.JobFailed,)+fitlines.FAILURES as e:` and in `if edata is None:`, replace Task 2's
     `self.mcaLiveClear()` with `self.mcaLiveClear(redraw=True)`.
   - The 'dropped' and success exits keep `self.mcaLiveClear()`.

`mcacheck.py`:
- After `ELEMENTS_OFF = …` add:

```python
LIVE_NOT_YET = 'not fitted yet (%s)'     # #743: the Elements page while Fit lines runs, at a spectrum still to come
```

- In `draw_elements`, replace the `fig.suptitle(...)` statement with:

```python
    title = ''
    if point is not None and st.get('live_note'):              # #743: how far the live fits have got, or the mark
        title = 'per-element fits, %s' % st['live_note']
    elif point is not None and st.get('method'):
        title = 'per-element fits, method: %s' % st['method']
    fig.suptitle(title, fontsize='small')
```

- In `draw_elements`' empty-text expression, add a case after `ELEMENTS_OFF`:

```python
        text = (ELEMENTS_OFF if st and st.get('elements_off') else
                LIVE_NOT_YET % st['live_note'] if st and st.get('live_note') and st.get('spectra') else
                AGAIN if stale and st.get('spectra') and stale(int(st.get('picked', 0)))
                else 'run Fit lines with the per-element option')
```

`views/mcameta.py`, `_title`:

```python
def _title(fig, st, name, drawn):
    """The page's name and, wrapped under it, the method (the fit code's names are long); while Fit lines runs (#743),
    how far its per-element fits have got, or the stopped mark."""
    text = ''
    if drawn and st.get('live_note'):
        text = name + '\n' + st['live_note']
    elif drawn and st.get('method'):
        text = name + '\n' + 'method: ' + st['method']
    fig.suptitle(text, fontsize='small', wrap=True)     # wrapped to the figure's width as drawn (a portrait screen)
```

- [ ] **Step 4: Run**

Run: `"$(git config lss.python)" -m pytest tests/test_mcalive.py tests/test_fit_lines_live_points.py -n 2 -p no:cacheprovider -q; echo "exit $?"`

Then: `LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_gui_mca_live_display.py tests/test_gui_mca_live_fits.py tests/test_gui_mca_elements.py tests/test_gui_mca_element_views.py tests/test_gui_mca_meta.py tests/test_gui_mca_compare.py tests/test_gui_mca_one_entry.py tests/test_gui_mca_check_blit.py tests/test_gui_mca_check_later.py tests/test_gui_mca_results_pane.py tests/test_gui_mca_partner_worker.py tests/test_gui_heartbeat.py tests/test_gui_mca_tab_fingerprint.py tests/test_fitlines_window.py tests/test_gid_script_window.py tests/test_addendum.py -n 2 -p no:cacheprovider -q; echo "exit $?"`

Expected: PASS, exit 0. The fingerprint is unchanged: its states are taken after the landing, and only the live
words changed.

- [ ] **Step 5: Commit**

```bash
git add views/mcalive.py mainwindow.py mcacheck.py views/mcameta.py tests/test_mcalive.py tests/test_gui_mca_live_display.py
git commit -m "Fit lines: the elements, Combined, Elements and Element checks fill in point by point (#743)" -m "#743 is the issue on drawing Fit lines' results as they come; the owner's answers of 2026-12-20 add the Elements sub-tab and Element checks to the displays that fill in, and Combined point by point. The elements' job is live under 'two-models'; under 'per-element' the elements come with the sum. The Elements page and Element checks are drawn whole at most once a second, with the newest point, and every display catches up when it is shown. A Stop in the elements' stage keeps their drawing marked, and the sum stays saved as before. Panel (b)'s element is unchanged, waiting on the owner's ruling (c)." -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: the docs, a heartbeat measurement, the fingerprint

**Files:**
- Modify: `docs/manual/08_fluorescence.md` ("One intensity per spectrum", "Fit check")
- Modify: `docs/manual/addendum.md` (`exp.fluo.check-card`)
- Modify: `docs/MANUAL_NOTES.md` (the 2026-12-09 section's caveat; a new section)
- Create: `docs/notes/2026-12-20-live-display.md`
- Possibly modify: `tests/reference/mca_tab.json` (only if the fingerprint fails because of a changed label)

**Interfaces:** none (docs and one measurement).

- [ ] **Step 1: Measure with the heartbeat** (a script outside the repository, never committed)

Write `$SCRATCH/measure_live.py`, where `$SCRATCH` is your session's scratch folder:

```python
"""#743's live drawing measured with views.heartbeat: a synthetic seven-element run of 20 points, Fit lines once with
one display on show, worker processes on. Not committed. Usage: measure_live.py <repo> <pane|check|elements|meta>
<summary.json>"""
import json
import os
import sys
import tempfile
import time

repo, display, out = sys.argv[1], sys.argv[2], sys.argv[3]
os.chdir(repo)
sys.path[:0] = [repo, os.path.join(repo, 'tests')]
tmp = tempfile.mkdtemp(prefix='lss_live_measure_')
for d in ('logs', 'cache', 'data'):
    os.makedirs(os.path.join(tmp, d), exist_ok=True)
os.environ.update(QT_QPA_PLATFORM='offscreen', MPLBACKEND='Agg', LSS_READER_LOG_DIR=os.path.join(tmp, 'logs'),
                  LSS_READER_PREFS=os.path.join(tmp, 'preferences.json'),
                  LSS_READER_DISK_CACHE=os.path.join(tmp, 'cache'), LSS_READER_LOCK_AT_OPEN='0',
                  LSS_READER_SELECTION_DELAY_MS='0', LSS_GUI_HEARTBEAT=out)
from PyQt5.QtWidgets import QApplication  # noqa: E402
app = QApplication(sys.argv)
import sweep  # noqa: E402
import test_fitlines_window as tfw  # noqa: E402
from views import heartbeat  # noqa: E402
from mainwindow import MainWindow  # noqa: E402

w = MainWindow()
w.resize(1400, 1000)
w.show()
app.processEvents()
spec = tfw._elements_spec(os.path.join(tmp, 'data'), npts=20)
w.prefs['auto_save'] = False
w.setPreference('mca_elements', True)
w.openSpecFile(fname=spec)
w.directory = tmp
w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
app.processEvents()
sweep._select_scans(w, app, None)
sweep._select_images(w, app, None)
w.ui.mcaRanLineEdit.setText(tfw.EL_RANGE)
pages = {'pane': w.mcaPlotSplitter, 'check': w.mcaCheckPages[0]['page'], 'elements': w.mcaElementsPage['page'],
         'meta': w.mcaMetaPage['page']}
w.mcaShowFitCheck = lambda later=False: None      # the display chosen stays on show
w.mcaSubTabs.setCurrentWidget(pages[display])
rec = heartbeat.recorder()


def settle():
    t = time.perf_counter()
    while rec.is_open and time.perf_counter() - t < 300:
        app.processEvents()
        time.sleep(0.002)


settle()
w.mcaFitLines()
settle()
s = json.load(open(out, encoding='utf-8'))
for name in sorted(s['sections']):
    if name.startswith(('Fit lines: live', 'draw: MCA', 'Fit check: a spectrum picked', 'Fit check: refresh')):
        print(display, name, s['sections'][name])
print(display, 'stalls', {k: v for k, v in s['stalls'].items() if k != 'by_section'})
```

Run it once per display, from the repository root:
`for d in pane check elements meta; do "$(git config lss.python)" "$SCRATCH/measure_live.py" "$(pwd)" $d "$SCRATCH/hb_$d.json"; done`.
Keep the printed lines. They are aggregates only (counts, totals, maxima), never a timeline (the heartbeat's privacy
rule), and the data are synthetic.

- [ ] **Step 2: Write `docs/notes/2026-12-20-live-display.md`**

Write it from the printed numbers, in this shape. Every value comes from Step 1's output; the table has one row per
operation seen.

```markdown
# Drawing Fit lines' points as they come: what each live draw costs

- **Date, who:** 2026-12-20, gui man (#743, the issue on drawing Fit lines' results as they come and not freezing;
  the owner's answers of 2026-12-20 asked every display to fill in point by point).
- **How it was measured:** `views/heartbeat.py` (off unless `LSS_GUI_HEARTBEAT` is set; a stall is a gap of over
  200 ms between its 20 ms ticks). The run was a synthetic seven-element file of 20 points (tests'
  `_elements_spec(npts=20)`), Fit lines once per display kept on show, worker processes on, the automatic save off,
  on the owner's PC. The script is not committed. Aggregates only.
- **Per operation:** one row per heartbeat section of the live drawing: its count, total and longest, per display on
  show (from the summaries' `sections`).

  | Display on show | Operation (section) | Count | Total (s) | Longest (s) |
  |---|---|---|---|---|

- **Stalls:** per display, the count and the longest (from `stalls`), and which operation led them.
- **What it means:** say whether any live draw is a stall (over 200 ms), and whether the throttle keeps the Elements
  page and Element checks to about one full draw a second.
- **Measured, and only read:** the numbers above were measured; that the landing replaces the live drawing as today
  was read from the code, and is held by `tests/test_gui_mca_live_display.py`.
```

- [ ] **Step 3: The manual and its breadcrumbs**

`docs/manual/08_fluorescence.md`, "One intensity per spectrum": replace the sentence
`A stopped fit leaves the list and the plots as they were.` with nothing, and add this subsection right after that
paragraph:

```markdown
### While Fit lines runs: the plots fill in

The plots fill in as the fits come in, spectrum by spectrum, so you can watch a run and stop a bad one early:

- **the result pane** under the spectra: the reader's fit and XeRay, point by point, its title saying how many are
  fitted ("Fit lines: 5 of 20 fitted"). With the per-element fits, Combined (hollow diamonds) and, with Elements on,
  each element's line;
- **the Fit check:** (b) shows each spectrum's fit as it is made, (c) the result so far, and the extra panels of
  1 / 2 / 4 each fit as it comes; (d) waits for the result;
- **Elements and Element checks:** the elements' fits so far, redrawn at most once a second.

Only the sub-tab on show is drawn; another one shown mid-run catches up at once and goes on live. When the run ends,
its results replace the live drawing. The method chosen from the conditions (Preferences) is drawn only at the end,
as before. The result list, the Ratio panel and PyMca beside are filled in at the end.

**Stop fitting** keeps what was drawn, marked "stopped at k of n — not saved": k spectra of n were fitted when you
stopped. The mark is in the result pane's title, the Fit check's header and its panel (b), and on the Elements and
Element checks pages. Nothing of a stopped run is saved: the list, the results, the workbook and the exports are as
they were. The mark goes when you run Fit lines again, open a file, or make new rows (Sum All, a merge).

A stop during the per-element fits keeps the sum, which is saved as before, and marks the elements' drawing "per-element
fits stopped at k of n — not saved". A fit that fails puts the plots back as they were.
```

In "Fit check", (b): replace `Panels (c) and (d) wait for the result.` with
`(c) fills in with the result so far, and (d) waits for the result.`

`docs/manual/addendum.md`, `exp.fluo.check-card`: replace `(c) the result, the line's intensity,` with
`(c) the result, the line's intensity (filled in point by point while Fit lines runs),`.

`docs/MANUAL_NOTES.md`, section "Fit lines draws each fit as it comes (2026-12-09)":
- In its caveats, replace `Stop, or a failed fit, puts the last run's fits back.` with
  `A failed fit puts the last run's fits back; since #743 (2026-12-20) Stop keeps what was drawn, marked (the
  section below).`
- Add right after that section:

```markdown
## Every display fills in while Fit lines runs (2026-12-20)

- **What:** while Fit lines runs, the result pane, the Fit check with its 1 / 2 / 4 panels, Elements and Element
  checks fill in point by point, Combined too. A display switched to mid-run catches up at once. After Stop, what was
  drawn stays, marked "stopped at k of n — not saved", and nothing is written. These are the owner's answers on #743
  (the issue on drawing Fit lines' results as they come), comment 7879611371.
- **Where:**
  - `lss_core/fitlines.py`: `LivePoint` and `LiveRows`, each point made in the job, equal to the landed rows to the
    bit (`tests/test_fit_lines_live_points.py`);
  - `lss_core/procjob.py`: the `('point', k, …)` items;
  - `views/mcalive.py`: `LiveState` and `PaneLive`, kept apart from the results;
  - `mainwindow.py`: the `mcaLive*` methods; the Fit check's header label (Addendum `mca.check-live`).
- **When:** the reader's fit; the elements in the second job under 'two-models', and with the sum under
  'per-element'. Only the display on show is drawn. The Elements page and Element checks are drawn at most once a
  second (`views.mcalive.FULL_EVERY_S`).
- **Caveats:**
  - The method chosen from the conditions is drawn only at the end; that waits on the owner's ruling (d).
  - Panel (b)'s element choice is unchanged, waiting on ruling (c).
  - The result list, the Ratio panel and PyMca beside are filled in at the end.
  - The mark also goes when new rows are made (Sum All, a merge), so that a stopped run is never drawn beside
    another sum's list.
  - The draw times are in `docs/notes/2026-12-20-live-display.md`.
```

- [ ] **Step 4: Run**

Run: `LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_addendum.py tests/test_gui_mca_tab_fingerprint.py tests/test_gui_mca_live_display.py tests/test_gui_mca_live_fits.py -n 2 -p no:cacheprovider -q; echo "exit $?"`

Expected: PASS. If the fingerprint fails, check `git diff` after
`LSS_UPDATE_MCA_TAB=1 "$(git config lss.python)" -m pytest tests/test_gui_mca_tab_fingerprint.py -n0 -p no:cacheprovider`:
- Regenerate only if the change is a text this plan changed. Say which, and why, in the commit.
- Otherwise find the cause and fix it; never regenerate to hide a change.

- [ ] **Step 5: Commit**

```bash
git add docs/manual/08_fluorescence.md docs/manual/addendum.md docs/MANUAL_NOTES.md docs/notes/2026-12-20-live-display.md
git commit -m "Manual: what fills in while Fit lines runs and what Stop leaves; the live draws measured (#743)" -m "#743 is the issue on drawing Fit lines' results as they come. Chapter 8, the Addendum's Fit check card and the manual notes say what fills in live, what Stop leaves (\"stopped at k of n — not saved\", nothing written) and what waits for the owner's rulings (c) and (d). docs/notes/2026-12-20-live-display.md gives each live draw's time on a synthetic 20-point seven-element run, measured with the heartbeat." -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

## Order and dependencies

```
Task 1 (points in the jobs) ──► Task 2 (live state, pane, Stop) ──► Task 3 (Fit check (c), extra panels)
                                                               └──► Task 4 (elements, Elements, Element checks)
Tasks 2–4 ──► Task 5 (docs, heartbeat note, fingerprint check)
```

Tasks 3 and 4 both edit `mainwindow.py`'s `mcaLiveDraw`/`mcaLiveCheckDraw` region, so make them one after the other
(3, then 4), not in parallel.

## Open items to post, not to code (rule 15: TO-CONSIDER comments on #743)

- The result list could fill in live too. It keeps the last run's rows until the landing; a live list would redraw
  per batch.
- The Ratio panel under the result pane could be drawn live from the same points.
