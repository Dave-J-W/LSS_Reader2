"""Every 2-D image of the Experiment layout has the line-cut range (the owner, 2026-12-23, #679: "2d images all should
have a line cut drag select and range text entry that updates along with the drag select"): the shared one
(views.linecut), or, until its cut panel is decided case by case, the band the page already had, which feeds its
cuts and has its own typed fields. A new image drawn in expgui fails here until it is listed."""
import glob
import os
import re

import pytest

pytestmark = pytest.mark.gui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (experiment, stage, the page's attribute path to its image: a matplotlib canvas or an ImagePanel)
SHARED = [
    ('reflectivity', 'raw', 'panel'),
    ('reflectivity', 'reduce', 'atlasWidget.roiImage'),
    ('gid', 'raw', 'canF'),
    ('gisaxs', 'raw', 'canF'),
]
# images whose page already had a dragged band with typed fields, feeding its own cuts (base.band_selector)
OWN_BAND = [
    ('gid', 'reduce', 'canMap', 'the map\'s Qz or Qxy band, typed in its Qz and Qxy fields, feeds the cut and the rod'),
    ('gisaxs', 'reduce', 'canQ', 'the q map\'s band feeds its horizontal and vertical cuts'),
    ('gixos', 'raw', 'canF', 'the mean frame\'s column band feeds the GIOXS profiles'),
]
# where expgui draws a 2-D image (figures.py's are the mock pages' illustrations, no data)
DRAWN = {'gid.py': 2, 'gisaxs.py': 2, 'gixos.py': 1}
IMAGE_CALL = re.compile(r'\.(imshow|pcolormesh)\(')


def _get(obj, path):
    for name in path.split('.'):
        obj = getattr(obj, name)
    return obj


@pytest.fixture
def layout(qapp, tmp_path):
    from expgui import window as W
    w = W.ExperimentWindow(None, None, 'experiment', str(tmp_path))
    yield w
    w.close()


def test_every_image_has_a_line_cut_or_its_own_band(layout, recorder):
    from views.linecut import LineCut
    for exp, stage, path in SHARED:
        target = _get(layout.pages[(exp, stage)], path)
        lc = getattr(target, 'lineCut', None)
        assert isinstance(lc, LineCut), (exp, stage, path)
        assert lc.widget.edit.objectName().endswith('RangeLineEdit') and lc.widget.edit.toolTip()
        assert lc.widget.axisCombo.toolTip()
    for exp, stage, path, why in OWN_BAND:
        page = layout.pages[(exp, stage)]
        _get(page, path)                                       # the image is still there
        assert hasattr(page, 'selector') and why, (exp, stage)
    assert recorder.exceptions == []


def test_a_new_image_in_expgui_must_be_listed():
    counts = {}
    for p in glob.glob(os.path.join(ROOT, 'expgui', '*.py')):
        name = os.path.basename(p)
        if name == 'figures.py':
            continue
        n = len(IMAGE_CALL.findall(open(p, encoding='utf-8').read()))
        if n:
            counts[name] = n
    assert counts == DRAWN, ('a 2-D image was added or removed in expgui: give it base.line_cut (or list its own '
                             'band in OWN_BAND), then update DRAWN: %s' % counts)


def test_the_image_panels_in_the_layout_all_have_one(layout):
    from views.image import ImagePanel
    for page in layout.pages.values():
        for panel in page.findChildren(ImagePanel):
            assert getattr(panel, 'lineCut', None) is not None, panel.objectName()
