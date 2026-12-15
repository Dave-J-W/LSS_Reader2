"""The beam energy where a file's #Energy and its scan's wavelength disagree (#658 part 3): the scatter peak decides
(lss_core.fitlines.scatter_seen, beam_of), and the window and the experiment layout use it for the sum's beam and for
the per-element fits' beams. Synthetic spectra only; the private real files are in test_private_mca_formats.py."""
import os

import numpy as np
import pytest

import synth
import sweep
from synthetic import mca_elements as me
from lss_core import fitlines
from lss_core import mcaelements as E
from lss_core.absorbers import energy_kev

GAIN_EV = 10.0


def _wl(kev):
    """The wavelength (Å) of ``kev``."""
    return energy_kev(1.0) / kev


def _counts(beam=10.0, lines=(), area=2000.0, n=2048, seed=0):
    """A spectrum on an eV calibration (0, GAIN_EV, 0) counted from channel 1: a flat background of 2 counts per
    channel, the scatter peak at ``beam`` keV (FWHM 0.2 keV, ``area`` counts) with a broader Compton peak 0.2 keV below
    it, and ``lines`` (keV) of 1500 counts each. ``beam`` None: no beam (a source alone)."""
    x = (np.arange(n) + 1) * GAIN_EV / 1000.0

    def g(c, a, fwhm=0.2):
        s = fwhm / 2.3548
        return a * GAIN_EV / 1000.0 / (s * np.sqrt(2 * np.pi)) * np.exp(-0.5 * ((x - c) / s) ** 2)
    mu = np.full(n, 2.0)
    if beam is not None:
        mu += g(beam, area) + g(beam - 0.2, 1.5 * area, 0.35)
    for c in lines:
        mu += g(c, 1500.0)
    return np.random.default_rng(seed).poisson(mu).astype(float)


def _parts(**kw):
    return [(_counts(**kw), (0.0, GAIN_EV, 0.0), 1)]


def _never():
    raise AssertionError('the spectrum was looked at where it need not be')


def test_the_scatter_peak_is_seen_at_the_beam_and_nowhere_else():
    p = _parts()
    assert fitlines.scatter_seen(p, 10.0)
    assert not fitlines.scatter_seen(p, 13.0)                 # the background only
    assert not fitlines.scatter_seen(p, 9.6)                    # on the Compton peak's low side: more above it
    assert not fitlines.scatter_seen(p, 30.0)                   # beyond the spectrum's last channel
    assert not fitlines.scatter_seen(p, 7.0)
    assert fitlines.scatter_seen(_parts(lines=(7.0,)), 7.0)  # a line with nothing above looks the same
    assert not fitlines.scatter_seen([(p[0][0], (0.0, 1.0, 0.0), 1)], 10.0)     # the channel axis: no keV at all
    assert not fitlines.scatter_seen(_parts(area=10.0), 10.0)  # too few counts in the window to say
    assert not fitlines.scatter_seen([], 10.0)


def test_the_elements_windows_are_taken_on_each_element_s_axis_and_added():
    """Two elements whose gains differ: each element's window is on its own axis, the counts added."""
    a = _counts(seed=1)
    x = (np.arange(a.size) + 1) * GAIN_EV / 1000.0
    b = np.interp(x * 1.05, x, _counts(seed=2))                 # the same spectrum on a 5 % larger gain
    parts = [(a, (0.0, GAIN_EV, 0.0), 1), (b, (0.0, GAIN_EV * 1.05, 0.0), 1)]
    assert fitlines.scatter_seen(parts, 10.0) and not fitlines.scatter_seen(parts, 13.0)


def test_a_stale_energy_gives_way_to_the_wavelength_where_the_scatter_peak_is():
    kev, how = fitlines.beam_of(13.0, _wl(10.0), _parts())
    assert how == 'scatter' and kev == pytest.approx(10.0)
    kev, how = fitlines.beam_of(7.0, _wl(10.0), _parts(lines=(7.0,)))      # both seen: the higher
    assert how == 'scatter' and kev == pytest.approx(10.0)
    kev, how = fitlines.beam_of(10.0, _wl(7.0), _parts(lines=(7.0,)))      # the stale one is the wavelength
    assert (kev, how) == (10.0, 'energy')
    assert fitlines.beam_of(13.0, _wl(10.0), lambda: _parts()) == fitlines.beam_of(13.0, _wl(10.0), _parts())


def test_the_energy_is_kept_where_nothing_can_be_checked():
    assert fitlines.beam_of(10.0, _wl(10.02), _never) == (10.0, 'energy')      # they agree: nothing looked at
    assert fitlines.beam_of(13.0, _wl(10.0)) == (13.0, 'energy')           # no spectrum: as before #658
    assert fitlines.beam_of(30.0, _wl(16.0), _parts(beam=None, lines=(5.0, 5.5))) == (30.0, 'neither')
    assert fitlines.beam_of(10.0, None, _never) == (10.0, 'energy')
    assert fitlines.beam_of(0.0, _wl(10.0), _never)[1] == 'wavelength'
    assert fitlines.beam_of(float('nan'), _wl(10.0), _never)[0] == pytest.approx(10.0)
    assert fitlines.beam_of(None, None) == (None, '')


def test_an_energy_scan_keeps_its_moving_energy():
    """An energy scan's #Energy follows the beam, and its wavelength is the energy before the scan. The two windows
    overlap one peak when they are this close, so only the moving #Energy tells them apart."""
    p = _parts(beam=9.10)
    assert fitlines.scatter_seen(p, 9.10) and fitlines.scatter_seen(p, 9.25)
    assert fitlines.beam_of(9.10, _wl(9.25), _never, moving=True) == (9.10, 'energy')
    assert fitlines.energy_moves([9.10, 9.102, 9.104])
    assert not fitlines.energy_moves([30.0, 30.0]) and not fitlines.energy_moves([10.0, 10.0005])
    assert not fitlines.energy_moves([None, 0, float('nan'), 'x']) and not fitlines.energy_moves([])


def test_the_sum_s_beam_says_where_it_came_from():
    kev, words = fitlines.beam_energy([13.0, 13.0], [(5, _wl(10.0)), (5, _wl(10.0))],
                                      lambda k: _parts(), [False, False])
    assert kev == pytest.approx(10.0)
    assert words == ('from the wavelength of scan 5: the scatter peak is there, not at the #Energy of the first '
                     'selected spectrum (13 keV)')
    kev, words = fitlines.beam_energy([30.0], [(7, _wl(16.0))], lambda k: _parts(beam=None, lines=(5.0,)))
    assert kev == 30.0 and words.startswith('#Energy of the first selected spectrum (scan 7') and 'neither' in words
    seen = []
    kev, words = fitlines.beam_energy([None, 9.10, 9.11], [(1, None), (2, _wl(9.25)), (2, _wl(9.25))],
                                      lambda k: seen.append(k) or _parts(beam=9.10), [False, True, True])
    assert (kev, seen) == (9.10, []) and words.startswith('#Energy of the first selected spectrum, the selection')
    assert fitlines.beam_energy([13.0], [(5, _wl(10.0))]) == (13.0, '#Energy of the first selected spectrum')


def test_pars_beams_with_the_wavelengths_and_counts():
    stale = dict(Energy=13.0, Calib=(0.0, GAIN_EV, 0.0))
    pars = [dict(stale), dict(stale), dict(Energy=9.10, Calib=stale['Calib']), dict(Energy=9.11, Calib=stale['Calib']),
            dict(Energy=0, Calib=stale['Calib'])]
    data = [dict(Vortex=_counts()), dict(Vortex=_counts(seed=1)), dict(Vortex=_counts(beam=9.10)),
            dict(Vortex=_counts(beam=9.11)), dict(Vortex=_counts())]
    wl = [_wl(10.0), _wl(10.0), _wl(9.25), _wl(9.25), _wl(10.0)]
    got = fitlines.pars_beams(pars, wl, data, [1, 1, 2, 2, 3])
    np.testing.assert_allclose(got, [10.0, 10.0, 9.10, 9.11, 10.0])
    np.testing.assert_allclose(fitlines.pars_beams(pars)[:4], [13.0, 13.0, 9.10, 9.11])   # as before


def _stale_file(root, name='b', energy=13.0):
    """A seven-element scan whose MCA file writes a stale #Energy: its spectra's scatter peak sits at about 10 keV
    (channel 500 at 0.02 keV per channel), as does the SPEC file's wavelength (synth.WAVELENGTH)."""
    root = os.fspath(root)
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    rows = np.column_stack([np.zeros(3), np.zeros(3), 0.01 + 0.005 * np.arange(3), np.ones(3), np.full(3, 1e5),
                            np.zeros(3)])
    text = synth.spec_scan(1, name, ['H', 'K', 'L', 'Seconds', 'Monc', 'Vortex'], rows,
                           command='hklscan 0 0 0 0 0.01 0.02 2 1', image=False)
    head, body = text.split('\n', 1)
    spec = synth.write_spec(os.path.join(root, name), [head + '\n#V vortex data:./vortex/%s_1_mca\n' % name + body])
    me.write_mca_elements(os.path.join(root, 'vortex', '%s_1_mca' % name), npts=3, calib_lins=[0.02] * 7,
                          energy=energy, name=name)
    return spec, os.path.join(root, 'vortex', '%s_1_mca' % name)


def test_elements_beams_with_the_wavelengths(tmp_path):
    _spec, mca = _stale_file(tmp_path)
    es = E.read(mca)
    ents = [(es, p) for p in range(3)]
    w10 = energy_kev(synth.WAVELENGTH)
    assert fitlines.elements_beams(ents) == [13.0] * 3                      # as before
    np.testing.assert_allclose(fitlines.elements_beams(ents, [synth.WAVELENGTH] * 3), [w10] * 3)
    assert fitlines.elements_beams(ents, [None] * 3) == [13.0] * 3
    _spec, mca = _stale_file(tmp_path / 'fresh', energy=10.0)
    es = E.read(mca)
    assert fitlines.elements_beams([(es, 0)], [synth.WAVELENGTH]) == [10.0]   # they agree: the file's


def test_the_window_takes_the_wavelength_where_the_file_s_energy_is_stale(window, qapp, recorder, tmp_path,
                                                                          monkeypatch):
    """The window's sum beam (line markers, the run's width) and its per-element fits' beams, with a stale #Energy:
    each fails without #658's wiring (the file's 13.0 keV)."""
    seen = []
    real = fitlines.elements_options

    def spy(plan, dt, beams=None):
        seen.append(beams)
        return real(plan, dt, beams)
    monkeypatch.setattr(fitlines, 'elements_options', spy)
    spec, _mca = _stale_file(tmp_path)
    w = window
    w.prefs['auto_save'] = False
    w.prefs['save_asks_note'] = False
    w.setPreference('mca_elements', True)
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w10 = energy_kev(synth.WAVELENGTH)
    kev, words = w.mcaBeamEnergy()
    assert kev == pytest.approx(w10) and 'the scatter peak is there' in words
    w.ui.mcaRanLineEdit.setText('9000:11000')
    w.mcaFitLines()
    qapp.processEvents()
    assert seen and np.allclose(seen[-1], w10)
    assert recorder.exceptions == []


def test_the_layout_takes_the_wavelength_where_the_file_s_energy_is_stale(qapp, recorder, tmp_path, monkeypatch):
    """The experiment layout's sum beam and per-element beams, as the window's."""
    from test_expgui_fluo import _reduce_page, _window
    seen = []
    real = fitlines.run_elements

    def spy(spectra, data, options, both, progress=None):
        seen.append(options)
        return real(spectra, data, options, both, progress)
    monkeypatch.setattr(fitlines, 'run_elements', spy)
    spec, _mca = _stale_file(tmp_path / 'layout')
    w10 = energy_kev(synth.WAVELENGTH)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        _reduce_page(qapp, w, m, sorted(m.exp.scans), '9000:11000')
        r = m.result
        assert r.beam[0] == pytest.approx(w10) and 'the scatter peak is there' in r.beam[1]
        np.testing.assert_allclose(r.beams, [w10] * 3)
    finally:
        w.close()
    assert seen and np.allclose(seen[0]['beams'], w10)
    assert recorder.exceptions == []
