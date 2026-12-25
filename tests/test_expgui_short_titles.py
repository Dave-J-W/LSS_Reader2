"""Short titles on every figure of the Experiment layout (the owner's standing rule, relayed 2026-12-23: "No long sentence
titles anywhere on a figure"). A figure card's caption, a group box's title, an axes title, a suptitle and an atlas
lane's label are a few words: at most ``expgui.base.TITLE_MAX`` characters, no colon followed by a clause, at most one
comma. What a figure shows in words goes in its tooltip; its state (a band, a background, why no peak) in a note on the
graph (``expgui.base.note_on``)."""
import ast
import glob
import os
import re
import time

import pytest

from expgui import base

pytestmark = pytest.mark.usefixtures('qapp')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
TITLE_CALLS = {'figure_card', 'QGroupBox', 'set_title', 'setTitle', 'suptitle', '_lane_label'}
FORMAT = re.compile(r'%[-#0 +]*\d*(?:\.\d+)?[sdgfeirx]')


def _literal(node):
    """The title a call's first argument spells out: a string, or a '...' % (...) template with each field as 'xx';
    None when it is built some other way (a name, a call), which the window test below reads instead."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod) and isinstance(node.left, ast.Constant) \
            and isinstance(node.left.value, str):
        return FORMAT.sub('xx', node.left.value)
    return None


def test_the_rule_itself():
    for ok in ('Patched curve', 'Join close-up', 'g_l2, g_l3 or absorber ratio', 'Residuals (y − fit)/σ',
               'S# xx pt xx · Det_Th xx°', ''):
        assert base.title_problem(ok) == '', ok
    assert base.title_problem('The ticked curves overlaid, and their ratio to the first') == 'long'
    assert base.title_problem('Burn: the peak') == 'colon and a clause'
    assert base.title_problem('a, b, c') == 'commas'


def test_no_title_in_the_code_is_a_sentence():
    files = sorted(glob.glob(os.path.join(ROOT, 'expgui', '*.py'))) + [os.path.join(ROOT, 'atlasplot.py')]
    bad = []
    for path in files:
        tree = ast.parse(open(path, encoding='utf-8').read())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not node.args:
                continue
            f = node.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, 'id', None)
            if name not in TITLE_CALLS:
                continue
            text = _literal(node.args[0])
            if text is not None and base.title_problem(text):
                bad.append('%s:%d %s (%s)' % (os.path.basename(path), node.lineno, text, base.title_problem(text)))
    assert bad == [], '\n'.join(bad)


def _settle(qapp, w, t=60):
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        base.wait_workers(200)
        qapp.processEvents()
        if not getattr(w.refl, 'running', False):
            break
    for _ in range(20):
        qapp.processEvents()


def _titles(page):
    from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
    from PyQt5.QtWidgets import QGroupBox, QLabel
    import atlasplot
    out = []
    for cap in page.findChildren(QLabel):
        par = cap.parentWidget()
        if par is not None and getattr(par, 'caption', None) is cap:
            out.append(('card', cap.text()))
    out += [('group', g.title()) for g in page.findChildren(QGroupBox) if g.title()]
    for can in page.findChildren(FigureCanvasQTAgg):
        fig = can.figure
        if fig._suptitle is not None:
            out.append(('suptitle', fig._suptitle.get_text()))
        for ax in fig.axes:
            out += [('axes', ax.get_title(loc)) for loc in ('center', 'left', 'right') if ax.get_title(loc)]
            out += [('lane', t.get_text()) for t in ax.texts if t.get_gid() == atlasplot.LANE_LABEL]
    return out


@needs_nx
def test_every_page_on_nx_has_short_titles(qapp, recorder, tmp_path):
    """Every page of the window on the public NX file, Reflectivity reduced and patched (S# 6–9) so the atlas lanes,
    the patched curve and the close-up are drawn."""
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, NX, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.resize(1920, 1100)
    w.show()
    try:
        _settle(qapp, w)
        w.goto('reflectivity', 'reduce')
        w.choose(('reflectivity', 'reduce'), [6, 7, 8, 9], 'S# 6–9')
        _settle(qapp, w)
        aw = w.pages[('reflectivity', 'reduce')].atlasWidget       # the lanes are Detail's; the View box opens on
        aw.presetCombo.setCurrentIndex(aw.presetCombo.findData('detail'))      # Comparison (m882rf, 2026-12-25)
        bad, kinds = [], set()
        for key, page in w.pages.items():
            w.goto(*key)
            _settle(qapp, w, 10)
            for kind, text in _titles(page):
                kinds.add(kind)
                if base.title_problem(text):
                    bad.append('%s %s: %s (%s)' % ('/'.join(key), kind, text, base.title_problem(text)))
        assert bad == [], '\n'.join(bad)
        assert {'card', 'group', 'lane'} <= kinds, kinds          # the test saw the atlas lanes and the cards
    finally:
        w.close()
    assert recorder.exceptions == []
