"""The Plot options dialog on a pyqtgraph plot (#475): a views.spectra.SpectraPanel answers for its texts, view
and curves itself; matplotlib's editor (Axes and curves...) lists only matplotlib plots. Synthetic data only."""
import pytest

import spectrapix as sx
from plotoptions import PlotOptionsDialog
from views import spectra as S

pytestmark = pytest.mark.gui


def test_the_dialog_reads_a_spectra_panel(qapp, recorder):
    p = S.SpectraPanel(plot_key='mcaPlotMplWidget')
    host = sx.host(qapp, p, size=(900, 500))
    p.show_plot(dict(spectra=sx.spectra(2, channels=256), title='Fluorescence Spectrum', xlabel='Energy (eV)',
                     ylabel='Intensity'))
    saved = {}
    d = PlotOptionsDialog(None, lambda key: dict(saved), lambda key, opts: saved.update(opts),
                          plots_for=lambda key: [(p.plot_id(), 'Plot 1: Intensity', p)])
    d.target('mcaTab', 'MCA', 10.0)
    assert d.plotCombo.currentData() == 'mcaPlotMplWidget:0'
    texts = {k: d.labelEdits[k].placeholderText() for k in ('title', 'x', 'y')}
    assert texts == dict(title='Fluorescence Spectrum', x='Energy (eV)', y='Intensity')      # drawn_texts
    assert [d.curveList.item(i).text() for i in range(d.curveList.count())] == ['1: 1 Qz=0.0000', '2: 2 Qz=0.0100']
    p.user_zoom(((100.0, 900.0), (0.0, 50.0)), 'box')
    d.use_view()                                                                 # view_range, in data units
    assert [d.rangeFields['x'][i].text() for i in (1, 2)] == ['100', '900']
    assert [d.rangeFields['y'][i].text() for i in (1, 2)] == ['0', '50']
    d._fill_axes_menu()
    (only,) = d.axesMenu.actions()
    assert only.text() == '(no matplotlib plot on this tab)' and not only.isEnabled()
    d.close()
    host.close()
    assert recorder.exceptions == []
