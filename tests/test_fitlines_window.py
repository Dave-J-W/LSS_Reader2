"""Before/after test of moving Fit lines' orchestration out of the main window into lss_core.fitlines (#399, the
experiment layout's part 2): the window's rows, command, recipe settings, limits, notices, list tooltip, per-element
rows and Fit check numbers on synthetic series are those it gave before the move, written once by the unmodified window
into tests/reference/fitlines_window/ (LSS_UPDATE_FITLINES_GOLDEN=1, by hand, as LSS_UPDATE_CRASHES=1 writes the crash
baselines). Since #796 (the owner, 2026-12-18, on #779: "Goldens hold numbers within a tolerance, not incidental
structure"), the seven window goldens (``WINDOW``) hold the numbers a change of the fit could move, and of the rest only
this: the recipe ``lines_fit``, its FitOptions as a dict of their fields, is compared on the keys its golden holds
(``RECIPE``: a new preset, option or recipe field passes, a changed value or a key the window no longer gives fails;
every other part keeps its exact key set); the strings command, script and tooltip are exact in ``default`` alone, and
the messages are kept where a case tests a message (``KEPT``); each test asserts the words its case is about. The
preset's own structure is checked once, by the presets' tests. Strings that are kept are exact. Numbers out of a fit
(the rows' I and dI, XeRay's, the per-element I/dI/centre/FWHM/chi2_dof, the Elements page's numbers, the limits and the
width's error, the Fit check's fitted rows, markers, view and partner ratios: ``FITTED``) at rtol 1e-5, since a
least-squares fit's last digits follow the float kernel (BLAS, SIMD, libm): measured under other OpenBLAS kernels, a
per-element chi2_dof moved by 1.3e-7 relative, and on CI's runners a per-element summing_cost by 1.8e-6 (PR 584), the
same before and after the move (#482: CI's runners differ); a per-element centre offset, a difference of two such
centres, within ``ABS_OFFSET_KEV``, and a per-element summing_cost at ``RTOL_SUMMING`` (both wider since the scatter
peak is held by default, #632/#640: measured below). Pure arithmetic (energies, sums, normalisations, recipes' numbers)
at rtol 1e-8. Neither tolerance is loose: RTOL_ARITH, 1e-8, sits well above the last digits CI's BLAS moves (CI's
runners and a PC differed by up to 5e-10 relative in tests/test_pinhole.py's distance calibration, a computation of its
own, not this file's), and RTOL_FIT, 1e-5, follows a least-squares fit's last digits. The per-element spectra of the
Elements page's point are compared as a digest (``_digest``), not channel by channel."""
import json
import math
import os
import re

import numpy as np
import pytest

import sweep
import synth
from synthetic import mca_elements as me

GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference', 'fitlines_window')
UPDATE = os.environ.get('LSS_UPDATE_FITLINES_GOLDEN') == '1'
XF_RANGE = '5600:7200'                    # eV, the synthetic XFNTR line's (test_gui_mca_fit_check's WINDOW)
EL_RANGE = '4600:5400'                    # eV, the seven-element file's (test_gui_mca_elements)
RTOL_FIT, RTOL_ARITH = 1e-5, 1e-8
# a per-element centre_offset is the difference of two fitted centres of about 5 keV, so its kernel noise is
# absolute, not relative to the small offset. With the Gaussian alone it was 6e-10 keV. With the scatter peak held
# under the line (rung 3 + 4, the default since #640: the scatter's shape is a least-squares fit of its own) the
# sum's centre, every offset's reference, moves more: on CI's runners an offset moved 3.6e-6 keV, and here under
# OpenBLAS's Sandybridge and Prescott kernels (OPENBLAS_CORETYPE, 2026-12-13) up to 5.1e-6 keV, every element's
# offset by about the same amount. Compared within 5e-5 keV (0.05 eV), ten times that
ABS_OFFSET_KEV = 5e-5
# a per-element summing_cost moved 1.1e-5 relative under the Sandybridge kernel with the scatter held (1.8e-6 on
# CI's runners before, PR 584): compared at 1e-4
RTOL_SUMMING = 1e-4
# the paths (as _same names them) of numbers out of a fit; every other number is arithmetic
FITTED = re.compile(r'''(
    ^[^.\[]+\.rows\[\d+\]\[[3-6]\]$             # the rows' I, dI, I_xeray, dI_xeray
  | \.elements\.rows\[\d+\]\[(4|5|7|8|9)\]$     # per element: I, dI, centre, fwhm, chi2_dof
  | \.point\.combined\.(I|dI)$                  # the Elements page's numbers: the sum's I, dI and each element's
  | \.point\.each\.\d+\.(I|dI|centre_offset|summing_cost)$                 # (exact keys: a new one is arithmetic)
  | \.(limits|width_err)\[0\]                   # #366's limits, #420's error from the sum's width (not the step)
  | \.lines_fit\.(noise_used|error_scale)$      # the noise measured, the recommender's error scale
  | _check\.(markers|view)\[                    # the Fit check: the fitted line's markers and its view
  | _check\.partner\.(ratio|ratio_err)\[        # the Kbeta/Kalpha ratios
  | _check\.rows\.(y|dy|xeray|net)(\[|$)        # the Fit check's fitted rows
  | \.sum_fit\.(peaks\[\d+\]\.\w+|chi2_dof)$    # the seven-element sum's fit (#796: once in its message only)
)''', re.X)
# the recipe's path (as _same names it), with every dict inside it (the preset, the pile-up settings): compared on
# the keys the golden holds, so that a new field of the preset or the recipe passes (#796)
RECIPE = re.compile(r'^[^.\[]+\.lines_fit(\.|\[|$)')
# the seven window goldens, each a _state: of its strings each holds only what KEPT names (#796)
WINDOW = ('centre_outside', 'default', 'elements', 'elements_typed', 'fallback', 'no_number', 'recommended')
STRINGS = ('command', 'script', 'tooltip', 'messages')
KEPT = {'default': ('command', 'script', 'tooltip'), 'fallback': ('messages',), 'no_number': ('messages',),
        'centre_outside': ('messages',)}


def _plain(v):
    """JSON-ready: arrays and tuples to lists, numpy scalars to Python ones, other objects to their repr."""
    if isinstance(v, dict):
        return {str(k): _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if isinstance(v, np.ndarray):
        return _plain(v.tolist())
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return float(v)
    if v is None or isinstance(v, str):
        return v
    return repr(v)


def _same(got, want, where, bad):
    """Compare ``got`` with the golden ``want``: a different structure fails at once; each number or string that
    differs is added to ``bad``, so that one run lists them all (CI's runners differ from a PC's, #482). A dict on
    the recipe's path (``RECIPE``) may hold keys the golden does not; every key the golden holds must be there."""
    if isinstance(want, dict):
        assert isinstance(got, dict), where
        if RECIPE.search(where):
            missing = sorted(set(want) - set(got))
            assert not missing, '%s: the window no longer gives %s' % (where, missing)
        else:
            assert sorted(got) == sorted(want), '%s: keys differ: %s' % (where, sorted(set(got) ^ set(want)))
        for k in want:
            _same(got[k], want[k], '%s.%s' % (where, k), bad)
    elif isinstance(want, list):
        assert isinstance(got, list) and len(got) == len(want), where
        for i, (g, w) in enumerate(zip(got, want)):
            _same(g, w, '%s[%d]' % (where, i), bad)
    elif isinstance(want, float):
        assert isinstance(got, (int, float)) and not isinstance(got, bool), where
        rtol = (RTOL_SUMMING if where.endswith('.summing_cost') else RTOL_FIT) if FITTED.search(where) else RTOL_ARITH
        atol = ABS_OFFSET_KEV if where.endswith('.centre_offset') else 1e-300
        if not ((math.isnan(got) and math.isnan(want)) or math.isclose(got, want, rel_tol=rtol, abs_tol=atol)):
            bad.append('%s: %r != %r (rtol %g, atol %g)' % (where, got, want, rtol, atol))
    elif got != want or isinstance(got, bool) != isinstance(want, bool):     # a bool matches a bool alone (1 == True)
        bad.append('%s: %r != %r' % (where, got, want))


def _kept(name, got):
    """What golden ``name`` holds of ``got``: a window golden (``WINDOW``) holds of the strings only those ``KEPT``
    names for it; any other golden all of ``got``."""
    if name not in WINDOW:
        return got
    return {k: v for k, v in got.items() if k not in STRINGS or k in KEPT.get(name, ())}


def _check(name, got):
    """Compare ``got`` with golden ``name``, or with LSS_UPDATE_FITLINES_GOLDEN=1 write it: either way only what
    ``_kept`` leaves, so that a golden holds no key the comparison ignores."""
    got = _kept(name, json.loads(json.dumps(_plain(got))))
    path = os.path.join(GOLDEN, name + '.json')
    if UPDATE:
        os.makedirs(GOLDEN, exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(got, f, indent=1, sort_keys=True)
        return
    with open(path, encoding='utf-8') as f:
        want = json.load(f)
    bad = []
    _same(got, want, name, bad)
    assert not bad, '%d differ:\n%s' % (len(bad), '\n'.join(bad))


def _state(w, recorder):
    import dataclasses
    lf = dict(getattr(w, 'mcaLinesFit', None) or {})
    if 'options' in lf:
        # the FitOptions as a dict of its fields, so that the recipe compares them on their keys (a new field
        # passes) and their numbers at RTOL_ARITH, not as its text (#796)
        o = lf['options']
        lf['options'] = {f.name: getattr(o, f.name) for f in dataclasses.fields(o)} if dataclasses.is_dataclass(o) \
            else repr(o)
    return dict(rows=w.mcaIntData, command=w.command, lines_fit=lf, limits=w.mcaLineLimits,
                width_err=w.mcaLineWidthErr, fallback=w.mcaLineFallback,
                tooltip=w.ui.mcaDataListWidget.toolTip(), script=w.fluorescenceScript('golden'),
                messages=[str(m) for m in recorder.messages if 'Fit lines' in str(m)])


def _calls(script):
    """The calls of the recipe ``script`` by their function's name (exp.fluorescence: 'fluorescence'), each as
    (positional arguments, keyword arguments), literal values with tuples as lists, None for an argument that is
    no literal (the FitOptions inside fit_lines): what a script carries, compared as values, not as text (#796)."""
    import ast

    def value(node):
        try:
            return _plain(ast.literal_eval(node))
        except ValueError:
            return None
    out = {}
    for node in ast.walk(ast.parse(script)):
        if isinstance(node, ast.Call):
            f = node.func
            out[f.attr if isinstance(f, ast.Attribute) else f.id] = (
                [value(a) for a in node.args], {k.arg: value(k.value) for k in node.keywords})
    return out


def _sum_fit(w, st):
    """The sum's fit (the window's ``mcaLineFits[0]``): every peak's centre, FWHM and area with their errors, and
    the chi2/dof, held at RTOL_FIT (``FITTED``). Before #796 the goldens whose messages are no longer kept held them
    only in the summary message, to 2 to 5 figures; the message is checked to print this fit."""
    ref = w.mcaLineFits[0]
    assert any('(sum: %s)' % ref.summary() in m for m in st['messages']), st['messages']
    return dict(chi2_dof=ref.chi2_dof, peaks=[dict(centre=p.centre, centre_err=p.centre_err, fwhm=p.fwhm,
                                                   fwhm_err=p.fwhm_err, area=p.area, area_err=p.area_err)
                                              for p in ref.peaks])


def _close(got, want):
    """Numbers (or lists of them) equal within RTOL_ARITH."""
    if isinstance(want, list):
        return isinstance(got, list) and len(got) == len(want) and all(map(_close, got, want))
    return isinstance(got, (int, float)) and not isinstance(got, bool) and math.isclose(got, want, rel_tol=RTOL_ARITH)


def _check_state(w):
    # #743: the partner areas come from a worker; the state is read once they have been taken (the first call asks
    # for them where the Fit check has not yet)
    w.mcaCheckState()
    assert w.mcaPartnerWait()
    st = w.mcaCheckState()
    assert not st.get('partner_pending')
    out = {k: st.get(k) for k in ('k', 'xlabel', 'labels', 'qz', 'markers', 'windows', 'qc', 'partner_why', 'view',
                                  'sum', 'e')}
    rows = st.get('rows')
    out['rows'] = {k: rows[k] for k in ('x', 'y', 'dy', 'xeray', 'net', 'xname', 'xlabel')} if rows else None
    p = st.get('partner')
    out['partner'] = {k: p[k] for k in ('ratio', 'ratio_err', 'table', 'partner', 'partner_kev', 'element')} \
        if p else None
    if p:
        # the tabulated Kbeta/Kalpha is PyMca5's (fluorescence.table_ratio), None where PyMca5 is not installed, as
        # where the golden files were written; CI installs it. It is checked against this environment's table here
        # and compared with the golden as None.
        from lss_core.fitcore import fluorescence
        want = fluorescence.table_ratio(p['element'])
        assert (p['table'] is None and want is None) or math.isclose(p['table'], want, rel_tol=1e-12), \
            'partner.table: %r != %r' % (p['table'], want)
        out['partner']['table'] = None
    return out


def _open_xf(w, qapp, tmp_path):
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    w.prefs['auto_save'] = False
    w.setPreference('mca_elements', False)
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText(XF_RANGE)
    return w


def _elements_spec(root, npts=3, name='m'):
    root = os.fspath(root)
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    rows = np.column_stack([np.zeros(npts), np.zeros(npts), 0.01 + 0.005 * np.arange(npts), np.ones(npts),
                            np.full(npts, 1e5), np.zeros(npts)])
    text = synth.spec_scan(1, name, ['H', 'K', 'L', 'Seconds', 'Monc', 'Vortex'], rows,
                           command='hklscan 0 0 0 0 0.01 0.02 2 1', image=False)
    head, body = text.split('\n', 1)
    spec = synth.write_spec(os.path.join(root, name), [head + '\n#V vortex data:./vortex/%s_1_mca\n' % name + body])
    me.write_mca_elements(os.path.join(root, 'vortex', '%s_1_mca' % name), npts=npts,
                          share=[1.0, 0.9, 1.1, 1.3, 0.8, 1.0, 0.7], name=name)
    return spec


def test_default_fit_lines_unchanged(window, qapp, tmp_path, recorder):
    w = _open_xf(window, qapp, tmp_path)
    recorder.messages.clear()
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    st = _state(w, recorder)
    _check('default', dict(st, sum_fit=_sum_fit(w, st)))
    _check('default_check', _check_state(w))


def test_recommended_fit_lines_unchanged(window, qapp, tmp_path, recorder):
    w = _open_xf(window, qapp, tmp_path)
    w.setPreference('mca_fit_recommended', True)
    recorder.messages.clear()
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    st = _state(w, recorder)
    # the golden holds no strings (#796): the method the recommender chose, named in the command, the list's
    # tooltip and the summary message, and its error scale in the recipe
    choice = '(p1p3+fallback)'
    assert 'the method chosen from the conditions: ' in st['command'] and choice in st['command']
    assert 'Fit method chosen from the conditions: ' in st['tooltip'] and choice in st['tooltip']
    assert any('chosen from the conditions' in m and choice in m for m in st['messages']), st['messages']
    fit = _calls(st['script'])['fit_lines'][1]
    assert _close(fit['error_scale'], st['lines_fit']['error_scale']), st['script']
    # the chosen method's detector width (False: the detector's noise, not a width) and its error scale, in the
    # script and the command; the tooltip's error-bar rule with its scales, and the methods tried first
    assert fit['detector_width'] is False, st['script']
    assert 'errors times %g' % st['lines_fit']['error_scale'] in st['command'], st['command']
    tip = st['tooltip']
    assert 'report its error × 1.052' in tip and 'template:win=2/series=1 × 1.053' in tip, tip
    assert 'Tried first: ' in tip and 'not run: ' in tip, tip
    # the tooltip's other numbers: the series' (from the rows, held), the line's (the sum fit's centre, held), and
    # the table's tie-breaks, gate and tuning conditions (the shipped table's; held nowhere else)
    qz = [r[1] for r in st['rows']]
    assert tip.startswith('Experiment type: xfntr (%d spectra at %d Qz levels, %g to %g 1/A: an XFNTR curve).'
                          % (len(qz), len(set(qz)), min(qz), max(qz))), tip
    assert 'The line: 6.4 keV, found by the reader\'s fit as set' in tip, tip
    for words in ('(0.0147; median 0.0121)', 'on 4 matching tuning conditions', '1 of the 51 methods left out by '
                  'the failure gate (median failure rate above 10 %)', '(0.0226; median 0.0195)',
                  "the area method's pull SD is 1.05", 'template:win=2/series=1/terr=1 × 1', 'its errors times 1.084'):
        assert words in tip, (words, tip)
    _check('recommended', dict(st, sum_fit=_sum_fit(w, st)))


DIGEST_AT = (0, 250, 500, 750, 999)          # the channels sampled


def _digest(series):
    """A per-element series (energy keV, y, sigma) as a few numbers, in place of its 1000 channels (0.9 MB of golden
    files): its length, first and last energy and NaN count (a calibration), Σy (a factor), Σ(y·E) (an axis), Σy²,
    Σσ² (an error model) and y, σ at DIGEST_AT (the element and point). elements_series is element-wise arithmetic,
    so a change anywhere moves one of them."""
    if series is None:
        return None
    a = np.asarray(series, float)
    e, y, s = a[:, 0], a[:, 1], a[:, 2]
    return dict(n=len(a), e_first=e[0], e_last=e[-1], nan=int(np.isnan(a).sum()), sum_y=np.nansum(y),
                sum_ye=np.nansum(y * e), sum_yy=np.nansum(y * y), sum_ss=np.nansum(s * s),
                at={str(i): [y[i], s[i]] for i in DIGEST_AT if i < len(a)})


def test_spectra_on_different_axes_refused_unchanged(window, qapp, tmp_path, recorder):
    """The refusal (fitlines.Refused, DIFFERENT_AXES): scan 2's spectrum has a calibration of its own, so the
    selected spectra do not share an energy axis; the window says so and fits nothing. Every message is kept (the
    refusal's text does not name Fit lines)."""
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    mca = tmp_path / 'xf' / 'vortex' / 'xf_2_mca'
    text = mca.read_text()
    old = '#@CALIB %g %g %g' % synth.XF_CALIB
    assert old in text
    mca.write_text(text.replace(old, '#@CALIB %g %g %g' % (synth.XF_CALIB[0], synth.XF_CALIB[1] * 1.01,
                                                          synth.XF_CALIB[2])))
    w = window
    w.prefs['auto_save'] = False
    w.setPreference('mca_elements', False)
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText(XF_RANGE)
    recorder.messages.clear()
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    _check('refused', dict(rows=getattr(w, 'mcaIntData', None), command=getattr(w, 'command', None),
                           lines_fit=repr(getattr(w, 'mcaLinesFit', None)),
                           tooltip=w.ui.mcaDataListWidget.toolTip(), messages=[str(m) for m in recorder.messages]))


def test_centre_outside_the_range_with_no_monitor_unchanged(window, qapp, tmp_path, recorder):
    """A notice before the fit: the Fit options name a line at 9 keV, outside the Range, so this fit leaves it out
    and says so; and the monitor None, so the script writes monitor=None and no monitor_gain."""
    import dataclasses
    w = _open_xf(window, qapp, tmp_path)
    box = w.ui.mcaNormComboBox
    i = box.findText('None')
    assert i >= 0
    box.setCurrentIndex(i)
    qapp.processEvents()
    w.mcaFitOptions = dataclasses.replace(w.mcaFitOptions, centres=(9.0,))
    recorder.messages.clear()
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    st = _state(w, recorder)
    # the golden holds no script (#796): the monitor None reaches it
    flu = _calls(st['script'])['fluorescence'][1]
    assert 'monitor' in flu and flu['monitor'] is None and 'monitor_gain' not in flu, st['script']
    assert st['tooltip'] == '', st['tooltip']         # no recommender: the list has no tooltip
    _check('centre_outside', st)


@pytest.mark.parametrize('case', ['fallback', 'no_number'])
def test_limits_and_fallback_unchanged(window, qapp, tmp_path, recorder, monkeypatch, case):
    """The branches after a fit that gives limits (#366): 'fallback', the sum's line absent, each spectrum fitted at
    the detector's width and flagged (#407: the command's fallback words, the fallback notice); 'no_number', no
    fit of the reader's at all, the 95 % intervals in its place (the "gave no number" notice). The fit's result is
    made so by wrapping fluorescence.fit_line_series, as test_gui_workbook's limits test does (the suite runs the
    fit in a thread): the real fit, then its fallback and limits set, so that the numbers stay the real fit's."""
    from lss_core.fitcore import fluorescence
    real = fluorescence.fit_line_series

    def limited(data, options, **kw):
        out = real(data, options, **kw)
        n = len(data)
        lims = [dict(upper=2e-3, area=5e-4, error=7e-4, lower=0.0, limit=True)] * (n - 1) \
            + [dict(upper=3e-3, area=2e-3, error=5e-4, lower=1e-3, limit=False)]
        if case == 'fallback':
            return dict(out, fallback='no line in the sum (a test)', limits=lims)
        return dict(out, each=[], j=None, refused='a test: no credible line', limits=lims)
    monkeypatch.setattr(fluorescence, 'fit_line_series', limited)
    w = _open_xf(window, qapp, tmp_path)
    recorder.messages.clear()
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    st = _state(w, recorder)
    # the golden holds no command (#796): the command's fallback words (#407); with no number, no line's centre
    # and FWHM in the command; no recommender, so the list has no tooltip
    if case == 'fallback':
        assert 'fallback: no line in the sum (a test)' in st['command'], st['command']
    else:
        assert 'of the line, ' in st['command'] and not re.search(r'of the line at \S+ \(FWHM', st['command']), \
            st['command']
    assert st['tooltip'] == '', st['tooltip']
    _check(case, st)


def _point(p):
    """The Elements page's numbers of one point (MainWindow.mcaElementsPoint), the fit objects left out, each
    element's series as its digest."""
    if p is None:
        return None
    return dict(series={e: _digest(s) for e, s in p['series'].items()}, combined=p['combined'],
                each={e: {k: v for k, v in g.items() if k != 'result'} for e, g in p['each'].items()})


def _open_elements(w, qapp, tmp_path):
    spec = _elements_spec(tmp_path)
    w.prefs['auto_save'] = False
    w.prefs['save_asks_note'] = False
    w.setPreference('mca_elements', True)
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText(EL_RANGE)
    return w


def _elements_state(w, recorder):
    from lss_core import mcaelements_store
    d = w.mcaElementsData
    assert d is not None
    arr, cols = mcaelements_store.long_rows(d)
    st = _state(w, recorder)
    # the golden holds none of the window's strings (#796): the pile-up correction (its tau and error are held in
    # the recipe) named in the command, written in the script and noticed, and the per-element fits announced
    tau = 'tau %g +- %g us' % (st['lines_fit']['pileup']['tau_us'], st['lines_fit']['pileup']['sigma_tau_us'])
    assert 'pile-up corrected (%s' % tau in st['command'], st['command']
    # the script carries the scans, the window, the FitOptions and the pile-up's tau and error as the recipe holds
    # them (values, not a prefix)
    calls = _calls(st['script'])
    scans, flu = calls['fluorescence']
    assert scans == [[1]] == [sorted(int(n) for n in w.selectedScanNums)], st['script']   # _elements_spec's scan 1
    assert _close(flu['window'], [float(e) / 1000 for e in EL_RANGE.split(':')]), st['script']
    options = _plain(st['lines_fit']['options'])
    opts = calls['FitOptions'][1]
    assert opts == {k: v for k, v in options.items() if k in opts} and set(options) - set(opts) <= {'terms'}, opts
    pile, held = calls['fit_lines'][1]['pileup'], st['lines_fit']['pileup']
    assert sorted(pile) == sorted(held) == ['sigma_tau_us', 'tau_us'], pile
    assert all(_close(pile[k], held[k]) for k in held), (pile, held)
    assert any(m.startswith('Fit lines, pile-up:') and tau in m for m in st['messages']), st['messages']
    assert any('now the 7 elements' in m for m in st['messages']), st['messages']
    assert st['tooltip'] == '', st['tooltip']         # no recommender: the list has no tooltip
    return dict(st, elements=dict(rows=arr, cols=cols, command=w.mcaElementsCommand()), sum_fit=_sum_fit(w, st),
                point=_point(w.mcaElementsPoint(w.selectedMcaScanNums[0])))


def test_elements_fit_lines_unchanged(window, qapp, tmp_path, recorder):
    w = _open_elements(window, qapp, tmp_path)
    recorder.messages.clear()
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    _check('elements', _elements_state(w, recorder))
    _check('elements_check', _check_state(w))


def test_elements_with_a_typed_calibration_unchanged(window, qapp, tmp_path, recorder):
    """The Calib box unticked: every element's spectra on the typed calibration (mcaElementsSeries' other branch,
    moved into fitlines.elements_series), here the file's own scaled by 1.001 so that the branch shows."""
    w = _open_elements(window, qapp, tmp_path)
    cal = (list(w.mcaPar[w.selectedMcaScanNums[0]]['Calib']) + [0.0, 0.0, 0.0])[:3]
    for edit, c in zip((w.ui.mcaCalibConLineEdit, w.ui.mcaCalibLinLineEdit, w.ui.mcaCalibQuaLineEdit), cal):
        edit.setText(repr(float(c) * 1.001))
    w.ui.mcaCalibCheckBox.setChecked(False)
    qapp.processEvents()
    recorder.messages.clear()
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    st = _elements_state(w, recorder)
    # the golden holds no script (#796): the typed calibration reaches the recipe
    flu = _calls(st['script'])['fluorescence'][1]
    assert _close(flu['calibration'], [float(c) * 1.001 for c in cal]), st['script']
    _check('elements_typed', st)


def test_the_recipe_compared_on_its_keys_is_no_loophole():
    """#796's relaxation on a copy of the default golden (no window): a new field of the recipe or of the preset
    inside it passes; a changed recipe value, a recipe key the window no longer gives, a number moved past its
    tolerance and a new key outside the recipe all fail; and the strings are kept only where KEPT says."""
    import copy
    with open(os.path.join(GOLDEN, 'default.json'), encoding='utf-8') as f:
        want = json.load(f)

    def bad_of(edit):
        got = copy.deepcopy(want)
        edit(got)
        bad = []
        _same(got, want, 'default', bad)
        return bad

    def moved(path, factor):
        def edit(g):
            *head, last = path
            for k in head:
                g = g[k]
            g[last] *= factor
        return edit

    # new fields of the recipe and of its preset pass
    assert bad_of(lambda g: g['lines_fit'].update(new_field=1.0)) == []
    assert bad_of(lambda g: g['lines_fit']['preset']['fit'].update(new_row='x')) == []
    # and of the FitOptions, held as a dict of their fields; a changed field fails, a number past RTOL_ARITH
    assert bad_of(lambda g: g['lines_fit']['options'].update(new_option=2)) == []
    assert bad_of(lambda g: g['lines_fit']['options'].update(shape='voigt')) != []
    assert len(bad_of(moved(('lines_fit', 'options', 'x_range', 1), 1 + 1e-6))) == 1
    # a changed value of a key the golden holds fails: a word of the preset, a recipe number by 1e-6 (RTOL_ARITH
    # is 1e-8), the noise measured by 1e-4 (RTOL_FIT is 1e-5), a row's I by 1e-4; within RTOL_FIT the I passes
    assert bad_of(lambda g: g['lines_fit']['preset']['fit'].update(main='each')) == [
        "default.lines_fit.preset.fit.main: 'each' != 'sum'"]
    assert len(bad_of(moved(('lines_fit', 'noise_kev'), 1 + 1e-6))) == 1
    assert len(bad_of(moved(('lines_fit', 'noise_used'), 1 + 1e-4))) == 1
    assert len(bad_of(moved(('rows', 0, 3), 1 + 1e-4))) == 1
    assert bad_of(moved(('rows', 0, 3), 1 + 1e-7)) == []
    assert len(bad_of(moved(('width_err', 0, 0), 1 + 1e-4))) == 1
    # a bool matches a bool alone: True for 1 in the recipe, 1 for True, True for a row's scan number 1
    assert bad_of(lambda g: g['lines_fit'].update(poisson=1)) == ['default.lines_fit.poisson: 1 != True']
    assert bad_of(lambda g: g['lines_fit']['preset']['line']['step'].update(on=1)) != []
    assert bad_of(lambda g: g['rows'][0].__setitem__(0, True)) == ['default.rows[0][0]: True != 1']
    with pytest.raises(AssertionError):                     # a bool for a float
        bad_of(lambda g: g['rows'][0].__setitem__(2, True))
    # a key the golden holds that the window no longer gives fails, in the recipe and in its preset, and so do a
    # list of the preset of another length and a dict of the recipe replaced by a scalar
    for edit in (lambda g: g['lines_fit'].pop('noise_used'), lambda g: g['lines_fit']['preset']['line'].pop('step'),
                 lambda g: g['lines_fit']['preset']['line']['fwhm_bounds_kev'].append(1.0),
                 lambda g: g['lines_fit'].update(preset='x'), lambda g: g['lines_fit']['preset'].update(fit=None),
                 lambda g: g.update(lines_fit=1.0),
                 lambda g: g.update(new_key=1.0), lambda g: g.pop('limits')):  # outside the recipe: exact keys
        with pytest.raises(AssertionError):
            bad_of(edit)
    # the strings: all three in 'default', the messages where a case tests one, none in the other window goldens;
    # a golden outside WINDOW keeps everything
    got = dict(want, messages=['m'])
    assert set(got) - set(_kept('default', got)) == {'messages'}
    assert set(got) - set(_kept('fallback', got)) == {'command', 'script', 'tooltip'}
    assert set(got) - set(_kept('recommended', got)) == set(STRINGS)
    assert _kept('refused', got) == got
