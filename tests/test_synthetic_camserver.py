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
