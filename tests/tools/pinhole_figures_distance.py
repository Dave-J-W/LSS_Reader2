"""Cases 9-11 of the pinhole GID figures (docs/figures/pinhole): the S4-detector distance, its calibration from
single frames, and what a narrow beam's light does to that calibration (#483).

Drawn by ``python tests/tools/pinhole_figures.py`` with the other eight (``--only 9 10 11``). As there, every
number is the reader's own (lss_core.pinhole: ``pixel_angles``, ``frame_columns``, ``frame_counts``,
``single_frame_peaks``, ``frames_agree``, ``calibrate_distance``, ``source_positions``, ``level_map``,
``level_light``; lss_core.gid: ``pinhole_frames``, ``set_distance``, ``calibrate_level``; the peak fit
lss_core.fitcore.peaks.fit with single_frame_peaks' options). Where a panel draws one frame's column profile
and its fit, the script refits it as ``single_frame_peaks`` does and refuses to draw if its centre differs
from the reader's. Case 9 and 10 use the public NX school scan 11; case 11 synthetic sets with a known truth
(tests/synthetic/gid_pinhole.py: NX 11's layout, frames drawn at 271 mm, ``beam=NX_BEAM``).
"""
import math
import os
import shutil
import sys
import tempfile
from dataclasses import replace

import numpy as np

import pinhole_figures as pf
from pinhole_figures import C, plt

ROOT = pf.ROOT
sys.path.insert(0, os.path.join(ROOT, 'tests'))

from lss_core import gid as gm, pinhole as ph                         # noqa: E402

ROWS = (-0.1, 2.0)                       # β band of the single-frame fits (calibrate_distance's default)
HALF = 0.4                               # their window, ± deg about the peak
COL = dict(recorded=C['beam'], divided=C['arm'], uniform=C['lab'], header=C['approx'], truth=C['det'])


def _app():
    from PyQt5.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def nx_level():
    """NX scan 11 as the reader patches it: ``gid.pinhole_frames``' first level, at the header distance."""
    _app()
    from lss_core.experiment import Experiment
    e = Experiment(pf.DATA['spec'])
    frames, _ = e.gid_frames([pf.DATA['scans'][11]])
    return gm.pinhole_frames(frames, gm.GIDParams())[0]


def at(level, d):
    return [replace(f, geom=replace(f.geom, d_pinhole=float(d))) for f in level]


def profile(f, peak, rows, distance=None, light=None):
    """One frame's column profile about ``peak`` as ``single_frame_peaks`` makes it: (2θ of each column, counts
    per monitor and row, its σ), and the Gaussian-on-a-line fit with the same options; light divided out when
    given (the frame's row of ``level_light``)."""
    from lss_core.fitcore import peaks
    g = f.geom if distance is None else replace(f.geom, d_pinhole=float(distance))
    cols = ph.frame_columns(replace(f, geom=g), f.counts.shape[1])
    tt, _ = ph.pixel_angles(g, np.arange(rows[0], rows[1] + 1), cols)
    x = np.degrees(tt).mean(axis=0)
    n, v = (a.sum(axis=0) for a in ph.frame_counts(f, rows[0], rows[1], cols))
    lt = np.ones(len(cols))
    if light is not None:
        lt = np.asarray(light, float)[cols]
        ok = np.isfinite(lt) & (lt >= ph.LIGHT_MIN)
        x, n, v, lt = x[ok], n[ok], v[ok], lt[ok]
    ok = np.abs(x - peak) <= HALF
    nrow = rows[1] - rows[0] + 1
    x, y, e = x[ok], n[ok] / f.monitor / nrow / lt[ok], np.sqrt(np.maximum(v[ok], 1)) / f.monitor / nrow / lt[ok]
    r = peaks.fit(x, y, e, peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1,
                                            centres=(float(x[np.argmax(y)]),), window=2 * HALF),
                  scale_by_misfit=True)                    # as pinhole.single_frame_peaks (#799)
    return x, y, e, r


def _checked(f, level, peak, rows, distance=None, light=None, k=None):
    """``profile`` of frame ``f``, refused unless its centre is the one ``single_frame_peaks`` returns."""
    x, y, e, r = profile(f, peak, rows, distance, light)
    lt = None if light is None else [light]
    ref = ph.single_frame_peaks([f], peak, HALF, rows, distance, lt)
    if not len(ref) or abs(ref[0, 1] - r.peaks[0].centre) > 1e-9:
        raise SystemExit('case figure: the refitted centre differs from single_frame_peaks; not drawn')
    return x, y, e, r


def _band(ax, lo, hi, color='#999999'):
    ax.axhspan(lo, hi, color=color, alpha=0.12, lw=0)


# ---- case 9: the distance sets each column's 2θ; single frames calibrate it -------------------------------------

def case9(out):
    level = nx_level()
    f = pf.frame(11, 16.0)
    f = min(level, key=lambda g: abs(math.degrees(g.geom.dth) - 16.0))
    header = float(f.geom.d_pinhole)
    cal = gm.calibrate_level(level)
    d_cal = cal.distance_mm
    rows = cal.rows
    peak = cal.peak_deg
    fig = pf.new_fig()
    gs = fig.add_gridspec(2, 2, left=0.07, right=0.98, top=0.9, bottom=0.12, hspace=0.38, wspace=0.24)
    # (a) what the distance changes: each column's 2θ, in proportion to its distance from c0
    a = fig.add_subplot(gs[0, 0])
    cols = ph.frame_columns(f, pf.NC)
    r0 = np.array([int(f.geom.r0)])
    t_h = np.degrees(ph.pixel_angles(replace(f.geom, d_pinhole=header), r0, cols)[0][0])
    for d, col in ((d_cal, COL['divided']), (2 * d_cal - header, COL['recorded'])):
        t_d = np.degrees(ph.pixel_angles(replace(f.geom, d_pinhole=d), r0, cols)[0][0])
        a.plot(cols, (t_d - t_h) * 1e3, color=col, lw=2, label='at %.1f mm instead of the header\'s %.0f mm'
               % (d, header))
        for j in (0, -1):
            a.annotate('%+.0f m°' % ((t_d[j] - t_h[j]) * 1e3), (cols[j], (t_d[j] - t_h[j]) * 1e3),
                       textcoords='offset points', xytext=(-5, 0) if j == 0 else (-4, 4),
                       ha='right', va='center' if j == 0 else 'bottom', fontsize=8.5, color=col)
    a.axvline(f.geom.c0, color=C['det'], lw=0.8, ls=':')
    a.annotate('direct-beam column c0 = %d:\n2θ = Det_Th, whatever the distance' % round(f.geom.c0),
               (f.geom.c0, 0), textcoords='offset points', xytext=(6, -34), fontsize=8, color=C['det'])
    a.axhline(0, color='#bbbbbb', lw=0.6)
    a.set_xlabel('detector column (the usable columns of this frame, %d-%d)' % (cols[0], cols[-1]))
    a.set_xlim(cols[0] - 0.17 * (cols[-1] - cols[0]), cols[-1] + 0.04 * (cols[-1] - cols[0]))
    a.set_ylabel('change of the column\'s 2θ (m°), row r0')
    a.set_title('(a) A column\'s 2θ − Det_Th is about its distance from c0 over\nthe S4-detector distance: '
                'a wrong distance stretches it', fontsize=10.5, loc='left')
    a.legend(fontsize=8.5, loc='upper left')
    yl = a.get_ylim()
    a.set_ylim(yl[0], yl[1] + 0.35 * (yl[1] - yl[0]))
    # (b) one frame's profile and its fit
    b = fig.add_subplot(gs[0, 1])
    x, y, e, r = _checked(f, level, peak, rows)
    xs = np.linspace(x.min(), x.max(), 300)
    b.errorbar(x, y * 1e6, yerr=e * 1e6, fmt='o', ms=3, color=C['ray'], lw=0.7,
               label='one point per column: its counts over rows %d-%d (β %.1f° to %.1f°)' % (rows[0], rows[1], *ROWS))
    b.plot(xs, r.model(xs) * 1e6, color=COL['divided'], lw=1.6,
           label='Gaussian on a line: centre %.4f ± %.4f°' % (r.peaks[0].centre, r.peaks[0].centre_err))
    b.axvline(r.peaks[0].centre, color=COL['divided'], lw=0.8, ls='--')
    b.set_xlabel('2θ of the column (deg, at the header distance): the fit window, ± %.1f°' % HALF)
    b.set_ylabel('counts per 10⁶ monitor counts, per row')
    yl = b.get_ylim()
    b.set_ylim(yl[0], yl[1] + 0.3 * (yl[1] - yl[0]))
    b.set_title('(b) One frame (Det_Th %.1f°): the peak fitted across its columns' % math.degrees(f.geom.dth),
                fontsize=10.5, loc='left')
    b.legend(fontsize=8, loc='upper left')
    # (c) the centre in every frame, at three distances
    c = fig.add_subplot(gs[1, 0])
    for d, lab, col in ((header, 'the header, %.0f mm' % header, COL['header']),
                        (d_cal, 'calibrated, %.1f mm' % d_cal, COL['divided']),
                        (d_cal - (header - d_cal), '%.1f mm (as far the other way)' % (2 * d_cal - header),
                         COL['recorded'])):
        pk = ph.single_frame_peaks(level, peak, HALF, rows, d)
        m, me, chi, drift, fw = ph.frames_agree(pk)
        c.errorbar(pk[:, 0], pk[:, 1], yerr=pk[:, 2], fmt='o', ms=3.5, color=col, lw=0.8,
                   label='%s: χ²/dof %.2f, drift %+.4f °/°' % (lab, chi, drift))
        fit = np.polyfit(pk[:, 0], pk[:, 1], 1, w=1 / pk[:, 2])
        c.plot(pk[:, 0], np.polyval(fit, pk[:, 0]), color=col, lw=1)
    c.set_xlabel('Det_Th of the frame (deg)')
    c.set_ylabel('the peak\'s fitted 2θ in that frame (deg)')
    c.set_title('(c) The same peak in every frame that holds it (%d frames)' % len(pk), fontsize=10.5, loc='left')
    c.legend(fontsize=8, loc='upper left')
    yl = c.get_ylim()
    c.set_ylim(yl[0], yl[1] + 0.45 * (yl[1] - yl[0]))
    # (d) the calibration: χ²/dof against the assumed distance
    d = fig.add_subplot(gs[1, 1])
    sc = cal.scan
    d.plot(sc[:, 0], sc[:, 3], 'o-', ms=3.5, color=COL['divided'], lw=1)
    d.axvline(header, color=COL['header'], lw=1.2, ls='--')
    d.annotate('the header, %.0f mm' % header, (header, 1), xycoords=('data', 'axes fraction'),
               textcoords='offset points', xytext=(4, -14), ha='left', fontsize=8.5, color=COL['header'])
    d.axvspan(d_cal - cal.error_mm, d_cal + cal.error_mm, color=COL['divided'], alpha=0.18, lw=0)
    d.axvline(d_cal, color=COL['divided'], lw=1.2)
    d.annotate('calibrated %.1f ± %.1f mm:\nthe vertex of a parabola\nthrough the minimum;\n± where '
               'χ² (1 per dof\nthere) rises by 1' % (d_cal, cal.error_mm), (d_cal, np.nanmin(sc[:, 3])),
               xycoords='data', textcoords='axes fraction', xytext=(0.66, 0.03), va='bottom', fontsize=8.5,
               color=COL['divided'],
               arrowprops=dict(arrowstyle='->', color=COL['divided'], lw=0.8))
    d.set_yscale('log')
    d.set_xlabel('S4-detector distance assumed (mm)')
    d.set_ylabel('χ²/dof of the frames\' centres about their mean')
    d.set_title('(d) The calibration: the distance where the frames agree', fontsize=10.5, loc='left')
    pf.caption(fig, 'Case 9 — The S4-detector distance sets each column\'s 2θ; single frames calibrate it',
               'A wrong distance stretches each column\'s angle from c0, so one peak drifts with Det_Th; the '
               'calibrated distance is where single frames agree (%s).'
               % ('the beam\'s light divided out' if cal.light else 'as they are'),
               'pixel_angles, frame_columns, single_frame_peaks, frames_agree; gid.calibrate_level',
               pf.provenance(f))
    pf.save(fig, [], os.path.join(out, 'case9_distance_and_calibration.png'))


# ---- case 10: each column sees its own footprint point, and the light there -------------------------------------

def case10(out):
    level = nx_level()
    gp_ = gm.GIDParams()
    light = ph.level_light(level, gp_.row_min, gp_.row_max)
    info = ph.level_map(level, gp_.row_min, gp_.row_max, response='beam')[4]
    phys = ph.level_map(level, gp_.row_min, gp_.row_max, response='physical')[4]['physical']
    xs = ph.source_positions(level, pf.NC)
    dth = np.array([math.degrees(f.geom.dth) for f in level])
    fig = pf.new_fig()
    gs = fig.add_gridspec(2, 2, left=0.07, right=0.97, top=0.9, bottom=0.12, hspace=0.38, wspace=0.26)
    # (a) the point on the beam axis each column sees, at three Det_Th
    a = fig.add_subplot(gs[0, 0])
    picks = [int(np.argmin(np.abs(dth - t))) for t in (14.0, 16.0, 18.0)]
    for k, col in zip(picks, ('#9ecae1', '#4292c6', '#08519c')):
        cols = ph.frame_columns(level[k], pf.NC)
        a.plot(cols, xs[k, cols], color=col, lw=2, label='Det_Th %.1f°' % dth[k])
    a.set_xlabel('detector column (usable columns of each frame)')
    a.set_ylabel('point on the beam axis the column sees (mm)')
    a.set_title('(a) Through S4 each column sees its own footprint point', fontsize=10.5, loc='left')
    a.legend(fontsize=8.5, loc='upper left', title='the point moves with Det_Th', title_fontsize=8.5)
    # (b) the light along the footprint
    b = fig.add_subplot(gs[0, 1])
    xb, rb = np.asarray(info['beam']['x_mm']), np.asarray(info['beam']['response'])
    lit = rb > 0
    b.step(xb[lit], rb[lit], where='mid', color=COL['divided'], lw=1.6,
           label='response "beam": R(x) fitted on this level, %.0f mm bins' % ph.BEAM_BIN_MM)
    gx = np.linspace(xb[lit].min(), xb[lit].max(), 300)
    g = np.exp(-4 * math.log(2) * ((gx - phys['centre_mm']) / phys['fwhm_mm']) ** 2)
    g = g / g[(gx >= xb[lit].min()) & (gx <= xb[lit].max())].mean() * np.nanmean(rb[lit])
    b.plot(gx, g, color=COL['recorded'], lw=1.2, ls='--',
           label='response "physical": a Gaussian beam, centre %.1f mm,\n%.0f µm high = %.0f mm FWHM along the '
                 'footprint (scaled to R\'s mean)' % (phys['centre_mm'], phys['fwhm_um'], phys['fwhm_mm']))
    b.set_xlabel('point on the beam axis (mm)')
    b.set_ylabel('light received (mean 1 over the lit bins)')
    b.set_title('(b) The light along the footprint, from the data', fontsize=10.5, loc='left')
    b.legend(fontsize=7.8, loc='lower center')
    yl = b.get_ylim()
    b.set_ylim(0, yl[1] * 1.05)
    # (c) the light each column of each frame receives
    c = fig.add_subplot(gs[1, 0])
    im = c.imshow(light, aspect='auto', origin='lower', cmap='viridis', interpolation='nearest',
                  extent=(-0.5, pf.NC - 0.5, -0.5, len(level) - 0.5))
    lo, hi = np.nanmin(np.where(np.isfinite(light), np.arange(pf.NC)[None, :], np.nan)), \
        np.nanmax(np.where(np.isfinite(light), np.arange(pf.NC)[None, :], np.nan))
    c.set_xlim(lo - 3, hi + 3)
    tk = np.linspace(0, len(level) - 1, 5).round().astype(int)
    c.set_yticks(tk)
    c.set_yticklabels(['%.1f' % dth[k] for k in tk])
    c.set_xlabel('detector column')
    c.set_ylabel('Det_Th of the frame (deg)')
    cb = fig.colorbar(im, ax=c, pad=0.02)
    cb.set_label('light the column receives (level_light)')
    c.set_title('(c) Every frame × column: the light follows the point, not the column', fontsize=10.5, loc='left')
    # (d) across one peak's columns
    d = fig.add_subplot(gs[1, 1])
    cal = gm.calibrate_level(level)
    held = ph.single_frame_peaks(level, cal.peak_deg, HALF, cal.rows, None)[:, 0]      # the frames that hold it
    held = [held[0], held[len(held) // 2], held[-1]]
    hold = [int(np.argmin(np.abs(dth - t))) for t in held]
    for k, col in zip(hold, ('#9ecae1', '#4292c6', '#08519c')):
        f = level[k]
        cols = ph.frame_columns(f, pf.NC)
        tt, _ = ph.pixel_angles(f.geom, np.arange(cal.rows[0], cal.rows[1] + 1), cols)
        x2 = np.degrees(tt).mean(axis=0)
        sel = np.abs(x2 - cal.peak_deg) <= HALF
        if sel.sum() < 3:
            continue
        lt = light[k][cols][sel]
        d.plot(x2[sel] - cal.peak_deg, lt, 'o-', ms=3, color=col, lw=1.2,
               label='Det_Th %.1f°: columns %d-%d' % (dth[k], cols[sel][0], cols[sel][-1]))
    d.axvline(0, color='#bbbbbb', lw=0.8)
    d.set_xlabel('2θ of the column − the peak\'s %.2f° (deg): the single-frame fit window' % cal.peak_deg)
    d.set_ylabel('light the column receives')
    d.set_title('(d) The light across one peak\'s columns: its slope changes with Det_Th', fontsize=10.5,
                loc='left')
    d.legend(fontsize=8.5, loc='best')
    pf.caption(fig, 'Case 10 — Each column sees its own point of the footprint, and the light there',
               'The beam lights the footprint unevenly; Det_Th moves the point each column sees, so a column\'s '
               'light changes from frame to frame (no factor per column can follow it; one profile in x can).',
               'source_positions, level_map(response=\'beam\', \'physical\'), level_light, frame_columns',
               pf.provenance(level[picks[1]]))
    pf.save(fig, [], os.path.join(out, 'case10_light_on_the_footprint.png'))


# ---- case 11: the light pulls each frame's peak; the calibration then settles short ------------------------------

def _synthetic(root, beam, seed):
    _app()
    from synthetic import gid_pinhole as gp
    from lss_core.experiment import Experiment
    spec, truth = gp.make_set(root, levels=1, points=41, seed=seed, beam=beam)
    frames, _ = Experiment(spec).gid_frames(truth.scan_numbers())
    return truth, gm.pinhole_frames(frames, gm.GIDParams.for_detector((487, 195)))[0]


def case11(out):
    from synthetic import gid_pinhole as gp
    tmp = tempfile.mkdtemp(prefix='case11_')
    try:
        _, flat0 = _synthetic(os.path.join(tmp, 'u0'), None, None)
        truth, beam0 = _synthetic(os.path.join(tmp, 'b0'), gp.NX_BEAM, None)
        _, flat1 = _synthetic(os.path.join(tmp, 'u1'), None, 1)
        _, beam1 = _synthetic(os.path.join(tmp, 'b1'), gp.NX_BEAM, 1)
        rod = truth.truth.rods[0].centre_deg
        rows = ph.rows_for_beta(beam0[0], ROWS)
        gp_ = gm.GIDParams.for_detector((487, 195))
        light0 = ph.level_light(beam0, gp_.row_min, gp_.row_max)
        fig = pf.new_fig()
        gs = fig.add_gridspec(2, 2, left=0.07, right=0.98, top=0.9, bottom=0.12, hspace=0.38, wspace=0.24)
        # (a) one frame, the light on and divided out
        a = fig.add_subplot(gs[0, 0])
        pr0 = ph.single_frame_peaks(beam0, rod, HALF, rows, None)
        pd0 = ph.single_frame_peaks(beam0, rod, HALF, rows, None, light0)
        pulls = [(t, c1 - c2) for t, c1 in pr0[:, :2] for t2, c2 in pd0[:, :2] if abs(t - t2) < 1e-9]
        t_big = max(pulls, key=lambda z: abs(z[1]))[0]                 # the frame the light pulls most
        k = int(np.argmin([abs(math.degrees(f.geom.dth) - t_big) for f in beam0]))
        f = beam0[k]
        for lt, lab, col in ((None, 'as recorded', COL['recorded']), (light0[k], 'light divided out', COL['divided'])):
            x, y, e, r = _checked(f, beam0, rod, rows, None, lt)
            sc = 1e3 / np.max(y)
            xs = np.linspace(x.min(), x.max(), 300)
            a.plot(x, y * sc, 'o', ms=3, color=col)
            a.plot(xs, r.model(xs) * sc, color=col, lw=1.4,
                   label='%s: centre %+.4f° from the truth' % (lab, r.peaks[0].centre - rod))
        a.axvline(rod, color=COL['truth'], lw=1, ls=':')
        a.annotate('the rod: %.2f°' % rod, (rod, 1.1e3), textcoords='offset points', xytext=(-4, 0), ha='right',
                   fontsize=8.5, color=COL['truth'])
        a.set_xlabel('2θ of the column (deg), at the true distance')
        a.set_ylabel('counts per monitor and row (peak scaled to 1000)')
        a.set_title('(a) The frame the light pulls most (Det_Th %.1f°; expected counts, NX 11\'s beam)'
                    % math.degrees(f.geom.dth), fontsize=10.5, loc='left')
        a.legend(fontsize=8, loc='upper left')
        yl = a.get_ylim()
        a.set_ylim(yl[0], yl[1] * 1.3)
        # (b) the pull in every frame, at the true distance
        b = fig.add_subplot(gs[0, 1])
        for lev, lt, lab, col in ((flat0, None, 'uniform light', COL['uniform']),
                                  (beam0, None, 'NX beam, as recorded', COL['recorded']),
                                  (beam0, light0, 'NX beam, light divided out', COL['divided'])):
            pk = ph.single_frame_peaks(lev, rod, HALF, rows, None, lt)
            slope = np.polyfit(pk[:, 0], pk[:, 1], 1)[0]
            b.plot(pk[:, 0], (pk[:, 1] - rod) * 1e3, 'o-', ms=3, lw=1, color=col,
                   label='%s: drift %+.2f m°/°' % (lab, round(slope * 1e3, 2) + 0.0))
        b.axhline(0, color=COL['truth'], lw=0.8, ls=':')
        b.set_xlabel('Det_Th of the frame (deg)')
        b.set_ylabel('fitted centre − the rod\'s 2θ (m°)')
        b.set_title('(b) Every frame at the true distance (expected counts)', fontsize=10.5, loc='left')
        b.legend(fontsize=8, loc='best')
        # (c) the calibration scans on Poisson sets
        c = fig.add_subplot(gs[1, 0])
        out_rows = []
        for lev, lt, lab, col in ((flat1, None, 'uniform light', COL['uniform']),
                                  (beam1, None, 'NX beam, as recorded', COL['recorded']),
                                  (beam1, 'beam', 'NX beam, light divided out (the reader now)', COL['divided'])):
            cal = gm.calibrate_level(lev, gp_) if lt == 'beam' else ph.calibrate_distance(lev)
            c.plot(cal.scan[:, 0], cal.scan[:, 3], 'o-', ms=3, lw=1, color=col,
                   label='%s: %.1f ± %.1f mm' % (lab, cal.distance_mm, cal.error_mm))
            out_rows.append((lab, cal))
        c.axvline(gp.DP, color=COL['truth'], lw=1.2, ls=':', label='the true distance, %.0f mm' % gp.DP)
        c.set_yscale('log')
        c.set_ylim(top=c.get_ylim()[1] * 6)     # room for the legend above the curves
        c.set_xlim(gp.DP - 12, gp.DP + 9)
        c.set_xlabel('S4-detector distance assumed (mm)')
        c.set_ylabel('χ²/dof of the frames\' centres')
        c.set_title('(c) The calibration on Poisson frames, the header right (271 mm)', fontsize=10.5, loc='left')
        c.legend(fontsize=8, loc='upper right')
        # (d) why: the shift's sign follows the light's slope across the peak
        d = fig.add_subplot(gs[1, 1])
        sh, sl, dd = [], [], []
        pr = ph.single_frame_peaks(beam0, rod, HALF, rows, None)
        pd = ph.single_frame_peaks(beam0, rod, HALF, rows, None, light0)
        for kf, fr in enumerate(beam0):
            cols = ph.frame_columns(fr, pf.NC)
            tt, _ = ph.pixel_angles(fr.geom, np.arange(rows[0], rows[1] + 1), cols)
            x2 = np.degrees(tt).mean(axis=0)
            sel = np.abs(x2 - rod) <= 0.15
            m = np.isclose(pr[:, 0], math.degrees(fr.geom.dth)) if len(pr) else []
            m2 = np.isclose(pd[:, 0], math.degrees(fr.geom.dth)) if len(pd) else []
            if sel.sum() < 3 or not np.any(m) or not np.any(m2):
                continue
            lt = light0[kf][cols][sel]
            sl.append(np.polyfit(x2[sel] - rod, np.log(lt), 1)[0])
            sh.append((pr[m][0, 1] - pd[m2][0, 1]) * 1e3)
            dd.append(math.degrees(fr.geom.dth))
        sc_ = d.scatter(sl, sh, c=dd, cmap='viridis', s=18)
        cb = fig.colorbar(sc_, ax=d, pad=0.02)
        cb.set_label('Det_Th (deg)')
        d.axhline(0, color='#bbbbbb', lw=0.8)
        d.axvline(0, color='#bbbbbb', lw=0.8)
        d.set_xlabel('slope of ln(light) across the rod\'s columns (per degree of 2θ)')
        d.set_ylabel('centre as recorded − centre light divided out (m°)')
        d.set_title('(d) The pull follows the light\'s slope across the peak', fontsize=10.5, loc='left')
        fig.text(0.07, 0.905, '', fontsize=1)
        src = ('tests/tools/pinhole_figures.py · synthetic (tests/synthetic/gid_pinhole.py): NX 11\'s layout, one '
               'level of 41 frames drawn at %.0f mm, the rod at %.2f°, the beam NX_BEAM (centre %.1f mm, FWHM %.0f mm '
               'along the beam)' % (gp.DP, rod, gp.NX_BEAM[0], gp.NX_BEAM[1]))
        pf.caption(fig, 'Case 11 — A narrow beam pulls each frame\'s peak; the frames then agree at a wrong distance',
                   'The light slopes across a peak\'s columns and the slope changes with Det_Th, so the fitted centres '
                   'drift as a wrong distance would make them; divided by the light they give the true distance.',
                   'single_frame_peaks(light=), calibrate_distance, level_light; gid.calibrate_level', src)
        pf.save(fig, [], os.path.join(out, 'case11_beam_light_biases_the_calibration.png'))
        return out_rows
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


CASES = (case9, case10, case11)
