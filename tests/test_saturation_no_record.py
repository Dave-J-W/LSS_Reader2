"""#462: full counters of a PILATUS3 frame whose detector has no record (no flat field in lss_core/data/pilatus).

Before, such a frame got no ``PixelErrors`` at all, so its full counters went into the boxes as valid counts: on
one private beamtime a still series' signal box held a few pixels pinned at Count_cutoff in every frame, and its
points were reduced as if measured. ``pilatus3.saturated_by_cutoff`` finds them from the header alone; the
truth here is ``tests/synthetic/camserver.py``'s (its full counters, ``Frame.full``), on a frame whose header
names a detector without a record.
"""
import numpy as np
import pytest

from lss_core import images, pilatus3
from synthetic import camserver

UNKNOWN = '9-9999'           # a serial with no record


def _frame(seed=7, exposure_s=1.0, bright=True):
    """A camserver frame (the 200K's flat field and table) with a background, a band of rates up to the counter's
    maximum and, when ``bright``, a spot well past it."""
    rng = np.random.default_rng(seed)
    shape = pilatus3.presented(pilatus3.flat_field(pilatus3.parse_header(camserver.header_text(exposure_s)))).shape
    inc = rng.uniform(50, 500, shape)
    cut = camserver.count_cutoff(exposure_s)
    inc[100:140, 40:160] = rng.uniform(0.3, 1.0, (40, 120)) * cut      # high rates, mostly not full
    if bright:
        inc[300:304, 90:96] = 5e7 * exposure_s                          # past the table's maximum: full
    return camserver.detect(inc, exposure_s, rng=rng, poisson=True)


def _unknown(frame):
    """The same frame with a header naming a detector without a record."""
    return pilatus3.parse_header(frame.text.replace(camserver.SERIAL, UNKNOWN))


def test_every_full_counter_is_found_from_the_header_alone():
    fr = _frame()
    h = _unknown(fr)
    assert pilatus3.flat_field(h) is None                      # really no record: the old path gave nothing
    sat = pilatus3.saturated_by_cutoff(fr.stored, h)
    alive = fr.stored >= 0
    assert fr.full[alive].sum() >= 24
    assert np.all(sat[fr.full & alive])                         # every full counter
    assert not np.any(sat[~alive])                              # never a masked pixel


def test_it_agrees_with_the_flat_field_rule_where_the_flat_field_is_known():
    """With the record, ``pixel_uncertainty`` marks c >= Count_cutoff - 2. Without it, every pixel it marks is
    marked, and the extra ones are the coincidences the docstring names: a small share of those past 0.4 x
    Count_cutoff, none below."""
    fr = _frame()
    known = pilatus3.pixel_uncertainty(fr.stored.astype(float), fr.header, exact=False).saturated
    sat = pilatus3.saturated_by_cutoff(fr.stored, _unknown(fr))
    assert np.all(sat[known])
    extra = sat & ~known
    high = (fr.stored >= 0.4 * fr.cutoff) & ~known
    assert not np.any(extra & (fr.stored < 0.4 * fr.cutoff))
    assert extra.sum() <= 0.02 * high.sum()


def test_no_header_cutoff_gives_none():
    assert pilatus3.saturated_by_cutoff(np.ones((4, 4)), None) is None
    h = pilatus3.parse_header(camserver.header_text(1.0).replace('# Count_cutoff', '# Count_cut_x'))
    assert pilatus3.saturated_by_cutoff(np.ones((4, 4)), h) is None


@pytest.fixture
def written(tmp_path):
    def write(frame, name):
        path = tmp_path / name
        frame.text = frame.text.replace(camserver.SERIAL, UNKNOWN)
        return camserver.write_frame(path, frame)
    return write


def test_the_detector_flags_them_and_leaves_the_errors_as_before(written, monkeypatch):
    from TwoDDetector import TwoDDetector
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', True)
    fr = _frame()
    path = written(fr, 'bright_00001.tif')
    det = TwoDDetector('Pilatus')
    det.openFile(path)
    pe = det.pixelErrors
    assert pe is not None and pe.form == 'saturation only' and pe.sigma_rate is None
    assert np.array_equal(pe.saturated, pilatus3.saturated_by_cutoff(det.imageData, _unknown(fr)))
    assert np.all(pe.saturated[fr.full & (fr.stored >= 0)])
    good = det.imageData >= 0
    assert np.array_equal(det.errorData[good], np.sqrt(det.imageData[good]))    # sqrt(value), as before


def test_a_frame_without_a_full_counter_is_unchanged(written, monkeypatch):
    from TwoDDetector import TwoDDetector
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', True)
    fr = _frame(bright=False, seed=3)
    fr.stored = np.where(fr.stored >= 0.4 * fr.cutoff, 1000, fr.stored).astype(np.int32)   # nothing near the cutoff
    path = written(fr, 'dim_00001.tif')
    det = TwoDDetector('Pilatus')
    det.openFile(path)
    assert det.pixelErrors is None


def test_the_legacy_preference_keeps_the_old_reading(written, monkeypatch):
    """"PILATUS3 frames: as camserver stored (legacy)" turns the camserver errors off; this with them."""
    from TwoDDetector import TwoDDetector
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)
    path = written(_frame(), 'legacy_00001.tif')
    det = TwoDDetector('Pilatus')
    det.openFile(path)
    assert det.pixelErrors is None


def _strip_record(folder):
    """Every frame of a rendered set rewritten with a header naming a detector without a record."""
    import glob
    import os
    from PIL import Image, TiffImagePlugin
    for path in glob.glob(os.path.join(folder, 'pilatus', '*.tif')):
        with Image.open(path) as im:
            arr = np.array(im)
            text = im.tag_v2[270]
        info = TiffImagePlugin.ImageFileDirectory_v2()
        info[270] = text.replace(camserver.SERIAL, UNKNOWN)
        Image.fromarray(arr).save(path, tiffinfo=info)


def test_reflectivity_leaves_the_point_out_as_for_a_known_detector(tmp_path, monkeypatch):
    """#388's end-to-end check on a set whose detector has no record: the frame with full counters is listed in
    ``saturated`` and left out by default; 'keep' keeps it. Before #462 it was reduced as a measured point."""
    import json
    import os
    from lss_core.experiment import Experiment
    from synthetic import xrr, xrr_images as xi, xrr_scans as xs
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', True)
    plan = xs.chain_plan([(0.015, 0.045, 0.0025), (0.04, 0.12, 0.005)], overlap=3)
    d = xs.measure(xrr.dppc(), plan, seed=4)
    folder = str(tmp_path / 'cam')
    cam = xi.render(d, folder, 'xrr', camserver=True)
    log = json.load(open(cam + '_camserver.json', encoding='utf-8'))
    e = [x for x in log if x['scan'] == sorted(d.scans)[1]][0]
    path = os.path.join(folder, 'pilatus', e['file'])
    f = camserver.detect(images.read_pilatus(path) * 1e3, e['exposure_s'])
    assert f.full.any()
    camserver.write_frame(path, f)
    _strip_record(folder)
    exp = Experiment(cam)
    scans = sorted(d.scans)
    out = exp.reflectivity(scans)
    assert [s[:2] for s in out.saturated] == [(e['scan'], e['point'])] and out.saturated[0][2] > 0
    assert e['point'] not in out.points[e['scan']]
    kept = exp.reflectivity(scans, saturated='keep')
    assert e['point'] in kept.points[e['scan']]
