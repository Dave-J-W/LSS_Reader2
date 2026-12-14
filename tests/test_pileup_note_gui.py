"""#656: the high-rate note in both windows. A busy synthetic seven-element scan (about 0.2 to 0.3 Mcps per element)
shows the core's note (lss_core.pileup.note_for_spectra: the same text, its why in the tooltip); a quiet one (about
0.01 Mcps) shows none. No statistic is computed in the GUI: the tests compare with the core's own note."""
import os

import numpy as np

import sweep
import synth
from synthetic import mca_elements as me
from lss_core import mcaelements, pileup


def _spec(root, scale, name='m', npts=3):
    """A one-scan SPEC file with a seven-element MCA file beside it, its counts times ``scale``."""
    root = os.fspath(root)
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    rows = np.column_stack([np.zeros(npts), np.zeros(npts), 0.01 + 0.005 * np.arange(npts), np.ones(npts),
                            np.full(npts, 1e5), np.zeros(npts)])
    text = synth.spec_scan(1, name, ['H', 'K', 'L', 'Seconds', 'Monc', 'Vortex'], rows,
                           command='hklscan 0 0 0 0 0.01 0.02 2 1', image=False)
    head, body = text.split('\n', 1)
    spec = synth.write_spec(os.path.join(root, name), [head + '\n#V vortex data:./vortex/%s_1_mca\n' % name + body])
    mca = os.path.join(root, 'vortex', '%s_1_mca' % name)
    me.write_mca_elements(mca, npts=npts, share=[1.0, 0.9, 1.1, 1.3, 0.8, 1.0, 0.7], name=name, scale=scale)
    return spec, mca


def test_the_synthetic_scans_straddle_the_note_s_rate(tmp_path):
    _s, busy = _spec(tmp_path / 'busy', 30.0)
    _s, quiet = _spec(tmp_path / 'quiet', 1.0)
    note = pileup.note_for_spectra(mcaelements.read(busy))
    assert note is not None and 0.15e6 < note.rate_cps < 0.4e6 and note.same_detector
    assert note.text.startswith('Pile-up:') and 'Why:' in note.tooltip
    assert pileup.note_for_spectra(mcaelements.read(quiet)) is None


def _open(w, qapp, spec, tmp_path):
    w.prefs['auto_save'] = False
    w.prefs['save_asks_note'] = False
    w.setPreference('mca_elements', True)
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    qapp.processEvents()
    return w


def test_the_main_window_shows_the_note_on_a_busy_scan(window, qapp, tmp_path, recorder):
    spec, mca = _spec(tmp_path / 'busy', 30.0)
    w = _open(window, qapp, spec, tmp_path)
    want = pileup.note_for_spectra(mcaelements.read(mca))
    lab = w.mcaPileupLabel
    assert not lab.isHidden() and lab.text() == want.text and lab.toolTip() == want.tooltip
    n = sum(1 for _s, t, text in w.messages if t == 'Pile-up' and text == want.text)
    assert n == 1                                                # once in the Messages pane
    w.mcaRebuildSpectra()                                        # the same scans again: said once, still on show
    qapp.processEvents()
    assert sum(1 for _s, t, _x in w.messages if t == 'Pile-up') == n and not lab.isHidden()
    w.setMcaElementsChosen([1])                                  # the elements in use: the core's note for them
    qapp.processEvents()
    one = pileup.note_for_spectra(mcaelements.read(mca), elements=[1])
    assert lab.text() == one.text
    assert recorder.exceptions == []


def test_the_main_window_shows_no_note_on_a_quiet_scan(window, qapp, tmp_path, recorder):
    spec, _mca = _spec(tmp_path / 'quiet', 1.0)
    w = _open(window, qapp, spec, tmp_path)
    assert w.mcaPileupLabel.isHidden() and w.mcaPileupNote is None
    assert not any(t == 'Pile-up' for _s, t, _x in w.messages)
    assert recorder.exceptions == []


def _layout_result(qapp, spec, tmp_path):
    from test_expgui_fluo import _reduce_page, _window
    w = _window(qapp, spec, str(tmp_path / 'out'))
    m = w.models['fluorescence']
    page = _reduce_page(qapp, w, m, sorted(m.exp.scans), '4600:5400')
    return w, m, page


def test_the_layout_shows_the_note_on_a_busy_scan(qapp, recorder, tmp_path):
    spec, mca = _spec(tmp_path / 'busy', 30.0)
    want = pileup.note_for_spectra(mcaelements.read(mca))
    w, m, page = _layout_result(qapp, spec, tmp_path)
    try:
        r = m.result
        assert r.pileup_note is not None and r.pileup_note.text == want.text
        assert (want.text, 'warning') in r.notices
        items = [page.notices.item(k) for k in range(page.notices.count())]
        hit = [it for it in items if it.text() == want.text]
        assert len(hit) == 1 and hit[0].toolTip() == want.tooltip
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_layout_shows_no_note_on_a_quiet_scan(qapp, recorder, tmp_path):
    spec, _mca = _spec(tmp_path / 'quiet', 1.0)
    w, m, page = _layout_result(qapp, spec, tmp_path)
    try:
        assert m.result.pileup_note is None
        assert not any(text.startswith('Pile-up:') for text, _l in m.result.notices)
    finally:
        w.close()
    assert recorder.exceptions == []
