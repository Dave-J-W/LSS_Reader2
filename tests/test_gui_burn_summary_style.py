"""#432 (the owner, 2026-12-03): on the Burn test tab each quantity's caption is a larger header in its colour, with
its judgement ("stable", "changing") set apart under it in bold italic; the colours are less saturated than pure
RGB and the same in the panel and in the caption. The plain summary (tooltips, scripts) is unchanged."""
import matplotlib.colors as mcolors
import pytest

from lss_core import burn as burnmod
from test_gui_gid_burn_tabs import _open

pytestmark = pytest.mark.gui


def test_headers_verdicts_and_one_colour_per_quantity(window, qapp, recorder, tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_GID_AUTO_BURN', '1')      # the burn test that showing the burn starts (#431)
    w = window
    _open(w, qapp, tmp_path)
    for _ in range(5):
        qapp.processEvents()
    res = w.burnResult
    fig = w.uipdburn.burnTrendPlotWidget.canvas.fig
    texts = [t for ax in fig.axes for t in ax.texts if t.get_gid() == burnmod.SUMMARY_GID]
    assert texts
    by = {t.get_text(): t for t in texts}
    body = max(t.get_fontsize() for t in texts if t.get_family()[0] == 'monospace')
    for q, c in res.trends.items():
        head = by[burnmod.LABELS[q]]
        assert head.get_fontweight() == 'bold' and head.get_fontsize() > body
        assert mcolors.same_color(head.get_color(), burnmod.COLOURS[q])
        # #961: the intensity's label says what its values were divided by (burn.ylabel, from the provenance), no
        # longer UNITS' '/ Monc'; a long label is wrapped, so the words are compared
        panel = next(ax for ax in fig.axes if ax.get_ylabel().split() == burnmod.ylabel(res, q).split())
        assert mcolors.same_color(panel.yaxis.label.get_color(), burnmod.COLOURS[q])     # the panel's colour too
        if c.stable is not None:
            i = texts.index(head)
            verdict = texts[i + 1]
            assert verdict.get_text() == ('stable' if c.stable else 'changing')
            assert verdict.get_fontstyle() == 'italic' and verdict.get_fontweight() == 'bold'
    for colour in burnmod.COLOURS.values():                  # less saturated than pure RGB
        h, s, v = mcolors.rgb_to_hsv(mcolors.to_rgb(colour))
        assert s < 0.7
    assert burnmod.summary_text(res).startswith(burnmod.LABELS[next(iter(res.trends))])   # the plain text as before
    assert recorder.exceptions == []
