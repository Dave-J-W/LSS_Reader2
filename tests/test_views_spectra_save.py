"""The MCA spectra panel's files (views.spectra_save, #475): matplotlib draws the panel's state again, as the canvas
drew it, with what the screen shows now."""
import os

import numpy as np
import pytest

import mplwidget
import spectrapix as sx
from views import spectra as S
from views import spectra_save

pytestmark = pytest.mark.gui


@pytest.fixture
def panel(qapp):
    p = S.SpectraPanel(plot_key='mcaPlotMplWidget')
    w = sx.host(qapp, p, size=(1000, 600))
    yield p
    w.close()
    w.deleteLater()


def _main(fig):
    return [a for a in fig.axes if not getattr(a, '_lss_inset', False)][0]


def test_the_file_draws_what_the_panel_shows(panel, qapp, tmp_path, recorder):
    sp = sx.spectra(3)
    fit = dict(x=np.linspace(7000, 9000, 300), y=np.full(300, 50.0), colour='k', style='--', width=1.6,
               name="reader's fit", legend=True, z=2.5, key=(0, 'reader'))
    panel.plot_options = lambda: dict(font=14, plots={'mcaPlotMplWidget:0': dict(labels={'Intensity': 'Counts'})})
    r = np.random.default_rng(1).normal(size=30)
    panel.show_plot(dict(spectra=sp, fits=[fit], ranges=(5600.0, 7200.0, 400.0), legend=True, legend_loc=2,
                         logy=True, grid=True, title='Fluorescence Spectrum', xlabel='Energy (eV)',
                         ylabel='Intensity', residuals=dict(x=np.linspace(6000, 7000, 30), r=r)), view='home')
    panel.set_markers([dict(energy=8638.9, label='Zn Kα', kind='line', tip='t'),
                       dict(energy=10000.0, label='elastic', kind='elastic', tip='e')])
    qapp.processEvents()
    st = panel.state()
    fig = spectra_save.figure_for(st)
    ax = _main(fig)
    assert tuple(fig.get_size_inches()) == pytest.approx((st['size_px'][0] / 100.0, st['size_px'][1] / 100.0))
    assert (ax.get_xscale(), ax.get_yscale()) == ('linear', 'log')
    assert np.ravel((ax.get_xlim(), ax.get_ylim())) == pytest.approx(np.ravel(st['view']))
    curves = mplwidget.data_curves(ax)
    assert [n for _l, n in curves] == panel.curve_names()
    assert [l.get_color() for l, _n in curves] == [c['colour'] for c in st['spectra'] + st['fits']]
    assert [l.get_linewidth() for l, _n in curves] == [c['width'] for c in st['spectra'] + st['fits']]
    assert [t.get_text() for t in ax.get_legend().get_texts()] == [e['label'] for e in st['legend']['entries']]
    assert ax.get_ylabel() == 'Counts' and ax.xaxis.get_major_ticks()[0].label1.get_size() == 14.0
    strip = [a for a in fig.axes if getattr(a, '_lss_inset', False)]
    assert len(strip) == 1 and strip[0].get_title() == 'Fluorescence Spectrum' and ax.get_title() == ''   # above it
    assert sorted(t.get_text() for t in ax.texts if getattr(t, '_lss_marker', None) is not None) == ['Zn Kα', 'elastic']
    for ext in ('png', 'pdf', 'svg'):
        path = str(tmp_path / ('spectra.' + ext))
        spectra_save.save_spectra(st, path)
        assert os.path.getsize(path) > 1000
    assert recorder.exceptions == []


def test_above_detail_max_the_file_mirrors_the_screen(panel, recorder):
    sp = sx.spectra(60, channels=256)
    panel.show_plot(dict(spectra=sp, legend=True))
    ax = _main(spectra_save.figure_for(panel.state()))
    assert {l.get_marker() for l, _n in mplwidget.data_curves(ax)} == {'None'}
    assert {l.get_linewidth() for l, _n in mplwidget.data_curves(ax)} == {1.44}   # 2 px up to WIDE_MAX (#552)
    assert [t.get_text() for t in ax.get_legend().get_texts()] == [sp[0]['label'], '… 58 more', sp[-1]['label']]
    assert recorder.exceptions == []
