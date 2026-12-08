"""The window's Ref Patch and ``Experiment.reflectivity`` walk the frames in two loops, each calling
``reflectivity.frame_row`` (2026-12-07: kept apart on purpose, the window's loop works on what it holds). So every
per-frame flag is collected twice. This test holds them together. On two synthetic sets that trip every flag, the
window lists the same frames as scripts do for:

- the full counters (#388);
- a signal box on a PILATUS3 chip boundary (#391);
- a signal box largely in the 1M's gaps (#463);
- a band along the 1M's row (#506).

A flag added to one loop and not the other fails here. Add the next flag to ``FLAGS``."""
import json
import os

import pytest

import sweep

pytestmark = pytest.mark.gui

# (the window's list, the result's list, how one entry is compared)
FLAGS = [
    ('refSaturated', 'saturated', lambda e: tuple(e)),
    ('refChipBoundary', 'chip_boundary', lambda e: tuple(e)),
    ('refMaskedBoxes', 'masked_boxes', lambda e: (e[0], e[1], round(float(e[2]), 12))),
    ('refRowBand', 'row_band', lambda e: (e[0], e[1], round(float(e[2]), 12), round(float(e[3]), 12))),
]


def _camserver_set(root):
    """A PILATUS3 reflectivity set as camserver writes it, its second scan's first frame at 1000 x the flux (full
    counters); its spot sits on a chip boundary (as test_synthetic_camserver's)."""
    from lss_core import images
    from synthetic import camserver as cs, xrr, xrr_images as xi, xrr_scans as xs
    plan = xs.chain_plan([(0.015, 0.045, 0.0025), (0.04, 0.12, 0.005)], overlap=3)
    d = xs.measure(xrr.dppc(), plan, seed=4)
    cam = xi.render(d, root, 'xrr', camserver=True)
    log = json.load(open(cam + '_camserver.json', encoding='utf-8'))
    e = [x for x in log if x['scan'] == sorted(d.scans)[1]][0]
    path = os.path.join(str(root), 'pilatus', e['file'])
    cs.write_frame(path, cs.detect(images.read_pilatus(path) * 1e3, e['exposure_s']))
    return cam, sorted(d.scans)


def _one_m_set(root):
    """A followed 1M scan with a band along the row, its beam 4 px from a module gap: some boxes lose a quarter of
    their pixels to it (#463), and the band is half the box on the later frames (#506)."""
    from synthetic import pilatus1m as p1m
    from test_row_band import BAND, QUIET
    spec, _ = p1m.make_run(str(root), kinds=('following',), seed=5, band=BAND, beam=(497, 500), **QUIET)
    return spec, [1]


@pytest.mark.parametrize('make', [_camserver_set, _one_m_set])
def test_the_window_flags_the_frames_scripts_flag(window, qapp, recorder, tmp_path, make):
    from lss_core.experiment import Experiment
    spec, scans = make(tmp_path / 'data')
    w = window
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path / 'out')
    w.prefs['auto_save'] = False
    qapp.processEvents()
    sweep._select_scans(w, qapp, [w.scanRow(s) for s in scans])
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    res = Experiment(spec).reflectivity(scans, errors=w.errorModel, rrf=False,
                                        saturated='keep' if w.prefs.get('ref_keep_saturated', False) else 'exclude')
    tripped = []
    for mine, theirs, key in FLAGS:
        a = sorted(key(e) for e in getattr(w, mine))
        b = sorted(key(e) for e in getattr(res, theirs))
        assert a == b, (mine, a[:4], b[:4])
        if a:
            tripped.append(theirs)
    # what each set is for: it must trip its flags, or the test proves nothing
    want = {'_camserver_set': {'saturated', 'chip_boundary'}, '_one_m_set': {'masked_boxes', 'row_band'}}[make.__name__]
    assert want <= set(tripped), tripped

