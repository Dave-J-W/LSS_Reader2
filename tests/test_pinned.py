"""From file or pinned (LSS_Reader2 #738, task A1c of the Fit setup plan): the presets' filed rows store a mode,
built-ins keep them on the file, and a pinned value that does not fit the file is flagged (lss_core.fitcore.pinned)."""
from lss_core.fitcore import peaks, pinned
from lss_core.fitcore import presets as P

ROW = {o.path: o for o in P.OPTIONS}
FACTS = pinned.FileFacts(families=('Cu K', 'Nd L'), elements_present=(1, 2, 3, 4, 5, 6, 7),
                         calibration=(0.0, 10.0, 0.0), detector_id='xsp3-7',
                         spectrum_kev=(0.0, 20.0), suggested={'strip.elements': None,
                         'strip.calibration': (0.0, 10.0, 0.0), 'window.range_kev': (7.6, 8.4)})


def test_file_mode_takes_the_suggestion():
    assert pinned.resolve(ROW['window.range_kev'], {'mode': 'file'}, FACTS) == (7.6, 8.4)
    assert pinned.resolve(ROW['window.range_kev'], {'mode': 'file'}, None) is None     # the window's own


def test_pinned_mode_takes_the_value():
    assert pinned.resolve(ROW['window.range_kev'], {'mode': 'pinned', 'value': (5.0, 5.6)}, FACTS) == (5.0, 5.6)


def test_pinned_element_absent_from_this_detector_is_a_misfit():
    why = pinned.misfit(ROW['strip.elements'], {'mode': 'pinned', 'value': '4,9'}, FACTS)
    assert why and '9' in why
    assert pinned.misfit(ROW['strip.elements'], {'mode': 'pinned', 'value': '4,7'}, FACTS) is None


def test_pinned_range_outside_the_spectrum_is_a_misfit():
    assert pinned.misfit(ROW['window.range_kev'], {'mode': 'pinned', 'value': (25.0, 26.0)}, FACTS)
    assert pinned.misfit(ROW['peaks.centres_kev'], {'mode': 'pinned', 'value': '8.047, 30'}, FACTS)
    assert pinned.misfit(ROW['window.range_kev'], {'mode': 'pinned', 'value': (7.0, 9.0)}, FACTS) is None


def test_pinned_calibration_of_another_detector_is_a_misfit():
    other = FACTS._replace(detector_id='vortex-1')
    stored = {'mode': 'pinned', 'value': (0.0, 10.0, 0.0), 'detector_id': 'xsp3-7'}
    assert pinned.misfit(ROW['strip.calibration'], stored, other)
    assert pinned.misfit(ROW['strip.calibration'], stored, FACTS) is None


def test_file_mode_is_never_a_misfit():
    for o in P.OPTIONS:
        if o.filed:
            assert pinned.misfit(o, pinned.FILE, FACTS) is None, o.path


def test_built_ins_keep_every_filed_row_on_file():
    for p in P.BUILT_IN:
        for o in P.OPTIONS:
            if o.filed:
                assert P._leaf(p, o.path) == {'mode': 'file'}, (p['meta']['id'], o.path)


def test_validate_reads_both_forms_and_a_plain_value():
    p = P.built_in('gauss')
    P.set_path(p, 'window.range_kev', {'mode': 'pinned', 'value': [8.4, 7.6]})
    P.set_path(p, 'peaks.centres_kev', '8.047')                       # plain: pinned
    P.set_path(p, 'strip.calibration', {'mode': 'pinned', 'value': '0, 10, 0', 'detector_id': 'xsp3-7'})
    P.set_path(p, 'strip.elements', None)                             # plain None: from file
    out, words = P.validate(p)
    assert out['window']['range_kev'] == {'mode': 'pinned', 'value': [7.6, 8.4]}
    assert out['peaks']['centres_kev'] == {'mode': 'pinned', 'value': '8.047'}
    assert out['strip']['calibration'] == {'mode': 'pinned', 'value': '0, 10, 0', 'detector_id': 'xsp3-7'}
    assert out['strip']['elements'] == {'mode': 'file'}
    assert any('window.range_kev sorted' in w for w in words)
    P.set_path(p, 'window.range_kev', {'mode': 'sideways'})
    out, words = P.validate(p)
    assert out['window']['range_kev'] == {'mode': 'file'} and any('window.range_kev' in w for w in words)


def test_to_options_resolves_filed_rows_with_the_file_facts():
    p = P.built_in('gauss')
    base = peaks.FitOptions(x_range=(1.0, 2.0))
    assert P.to_options(p, line_options=base).sum['options'].x_range == (1.0, 2.0)       # no facts: the window's
    assert P.to_options(p, line_options=base, file_facts=FACTS).sum['options'].x_range == (7.6, 8.4)
    P.set_path(p, 'window.range_kev', pinned.pinned([5.0, 5.6]))
    po = P.to_options(p, line_options=base, file_facts=FACTS)
    assert po.sum['options'].x_range == (5.0, 5.6)
    P.set_path(p, 'strip.elements', pinned.pinned('4,9'))
    po = P.to_options(p, file_facts=FACTS)
    assert po.window['strip.elements'] == '4,9' and any('no element 9' in w for w in po.words)


def test_example_other_value_of_a_filed_row_is_pinned():
    for o in P.OPTIONS:
        if o.filed:
            v = P.example_other_value(o)
            assert pinned.mode(v) == 'pinned' and v != o.default, o.path
