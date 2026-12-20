"""The reader's opt-in recommender (fitbench phase 6, task 4): lss_core.fitcore.fluorescence.fit_line_series_recommended
recognises the conditions, looks up the reader's copy of the rule table and runs its choice where it is one of the
reader's own fits, else the reader's fit as set. ``fit_line_series`` itself is unchanged (its own tests run
untouched). The data are the committed public real blank E10-k with a synthetic Zn K line added
(fitstudies/xrf_blanks.py), as in test_fluorescence_credible.py."""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools')
sys.path.insert(0, TOOLS)

from fitstudies import xrf_blanks as xb          # noqa: E402
from fitstudies import xrf_shootout as xs        # noqa: E402
from lss_core import preferences  # noqa: E402
from lss_core.fitcore import fluorescence as fluo, peaks, xrf_conditions as xc   # noqa: E402

NAME = 'E10-k|Zn K|1000|1'
ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope='module')
def series():
    bc = xb.design((NAME.split('|')[0],))[NAME]
    spec = bc.spectra()
    rng = np.random.default_rng([xb.SEED, 13, xb.condition_index(NAME), 1])
    data = [xs._normalise(bc.draw(spec, rng), spec.calib) for _ in range(bc.cond.series)]
    o = peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(bc.cond.line,),
                         x_range=bc.cond.box_range(), window=50.0)
    return data, o, float(bc.cond.beam.energy)


def _one_cell(area, scale=1.0, kind='time_series'):
    cell = dict(cell='overall', levels={}, n_conditions=10, own=True, area_method=area, error_method=area,
                fallback=[], error_scale=scale, reason='any conditions: a test table', error_reason='')
    return dict(min_conditions=3, unknown=xc.UNKNOWN, axes=list(xc.AXES), types={kind: dict(cells=[cell])})


def _areas(both):
    return [(r.peaks[both['j']].area, r.peaks[both['j']].area_err) for r in both['each']]


def test_the_shipped_table_is_fitcores():
    """The rule table is fitcore's ``data/fit_rules.json``, made by xrf-fitbench's ``fitbench rules``. That this copy is
    the bench's table, and that the reader's lookup and its fits are the bench's (``choose_rule`` against the bench's
    ``xrf_recommend.choose``, ``READER_FITS`` against ``fitbench.rules``), is checked in xrf-fitbench, which imports
    this fitcore from the reader (#648)."""
    assert os.path.abspath(fluo.RULES_FILE) == os.path.abspath(
        str(ROOT / 'lss_core' / 'fitcore' / 'data' / 'fit_rules.json'))
    assert json.loads(open(fluo.RULES_FILE, encoding='utf-8').read())


def test_the_reader_does_not_import_the_bench():
    src = open(os.path.join(str(ROOT), 'lss_core', 'fitcore', 'fluorescence.py'), encoding='utf-8').read()
    assert 'fitbench' not in [ln.split()[1].split('.')[0] for ln in src.splitlines()
                              if ln.strip().startswith(('import ', 'from '))]
    spec = open(os.path.join(str(ROOT), 'packaging', 'lss_reader.spec'), encoding='utf-8').read()
    assert "glob.glob(os.path.join(ROOT, 'lss_core', 'fitcore', 'data', '*.json'))" in spec   # the built app ships the table




@pytest.mark.parametrize('mid,want', [
    ('p1p2p3', dict(poisson=True, detector_width=True, strip_escapes=True, credible=False)),
    ('p1p3+credible', dict(poisson=True, detector_width=False, strip_escapes=True, credible=True)),
    ('fit_data', dict(poisson=False, detector_width=False, strip_escapes=False, credible=False)),
])
def test_the_readers_methods_by_their_options(mid, want):
    assert fluo.reader_method(mid, 10) == (want, '')


@pytest.mark.parametrize('mid,words', [
    ('bayes:win=2/series=1/width=detector', 'not ported'), ('template:win=2/series=0', 'not ported'),
    ('sherpa:stat=wstat/bkg=template', 'not part of the reader'), ('window', 'not a line fit'),
])
def test_the_others_are_not_run(mid, words):
    fit, why = fluo.reader_method(mid, 10)
    assert fit is None and words in why


def test_a_chosen_reader_method_runs_by_its_options(series):
    data, o, beam = series
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=_one_cell('p1p2p3'), noise_set=True)
    assert got['method'] == got['chosen'] == 'p1p2p3' and got['conditions'] is not None
    plain = fluo.fit_line_series(data, o, detector_width=True, strip_escapes=True, credible=False)
    assert _areas(got) == _areas(plain) and got['each']
    assert 'Ran p1p2p3' in got['reason'] and 'Recognised:' in got['reason']


def test_the_error_scale_is_applied(series):
    data, o, beam = series
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=_one_cell('p1p2p3', scale=1.5),
                                           noise_set=True)
    plain = fluo.fit_line_series(data, o, detector_width=True, strip_escapes=True, credible=False)
    assert [a for a, _ in _areas(got)] == [a for a, _ in _areas(plain)]
    assert np.allclose([e for _, e in _areas(got)], [1.5 * e for _, e in _areas(plain)])
    assert 'times 1.5' in got['reason']


def test_a_method_the_reader_lacks_falls_back_with_a_reason(series):
    data, o, beam = series
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam,
                                           rules=_one_cell('bayes:win=2/series=1/width=detector'))
    assert got['method'] == 'default' and got['chosen'].startswith('bayes')
    assert 'not ported' in got['reason'] and "reader's fit as set ran" in got['reason']
    # the fit as set at the run's beam: since #446's line test the detector's width (measured from the run's
    # elastic peak, #459) decides the fallback, so the beam is part of "as set" (before the rule the series kept
    # the sum's line either way and the plain call without the beam gave the same areas)
    assert _areas(got) == _areas(fluo.fit_line_series(data, o, beam_kev=beam))


def test_the_committed_table_on_the_known_case(series):
    """The committed table on the public blank. The reader states no other element's lines, so the neighbours axis
    is 'unknown' (before the review's fix it was 'none', which looked up a narrower cell than the data can tell:
    a deliberate change of this expectation), and the lookup takes the cell that fills it. On the series that is
    the reader's p1p2p3 (the width from the detector), and on one spectrum readereach:m=p1p2p3: both run only once
    the user has set the detector noise; until then each falls through its fallbacks (not in the reader) to the
    reader's fit as set, and says why.
    The committed table now comes from the types runs: the time series' area method and its fallbacks are template
    fits (``template:win=2/series=1/smooth=5`` first), which need a stated blank that the reader does not state, so
    the reader tries each, says it is not run, and goes on to its last fallbacks, the reader's own best (p1p2p3,
    with the noise set) and the best without the width from the detector (p1p3, with it not set). Before, the
    table's area method was p1p2p3 itself: a deliberate change of this expectation. No template fit is ever run."""
    data, o, beam = series
    table = fluo.read_rules()
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam)
    assert got['experiment_type'] == 'time_series' and got['conditions'].neighbours == xc.UNKNOWN
    assert got['conditions'].detector == xc.UNKNOWN     # the noise is not set
    cell, _ = fluo.choose_rule(table, 'time_series', got['conditions'].levels())
    table_own = [cell['area_method']] + list(cell['fallback'])
    assert got['chosen'] == cell['area_method'] and got['chosen'].startswith('template:')
    # every template fit the table offers is tried and not run: the reader states no blank
    for m, what in got['tried']:
        if m.startswith('template:'):
            assert what.startswith('not run') and fluo.reader_method(m, 10)[0] is None
    assert [m for m, _ in got['tried']][:len(table_own)] == table_own
    assert not got['method'].startswith('template:')
    # second review: the cell ends with the reader's own best, and the one without the width from the detector
    # runs with the noise not set (before, the reader's fit as set ran: a deliberate change of this expectation)
    last = {r['method']: r['error_scale'] for r in cell['reader_fallback']}
    assert cell['reader_fallback'][0]['method'] == 'p1p2p3'
    assert got['method'] in last and not fluo.reader_method(got['method'], 10)[0]['detector_width']
    assert got['error_scale'] == last[got['method']]
    assert fluo.DETECTOR_WIDTH_NEEDS in got['reason'] and 'Tried first:' in got['reason']
    assert "the reader's last fallback" in got['reason']
    assert ('p1p2p3', "not run: p1p2p3 %s" % fluo.DETECTOR_WIDTH_NEEDS) in got['tried']
    fit = fluo.reader_method(got['method'], 10)[0]
    plain = fluo.fit_line_series(data, o, **fit)
    assert np.allclose([e for _, e in _areas(got)], [last[got['method']] * e for _, e in _areas(plain)])
    set_ = fluo.fit_line_series_recommended(data, o, beam_kev=beam, noise_set=True)
    assert set_['method'] == 'p1p2p3' and set_['error_scale'] == last['p1p2p3']
    # the trend's conditions now have levels (fitbench.levels.type_levels), so the cell is the real blanks' own
    # (middling counts, far, tails), where p1p2p3's rate pull SD gives it a scale (0.8941): its errors are the plain
    # fit's times that scale, its areas the plain fit's (before, scale 1: a deliberate change of this expectation)
    plain = _areas(fluo.fit_line_series(data, o, detector_width=True, credible=False))
    assert [a for a, _ in _areas(set_)] == [a for a, _ in plain]
    assert np.allclose([e for _, e in _areas(set_)], [last['p1p2p3'] * e for _, e in plain])
    one = fluo.fit_line_series_recommended(data[:1], o, beam_kev=beam, noise_set=True)
    # xrf-fitbench #31 (synced 2026-12-06): the single-spectrum cell's area method is the reader's fit with the
    # app's fallback, readereach:m=p1p3+fallback, benched as grid part 7. LSS_Reader2 #484 (xrf-fitbench #42, a
    # defect fixed at once under #486): one spectrum keeps the detector's width, so that choice runs as its twin
    # readereach:m=p1p2p3+credible, with its own errors (error scale 1). Before, the spectrum's own width with its
    # errors times the cell's scale, which ran to 2.8 x the line off calibration: a deliberate change of this
    # expectation
    m, twin = 'readereach:m=p1p3+fallback', 'readereach:m=p1p2p3+credible'
    assert one['experiment_type'] == 'single_spectrum' and one['chosen'] == m and one['method'] == twin
    assert one['error_scale'] == 1.0 and (m, "run at the detector's width instead: " + fluo.ONE_SPECTRUM_WIDTH) \
        in one['tried'] and (twin, 'ran') in one['tried']
    fit = fluo.reader_method(twin, 1)[0]
    assert fit == dict(poisson=True, detector_width=True, strip_escapes=True, credible=True) == one['fit']
    plain = _areas(fluo.fit_line_series(data[:1], o, noise_set=True, beam_kev=beam, **fit))
    assert _areas(one) == plain
    words = fluo.recommended_words(one)
    # the table labels no twin: its words come from its options (xrf-fitbench #42), never the bare id
    assert twin not in table['labels']
    assert words.startswith("Fit method chosen from the conditions: The reader's Poisson fit, width fixed at the "
                            "detector's resolution, Si escape peaks stripped, with Fit lines' check of the sum's "
                            "line and its line test, each spectrum alone (%s)." % twin)
    assert "Without the check of the sum's line (#259)" not in words.splitlines()[0]   # it has the check now
    assert '`' not in words
    unset = fluo.fit_line_series_recommended(data[:1], o, beam_kev=beam)
    # with the noise not set the twin can't run (it takes its width from a noise set), nor can the cell's other
    # detector's-width fallback, so the reader's fit as set runs, at the width the caller passes (before, the
    # spectrum's own width ran, its fallback at the run's width or the default noise, which the bench had not
    # scored, xrf-fitbench #34: a deliberate change of this expectation)
    assert unset['method'] == 'default' and unset['chosen'] == m
    assert ('%s' % twin, 'not run: %s %s' % (twin, fluo.DETECTOR_WIDTH_NEEDS)) in unset['tried']
    assert _areas(unset) == _areas(fluo.fit_line_series(data[:1], o, beam_kev=beam, **unset['fit']))
    with pytest.MonkeyPatch.context() as mp:            # the line test plays no part in that choice
        mp.setattr(fluo, 'LINE_DELTA_CHI2', float('-inf'))
        free = fluo.fit_line_series_recommended(data[:1], o, beam_kev=beam)
    assert free['method'] == 'default'


def test_the_fallbacks_are_tried_in_order(series):
    """The table's area method first, then its fallbacks in order, the first the reader has running (with its own
    errors: the error scale is the area method's)."""
    data, o, beam = series
    t = _one_cell('bayes:win=2/series=1', scale=2.0)
    t['types']['time_series']['cells'][0]['fallback'] = ['template:win=2/series=1', 'p1p3']
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=t)
    assert got['method'] == 'p1p3' and got['chosen'] == 'bayes:win=2/series=1' and got['error_scale'] == 1.0
    assert [m for m, _ in got['tried']] == ['bayes:win=2/series=1', 'template:win=2/series=1', 'p1p3']
    assert 'Tried first:' in got['reason'] and 'Ran p1p3 (fallback 2)' in got['reason']
    assert _areas(got) == _areas(fluo.fit_line_series(data, o, credible=False))


def test_a_table_fallback_carries_its_own_error_scale(series):
    """2026-12-04 (xrf-fitbench's ``fallback_scales``; the owner: "one system in two repos"): a table fallback's
    errors are times its own scale in the cell, as the area method's are times the cell's. A table without the key
    gives 1 (test_the_fallbacks_are_tried_in_order)."""
    data, o, beam = series
    t = _one_cell('bayes:win=2/series=1', scale=2.0)
    t['types']['time_series']['cells'][0].update(fallback=['template:win=2/series=1', 'p1p3'],
                                                 fallback_scales=[1.3, 1.7])
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=t)
    plain = _areas(fluo.fit_line_series(data, o, credible=False))
    assert got['method'] == 'p1p3' and got['error_scale'] == 1.7
    assert [a for a, _ in _areas(got)] == [a for a, _ in plain]
    assert np.allclose([e for _, e in _areas(got)], [1.7 * e for _, e in plain])
    assert 'Ran p1p3 (fallback 2)' in got['reason'] and 'its errors times 1.7' in got['reason']


def test_a_methods_scale_in_a_cell_is_the_same_whatever_its_place():
    """Invariant I50: in every cell of the shipped table, a method's error scale is one, whether it is the area
    method, a table fallback or the reader's last fallback (one rule on the cell's tuning rows). Before
    2026-12-04, in the single-spectrum cell "high counts, far, tailed, stable", the reader reached
    readereach:m=p1p3 as the table's fallback and reported its error unscaled, its scale as the last fallback 1.5."""
    for x, t in fluo.read_rules()['types'].items():
        for c in t.get('cells') or []:
            fs = c.get('fallback_scales')
            assert fs is not None and len(fs) == len(c['fallback']), (x, c['levels'])
            scale = dict(zip(c['fallback'], fs))
            if c.get('area_method'):
                scale[c['area_method']] = c['error_scale']
            for r in c.get('reader_fallback') or ():
                assert scale.get(r['method'], r['error_scale']) == r['error_scale'], (x, c['levels'], r['method'])


def test_a_detector_width_method_needs_the_noise_set(series):
    data, o, beam = series
    t = _one_cell('p1p2p3')
    t['types']['time_series']['cells'][0]['fallback'] = ['p1p3']
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=t)
    assert got['method'] == 'p1p3' and fluo.DETECTOR_WIDTH_NEEDS in got['reason']
    assert fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=t, noise_set=True)['method'] == 'p1p2p3'


def test_the_fit_as_set_runs_once(series, monkeypatch):
    """With no line energy and no method the reader has, the fit as set that finds the line is the result too: it is
    not run twice."""
    import dataclasses
    data, o, beam = series
    free = dataclasses.replace(o, centres=())
    calls = []
    real = fluo.fit_line_series

    def counted(*a, **k):
        calls.append(k)
        return real(*a, **k)
    monkeypatch.setattr(fluo, 'fit_line_series', counted)
    got = fluo.fit_line_series_recommended(data, free, beam_kev=beam, rules=_one_cell('bayes:win=2/series=1'))
    assert got['method'] == 'default' and len(calls) == 1


def test_the_messages_say_why_in_plain_words(series):
    data, o, beam = series
    nob = fluo.fit_line_series_recommended(data, o, beam_kev=None)
    assert 'beam energy is not known' in nob['reason'] and 'the table is not asked' in nob['reason']
    assert fluo.recommended_words(nob).startswith('Fit method chosen from the conditions: none '
                                                  "chosen, so the reader's fit as set ran")
    import dataclasses
    empty = dataclasses.replace(o, centres=(o.centres[0],), x_range=(30.0, 31.0))
    got = fluo.fit_line_series_recommended(data, empty, beam_kev=beam, rules=_one_cell('p1p3'))
    assert got['method'] == 'default'
    assert any(w.startswith('ran and gave no number') for _, w in got['tried'])


def test_each_spectrum_alone_falls_back_on_a_series(series):
    data, o, beam = series
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=_one_cell('readereach:m=p1p2p3'))
    assert got['method'] == 'default' and 'each spectrum alone' in got['reason']


@pytest.mark.parametrize('what', ['no beam', 'no line', 'recogniser fails', 'no such type'])
def test_any_failure_is_the_readers_fit_as_set(series, monkeypatch, what):
    import dataclasses
    data, o, beam = series
    kw = dict(beam_kev=beam, rules=_one_cell('p1p2p3'), noise_set=True)
    if what == 'no beam':
        kw['beam_kev'] = None
    elif what == 'no line':                        # no energy given and no line found in an empty window
        o = dataclasses.replace(o, centres=(), x_range=(30.0, 31.0))
    elif what == 'recogniser fails':
        def boom(*a, **k):
            raise RuntimeError('boom')
        monkeypatch.setattr(xc, 'recognise', boom)
    else:
        kw['experiment_type'] = 'exafs'
    got = fluo.fit_line_series_recommended(data, o, **kw)
    assert got['method'] == 'default' and got['reason']
    assert got['fit'] == dict(poisson=True, detector_width=False, strip_escapes=True, credible=True)
    assert _areas(got) == _areas(fluo.fit_line_series(data, o))


def test_with_no_line_energy_the_line_found_is_used(series):
    import dataclasses
    data, o, beam = series
    free = dataclasses.replace(o, centres=())
    got = fluo.fit_line_series_recommended(data, free, beam_kev=beam, rules=_one_cell('p1p2p3'), noise_set=True)
    assert got['method'] == 'p1p2p3' and 'found by the reader' in got['reason']
    assert _areas(got) == _areas(fluo.fit_line_series(data, free, detector_width=True, credible=False))


def test_the_preference_is_off_by_default():
    # the owner, 2026-12-06: on by default (#485), then off again the same day after #484's comparison ("use plain
    # fit as default so we can get on with it"; the 10 keV series need tuning, #488)
    assert preferences.DEFAULTS['mca_fit_recommended'] is False


# ---- review round 2 ---------------------------------------------------------------------------------------------

def test_a_method_that_raises_is_recorded_and_the_next_is_tried(series, monkeypatch):
    data, o, beam = series
    t = _one_cell('p1p2p3')
    t['types']['time_series']['cells'][0]['fallback'] = ['p1p3']
    real = fluo.fit_line_series

    def boom_on_width(*a, **k):
        if k.get('detector_width'):
            raise RuntimeError('the width fit broke')
        return real(*a, **k)
    monkeypatch.setattr(fluo, 'fit_line_series', boom_on_width)
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=t, noise_set=True)
    assert got['method'] == 'p1p3'
    assert got['tried'][0] == ('p1p2p3', 'failed: RuntimeError: the width fit broke')
    assert got['tried'][-1] == ('p1p3', 'ran')
    monkeypatch.undo()
    assert _areas(got) == _areas(fluo.fit_line_series(data, o, credible=False))


def _falls_back_without_escapes(real):
    """fit_line_series as if the sum's line were not credible for the fits that keep the escape (#407)."""
    def fit(*a, **k):
        both = real(*a, **k)
        if not k.get('strip_escapes', True):
            both['fallback'] = 'a test: the sum shows no line'
        return both
    return fit


def test_a_fallback_number_is_passed_over_for_the_next_method(series, monkeypatch):
    """#407: a method whose number is fit_line_series' fallback is recorded and the next is tried; the first that
    reads the sum's line is the result."""
    data, o, beam = series
    t = _one_cell('p1', scale=2.0)
    t['types']['time_series']['cells'][0]['fallback'] = ['p1p3']
    monkeypatch.setattr(fluo, 'fit_line_series', _falls_back_without_escapes(fluo.fit_line_series))
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=t)
    assert got['method'] == 'p1p3' and got['error_scale'] == 1.0 and not got['fallback']
    assert got['tried'][0] == ('p1', "ran and fell back to the detector's width (a test: the sum shows no line)")


def test_where_every_method_falls_back_the_fit_as_set_runs(series, monkeypatch):
    """Never refuse (#407; review: the user's escape mode before the first table method's): every table method
    falls back, so the reader's fit as set runs, with the Fit options' escape setting, its errors as fitted (not
    times the table's error scale of 2), and the reason says so. Here the fit as set (escapes stripped) reads
    the sum's line: with #446's line test this series' line (1.03 x the detector's width) falls back by the rule,
    so the test switches the line test off to keep that case (the next test is the one where the fit as set
    falls back too)."""
    data, o, beam = series
    monkeypatch.setattr(fluo, 'LINE_DELTA_CHI2', float('-inf'))
    t = _one_cell('p1', scale=2.0)
    t['types']['time_series']['cells'][0]['fallback'] = ['fit_data']
    real = fluo.fit_line_series
    with monkeypatch.context() as mp:
        mp.setattr(fluo, 'fit_line_series', _falls_back_without_escapes(real))
        got = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=t)
    assert got['method'] == 'default' and got['error_scale'] == 1.0 and not got['fallback']
    assert 'every table method that ran (p1, fit_data) fell back' in got['reason']
    assert [m for m, _ in got['tried']] == ['p1', 'fit_data']
    assert _areas(got) == _areas(fluo.fit_line_series(data, o))


def test_where_the_fit_as_set_falls_back_too_its_fallback_stands(series, monkeypatch):
    """... and where the fit as set falls back too, its own fallback is the result (never refuse)."""
    data, o, beam = series
    t = _one_cell('p1', scale=2.0)
    real = fluo.fit_line_series

    def always(*a, **k):
        both = real(*a, **k)
        both['fallback'] = 'a test: the sum shows no line'
        return both
    monkeypatch.setattr(fluo, 'fit_line_series', always)
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=t, strip_escapes='auto')
    assert got['method'] == 'default' and got['fallback'] and got['fit']['strip_escapes'] == 'auto'
    assert got['label'] == "the reader's fit as set" and 'fell back' in got['reason']


def test_the_readers_last_fallback_runs_after_the_tables_with_its_own_scale(series):
    data, o, beam = series
    t = _one_cell('bayes:win=2/series=1', scale=3.0)
    t['types']['time_series']['cells'][0].update(
        fallback=['template:win=2/series=1'],
        reader_fallback=[dict(method='p1p2p3', error_scale=1.0, reason='x'),
                         dict(method='p1p3', error_scale=1.25, reason='y')])
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=t)       # the noise not set
    assert [m for m, _ in got['tried']] == ['bayes:win=2/series=1', 'template:win=2/series=1', 'p1p2p3', 'p1p3']
    assert got['method'] == 'p1p3' and got['error_scale'] == 1.25
    plain = fluo.fit_line_series(data, o, credible=False)
    assert np.allclose([e for _, e in _areas(got)], [1.25 * e for _, e in _areas(plain)])
    assert "(the reader's last fallback)" in got['reason']
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=t, noise_set=True)
    assert got['method'] == 'p1p2p3' and got['error_scale'] == 1.0


def test_noise_was_set():
    default = preferences.DEFAULTS['mca_line_options']['noise_kev']
    assert fluo.noise_was_set({'noise_kev': 0.105, 'noise_set': False}, default) is False      # the key says
    assert fluo.noise_was_set({'noise_kev': default, 'noise_set': True}, default) is True
    # options kept before the key existed: set where the noise differs from the default
    assert fluo.noise_was_set({'noise_kev': 0.105, 'detector_width': False}, default) is True
    assert fluo.noise_was_set({'noise_kev': default}, default) is False
    assert fluo.noise_was_set({}, default) is False and fluo.noise_was_set(None, default) is False


def test_the_noise_message_says_not_set_and_the_detector_is_unknown(series):
    data, o, beam = series
    t = _one_cell('p1p2p3')
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=t, noise_kev=0.105)
    assert 'the noise has not been set' in got['reason'] and 'is the default' not in got['reason']
    assert '0.105' not in got['reason']
    assert got['conditions'].detector == xc.UNKNOWN
    assert 'noise has not been set' in got['conditions'].reasons['detector']
    assert 'unknown: ' in got['reason'] and 'detector' in got['reason'].split('unknown: ', 1)[1].split('.')[0]
    on = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=t, noise_set=True)
    assert 'noise has not been set' not in on['conditions'].reasons['detector']
    plain = xc.recognise(np.asarray(data[0])[:, 0], [np.asarray(d)[:, 1] for d in data], o.centres[0],
                         fluo.detector_fwhm(o.centres[0], 0.12), beam, detector={'escape': 1.0},
                         sigma=[np.asarray(d)[:, 2] for d in data])
    assert on['conditions'].detector == plain.detector


def test_the_words_are_plain():
    table = fluo.read_rules()
    assert table['labels'] and all(table['labels'].values())
    assert table['level_words']['scatter_proximity']['far'] == 'far from the excitation scatter'
    both = dict(method='p1p3', label="The reader's Poisson fit (p1p3)", fit=dict(credible=False), reason='r')
    assert fluo.recommended_command(both) == ("the method chosen from the conditions: The reader's "
                                              "Poisson fit (p1p3)")
    assert fluo.recommended_command(dict(method='default')) == (
        "the method chosen from the conditions: none ran; the reader's fit as set")
    words = fluo.recommended_words(both)
    assert "Without the check of the sum's line (#259)" in words
    assert 'Without the check' not in fluo.recommended_words(dict(both, fit=dict(credible=True)))




@pytest.mark.parametrize('qz, n', [
    ([0.020, 0.0201, 0.0203, 0.0199, 0.0202], 1),          # repeat scans at one nominal Qz: readbacks spread 4e-4
    ([0.010, 0.011, 0.0125, 0.014, 0.016, 0.0185], 6),    # a real-looking XFNTR curve, steps 1e-3 and larger
    ([0.020, 0.0204, 0.030, 0.0303], 2),
])
def test_the_qz_levels(qz, n):
    assert len(fluo.qz_levels(qz)) == n
    assert fluo.QZ_LEVEL_STEP == 5e-4 and fluo.XFNTR_MIN_LEVELS == 3


def _live(seen):
    return dict(on_method=lambda m: seen.append(m), on_fit=lambda k, f: seen.append((k, f)))


def _passes(seen):
    """``seen`` (the hooks' calls in order) as [(method, [k, ...])], one entry per fit tried."""
    out = []
    for s in seen:
        if isinstance(s, str):
            out.append((s, []))
        else:
            out[-1][1].append(s[0])
    return out


def test_the_live_hooks_follow_each_fit_tried_and_change_nothing(series):
    """LSS_Reader2 #743 (the owner's ruling (d): the recommended fit drawn live, then redrawn once): ``on_method`` as
    each fit tried starts (a method the reader lacks is not run, so not announced), then ``on_fit`` with each of its
    points as that fit makes it; nothing after the accepted fit's points; the result the same to the bit as with no
    hooks."""
    data, o, beam = series
    t = _one_cell('bayes:win=2/series=1', scale=2.0)
    t['types']['time_series']['cells'][0]['fallback'] = ['template:win=2/series=1', 'p1p3']
    seen = []
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=t, **_live(seen))
    plain = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=t)
    assert _areas(got) == _areas(plain) and got['method'] == plain['method'] == 'p1p3'
    passes = _passes(seen)
    assert [m for m, _ in passes] == ['p1p3'] and passes[-1][1] == list(range(len(data)))
    fits = [f for f in seen if not isinstance(f, str)]
    assert [f.peaks[got['j']].area for _, f in fits] == [r.peaks[got['j']].area for r in got['each']]


def test_the_live_hooks_announce_the_fit_as_set_where_it_runs(series):
    """Where none of the table's methods can be used, the reader's fit as set runs: announced as 'default'."""
    data, o, beam = series
    seen = []
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=_one_cell('bayes:win=2/series=1'),
                                           **_live(seen))
    assert got['method'] == 'default'
    assert _passes(seen) == [('default', list(range(len(data))))]
