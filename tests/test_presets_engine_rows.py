"""The one engine's fields as Fit setup rows (#739 step 9; step 9a, pull request #804, added the fields): the pull on a
freed tail length and what it pulls toward (#773, ``ElementsOptions.shape_pull`` / ``shape_pull_target``), the line
test (``line_test``: 'off' or 'on'; 'nocheck' is internal and has no choice) and the fallback's core
(``fallback_core``); and the line's centre (``centre``: 'pulled', today's, or 'held' at the series' shape; the
owner's answer of 2026-12-19, #739 comment 7879611576). Each is an Advanced row at today's value, so that every
built-in fits as before; ``to_options`` carries each to the engine, and says where one cannot act. The engine's own
tests cover what each field does (tests/test_shape_pull.py, tests/test_line_test.py, tests/test_model_fit.py,
tests/test_linear_solver.py); one fit here shows the centre's row reaching it, 'pulled' to the bit, and every
built-in fitted through the window's own plan shows 'pulled' to the bit there (main man's rule of 2026-12-20 for a
row added at its old behaviour)."""
import copy

import pytest

from lss_core.fitcore import elements as E
from lss_core.fitcore import presets as P

ROWS = {'line.pull_length_ev': 0.0, 'line.pull_target': 'held', 'statistics.line_test': 'off',
        'statistics.fallback_core': 'preset', 'line.centre': 'pulled'}


def test_the_rows_are_advanced_at_todays_values():
    for path, default in ROWS.items():
        row = next(o for o in P.OPTIONS if o.path == path)
        assert row.default == default and row.tier == 'advanced' and row.part == 'advanced', path
        assert row.acts_on == 'elements' and row.status is None and not row.filed, path
        assert row.path in P.TAB_ONLY
    assert next(o for o in P.OPTIONS if o.path == 'statistics.line_test').allowed == ('off', 'on')   # no 'nocheck'
    assert set(next(o for o in P.OPTIONS if o.path == 'line.pull_target').allowed) == set(E.PULL_TARGETS)
    assert set(next(o for o in P.OPTIONS if o.path == 'statistics.fallback_core').allowed) == set(E.FALLBACK_CORES)
    assert set(next(o for o in P.OPTIONS if o.path == 'line.centre').allowed) == set(E.CENTRES)
    for key in (('line.pull_target', 'law'), ('statistics.line_test', 'on'), ('statistics.fallback_core', 'preset'),
                ('line.centre', 'held')):
        assert P.CHOICE_NOTES[key]


@pytest.mark.parametrize('pid', [b['meta']['id'] for b in P.BUILT_IN])
def test_every_built_in_gives_the_engine_its_defaults(pid):
    """Each built-in gives the engine its defaults for these rows, but for the tail: a built-in with the tail on
    frees its length at each point and pulls it 10 eV toward each series' own law in rate (#773, the owner's answer
    of 2026-12-19); one without a tail has no pull."""
    eo = P.to_options(P.built_in(pid)).elements
    d = E.ElementsOptions()
    if P.built_in(pid)['line']['tail']['on']:
        assert (eo.shape_free, eo.shape_pull, eo.shape_pull_target) == (('tail_kev',), {'tail_kev': 0.010}, 'law')
    else:
        assert (eo.shape_pull, eo.shape_pull_target) == (d.shape_pull, d.shape_pull_target)
    assert (eo.line_test, eo.fallback_core, eo.fallback, eo.limits, eo.centre) == \
        (d.line_test, d.fallback_core, d.fallback, d.limits, d.centre)


def _with(**paths):
    p = copy.deepcopy(P.built_in('tail'))
    for path, v in paths.items():
        P.set_path(p, path.replace('__', '.'), v)
    return P.to_options(p)


def test_to_options_carries_each_row_to_the_engine():
    po = _with(line__free_length=True, line__pull_length_ev=20.0, line__pull_target='law',
               statistics__line_test='on', statistics__fallback_core='preset', statistics__fallback=False,
               statistics__limits=False, line__centre='held')
    eo = po.elements
    assert eo.shape_pull == {'tail_kev': pytest.approx(0.02)} and eo.shape_pull_target == 'law'
    assert (eo.line_test, eo.fallback_core, eo.fallback, eo.limits, eo.centre) == ('on', 'preset', False, False, 'held')
    assert not any('pull' in w for w in po.words)


def test_a_pull_that_cannot_act_is_said_and_left_out():
    held = _with(line__free_length=False, line__pull_length_ev=20.0)     # the tail's length held
    assert held.elements.shape_pull is None
    assert any(w.startswith("the tail length's pull: the length is held") for w in held.words)
    p = copy.deepcopy(P.built_in('gauss'))
    P.set_path(p, 'line.pull_length_ev', 20.0)
    off = P.to_options(p)
    assert off.elements.shape_pull is None
    assert any(w.startswith("the tail length's pull: the tail is off") for w in off.words)
    law = _with(line__pull_length_ev=0.0, line__pull_target='law')        # the law, but no pull
    assert law.elements.shape_pull_target == 'law' and law.elements.shape_pull is None
    assert any(w.startswith('the tail length pulled toward its law: no pull acts') for w in law.words)


def test_a_stored_preset_without_the_rows_reads_them_at_their_defaults():
    p = copy.deepcopy(P.built_in('tail'))
    for path in ROWS:
        sec, key = path.split('.')
        p[sec].pop(key)
    q, words = P.validate(p)
    assert all(P._leaf(q, path) == v for path, v in ROWS.items())
    assert not any(path in w for w in words for path in ROWS)


def test_the_fallback_and_limits_rows_say_they_act_on_both_fits():
    """M1 of the review: since the line test's row (#739 step 9) the Fallback and Limits rows reach the per-element
    fit too, where the line test is on; their rows said "sum fit only"."""
    from views import fitsetupcontrols as C
    for path in ('statistics.fallback', 'statistics.limits'):
        row = next(o for o in P.OPTIONS if o.path == path)
        assert row.acts_on == 'both', path
        assert 'line test on' in row.label and 'sum fit only' not in C.short_tip(row), path


def test_the_centres_row_reaches_the_fit_pulled_to_the_bit_and_held_at_the_series_shape():
    """A Cu K series (tests/test_family_lines.py's) fitted with the options of built-in gauss: its centre 'pulled'
    (the row at its default, set to it, or a preset saved before the row) gives one fit to the bit; 'held' puts
    every point's line at the series' shape's centre, the sum's and each element's alike."""
    import test_family_lines as T
    from dataclasses import replace
    sp, tot, _ = T.series(T.X_CU, T.CU_LINES, seed=3)
    base = T.cu_options(len(tot))

    def fit(**paths):
        p = copy.deepcopy(P.built_in('gauss'))
        for path, v in paths.items():
            P.set_path(p, path.replace('__', '.'), v)
        eo = P.to_options(p, base.line_options).elements
        return E.fit_elements(sp, tot, replace(eo, strip_escapes=False, beam_kev=base.beam_kev).check())
    old = copy.deepcopy(P.built_in('gauss'))
    old['line'].pop('centre')
    eo_old = P.to_options(P.validate(old)[0], base.line_options).elements
    pulled, ref = fit(), fit(line__centre='pulled')
    ref0 = E.fit_elements(sp, tot, replace(eo_old, strip_escapes=False, beam_kev=base.beam_kev).check())
    for f in (ref, ref0):
        assert [c['area'] for c in f.combined] == [c['area'] for c in pulled.combined]
        assert [c['area_err'] for c in f.combined] == [c['area_err'] for c in pulled.combined]
    held = fit(line__centre='held')
    centres = {round(r.peaks[0].centre, 12) for rs in [held.total] + held.each for r in rs}
    assert len(centres) == 1 and abs(centres.pop() - held.shape[0]) < 1e-9    # the series' shape (centre, FWHM)
    assert len({round(r.peaks[0].centre, 12) for r in pulled.total}) > 1         # pulled: each point its own


@pytest.fixture(scope='module')
def window_series(tmp_path_factory):
    """test_fitlines_window's three-element file (synthetic) as the window reads it: the sum's spectra, the points'
    parameters, each element's spectra and dead-time factors, and the plan's options for the window's range."""
    from test_fitlines_window import _elements_spec
    from lss_core import fitlines
    from lss_core.experiment import Experiment
    exp = Experiment(_elements_spec(tmp_path_factory.mktemp('centre')))
    scans = sorted(exp.scans)
    flu = exp.fluorescence(scans, elements=True)
    pars = [p for _s, _n, _d, p in exp.spectra(scans)]
    spectra, dt = fitlines.elements_inputs(flu)
    options = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='4600:5400',
                            line_opts=fitlines.line_options({})).options
    return flu, pars, spectra, dt, options


def _window_numbers(series, preset):
    """Fit lines' Sum and the per-element fits of ``preset`` as the window makes them: the plan from the preset
    (``fitpreview.plan_from_preset``: ``fitlines.plan`` with ``mcapresets.to_legacy``'s options), the one entry's
    first half (``fitlines.run``), then the elements after the sum (``fitlines.run_elements``) where the model leaves
    them there. Their areas, errors and centres, as a list."""
    import numpy as np
    from lss_core import fitlines, fitpreview
    flu, pars, spectra, dt, options = series
    p = fitpreview.plan_from_preset(flu.spectra, preset, pars=pars, options=options)
    eo = fitlines.elements_options(p, dt, fitlines.pars_beams(pars))
    both = fitlines.run(p, spectra=spectra, element_options=eo)
    efit = both.get('elements')
    if efit is None:
        efit = fitlines.run_elements(spectra, p.data, eo, both, po=p.engine_options())
    j = both['j']
    out = [[(f.peaks[j].area, f.peaks[j].area_err, f.peaks[j].centre, f.peaks[j].fwhm) for f in both['each']]]
    if isinstance(efit.combined, dict):                 # the window's ElementsFit (lss_core.mcaelements_fit)
        out.append([np.asarray(efit.combined['I']).tolist(), np.asarray(efit.combined['dI']).tolist()])
        for n in sorted(efit.each):
            out.append([np.asarray(efit.each[n]['I']).tolist(), np.asarray(efit.each[n]['dI']).tolist()])
    else:                                               # the engine's (fitcore.elements)
        out.append([(c['area'], c['area_err']) for c in efit.combined])
        for rs in efit.each:
            out.append([(r.peaks[0].area, r.peaks[0].area_err, r.peaks[0].centre) for r in rs])
    return out


@pytest.mark.parametrize('pid', [b['meta']['id'] for b in P.BUILT_IN])
def test_the_centres_row_left_set_or_missing_fits_every_built_in_to_the_bit_through_the_windows_plan(window_series,
                                                                                                     pid):
    """main man's rule for a row added at its old behaviour (2026-12-20): through the window's own plan, for every
    built-in the row is added to, 'pulled' left at its default, set explicitly, and missing from a preset saved before
    the row (read back as the window reads a stored preset, ``mcapresets.from_json``) give the Sum and the per-element
    fits to the bit (compared by repr, which is exact for floats). 'held' moves them, so the row does reach the fits,
    except under rung 0 ('fit-lines'), which never reads it (views/fitsetupcontrols.py's RUNG0_UNREAD)."""
    from lss_core import mcapresets
    left = P.built_in(pid)
    assert left['line']['centre'] == 'pulled'
    explicit = copy.deepcopy(left)
    P.set_path(explicit, 'line.centre', 'pulled')
    old = copy.deepcopy(left)
    old['line'].pop('centre')
    old = mcapresets.from_json(mcapresets.to_json(old))
    assert old['line']['centre'] == 'pulled'
    held = copy.deepcopy(left)
    P.set_path(held, 'line.centre', 'held')
    ref = repr(_window_numbers(window_series, left))
    assert repr(_window_numbers(window_series, explicit)) == ref, pid
    assert repr(_window_numbers(window_series, old)) == ref, pid
    moved = repr(_window_numbers(window_series, held)) != ref
    assert moved == (left['fit']['model'] != 'fit-lines'), pid
