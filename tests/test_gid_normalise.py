"""GID Patch's normalisation of each frame (the owner, 2026-11-29: build "the
photons out per photons in option, and the apply A(n) per frame option ...
make accessible in gui, but for now only warn on mixed settings").
GIDParams.normalise: 'monitor' (the default, as before: no absorber factor),
'absorbers' (× A(n)), 'photons' (× A(n) × M/N). NX school scan 11's frames
are all at absorber 12, so 'absorbers' scales the whole map by A(12) and
'photons' by A(12) times the monitor's counts-to-photons factor."""
import dataclasses

import numpy as np
import pytest

from lss_core import absorbers, flux, gid
from lss_core.experiment import Experiment

SPEC = 'sample_data/NX_school/2026sep/20260923'


@pytest.fixture(scope='module')
def nx11():
    exp = Experiment(SPEC)
    frames, det = exp.gid_frames([11])
    return exp, frames, det, gid.GIDParams.for_detector(np.shape(frames[0].data))


def _map(frames, gp, det):
    """(X, Y, D, E) of the patched map (gid.map_arrays)."""
    a = gid.pinhole_patch(frames, gp)[0] if gp.pinhole else gid.legacy_patch(frames, gp, det)[0]
    return [np.asarray(v, float) for v in gid.map_arrays(a)]


@pytest.mark.parametrize('pinhole, first', [(True, 9), pytest.param(True, None, marks=pytest.mark.slow), (False, None)])
def test_absorbers_and_photons_scale_a_one_setting_map(nx11, pinhole, first):
    """Quick (#439): the pinhole map of the first 9 frames; all of scan 11's frames (106 s on CI, three patches)
    nightly. The scale does not depend on how many frames are patched."""
    exp, frames, det, gp = nx11
    frames = frames[:first]
    gp = dataclasses.replace(gp, pinhole=pinhole)
    assert gp.normalise == 'monitor' and gid.GIDParams().normalise == 'monitor'
    base = _map(frames, gp, det)
    a12 = absorbers.calibrated(10.0).factor(12)
    p = exp.scans[11].parameters
    pf = flux.photon_factor(p['MoncGain'], absorbers.energy_kev(p['Wavelength']), None)[0]
    for norm, k in (('absorbers', a12), ('photons', a12 * pf)):
        m = _map(frames, dataclasses.replace(gp, normalise=norm), det)
        ok = np.isfinite(base[2]) & (base[2] != 0)
        assert ok.sum() > 1000
        assert np.allclose(m[2][ok] / base[2][ok], k, rtol=1e-6), norm           # the intensity
        okE = np.isfinite(base[3]) & (base[3] != 0)
        assert np.allclose(m[3][okE] / base[3][okE], k, rtol=1e-6), norm         # and its error
        assert np.array_equal(m[0], base[0]) and np.array_equal(m[1], base[1])  # the angles do not move
    assert gid.frame_scale(frames[0], 'absorbers')[0] == pytest.approx(a12)
    assert 'per photon' in gid.frame_scale(frames[0], 'photons')[1]


def test_a_mixed_map_warns_only_per_monitor(nx11):
    exp, frames, det, gp = nx11
    mixed = [dataclasses.replace(f, absorber=8) if k % 2 else f for k, f in enumerate(frames)]
    note = gid.absorber_note(mixed, 'monitor')
    assert 'absorber settings 8, 12' in note and 'absorbers out' in note
    assert gid.absorber_note(mixed, 'absorbers') == gid.absorber_note(frames, 'monitor') == ''
    res = exp.gid([11])
    assert not any('absorber settings' in w for w in res.warnings)


def test_refusals(nx11):
    exp, frames, det, gp = nx11
    f30 = dataclasses.replace(frames[0], wavelength=12.39842 / 30.0)      # Cu foils: factor not known
    with pytest.raises(gid.GIDError, match='not known'):
        gid.frame_scale(f30, 'absorbers')
    assert gid.frame_scale(f30, 'absorbers', absfac=2.0)[0] == 2.0 ** 12
    nogain = dataclasses.replace(frames[0], params={k: v for k, v in frames[0].params.items() if k != 'MoncGain'})
    with pytest.raises(gid.GIDError, match='Monc gain'):
        gid.frame_scale(nogain, 'photons')
    with pytest.raises(gid.GIDError):
        gid.frame_scale(frames[0], 'counts')


@pytest.mark.gui
def test_the_worksheet_sets_it_and_the_window_warns_once(window, qapp, recorder, tmp_path):
    import sweep
    window.openSpecFile(fname=SPEC)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, [10, 11])
    sweep._select_images(window, qapp)
    window.gidWorksheetPushButton.click()
    qapp.processEvents()
    d = window.gidWorksheet
    assert d.gidNormaliseComboBox.currentText() == 'per monitor' and d.gidAbsorberLabel.text() == 'not applied'
    d.gidNormaliseComboBox.setCurrentIndex(1)
    assert window.gidParams.normalise == 'absorbers' and d.gidAbsorberLabel.text() == 'applied'
    assert window.gidEffectiveParams().absfac is None            # with "from E": each scan's energy
    d.gidNormaliseComboBox.setCurrentIndex(0)
    frames = window.gidFrames()
    window.pil_AbsNum = dict(window.pil_AbsNum) if isinstance(window.pil_AbsNum, dict) else list(window.pil_AbsNum)
    k = window.selectedPilFramesNums[1]
    window.pil_AbsNum[k] = 8                                     # one frame at another setting
    recorder.messages.clear()
    for _ in range(2):
        window.pilGIDpatchData()
        qapp.processEvents()
    warned = [m for m in recorder.messages if 'absorber settings' in m]
    assert len(warned) == 1 and 'Normalise' in warned[0]
    assert recorder.exceptions == []
