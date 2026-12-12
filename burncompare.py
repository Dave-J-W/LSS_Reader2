"""The burn dialog's "Compare models" tab (#219). The owner, 2026-11-29: "Make it easy to compare fit models rather
than stressing about which to trust."

Every model fitted to each quantity side by side (``lss_core.trends.model_rows``):
- **left**, the data with every model's curve, one style per model (the same as the Trends tab), its support in the
  legend; **right**, each model's residuals in units of the errors, so a misfit shows as a pattern;
- **the table**, one row per quantity and model: support (Akaike weight), χ²/dof, the change time that model gives,
  its parameters, and a note (best supported, used for the limit, time constant at its noise-sized bound);
- **one line per quantity** (``lss_core.trends.agreement_text``): how far apart the plausible models' change times
  are. When they agree, the choice hardly matters; when they differ, the plot shows why.

The best-supported model stays the default. A double-click on a row uses that model for its quantity's limit,
another on the same row (or on the best) goes back. Nothing has to be chosen.
"""
import math

import numpy as np
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import QHeaderView, QLabel, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

from lss_core import burn as burnmod
from lss_core import trends
from mplwidget import MplWidget
from views import plot as V

# one colour and line style per model, the same in every quantity (colourblind-checked: the dataviz skill's slots
# 1, 2, 3 and 7, validated 2026-11-29: CVD ΔE ≥ 12.6); the line styles are the Trends tab's (burn.STYLES)
MODEL_COLOURS = {'constant': '#257de0', 'linear': '#f47230', 'exponential': '#00b894', 'double exponential': '#6a4ce2'}
NAMES = {'intensity': 'Intensity', 'centre': 'Position', 'fwhm': 'Width (FWHM)', 'shoulder': 'Shoulder'}
QUANTITY_ROLE = Qt.UserRole + 50
MODEL_ROLE = Qt.UserRole + 51


def _time(v, unit):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return '—'
    return 'never (within the horizon)' if math.isinf(v) else '%.3g %s' % (v, unit)


class ModelComparePage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('burnComparePage')
        self.res = None
        self.chooseRequested = None          # set by the window: (quantity, model or '') -> redraw
        v = QVBoxLayout(self)
        self.summaryLabel = QLabel('', self)
        self.summaryLabel.setObjectName('burnCompareSummaryLabel')
        self.summaryLabel.setWordWrap(True)
        self.summaryLabel.setToolTip(
            'How much the choice of model matters, per quantity: the change times of the plausible models (Akaike '
            'support ≥ %d %%, time constant not at its noise-sized bound), from the shortest to the longest. Close '
            'together: any of them will do. Far apart: look at the residuals on the right, where a model that misses '
            'shows a pattern rather than scatter.' % round(100 * trends.PLAUSIBLE))
        v.addWidget(self.summaryLabel)
        split = QSplitter(Qt.Vertical, self)
        split.setObjectName('burnCompareSplitter')       # handle and kept sizes: the window's keepSplitter (#585)
        self.splitter = split
        self.plotWidget = MplWidget(split)
        self.plotWidget.setObjectName('burnComparePlotWidget')
        self.plotWidget.canvas.setToolTip(
            'Left: the data (black, with errors) and every model fitted, one colour and line style per model, the '
            'same in every row (dotted constant, dashed linear, dash-dot exponential, solid double exponential); the '
            'legend gives each model\'s support. The model used for the limit is thick. Right: each model\'s '
            'residuals, (data − model) / error; the grey band is ±1. Scatter about 0 is a good fit, a wave or a '
            'trend is a model that misses. Each residual panel is scaled to the plausible models and the one in use; '
            'a model far off that scale is named at the bottom left.')
        self.table = QTableWidget(0, 8, split)
        self.table.setObjectName('burnCompareTable')
        self.table.setHorizontalHeaderLabels(['Quantity', 'Model', 'Support (share of evidence)', 'χ²/dof',
                                              'Change time (confident)',
                                              'Best estimate', 'Parameters', 'Note'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setToolTip(
            'Every model of every quantity, side by side. Support: the Akaike weight, each model\'s share of the '
            'evidence (they add to 100 % per quantity). Change time: when that model reaches the change threshold, '
            'at the confidence the Trends tab uses. The limit uses the best-supported model by default; double-click '
            'a row to use that model for its quantity instead, and again to go back.')
        self.table.cellDoubleClicked.connect(self.rowChosen)
        split.addWidget(self.plotWidget)
        split.addWidget(self.table)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        v.addWidget(split, 1)
        self.clear()

    def clear(self, text='Analyse a burn test: every model fitted to each quantity is compared here.'):
        self.res = None
        self.summaryLabel.setText(text)
        self.table.setRowCount(0)
        fig = self.plotWidget.canvas.figure
        fig.clf()
        self.plotWidget.canvas.ax = fig.add_subplot(111)
        self.plotWidget.canvas.ax.set_axis_off()
        self.plotWidget.canvas.draw()

    def quantities(self, res):
        return [q for q in res.trends if res.trends[q] is not None and res.trends[q].fits]

    def show_result(self, res):
        self.res = res
        unit = res.x_unit() if hasattr(res, 'x_unit') else 's'
        rows = {q: trends.model_rows(res.trends[q]) for q in self.quantities(res)}
        self.summaryLabel.setText('<br>'.join('<b>%s</b>: %s; the limit uses %s' % (
            NAMES.get(q, q), trends.agreement_text(r, unit), res.trends[q].chosen or
            '%s (best supported)' % res.trends[q].best) for q, r in rows.items())
            + '<br><i>Support = each model\'s share of the evidence (its Akaike weight, adding to 100 % per '
              'quantity): how strongly the data prefer it over the others, not whether it fits well. With small '
              'error bars a few-σ wave in the residuals is enough to move it to 0 %. '
              'Double-click a row to use that model for its quantity.</i>')
        self.fill_table(rows, unit)
        self.draw(rows)

    def fill_table(self, rows, unit):
        t = self.table
        t.setRowCount(sum(len(r) for r in rows.values()))
        i = 0
        bold = QFont()
        bold.setBold(True)
        for q, rs in rows.items():
            c = self.res.trends[q]
            used = c.chosen or c.best
            for r in rs:
                notes = []
                if r.best:
                    notes.append('best supported')
                if r.model == used:
                    notes.append('used for the limit' + (' (your choice)' if r.chosen else ''))
                if r.at_bound:
                    notes.append('time constant at its noise-sized bound: not used by default')
                vals = (NAMES.get(q, q), r.model, '%.0f %%' % (100 * r.support) if r.ok else '—',
                        '%.2f' % r.chi2_dof if r.ok and np.isfinite(r.chi2_dof) else '—',
                        _time(r.change.confident, unit) if r.change is not None else '—',
                        _time(r.change.best, unit) if r.change is not None else '—',
                        r.describe.split(': ', 1)[-1] if r.ok else r.describe, '; '.join(notes))
                for j, text in enumerate(vals):
                    it = QTableWidgetItem(text)
                    it.setData(QUANTITY_ROLE, q)
                    it.setData(MODEL_ROLE, r.model)
                    if r.model == used:
                        it.setFont(bold)
                    t.setItem(i, j, it)
                i += 1

    def draw(self, rows):
        res = self.res
        canvas = self.plotWidget.canvas
        fig = canvas.figure
        fig.clf()
        fig.set_layout_engine('constrained')
        qs = list(rows)
        axes = fig.subplots(len(qs), 2, sharex=True, squeeze=False, gridspec_kw=dict(width_ratios=[3, 2]))
        canvas.ax = axes[0][0]
        x_label = 'dose (%s)' % res.x_unit() if getattr(res, 'axis', 'time') == 'dose' else 'time (s)'
        for k, q in enumerate(qs):
            c = res.trends[q]
            ax, rax = axes[k]
            t = np.asarray(c.t, float)
            y = np.asarray(c.y, float)
            s = np.asarray(c.sigma, float)
            V.points(ax, t, y, s, colour_='0.15', zorder=3)
            tt = np.linspace(float(np.nanmin(t)), float(np.nanmax(t)), 300)
            used = c.chosen or c.best
            span = 3.0                        # the residuals' scale: the plausible models' and the one in use
            off = []
            for r in rows[q]:
                f = c.fits[r.model]
                if not f.ok:
                    continue
                col = MODEL_COLOURS.get(r.model, 'k')
                ls = burnmod.STYLES.get(r.model, '-')
                lw = (1.3 if r.model == used else 0.7) * V.FIT_LW     # the model in use thicker (2.6 against 1.4 at the default weight, as before)
                ax.plot(tt, f(tt), ls=ls, color=col, lw=lw, alpha=0.6 if r.at_bound else 1.0,
                        label='%s %.0f %%%s' % (r.model, 100 * r.support, ', τ bound' if r.at_bound else ''))
                with np.errstate(all='ignore'):
                    z = (y - f(t)) / s
                rax.plot(t, z, ls=ls, marker='o', ms=V.MARKER_MS, mew=V.MARKER_MEW, color=col, lw=V.LINE_LW,
                         alpha=0.6 if r.at_bound else 1.0)
                big = float(np.nanmax(np.abs(z))) if np.any(np.isfinite(z)) else 0.0
                if r.support >= trends.PLAUSIBLE or r.model == used:
                    span = max(span, 1.15 * big)
                else:
                    off.append((r.model, big))
            rax.set_ylim(-span, span)
            far = [m for m, big in off if big > span]
            if far:                            # an implausible model off the scale: said, not drawn over the others
                rax.text(0.01, 0.02, 'off scale: ' + ', '.join(far), transform=rax.transAxes, fontsize='x-small',
                         color='0.3', va='bottom')
            rax.axhspan(-1, 1, color='0.85', lw=0, zorder=0)
            V.ref_line(rax, y=0, colour_='0.5', ls='-')
            ax.set_ylabel(NAMES.get(q, q))
            rax.set_ylabel('residual / σ')
            ax.legend(fontsize='x-small', frameon=False, ncol=2, title='model: share of evidence',
                      title_fontsize='x-small')
            if k == 0:
                ax.set_title('Data and every model', fontsize='medium')
                rax.set_title('Each model\'s residuals', fontsize='medium')
        axes[-1][0].set_xlabel(x_label)
        axes[-1][1].set_xlabel(x_label)
        from matplotlib.lines import Line2D
        from matplotlib.patches import Patch
        handles = [Line2D([], [], ls=burnmod.STYLES.get(m, '-'), marker='o', ms=V.MARKER_MS, mew=V.MARKER_MEW,
                          color=MODEL_COLOURS[m], lw=V.FIT_LW, label=m) for m in trends.MODELS if any(r.model == m for rs in rows.values() for r in rs)]
        handles += [Patch(color='0.85', label='±1 σ: where counting noise puts 68 % of points'),
                    Line2D([], [], color='0.5', lw=V.REF_LW, label='0: the model through the point')]
        fig.legend(handles=handles, loc='outside lower center', ncol=3, fontsize='x-small', frameon=False,
                   title='Residuals (right panels): (data − model) / error. Scatter = a good fit; a wave = a miss',
                   title_fontsize='x-small')
        canvas.draw()

    def rowChosen(self, row, col):
        it = self.table.item(row, 0)
        if it is None or self.res is None or not callable(self.chooseRequested):
            return
        q, m = it.data(QUANTITY_ROLE), it.data(MODEL_ROLE)
        c = self.res.trends[q]
        if m == c.chosen or (not c.chosen and m == c.best):
            m = ''                                    # back to the best supported
        self.chooseRequested(q, m)
