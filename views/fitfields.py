"""The fields of a peak fit's options (lss_core.fitcore.peaks.FitOptions), shared by the line cuts' "Fit peaks"
options (MainWindow.buildCutFitDialog) and the MCA's preset panel (views/mcapresetpanel.py, #636).

``fields`` makes the ten widgets with their objectNames (and the short tooltips of six; the other four get theirs from
the window, CUT_ENTRIES or MCA_ENTRIES); ``show`` puts options in them, the energies
times ``k`` (the MCA tab shows eV or channels, the fit keeps keV); ``read`` reads the typed energies back. An energy
field left as it was shown keeps the stored value exactly, so a round trip through the shown digits never moves it.
"""
from PyQt5.QtWidgets import QCheckBox, QComboBox, QDoubleSpinBox, QLineEdit, QSpinBox

from lss_core.fitcore import peaks

NAMES = ('shape', 'bg', 'npk', 'mpk', 'prom', 'win', 'fw', 'rng', 'cen', 'fix')
LABELS = {'shape': 'Shape', 'bg': 'Background', 'npk': 'Peaks per cut (0 = automatic)', 'mpk': 'At most',
          'prom': 'Sensitivity (sigma)', 'win': 'Window half width (0 = automatic)', 'fw': 'Fixed FWHM (0 = fitted)',
          'rng': 'x range (min:max)', 'cen': 'Centres'}


# The short tooltips of the fields that carry a long explanation, and their Addendum entries (the explanations are
# there). ``fields`` sets none of these four: each window sets its own, the cut-fit dialog's from CUT_ENTRIES and the
# MCA preset panel's from MCA_ENTRIES.
CUT_ENTRIES = {
    'shape': ('The shape of each fitted peak: Gaussian, Lorentzian or pseudo-Voigt.', 'cuts.fit-shape'),
    'bg': ('The polynomial background under the peaks, over each fit window.', 'cuts.fit-background'),
    'prom': ('How many sigma a peak must stand above the running-median background to be found.',
             'cuts.fit-prominence'),
    'win': ('Half width of each peak\'s fit window, in the cut\'s x units; 0 is automatic.', 'cuts.fit-window'),
}
MCA_ENTRIES = {
    'shape': ('The shape of each fitted line: Gaussian, Lorentzian or pseudo-Voigt.', 'mca.fit-shape'),
    'bg': ('The polynomial background under the lines, over each fit window.', 'mca.fit-background'),
    'prom': ('How many sigma a line must stand above the running-median background to be found.',
             'mca.fit-sensitivity'),
    'win': ('Half width of each line\'s fit window, in the tab\'s units; 0 is automatic.', 'mca.fit-window'),
    'fw': ('A fixed FWHM for every line, in the tab\'s units; 0 is fitted.', 'mca.fit-fwhm'),
    'rng': ('The energy range to fit, min:max in the tab\'s units; empty is the Range field\'s.',
            'mca.fit-this-range'),
    'cen': ('Line energies to start from, comma-separated; empty is found automatically.', 'mca.fit-centres'),
}


def fields(parent, o):
    """{name: widget} for ``NAMES``, showing FitOptions ``o`` as typed (no unit factor)."""
    f = {}
    f['shape'] = shape = QComboBox(parent)
    shape.setObjectName('cutFitShapeComboBox')
    shape.addItems(list(peaks.SHAPES))
    shape.setCurrentText(o.shape)
    f['bg'] = bg = QComboBox(parent)
    bg.setObjectName('cutFitBackgroundComboBox')
    bg.addItems(list(peaks.BACKGROUNDS))
    bg.setCurrentText(o.background)
    f['npk'] = npk = QSpinBox(parent)
    npk.setObjectName('cutFitNumberSpinBox')
    npk.setRange(0, 20)
    npk.setValue(o.n_peaks)
    npk.setToolTip('Number of peaks to fit per cut; 0: every peak that stands out (up to the maximum below).')
    f['mpk'] = mpk = QSpinBox(parent)
    mpk.setObjectName('cutFitMaxSpinBox')
    mpk.setRange(1, 20)
    mpk.setValue(o.max_peaks)
    mpk.setToolTip('With 0 above: at most this many peaks, the strongest first.')
    f['prom'] = prom = QDoubleSpinBox(parent)
    prom.setObjectName('cutFitProminenceSpinBox')
    prom.setRange(1, 100)
    prom.setDecimals(1)
    prom.setValue(o.min_prominence)
    f['win'] = win = QDoubleSpinBox(parent)
    win.setObjectName('cutFitWindowSpinBox')
    win.setRange(0, 1e6)
    win.setDecimals(4)
    win.setValue(o.window)
    f['fw'] = fw = QDoubleSpinBox(parent)
    fw.setObjectName('cutFitFwhmSpinBox')
    fw.setRange(0, 1e6)
    fw.setDecimals(4)
    fw.setValue(o.fwhm)
    fw.setToolTip('A fixed FWHM for every peak (e.g. the resolution); 0: fitted.')
    f['rng'] = rng = QLineEdit(parent)
    rng.setObjectName('cutFitRangeLineEdit')
    rng.setText('' if o.x_range is None else '%g:%g' % tuple(o.x_range))
    rng.setToolTip('x range to fit, "min:max" in the cut\'s x units; empty: the whole cut.')
    f['cen'] = cen = QLineEdit(parent)
    cen.setObjectName('cutFitCentresLineEdit')
    cen.setText(', '.join('%g' % c for c in o.centres))
    cen.setToolTip('Centres to start from, comma-separated (e.g. known lines); empty: found automatically.')
    f['fix'] = fix = QCheckBox('fix the centres', parent)
    fix.setObjectName('cutFitFixCheckBox')
    fix.setChecked(o.fix_centres)
    fix.setToolTip('Keep the given centres fixed and fit only heights, widths and background.')
    return f


def show(f, o, k=1.0):
    """Put FitOptions ``o`` in the fields (signals blocked), the energies times ``k``; returns what the energy
    fields show, for ``read``."""
    ws = [f[n] for n in NAMES]
    for w in ws:
        w.blockSignals(True)
    try:
        f['shape'].setCurrentText(o.shape)
        f['bg'].setCurrentText(o.background)
        f['npk'].setValue(o.n_peaks)
        f['mpk'].setValue(o.max_peaks)
        f['prom'].setValue(o.min_prominence)
        f['win'].setValue(o.window * k)
        f['fw'].setValue(o.fwhm * k)
        f['rng'].setText('' if o.x_range is None else '%g:%g' % (o.x_range[0] * k, o.x_range[1] * k))
        f['cen'].setText(', '.join('%g' % (c * k) for c in o.centres))
        f['fix'].setChecked(o.fix_centres)
    finally:
        for w in ws:
            w.blockSignals(False)
    return shown(f, k)


def shown(f, k):
    return dict(k=k, win=f['win'].value(), fw=f['fw'].value(), rng=f['rng'].text(), cen=f['cen'].text())


def read(f, o, was):
    """(x_range, centres, window, fwhm) as typed, divided by the factor they were shown with (``was``, from
    ``show``); a field left as shown gives ``o``'s value. A range or centres that do not read: none."""
    k = was.get('k', 1.0)
    rng, cen = f['rng'].text(), f['cen'].text()
    if rng == was.get('rng'):
        xr = o.x_range
    else:
        try:
            xr = tuple(float(v) / k for v in rng.split(':')) if rng.strip() else None
            if xr is not None and len(xr) != 2:
                raise ValueError
        except ValueError:
            xr = None
    if cen == was.get('cen'):
        cs = o.centres
    else:
        try:
            cs = tuple(float(v) / k for v in cen.replace(';', ',').split(',') if v.strip())
        except ValueError:
            cs = ()
    wv = o.window if f['win'].value() == was.get('win') else f['win'].value() / k
    fv = o.fwhm if f['fw'].value() == was.get('fw') else f['fw'].value() / k
    return xr, cs, wv, fv
