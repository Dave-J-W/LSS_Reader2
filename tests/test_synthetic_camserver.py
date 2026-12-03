"""PILATUS3 frames as camserver writes them (tests/synthetic/camserver.py, #387-#391), read back by the reader.

The generator applies the arithmetic measured on the 200K (S/N 2-0325, 2026-12-02); the reader's side is
``lss_core.pilatus3`` and ``images.read_pilatus``. These tests check that the two agree: the header identifies
the table, the default read (flat field exact) gives back the incident counts, saturation is flagged where
the counter was full, and a whole reflectivity data set written this way reduces to the same curve.
"""
import json
import os

import numpy as np
import pytest

from lss_core import display, images, pilatus3
from lss_core.experiment import Experiment
from synthetic import camserver as cs
from synthetic import xrr
from synthetic import xrr_images as xi
from synthetic import xrr_scans as xs

SHAPE = (487, 195)       # presented


def _beam(peak, background=3.0, row=240, col=97, sigma=(1.0, 2.0)):
    r, c = np.mgrid[0:SHAPE[0], 0:SHAPE[1]]
    return background + peak * np.exp(-0.5 * (((r - row) / sigma[0]) ** 2 + ((c - col) / sigma[1]) ** 2))


@pytest.mark.parametrize('t', [0.5, 1, 2, 3, 6, 10])
def test_header_cutoffs_are_camservers_and_identify_the_table(t):
    measured = {0.5: 1941040, 1: 1340952, 2: 1175641, 3: 1131208, 6: 1088344, 10: 1074509}
    assert abs(cs.count_cutoff(t) - measured[t]) <= 4          # +0.8 to +3.7 counts (MEASURED, 2026-12-02)
    tab = pilatus3.identify_table(pilatus3.parse_header(cs.header_text(t)))
    assert tab.vrf == pytest.approx(cs.VRF, abs=1e-4) and tab.thr_over_e == pytest.approx(0.45)


def test_written_frame_reads_back_with_its_header(tmp_path):
    f = cs.detect(_beam(2e4), 2.0)
    path = cs.write_frame(tmp_path / 'f.tif', f)
    h = pilatus3.read_header(path)
    assert h.count_cutoff == f.cutoff and h.exposure_s == 2.0 and h.serial == cs.SERIAL
    assert np.array_equal(images.read_pilatus(path, exact_flat_field=False), f.stored)
    assert f.stored[376, 152] == pilatus3.MASKED                    # camserver's masked pixel


def test_default_read_gives_back_the_incident_counts(tmp_path):
    inc = np.round(_beam(4e4))                                     # 2e4 cps at the peak: target band
    f = cs.detect(inc, 2.0)
    path = cs.write_frame(tmp_path / 'f.tif', f)
    exact = images.read_pilatus(path)
    alive = f.stored >= 0
    box = np.s_[230:251, 87:108]
    assert np.allclose(exact[alive], inc[alive], atol=3.0)        # per pixel, within the roundings
    assert exact[box].sum() == pytest.approx(inc[box].sum(), rel=2e-4)
    pk = np.unravel_index(np.argmax(inc), inc.shape)
    assert f.counter[pk] < f.detected[pk] * 0.999                  # the counter really lost counts


def test_as_stored_the_low_counts_miss_the_flat_field(tmp_path):
    """A frame of 20 photons a pixel: as stored the pixels read I / FF (camserver's rounding undoes q),
    with the flat field exact they read I. Mean over pixels with FF 0.985-1.013."""
    inc = np.full(SHAPE, 20.0)
    f = cs.detect(inc, 2.0)
    path = cs.write_frame(tmp_path / 'f.tif', f)
    ff = pilatus3.presented(pilatus3.flat_field(f.header))
    sel = (ff > 0.985) & (ff < 1.013) & (f.stored >= 0)
    stored = images.read_pilatus(path, exact_flat_field=False)[sel]
    exact = images.read_pilatus(path)[sel]
    assert np.allclose(stored, np.round(20 / ff[sel]))             # the flat field not applied
    assert abs(exact.mean() / 20 - 1) < abs(stored.mean() / 20 - 1) or abs(exact.mean() / 20 - 1) < 2e-3
    assert np.max(np.abs(exact - 20)) <= 1.02


def test_a_full_counter_is_flagged_and_cued(tmp_path):
    inc = _beam(2 * 3e6)                                           # 3e6 cps peak in 2 s: the counter fills
    f = cs.detect(inc, 2.0)
    q = pilatus3.quantise(pilatus3.presented(pilatus3.flat_field(f.header)))
    assert f.full.any() and np.array_equal(f.stored[f.full], np.floor(q[f.full] * (f.cutoff - 1) + 0.5))
    assert (f.stored[f.full] < f.cutoff).any()                     # where FF < 1: below the cutoff
    path = cs.write_frame(tmp_path / 'f.tif', f)
    v, h = images.read_pilatus(path), pilatus3.read_header(path)
    sat = pilatus3.saturated(v, h)
    assert np.array_equal(sat, f.full)                             # recall 1, nothing else
    _, hard, _ = display.saturation(v, None, header=h)
    assert hard[f.full].all()
    pe = pilatus3.pixel_uncertainty(v, h)
    b = pilatus3.box_uncertainty(pe, (230, 251, 87, 108))
    assert b.lower_bound and np.isnan(b.sigma_stat) and b.value < inc[230:251, 87:108].sum()


def test_uncertainty_sees_the_counter(tmp_path):
    f = cs.detect(np.round(_beam(8e5)), 2.0)                       # 4e5 cps peak: amber band
    path = cs.write_frame(tmp_path / 'f.tif', f)
    pe = pilatus3.pixel_uncertainty(images.read_pilatus(path), pilatus3.read_header(path))
    ok = (f.stored >= 0) & (pilatus3.quantise(pilatus3.presented(pilatus3.flat_field(f.header))) >= 1)
    assert np.allclose(pe.raw[ok], f.counter[ok], atol=1.5)
    b = pilatus3.box_uncertainty(pe, (230, 251, 87, 108))
    assert b.band == 'amber' and b.sigma_rate > 0


def test_poisson_draws_scatter_as_the_sigma_says():
    rng = np.random.default_rng(5)
    inc = np.full(SHAPE, 2e4)                                      # 1e4 cps
    vals = []
    for _ in range(60):
        f = cs.detect(inc, 2.0, rng=rng, poisson=True)
        vals.append(pilatus3.exact_flat_field(f.stored, f.header)[100:110, 50:150])
    spread = np.std(np.array(vals), axis=0, ddof=1)
    pe = pilatus3.pixel_uncertainty(pilatus3.exact_flat_field(f.stored, f.header), f.header, exact=True)
    assert np.median(pe.sigma_stat[100:110, 50:150] / spread) == pytest.approx(1.0, abs=0.08)


def test_a_reflectivity_data_set_written_by_camserver_reduces_to_the_same_curve(tmp_path):
    plan = xs.chain_plan([(0.015, 0.045, 0.0025), (0.04, 0.12, 0.005), (0.10, 0.30, 0.01)], overlap=3)
    d = xs.measure(xrr.dppc(), plan, seed=4)
    plain = xi.render(d, tmp_path / 'plain', 'xrr')
    cam = xi.render(d, tmp_path / 'cam', 'xrr', camserver=True)
    a = Experiment(plain).reflectivity(sorted(d.scans))
    b = Experiment(cam).reflectivity(sorted(d.scans))
    for k in d.per_scan:
        ra, rb = a.per_scan[k], b.per_scan[k]
        assert rb[:, 3] == pytest.approx(ra[:, 3], rel=5e-3)       # the signal box per Monc
    log = json.load(open(cam + '_camserver.json', encoding='utf-8'))
    assert len(log) == sum(len(r.qz) for r in d.scans.values())
    assert {e['band'] for e in log} <= {'green', 'target', 'amber', 'red'}
    assert all(e['count_cutoff'] == cs.count_cutoff(e['exposure_s']) for e in log)
    assert os.path.exists(os.path.join(str(tmp_path / 'cam'), 'pilatus', log[0]['file']))


def _saturate_one_frame(tmp_path):
    """A camserver reflectivity set whose second scan's first frame is rewritten at 1000 x the flux: the
    counters at the spot fill. Returns (SPEC path, scans, (scan, point) of that frame)."""
    plan = xs.chain_plan([(0.015, 0.045, 0.0025), (0.04, 0.12, 0.005)], overlap=3)
    d = xs.measure(xrr.dppc(), plan, seed=4)
    cam = xi.render(d, tmp_path / 'cam', 'xrr', camserver=True)
    log = json.load(open(cam + '_camserver.json', encoding='utf-8'))
    e = [x for x in log if x['scan'] == sorted(d.scans)[1]][0]
    path = os.path.join(str(tmp_path / 'cam'), 'pilatus', e['file'])
    f = cs.detect(images.read_pilatus(path) * 1e3, e['exposure_s'])
    assert f.full.any()
    cs.write_frame(path, f)
    return cam, sorted(d.scans), (e['scan'], e['point'])


def test_a_point_with_a_full_counter_is_flagged_and_left_out_of_the_patch(tmp_path, monkeypatch):
    """#388: a box holding a full counter is a lower bound, so the point is left out before the patch by
    default (saturated='keep' keeps it); either way it is listed. The legacy reading flags nothing."""
    cam, scans, (scan, point) = _saturate_one_frame(tmp_path)
    exp = Experiment(cam)
    out = exp.reflectivity(scans)
    assert [s[:2] for s in out.saturated] == [(scan, point)] and out.saturated[0][2] > 0
    assert out.settings['saturated'] == 'exclude' and point not in out.points[scan]
    kept = exp.reflectivity(scans, saturated='keep')
    assert kept.saturated == out.saturated and point in kept.points[scan]
    assert len(kept.per_scan[scan]) == len(out.per_scan[scan]) + 1
    with pytest.raises(ValueError):
        exp.reflectivity(scans, saturated='drop')
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)
    legacy = exp.reflectivity(scans)
    assert legacy.saturated == [] and point in legacy.points[scan]


def test_the_window_leaves_the_saturated_point_out_with_a_message(tmp_path, window, qapp, recorder):
    import sweep
    cam, scans, (scan, point) = _saturate_one_frame(tmp_path)
    window.openSpecFile(fname=cam)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, [s - 1 for s in scans])
    sweep._select_images(window, qapp)
    window.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    assert [s[:2] for s in window.refSaturated] == [(scan, point)]
    assert (scan, point) in [tuple(sp) for sp in window.refMaskUsed]
    assert any('saturated pixels' in m and 'S%d pt %d' % (scan, point) in m for m in recorder.messages)
    assert not any('masked point' in m for m in recorder.messages)          # not reported as the workbook's


def _tier_frame(tmp_path):
    """50 photons a pixel, with 1e4 at a module-edge pixel (tier 1, column 0) and at an edge-ramp pixel
    (tier 2, column 6) of row 300, written by camserver."""
    inc = np.full(SHAPE, 50.0)
    inc[300, 0] = inc[300, 6] = 1e4
    return cs.write_frame(tmp_path / 'tiers.tif', cs.detect(inc, 2.0))


def test_excluded_tiers_never_enter_a_box(tmp_path, monkeypatch):
    """#391: tiers 0 and 1 are left out of every box, tier 2 out of a background box only; the box is summed
    over its other pixels times n / m. The legacy reading sums every pixel, as before."""
    from TwoDDetector import TwoDDetector
    path = _tier_frame(tmp_path)
    det = TwoDDetector('Pilatus')
    det.openFile(path)
    t = det.pixelTiers
    assert t[300, 0] == 1 and t[300, 6] == 2 and t[376, 152] == 0
    v = det.imageData
    # signal box on the edge, columns 0-6, rows 297-303 (slit 8 -> 7 x 7): tier 1 (columns 0-1) left out,
    # the tier-2 pixel at 1e4 kept
    sig, sigerr = det.sumROI(slit=[8, 8], cen=[3, 300])[:2]
    assert sig == pytest.approx(v[297:304, 2:7].sum() * 49 / 35)
    assert v[300, 6] > 5000 and np.isfinite(sigerr)
    # background boxes beside a signal box at column 20 (bg 2 box widths: columns 5-11 and 29-35): the left
    # one leaves the ramp (columns 5-7, the 1e4 pixel among them) out
    vals = det.sumROI(slit=[8, 8], cen=[20, 300], bg=2, dir='H')
    assert vals[2] == pytest.approx(v[297:304, 8:12].sum() * 49 / 28)
    assert vals[4] == pytest.approx(v[297:304, 29:36].sum())
    # camserver's -2 pixel in a box: left out, never NaN (D11)
    sig2, err2 = det.sumROI(slit=[8, 8], cen=[152, 376])[:2]
    assert np.isfinite(sig2) and np.isfinite(err2) and sig2 == pytest.approx(
        (v[373:380, 149:156].sum() + 2) * 49 / 48)
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)          # legacy: every pixel, as before
    det.openFile(path)
    assert det.pixelTiers is None
    assert det.sumROI(slit=[8, 8], cen=[3, 300])[0] == pytest.approx(det.imageData[297:304, 0:7].sum())


def test_a_signal_box_on_a_chip_boundary_is_reported(tmp_path):
    from TwoDDetector import TwoDDetector
    from lss_core import reflectivity as refl
    path = cs.write_frame(tmp_path / 'f.tif', cs.detect(np.round(_beam(2e4, row=121, col=97)), 2.0))
    det = TwoDDetector('Pilatus')
    det.openFile(path)
    assert det.pixelTiers[121, 97] == 3                             # presented rows 120-122: a chip boundary
    args = (det, det.imageData, det.errorData, 1.0, (97, 121), 0.1, (11, 11), 0.5, 'H', 551.0, False)
    _, on = refl.frame_row(*args)
    assert on['chip_boundary'] is True
    # presented, the boundaries are rows 59-61, 120-122, ..., 425-427 and columns 96-98
    det.openFile(cs.write_frame(tmp_path / 'g.tif', cs.detect(np.round(_beam(2e4, row=150, col=60)), 2.0)))
    _, off = refl.frame_row(det, det.imageData, det.errorData, 1.0, (134, 150), 0.1, (11, 11), 0.5, 'H',
                            551.0, False)                          # SPEC's X is mirrored: column 195 - 134 - 1
    assert off['chip_boundary'] is False and off['centre'] == (60, 150)


def test_beamtime_and_the_tools_writer_offer_it(tmp_path):
    from synthetic import beamtime
    m = beamtime.make_beamtime(tmp_path / 'bt', 'small', 0, kinds=['xrr'], camserver=True)
    d = m.datasets[0]
    assert os.path.exists(os.path.join(m.root, d.spec + '_camserver.json'))
    frame = sorted(n for n in os.listdir(os.path.join(m.root, 'pilatus')) if n.startswith(d.name + '_SCAN-'))[0]
    h = pilatus3.read_header(os.path.join(m.root, 'pilatus', frame))   # kept through the recompression
    assert h is not None and h.count_cutoff == cs.count_cutoff(h.exposure_s)
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
    import synthetic_dataset
    assert synthetic_dataset.main(['--out', str(tmp_path / 'w'), '--kind', 'xrr', '--camserver']) == 0
    assert json.load(open(tmp_path / 'w' / 'truth.json', encoding='utf-8'))['camserver'] is True
    assert os.path.exists(str(tmp_path / 'w' / 'xrr') + '_camserver.json')
