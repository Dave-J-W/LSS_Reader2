"""The reader's opt-in recommender (fitbench phase 6, task 4): lss_core.fluorescence.fit_line_series_recommended
recognises the conditions, looks up the reader's copy of the rule table and runs its choice where it is one of the
reader's own fits, else the reader's fit as set. ``fit_line_series`` itself is unchanged (its own tests run
untouched). The data are the committed public real blank E10-k with a synthetic Zn K line added
(tests/tools/xrf_blanks.py), as in test_fluorescence_credible.py."""
import os
import sys

import numpy as np
import pytest

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools')
sys.path.insert(0, TOOLS)

import xrf_blanks as xb          # noqa: E402
import xrf_shootout as xs        # noqa: E402
from fitbench import ROOT, rules  # noqa: E402
from lss_core import fluorescence as fluo, peaks, preferences, xrf_conditions as xc   # noqa: E402

NAME = 'E10-k|Zn K|1000|1'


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


def test_the_shipped_table_is_the_committed_rules():
    with open(fluo.RULES_FILE, encoding='utf-8', newline='') as f:
        shipped = f.read()
    assert shipped == rules.reader_table(rules.read()), \
        'lss_core/data/fit_rules.json is stale: rerun python -m fitbench rules (or rules.reader_table)'
    assert os.path.abspath(fluo.RULES_FILE) == os.path.abspath(str(ROOT / rules.READER_TABLE))


def test_the_reader_does_not_import_the_bench():
    src = open(os.path.join(str(ROOT), 'lss_core', 'fluorescence.py'), encoding='utf-8').read()
    assert 'fitbench' not in [ln.split()[1].split('.')[0] for ln in src.splitlines()
                              if ln.strip().startswith(('import ', 'from '))]
    spec = open(os.path.join(str(ROOT), 'packaging', 'lss_reader.spec'), encoding='utf-8').read()
    assert "'lss_core', 'data', 'fit_rules.json'" in spec          # the built app ships the table


def test_the_lookup_is_the_benchs():
    """The reader's choose_rule gives the bench recommender's cell for every recognised combination of the table's
    levels, with axes unknown too."""
    import xrf_recommend as xr
    full, mine = rules.read(), fluo.read_rules()
    for kind in fluo.RECOMMEND_TYPES:
        cells = full.types[kind]['cells']
        combos = [dict(c['levels']) for c in cells[1:]]
        for lv in list(combos):
            for a in xc.AXES:                       # each axis made unknown in turn
                combos.append(dict(lv, **{a: xc.UNKNOWN}))
        combos += [{a: xc.UNKNOWN for a in xc.AXES}, {'series': 'changing'}, {'signal': 'low', 'detector': 'gaussian'}]
        for lv in combos:
            got, how = fluo.choose_rule(mine, kind, lv)
            want, whow = xr.choose(full, kind, lv)
            assert (got['area_method'], got['error_scale'], got['n_conditions'], got['levels'], how) == \
                (want.area_method, want.error_scale, want.n_conditions, want.levels, whow)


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
    assert _areas(got) == _areas(fluo.fit_line_series(data, o))


def test_the_committed_table_on_the_known_case(series):
    """The committed table on the public blank. The reader states no other element's lines, so the neighbours axis
    is 'unknown' (before the review's fix it was 'none', which looked up a narrower cell than the data can tell:
    a deliberate change of this expectation), and the lookup takes the cell that fills it. On the series that is
    the reader's p1p2p3 (the width from the detector), and on one spectrum readereach:m=p1p2p3: both run only once
    the user has set the detector noise; until then each falls through its fallbacks (not in the reader) to the
    reader's fit as set, and says why."""
    data, o, beam = series
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam)
    assert got['experiment_type'] == 'time_series' and got['conditions'].neighbours == xc.UNKNOWN
    assert got['method'] == 'default' and got['chosen'] == 'p1p2p3'
    assert "needs the detector's own noise" in got['reason'] and 'Tried:' in got['reason']
    assert [m for m, _ in got['tried']][0] == 'p1p2p3'
    assert got['reason'] and _areas(got) == _areas(fluo.fit_line_series(data, o))
    set_ = fluo.fit_line_series_recommended(data, o, beam_kev=beam, noise_set=True)
    assert set_['method'] == 'p1p2p3'
    assert _areas(set_) == _areas(fluo.fit_line_series(data, o, detector_width=True, credible=False))
    one = fluo.fit_line_series_recommended(data[:1], o, beam_kev=beam, noise_set=True)
    assert one['experiment_type'] == 'single_spectrum' and one['method'] == 'readereach:m=p1p2p3'
    assert _areas(one) == _areas(fluo.fit_line_series(data[:1], o, detector_width=True, credible=False))
    words = fluo.recommended_words(one)
    assert words.startswith('Fit method chosen from the conditions (experimental): readereach:m=p1p2p3.')
    assert '`' not in words
    unset = fluo.fit_line_series_recommended(data[:1], o, beam_kev=beam)
    assert unset['method'] == 'default' and fluo.recommended_words(unset).startswith(
        'Fit method chosen from the conditions (experimental): the table chose readereach:m=p1p2p3, but neither')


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


def test_a_detector_width_method_needs_the_noise_set(series):
    data, o, beam = series
    t = _one_cell('p1p2p3')
    t['types']['time_series']['cells'][0]['fallback'] = ['p1p3']
    got = fluo.fit_line_series_recommended(data, o, beam_kev=beam, rules=t)
    assert got['method'] == 'p1p3' and "needs the detector's own noise" in got['reason']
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
    assert fluo.recommended_words(nob).startswith('Fit method chosen from the conditions (experimental): none '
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
    assert preferences.DEFAULTS['mca_fit_recommended'] is False
