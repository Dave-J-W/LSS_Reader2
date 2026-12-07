"""Cases 12-15 of the pinhole GID figures (docs/figures/pinhole): the response 'beam' from start to finish.

12. Where the light on the footprint comes from: the beam's height profile, spread along the surface by the
    grazing angle; and through S4 each footprint point lands on another column, at another 2θ, in every frame.
13. The model the reader fits: a pixel's counts N = W · S(2θ) · R(x). W is known (monitor, footprint area,
    polarisation); S, the scattering, depends on the pixel's 2θ; R, the light, on the point x of the beam axis
    its column looks at. Each frame samples (2θ, x) along its own line, which is what lets the two be told apart.
14. The fit: S and R found in turn (``beam_response``), one light R(x) for every Qz level of the set and an S(2θ)
    for each (``shared_beam``, #500), and why a short level cannot find its own light.
15. The checks: the light divided out, the frames' agreement (``consistency_chi2``), and a synthetic set with a
    known light (tests/synthetic/gid_pinhole.py, NX 11 + 12's layout, ``beam=NX_BEAM``).

Drawn by ``python tests/tools/pinhole_figures.py`` with the other eleven (``--only 12 13 14 15``). As there, every
number is the reader's own: lss_core.pinhole ``ray_geometry``, ``column_at_source``, ``source_positions``,
``frame_columns``, ``footprint_length``, ``lit_stretch``, ``_level_arrays`` (the arrays the fit itself sees),
``beam_response``, ``shared_beam``, ``light_at``, ``level_map``; lss_core.gid ``pinhole_frames``,
``patch_distance``, ``pinhole_patch``. The NX set is NX 11 + 12 as the window patches it (its calibrated distance,
``shared_edges``); the script refuses to draw if its light differs from the one ``gid.pinhole_patch`` used, or if
its own call of ``beam_response`` (case 14's iterations) at the reader's 20 iterations differs from
``shared_beam``. The drawing adds only the rows summed per column (the fit uses every pixel) and the slices of
case 13 (d).
"""
import csv
import math
import os
import shutil
import sys
import tempfile
from dataclasses import replace
from functools import lru_cache

import numpy as np

import pinhole_figures as pf
from pinhole_figures import C, FILL, plt

ROOT = pf.ROOT
sys.path.insert(0, os.path.join(ROOT, 'tests'))

from lss_core import gid as gm, pinhole as ph                         # noqa: E402

ITERATIONS = 20                       # beam_response's default: what shared_beam and level_map run
SHADES = ('#c6dbef', '#9ecae1', '#6baed6', '#3182bd', '#08519c')       # light to dark: early to late, 14° to 18°
LEVEL_COL = (C['arm'], C['comp'])     # low Qz level, middle Qz level
STUDY = os.path.join(ROOT, 'docs', 'studies', 'gid_defaults_483')


def _app():
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PyQt5.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


# ---- the set, as the reader patches it -------------------------------------------------------------------------

def patched_set(spec, scans, params):
    """``scans`` of ``spec`` as ``gid.pinhole_patch`` takes them: the Qz levels at the set's distance
    (``patch_distance``), the shared 2θ grid, and the set's one light (``shared_beam``)."""
    _app()
    from lss_core.experiment import Experiment
    frames, _ = Experiment(spec).gid_frames(list(scans))
    byqz = gm.pinhole_frames(frames, params)
    d_mm, dist = gm.patch_distance(frames, params, byqz)
    gp_ = replace(params, pinhole_distance_mm=d_mm) if d_mm and not params.pinhole_distance_mm else params
    byqz = gm.pinhole_frames(frames, gp_)
    edges = ph.shared_edges([f for lv in byqz for f in lv])
    light = ph.shared_beam(byqz, gp_.row_min, gp_.row_max, edges, gp_.area_correction, gp_.polarisation, gp_.angles)
    return dict(frames=frames, params=params, gp=gp_, byqz=byqz, edges=edges, light=light, distance=dist,
                d_mm=d_mm or float(byqz[0][0].geom.d_pinhole))


@lru_cache(maxsize=None)
def nx():
    """NX 11 + 12 (or ``--spec``'s two scans), with the patch's own light checked against this one."""
    s = patched_set(pf.DATA['spec'], (pf.DATA['scans'][11], pf.DATA['scans'][12]), gm.GIDParams())
    _, _, linfo, jinfo = gm.pinhole_patch(s['frames'], s['params'])
    b = linfo[0].get('beam') or {}
    if not (np.array_equal(np.asarray(b.get('x_mm', [])), s['light'][0])
            and np.array_equal(np.asarray(b.get('response', [])), s['light'][1])):
        raise SystemExit('cases 12-15: the light differs from the one gid.pinhole_patch used; not drawn')
    each = gm.pinhole_patch(s['frames'], replace(s['params'], beam_levels='each'))[3]
    s.update(jinfo=jinfo, join_shared=jinfo['factors'], join_each=each['factors'])
    return s


def pair():
    """The two scans drawn, as the headers name them: 'NX 11 + 12' on the public file."""
    lab = 'NX' if pf.DATA['label'].startswith('NX') else pf.DATA['label']
    return '%s %d + %d' % (lab, pf.DATA['scans'][11], pf.DATA['scans'][12])


def arrays(s, k):
    """Level ``k``'s arrays as the fit sees them (``_level_arrays``): per frame, row and column the pixel's 2θ
    (NaN outside the usable columns), its counts N and weight W; per frame and column the point x on the beam axis
    (``source_positions``, usable columns only)."""
    gp_, lv = s['gp'], s['byqz'][k]
    theta, _, _, w, _, nfit, _ = ph._level_arrays(lv, gp_.row_min, gp_.row_max, 'beam', gp_.area_correction,
                                                  gp_.polarisation, gp_.angles)
    x = ph.source_positions(lv, lv[0].counts.shape[1])
    x = np.where(np.isfinite(theta).any(axis=1), x, np.nan)
    return theta, nfit, w, x


def fit_light(s, iterations, levels=None):
    """``beam_response`` over the levels' frames at once, as ``shared_beam`` calls it, after ``iterations``
    rounds: (x bin centres, R(x)). With all levels and the reader's 20 rounds it must equal ``shared_beam``."""
    levels = range(len(s['byqz'])) if levels is None else levels
    th, nf, ww, xs, groups, scans = [], [], [], [], [], []
    for k in levels:
        theta, n, w, x = arrays(s, k)
        th.append(theta)
        nf.append(n)
        ww.append(w)
        xs.append(x)
        groups += [k] * len(s['byqz'][k])
        scans += [f.scan for f in s['byqz'][k]]
    return ph.beam_response(np.concatenate(th), np.concatenate(nf), np.concatenate(ww), np.asarray(s['edges'], float),
                            np.concatenate(xs), iterations=iterations, scans=scans, groups=groups)[1]


def checked_iterations(s, ks):
    out = {k: fit_light(s, k) for k in ks}
    ref = fit_light(s, ITERATIONS)
    if not (np.array_equal(ref[0], s['light'][0]) and np.array_equal(ref[1], s['light'][1])):
        raise SystemExit('case 14: beam_response called as shared_beam does differs from shared_beam; not drawn')
    return out


def scattering(s, k, light):
    """Level ``k``'s S(2θ) under ``light``: ΣN / Σ W·R over its pixels in each bin of the shared grid, rows
    row_min..row_max (each level is one scan here, so its scan's scale is inside its S). (bin centres, S, used)."""
    theta, n, w, x = arrays(s, k)
    r = ph.light_at(light, x)
    edges = np.asarray(s['edges'], float)
    idx = np.digitize(theta, edges) - 1
    ok = np.isfinite(theta) & (idx >= 0) & (idx < len(edges) - 1)
    rw = (w * r[:, None, :])[ok]
    nb = len(edges) - 1
    sn = np.bincount(idx[ok], weights=n[ok], minlength=nb)
    sw = np.bincount(idx[ok], weights=rw, minlength=nb)
    seen = sum(np.bincount(np.unique(i[o]), minlength=nb) > 0 for i, o in zip(idx, ok))   # frames per bin
    used = (sw > 0) & (seen >= s['gp'].min_frames)
    return 0.5 * (edges[:-1] + edges[1:]), np.where(used, sn / np.where(used, sw, 1), np.nan), used


def per_column(s, k, light=None):
    """Rows summed, per frame and usable column of level ``k``: (2θ: the rows' mean, x, N, W, model W·S·R
    summed over the rows / W). The model needs ``light``."""
    theta, n, w, x = arrays(s, k)
    with np.errstate(invalid='ignore'):
        tt = np.nanmean(np.where(np.isfinite(theta), theta, np.nan), axis=1)
    N, W = n.sum(axis=1), w.sum(axis=1)
    model = None
    if light is not None:
        centres, S, used = scattering(s, k, light)
        edges = np.asarray(s['edges'], float)
        idx = np.clip(np.digitize(theta, edges) - 1, 0, len(S) - 1)
        Sp = np.where(np.isfinite(theta), np.nan_to_num(S[idx]), 0.0)
        r = ph.light_at(light, x)
        with np.errstate(invalid='ignore', divide='ignore'):
            model = (w * Sp).sum(axis=1) * r / np.where(W > 0, W, np.nan)
    return tt, x, N, W, model


def lit(light):
    x, r = (np.asarray(a, float) for a in light)
    return x[r > 0], r[r > 0]


# ---- case 12: where the light comes from -----------------------------------------------------------------------

def case12(out):
    s = nx()
    lv = s['byqz'][0]
    gp_ = s['gp']
    f0 = lv[0]
    g = f0.geom
    alpha = g.alpha
    s1v = f0.areainfo[1]
    ftp = ph.footprint_length(g, s1v, f0.s1_to_sample_mm)
    phys = ph.level_map(lv, gp_.row_min, gp_.row_max, response='physical', edges=s['edges'])[4]['physical']
    h_um, xc = phys['fwhm_um'], phys['centre_mm']
    along = h_um * 1e-3 / math.sin(alpha)
    xl, rl = lit(s['light'])
    stretch = [ph.lit_stretch(l) for l in s['byqz']]
    fig = pf.new_fig()
    gs = fig.add_gridspec(3, 3, left=0.07, right=0.97, top=0.9, bottom=0.11, hspace=0.6, wspace=0.34,
                          height_ratios=(1.0, 0.85, 1.05), width_ratios=(1, 1, 0.62))
    X0, X1 = -ftp / 2 - 14, ftp / 2 + 8
    # (a) side view: the beam band, its intensity, the surface
    a = fig.add_subplot(gs[0, :2])
    xx = np.linspace(X0, X1, 700)
    zmax_um = (ftp / 2 - X0) * math.tan(alpha) * 1e3 * 1.12
    zz = np.linspace(0, zmax_um, 300)
    XX, ZZ = np.meshgrid(xx, zz)
    u_um = (XX * math.sin(alpha) + ZZ * 1e-3 * math.cos(alpha)) * 1e3          # height in the beam (µm)
    uc_um = xc * math.sin(alpha) * 1e3
    inten = np.exp(-4 * math.log(2) * ((u_um - uc_um) / h_um) ** 2)
    inside = np.abs(u_um) <= s1v * 1e3 / 2
    a.imshow(np.where(inside, inten, np.nan), origin='lower', aspect='auto', extent=(X0, X1, 0, zmax_um),
             cmap='Oranges', vmin=0, vmax=1.15, interpolation='bilinear')
    for sgn in (-1, 1):                                                        # the band's edges (S1's shadow)
        x_hit = sgn * ftp / 2
        a.plot([X0, x_hit], [(x_hit - X0) * math.tan(alpha) * 1e3, 0], color=C['beam'], lw=1.1)
    a.plot([X0, xc], [(xc - X0) * math.tan(alpha) * 1e3, 0], color=C['beam'], lw=0.9, ls=(0, (4, 2)))
    a.axhline(0, color='#555555', lw=1.5)
    a.plot([-ftp / 2, ftp / 2], [0, 0], color=FILL['seen'], lw=5, solid_capstyle='butt')
    a.annotate('the beam\'s centre lands at x = %.1f mm' % xc, (xc, 0), xytext=(xc + 6, zmax_um * 0.55),
               fontsize=8.5, color=C['beam'], arrowprops=dict(arrowstyle='-', color=C['beam'], lw=0.6))
    a.text(-ftp / 2, -zmax_um * 0.1, 'footprint %.1f mm = S1\'s %.0f µm / sin α' % (ftp, s1v * 1e3), ha='left',
           va='top', fontsize=8.5, color=C['fp'])
    a.text(X1 - 1, zmax_um * 0.95, 'k_in at α = %.4f°: S1, %.0f mm upstream, passes %.0f µm of the beam' %
           (math.degrees(alpha), f0.s1_to_sample_mm, s1v * 1e3), fontsize=8.5, color=C['beam'], va='top', ha='right')
    a.set_xlim(X0, X1)
    a.set_ylim(-zmax_um * 0.3, zmax_um)
    a.set_ylabel('height above the\nsurface (µm)')
    a.tick_params(labelbottom=False)
    late = []

    def title_a():
        m = pf.plan_magnification(a) * 1e3                                    # µm on y, mm on x
        a.set_title('(a) Side view: a ray at height u in the beam lands at x = u / sin α (heights drawn ×%.0f)' % m,
                    fontsize=10.5, loc='left')
    late.append(title_a)
    # (a') the beam's height profile
    a2 = fig.add_subplot(gs[0, 2])
    uu = np.linspace(-s1v * 1e3 / 2, s1v * 1e3 / 2, 300)
    prof = np.exp(-4 * math.log(2) * ((uu - uc_um) / h_um) ** 2)
    a2.fill_betweenx(uu, 0, prof, color=FILL['footprint'])
    a2.plot(prof, uu, color=C['beam'], lw=1.6)
    a2.annotate('', (0.5, uc_um - h_um / 2), (0.5, uc_um + h_um / 2),
                arrowprops=dict(arrowstyle='<|-|>', color=C['beam'], lw=1, mutation_scale=9))
    a2.text(0.12, uc_um, 'FWHM\n%.0f µm' % h_um, fontsize=8.5, color=C['beam'], va='center')
    a2.axhline(0, color='#999999', lw=0.6, ls=':')
    a2.set_xlim(0, 1.15)
    a2.set_ylim(-s1v * 1e3 / 2 * 1.05, s1v * 1e3 / 2 * 1.05)
    a2.set_xlabel('relative intensity')
    a2.set_ylabel('height u in the beam (µm)')
    a2.set_title('(a\') The beam\'s height profile\n("physical"), cut by S1 to %.0f µm' % (s1v * 1e3),
                 fontsize=10, loc='left')
    # (b) the light along the footprint
    b = fig.add_subplot(gs[1, :2], sharex=a)
    gx = np.linspace(-ftp / 2, ftp / 2, 400)
    gg = np.exp(-4 * math.log(2) * ((gx - xc) / along) ** 2)
    gg = gg / np.exp(-4 * math.log(2) * ((xl - xc) / along) ** 2).mean() * rl.mean()
    b.plot(gx, gg, color=C['beam'], lw=1.3, ls='--', label='the profile of (a\') along x: FWHM %.0f µm / sin α = '
           '%.0f mm (scaled to R\'s mean)' % (h_um, along))
    b.step(xl, rl, where='mid', color=C['arm'], lw=1.8, label='R(x), the response "beam": one light for %s, '
           '%.0f mm bins' % (pair(), ph.BEAM_BIN_MM))
    for k, (st, col) in enumerate(zip(stretch, LEVEL_COL)):
        if st:
            yb = -0.1 - 0.18 * k
            b.plot(st, [yb, yb], color=col, lw=3, solid_capstyle='butt')
            b.text(st[0] - 1, yb, 'level %d\'s usable columns see' % (k + 1), fontsize=8, color=col, va='center',
                   ha='right')
    b.axvspan(-ftp / 2, ftp / 2, color=FILL['footprint'], alpha=0.25, lw=0)
    b.set_ylim(-0.5, max(rl.max(), gg.max()) * 1.4)
    b.axhline(0, color='#bbbbbb', lw=0.6)
    b.set_xlabel('x, the point on the beam axis (mm; 0 = the sample\'s centre, on the arm\'s axis)')
    b.set_ylabel('light (mean 1\nover R\'s bins)')
    b.legend(fontsize=8, loc='upper left')
    b.set_title('(b) So the light along the footprint is the beam\'s height profile, stretched 1 / sin α = %.0f×'
                % (1 / math.sin(alpha)), fontsize=10.5, loc='left')
    # (c) seen from the arm: the footprint turns with Det_Th
    c = fig.add_subplot(gs[2, :2])
    dth = np.array([math.degrees(f.geom.dth) for f in lv])
    picks = [lv[int(np.argmin(np.abs(dth - t)))] for t in (14.0, 18.0)]
    pts = (-10.0, 10.0, 30.0)
    STRETCH = 8.0

    def q(gf, p):                                       # lab point -> (along the arm, across towards higher 2θ)
        d_ = gf.dth
        return np.array([p[0] * math.cos(d_) + p[1] * math.sin(d_), -p[0] * math.sin(d_) + p[1] * math.cos(d_)])

    hits = {}
    for j, (f, col) in enumerate(zip(picks, (SHADES[2], SHADES[4]))):
        gf = f.geom
        ends = [q(gf, (sx * ftp / 2, 0.0)) for sx in (-1, 1)]
        c.plot(*np.array(ends).T, color=col, lw=4, solid_capstyle='butt', alpha=0.85)
        for xp in pts:
            cc = ph.column_at_source(gf, xp)
            r = ph.ray_geometry(gf, gf.r0, cc)
            c.plot(*np.array([q(gf, r.source), q(gf, r.slit), q(gf, r.pixel)]).T, color=col, lw=1.0)
            c.plot(*q(gf, r.source), 'o', color=col, ms=3.5)
            hits[(j, xp)] = (q(gf, r.pixel), cc)
        cols = ph.frame_columns(f, pf.NC)
        det = [q(gf, ph.ray_geometry(gf, gf.r0, cc).pixel) for cc in (cols[0] - 0.5, cols[-1] + 0.5)]
        c.plot(*np.array(det).T, color=C['det'], lw=5, solid_capstyle='butt', alpha=0.5)
        e0 = q(gf, ((1 if j else -1) * ftp / 2, 0.0))
        c.annotate('the footprint at Det_Th %.1f°' % math.degrees(gf.dth), e0, textcoords='offset points',
                   xytext=(8, 0), ha='left', va='center', fontsize=8.2, color=col)
    s4 = q(picks[0].geom, ph.ray_geometry(picks[0].geom, picks[0].geom.r0, picks[0].geom.c0).slit_centre)
    c.plot(*s4, 'o', color='k', ms=4, zorder=5)
    c.annotate('S4', s4, textcoords='offset points', xytext=(0, -12), ha='center', fontsize=9)
    for xp in pts:
        (p0, c0_), (p1, c1_) = hits[(0, xp)], hits[(1, xp)]
        c.annotate('%+.0f mm: %.0f → %.0f' % (xp, c0_, c1_), (max(p0[0], p1[0]), 0.5 * (p0[1] + p1[1])),
                   textcoords='offset points', xytext=(10, 0), va='center', fontsize=8.2, color=SHADES[4])
    top = max(hits[(0, pts[-1])][0][1], hits[(1, pts[-1])][0][1])
    c.annotate('x: the column at %.0f° → %.0f°' % (dth[0], dth[-1]), (hits[(1, pts[-1])][0][0], top),
               textcoords='offset points', xytext=(10, 13), fontsize=8.2, color=SHADES[4])
    c.annotate('the detector\'s usable columns', det[0], textcoords='offset points', xytext=(0, -9), ha='center',
               va='top', fontsize=8, color=C['det'])
    c.set_aspect(STRETCH)
    c.set_xlim(-45, 700)
    c.set_ylim(-13, 13)
    c.set_xlabel('along the arm (mm)')
    c.set_ylabel('across the arm (mm)')
    c.axhline(0, color='#dddddd', lw=0.6, zorder=0)

    def title_c():
        m = pf.plan_magnification(c)
        c.set_title('(c) Seen from the arm (across the arm drawn ×%.0f): the footprint turns with Det_Th, and each '
                    'point\nlands on another column' % m, fontsize=10.5, loc='left')
    late.append(title_c)
    # (d) frame by frame: the column that sees a point, and its 2θ
    d = fig.add_subplot(gs[1:, 2])
    for xp, col in zip((-10.0, 0.0, 10.0, 20.0, 30.0), SHADES):
        cc = np.array([ph.column_at_source(f.geom, xp) for f in lv])
        d.plot(dth, cc, color=col, lw=1.8, label='x = %+.0f mm' % xp)
    lo = [ph.frame_columns(f, pf.NC)[0] for f in lv]
    hi = [ph.frame_columns(f, pf.NC)[-1] for f in lv]
    d.fill_between(dth, lo, hi, color=FILL['detector'], alpha=0.6, lw=0, label='usable columns')
    d.set_xlabel('Det_Th of the frame (deg)')
    d.set_ylabel('the column that sees the point x')
    d.legend(fontsize=7.5, loc='upper left', ncol=2)
    yl = d.get_ylim()
    d.set_ylim(yl[0], yl[1] + 0.3 * (yl[1] - yl[0]))
    t10 = [math.degrees(ph.ray_geometry(f.geom, f.geom.r0, ph.column_at_source(f.geom, 10.0)).two_theta)
           for f in (lv[0], lv[-1])]
    d.set_title('(d) Over the scan, x = 0 stays\non c0; x = 10 mm is seen\nat 2θ %.2f° → %.2f°'
                % tuple(t10), fontsize=10, loc='left')
    pf.caption(fig, 'Case 12 — Where the light on the footprint comes from, and where it lands',
               'The beam\'s height profile is spread along the footprint by 1 / sin α; through S4 each footprint '
               'point is seen by another column, at another 2θ, in every frame.',
               'footprint_length, level_map(response=\'physical\', \'beam\'), shared_beam, lit_stretch, ray_geometry, '
               'column_at_source, frame_columns', pf.provenance(f0))
    pf.save(fig, [], os.path.join(out, 'case12_where_the_light_comes_from.png'), late=late)


# ---- case 13: the model -------------------------------------------------------------------------------------------

def case13(out):
    s = nx()
    gp_ = s['gp']
    lv = s['byqz'][0]
    light = s['light']
    dth = np.array([math.degrees(f.geom.dth) for f in lv])
    k = int(np.argmin(np.abs(dth - 16.0)))
    f = lv[k]
    cols = ph.frame_columns(f, pf.NC)
    tt, x, N, W, model = per_column(s, 0, light)
    fig = pf.new_fig()
    gs = fig.add_gridspec(2, 2, left=0.07, right=0.97, top=0.86, bottom=0.11, hspace=0.55, wspace=0.28,
                          width_ratios=(0.8, 1.2))
    # (a) the frame
    a = fig.add_subplot(gs[0, 0])
    im = a.imshow(np.log10(np.maximum(f.counts, 0.5)), origin='lower', aspect='auto', cmap='magma',
                  interpolation='nearest')
    for cc in (cols[0] - 0.5, cols[-1] + 0.5):
        a.axvline(cc, color=C['det'], lw=1.2, ls='--')
    for rr in (gp_.row_min - 0.5, gp_.row_max + 0.5):
        a.axhline(min(rr, f.counts.shape[0] - 0.5), color='#9ecae1', lw=1.0)
    a.plot(f.geom.c0, f.geom.r0, '+', color='w', ms=9, mew=1.5)
    a.annotate('direct beam (c0, r0)', (f.geom.c0, f.geom.r0), textcoords='offset points', xytext=(-6, 12),
               ha='right', color='w', fontsize=8)
    a.annotate('usable columns %d–%d' % (cols[0], cols[-1]), (cols[-1], f.counts.shape[0] * 0.92),
               textcoords='offset points', xytext=(4, 0), color=C['det'], fontsize=8.5, ha='left',
               path_effects=pf.HALO)
    cb = fig.colorbar(im, ax=a, pad=0.02)
    cb.set_label('log₁₀ counts')
    a.set_xlabel('detector column')
    a.set_ylabel('detector row (β rises upwards)')
    a.set_title('(a) One frame (Det_Th %.1f°): rows %d–%d are summed\nfor the drawing (the fit uses every pixel)'
                % (dth[k], gp_.row_min, min(gp_.row_max, f.counts.shape[0] - 1)), fontsize=10.5, loc='left')
    # (b) that frame, column by column: N/W = S(2θ) · R(x)
    b = fig.add_subplot(gs[0, 1])
    sel = cols
    ref = np.nanmedian(N[k, sel] / W[k, sel])
    b.plot(sel, N[k, sel] / W[k, sel] / ref, 'o', ms=3.2, color=C['ray'], label='N / W of each column (counts over '
           'weight: monitor × footprint area × polarisation)')
    b.plot(sel, model[k, sel] / ref, color=C['beam'], lw=1.5, label='the model: S(2θ) × R(x), fitted on all frames')
    r = ph.light_at(light, x)[k, sel]
    b.plot(sel, r / np.nanmedian(r), color=C['arm'], lw=1.2, ls='--',
           label='R(x) alone: the light at the point each column sees (median 1)')
    b.set_yscale('log')
    b.set_xlabel('detector column')
    b.set_ylabel('relative to the frame\'s median')
    top = b.secondary_xaxis('top', functions=(lambda c_: np.interp(c_, sel, tt[k, sel]),
                                              lambda t_: np.interp(t_, tt[k, sel], sel)))
    top.set_xlabel('2θ of the column (deg)', fontsize=9)
    bot = b.secondary_xaxis(-0.17, functions=(lambda c_: np.interp(c_, sel, x[k, sel]),
                                              lambda t_: np.interp(t_, x[k, sel], sel)))
    xr = x[k, sel]
    bot.set_xticks([v for v in range(-30, 40, 10) if np.nanmin(xr) <= v <= np.nanmax(xr)])
    bot.set_xlabel('x, the footprint point the column sees (mm)', fontsize=9)
    b.legend(fontsize=7.8, loc='lower left')
    yl = b.get_ylim()
    b.set_ylim(yl[0] / 1.6, yl[1] * 1.2)
    b.set_title('(b) Each column has a 2θ and an x: N = W · S(2θ) · R(x)', fontsize=10.5, loc='left', pad=24)
    # (c) the (2θ, x) plane
    c = fig.add_subplot(gs[1, 0])
    allv = []
    for kk, (ttk, xk, Nk, Wk) in enumerate(zip(tt, x, N, W)):
        ok = np.isfinite(ttk) & np.isfinite(xk) & (Wk > 0)
        allv.append(np.log10(np.maximum(Nk[ok], 0.5) / Wk[ok]))
    vmin, vmax = np.percentile(np.concatenate(allv), [2, 99.5])
    for kk, (ttk, xk, Nk, Wk) in enumerate(zip(tt, x, N, W)):
        ok = np.isfinite(ttk) & np.isfinite(xk) & (Wk > 0)
        scat = c.scatter(ttk[ok], xk[ok], c=np.log10(np.maximum(Nk[ok], 0.5) / Wk[ok]), s=5, marker='s', lw=0,
                         cmap='viridis', vmin=vmin, vmax=vmax)
    ok = np.isfinite(tt[k]) & np.isfinite(x[k])
    c.plot(tt[k][ok], x[k][ok], color='w', lw=2.6)
    c.plot(tt[k][ok], x[k][ok], color=C['ray'], lw=1.0)
    c.annotate('the frame of (a), (b)', (tt[k][ok][0], x[k][ok][0]), textcoords='offset points', xytext=(-6, -2),
               ha='right', va='top', fontsize=8.5, path_effects=pf.HALO)
    pk = float(centres_peak(s, light))
    c.axvline(pk, color=C['beam'], lw=0.8, ls=':')
    _, rod = rod_by_frame(s, light)
    c.annotate('a rod at %.2f°:\none 2θ at every x\n(not x > %.0f mm:\ncase 15)'
               % (pk, rod[rod[:, 2] < 0.5, 1].min()), (pk, -8),
               xytext=(pk + 1.15, np.nanmin(x) + 0.5), ha='left', va='bottom', fontsize=8.2, color=C['beam'],
               path_effects=pf.HALO, arrowprops=dict(arrowstyle='->', color=C['beam'], lw=0.8))
    cb = fig.colorbar(scat, ax=c, pad=0.02)
    cb.set_label('log₁₀ N / W, rows summed')
    c.set_xlabel('2θ of the column (deg)')
    c.set_ylabel('x, the footprint point it sees (mm)')
    c.set_title('(c) All %d frames: each samples (2θ, x) along its own line' % len(lv), fontsize=10.5, loc='left')
    # (d) slices: at one 2θ the frames trace R(x); at one x they trace S(2θ)
    sub = gs[1, 1].subgridspec(2, 1, hspace=0.6)
    d1, d2 = fig.add_subplot(sub[0]), fig.add_subplot(sub[1])
    xl, rl = lit(light)
    theta, n, w, xpx = arrays(s, 0)
    edges = np.asarray(s['edges'], float)
    idx = np.digitize(theta, edges) - 1
    cent = 0.5 * (edges[:-1] + edges[1:])
    cS, S, usedS = scattering(s, 0, light)
    broad = cS[usedS][(cS[usedS] > pk - 1.6) & (cS[usedS] < pk - 0.6)]
    s_broad = S[usedS][(cS[usedS] > pk - 1.6) & (cS[usedS] < pk - 0.6)]
    for t0_, col in ((float(broad[np.argmax(s_broad)]), C['beam']), (pk + 0.8, C['comp'])):
        bb = int(np.digitize(t0_, edges) - 1)
        xs_, ys_ = [], []
        for kk in range(len(lv)):
            m = idx[kk] == bb
            if m.sum() == 0:
                continue
            cw = m.any(axis=0)
            xs_.append(np.nanmean(xpx[kk][cw]))
            ys_.append(n[kk][m].sum() / w[kk][m].sum())
        ys_ = np.array(ys_)
        sc_ = np.exp(np.mean(np.log(np.maximum(ys_, 1e-300)) - np.log(np.interp(xs_, xl, rl))))
        d1.plot(xs_, ys_ / sc_, 'o', ms=3.5, color=col, label='the frames\' pixels in the 2θ bin at %.2f°' % cent[bb])
    d1.step(xl, rl, where='mid', color=C['arm'], lw=1.4, label='R(x)')
    d1.set_xlabel('x (mm)')
    d1.set_ylabel('N / W, scaled')
    d1.legend(fontsize=7.5, loc='upper center', ncol=3)
    yl = d1.get_ylim()
    d1.set_ylim(0, yl[1] * 1.35)
    d1.set_title('(d) Hold 2θ fixed: across the frames, N / W traces the light R(x)', fontsize=10, loc='left')
    xbin = ph.BEAM_BIN_MM
    span = []
    for x0_, col in ((xl[np.argmax(rl)], C['arm']), (xl[np.argmax(rl)] + 18, C['det'])):
        ts_, ys_ = [], []
        for kk in range(len(lv)):
            cw = np.isfinite(xpx[kk]) & (np.abs(xpx[kk] - x0_) <= xbin / 2)
            if not cw.any():
                continue
            m = np.isfinite(theta[kk]) & cw[None, :]
            ts_.append(np.nanmean(theta[kk][m]))
            ys_.append(n[kk][m].sum() / w[kk][m].sum())
        ts_, ys_ = np.array(ts_), np.array(ys_)
        ref_ = np.interp(ts_, cS[usedS], S[usedS])
        sc_ = np.exp(np.mean(np.log(np.maximum(ys_, 1e-300)) - np.log(ref_)))
        d2.plot(ts_, ys_ / sc_, 'o', ms=3.5, color=col, label='the frames\' columns that see x = %.1f mm' % x0_)
        span += [ts_.min(), ts_.max()]
    d2.plot(cS[usedS], S[usedS], color=C['beam'], lw=1.3, label='S(2θ)')
    d2.set_xlim(min(span) - 0.15, max(span) + 0.15)
    d2.set_yscale('log')
    d2.set_xlabel('2θ (deg)')
    d2.set_ylabel('N / W, scaled')
    d2.legend(fontsize=7.5, loc='upper left')
    d2.set_title('Hold x fixed: across the frames, N / W traces the scattering S(2θ)', fontsize=10, loc='left')
    pf.caption(fig, 'Case 13 — The model of the response "beam": counts = W × S(2θ) × R(x)',
               'Through S4 each column looks at one 2θ and one footprint point x; Det_Th moves both, so the frames '
               'sample S at many x and R at many 2θ, and the two can be told apart.',
               'frame_columns, _level_arrays (N, W, 2θ), source_positions, shared_beam, light_at', pf.provenance(f))
    pf.save(fig, [], os.path.join(out, 'case13_the_model.png'))


def centres_peak(s, light):
    c, S, used = scattering(s, 0, light)
    return c[used][np.nanargmax(S[used])]


ROD_HALF, BG_IN, BG_OUT = 0.15, 0.25, 0.5    # deg from the rod: its columns, and the background's on either side


def rod_by_frame(s, light):
    """Level 1, every frame whose columns hold the rod (S's highest bin) and its background on either side, with
    the light divided out: (Det_Th deg, x mm the rod's columns see, the rod's mean height above the background's
    median, the background's median), both over the same of S(2θ): 1 where the frame follows S·R."""
    tt, x, N, W, _ = per_column(s, 0)
    c, S, used = scattering(s, 0, light)
    pk = c[used][np.nanargmax(S[used])]
    d = np.abs(c - pk)
    s_bg = np.nanmedian(S[used & (d > BG_IN) & (d < BG_OUT)])
    s_rod = np.nanmean(S[used & (d < ROD_HALF)]) - s_bg
    r = ph.light_at(light, x)
    rows = []
    for k, f in enumerate(s['byqz'][0]):
        ok = np.isfinite(tt[k]) & (W[k] > 0) & (r[k] > 0)
        dk = np.abs(tt[k] - pk)
        rc, bc = ok & (dk < ROD_HALF), ok & (dk > BG_IN) & (dk < BG_OUT)
        if not (rc.sum() >= 6 and bc.sum() >= 4 and np.nanmin(tt[k][ok]) < pk - ROD_HALF
                and np.nanmax(tt[k][ok]) > pk + ROD_HALF):
            continue
        y = N[k] / np.where(ok, W[k] * r[k], np.nan)
        bg = np.nanmedian(y[bc])
        rows.append((math.degrees(f.geom.dth), float(np.mean(x[k][rc])), (np.nanmean(y[rc]) - bg) / s_rod,
                     bg / s_bg))
    return pk, np.array(rows)


# ---- case 14: the fit -------------------------------------------------------------------------------------------

def case14(out):
    s = nx()
    gp_ = s['gp']
    ks = (1, 2, 3, 5, ITERATIONS)
    its = checked_iterations(s, ks)
    fig = pf.new_fig()
    gs = fig.add_gridspec(2, 2, left=0.07, right=0.97, top=0.9, bottom=0.11, hspace=0.42, wspace=0.26)
    # (a) R after each round
    a = fig.add_subplot(gs[0, 0])
    for kk, col in zip(ks, SHADES):
        xl, rl = lit(its[kk])
        a.step(xl, rl, where='mid', color=col, lw=1.6 if kk == ITERATIONS else 1.1,
               label='after %d round%s%s' % (kk, '' if kk == 1 else 's', ' (the reader)' if kk == ITERATIONS else ''))
    a.text(0.02, 0.04, 'Start with R = 1. Then, in turn:\n'
           '  S(2θ) = Σ N / Σ W·R   over each level\'s pixels in a 2θ bin\n'
           '  R(x)  = Σ N / Σ W·S   over the pixels whose column sees x\n'
           '  R scaled to mean 1 over its lit bins; each scan its own scale',
           transform=a.transAxes, fontsize=8.2, family='monospace', va='bottom',
           bbox=dict(boxstyle='round', fc='white', ec='#cccccc'))
    a.set_xlabel('x, the point on the beam axis (mm)')
    a.set_ylabel('R(x), the light')
    a.legend(fontsize=8, loc='upper right')
    yl = a.get_ylim()
    a.set_ylim(yl[0] - 0.55 * (yl[1] - yl[0]), yl[1])
    a.set_yticks([t for t in np.arange(0, 2.01, 0.25) if t <= yl[1]])
    a.set_title('(a) The light, found round by round (one R for %s)' % pair(), fontsize=10.5, loc='left')
    # (b) S per level
    b = fig.add_subplot(gs[0, 1])
    for k, col in enumerate(LEVEL_COL):
        for kk, ls, lw in ((1, (0, (3, 2)), 0.9), (ITERATIONS, '-', 1.5)):
            cS, S, used = scattering(s, k, its[kk])
            lv = s['byqz'][k]
            b.plot(cS[used], S[used] * lv[0].monitor, color=col, ls=ls, lw=lw,
                   label='level %d (scan %d, %d frame%s), after %d round%s' % (
                       k + 1, lv[0].scan, len(lv), '' if len(lv) == 1 else 's', kk, '' if kk == 1 else 's'))
    b.set_yscale('log')
    b.set_xlabel('2θ (deg; bins one column wide, shared by the levels)')
    b.set_ylabel('S(2θ) × the level\'s first monitor\n(a pixel\'s counts at W = R = 1 per monitor)')
    b.legend(fontsize=7.8, loc='lower left')
    b.set_title('(b) The scattering, one S(2θ) for each Qz level (bins %d or more frames see)' % gp_.min_frames,
                fontsize=10.5, loc='left')
    # (c) convergence, and the frames' agreement
    sub = gs[1, 0].subgridspec(1, 2, wspace=0.42)
    c, c2 = fig.add_subplot(sub[0]), fig.add_subplot(sub[1])
    rounds = np.arange(1, 31)
    prev = None
    ch = []
    for kk in rounds:
        cur = fit_light(s, int(kk))[1]
        if prev is not None:
            m = (cur > 0) & (prev > 0)
            ch.append(np.max(np.abs(cur[m] - prev[m])))
        prev = cur
    c.semilogy(rounds[1:], ch, 'o-', ms=3, color=C['arm'])
    c.axvline(ITERATIONS, color='#999999', lw=0.8, ls='--')
    c.annotate('the reader\nstops: %d' % ITERATIONS, (ITERATIONS, 1), xycoords=('data', 'axes fraction'),
               textcoords='offset points', xytext=(4, -24), fontsize=8.2, color='#666666')
    c.set_xlabel('round')
    c.set_ylabel('largest change of R(x)\nfrom the round before (mean 1)')
    c.set_title('(c) It settles geometrically,', fontsize=10.5, loc='left')
    for k, col in enumerate(LEVEL_COL):
        chis = []
        for kk in (0, 1, 2, 3, 5, 10, ITERATIONS):
            if kk == 0:
                info = ph.level_map(s['byqz'][k], gp_.row_min, gp_.row_max, response='none', edges=s['edges'])[4]
            else:
                info = ph.level_map(s['byqz'][k], gp_.row_min, gp_.row_max, response='beam', edges=s['edges'],
                                    beam_light=fit_light(s, kk))[4]
            chis.append((kk, info['consistency_chi2']))
        c2.plot(*zip(*chis), 's-', ms=4, lw=1, color=col, label='level %d' % (k + 1))
    c2.set_ylabel('χ²/dof of the frames about the map')
    c2.set_xlabel('round (0: no light, R = 1)')
    c2.set_yscale('log')
    c2.legend(fontsize=8, loc='upper right')
    c2.set_title('and the frames agree after 2', fontsize=10.5, loc='left')
    # (d) one light for the set
    d = fig.add_subplot(gs[1, 1])
    own = [ph.level_map(lv, gp_.row_min, gp_.row_max, response='beam', edges=s['edges'])[4]['beam']
           for lv in s['byqz']]
    xl, rl = lit(s['light'])
    d.step(xl, rl, where='mid', color=C['ray'], lw=2.0, label='one light for the set (the default since #500)')
    for k, (bm, col) in enumerate(zip(own, LEVEL_COL)):
        x1, r1 = lit((bm['x_mm'], bm['response']))
        lv = s['byqz'][k]
        d.step(x1, r1, where='mid', color=col, lw=1.1, ls='-' if k == 0 else (0, (3, 1.5)),
               label='level %d on its own (%d frames, Det_Th %.1f–%.1f°)' % (
                   k + 1, len(lv), math.degrees(lv[0].geom.dth), math.degrees(lv[-1].geom.dth)))
    je, js = s['join_each']['middle Qz'], s['join_shared']['middle Qz']
    bias, nsets = {}, set()
    with open(os.path.join(STUDY, 'shared_light_500_summary.csv'), encoding='utf-8') as fh:
        for row in csv.DictReader(fh):
            if row['layout'].startswith('NX') and row['light'] == 'NX beam' and float(row['header_mm']) == 271.0:
                bias[row['setting']] = float(row['join_bias_mean'])
                nsets.add(int(row['sets']))
    d.text(0.02, 0.03, 'The join, level 2 over level 1, on %s: %.4f ± %.4f with each level\'s own light,\n'
           '%.4f ± %.4f with one light. On synthetic sets of this layout (#500, %s sets) the\njoin read %+.1f %% '
           'with each level\'s own light, %+.1f %% with one.' % (
               pair(), je[0], je[1], js[0], js[1], '/'.join(map(str, sorted(nsets))), 100 * bias['each'],
               100 * bias['shared']),
           transform=d.transAxes, fontsize=8, va='bottom', bbox=dict(boxstyle='round', fc='white', ec='#cccccc'))
    d.set_xlabel('x, the point on the beam axis (mm)')
    d.set_ylabel('R(x)')
    d.legend(fontsize=7.8, loc='upper right')
    yl = d.get_ylim()
    d.set_ylim(yl[0] - 0.5 * (yl[1] - yl[0]), yl[1] + 0.25 * (yl[1] - yl[0]))
    d.set_yticks([t for t in np.arange(0, 2.01, 0.25) if t <= d.get_ylim()[1]])
    d.set_title('(d) A short level can\'t tell its light from its scattering: one light for all', fontsize=10.5,
                loc='left')
    pf.caption(fig, 'Case 14 — The fit: the scattering and the light in turn, one light for every Qz level',
               'S(2θ) per level and R(x) for the set are found alternately; a level of a few frames at one Det_Th '
               'can\'t separate them, so all levels share the light (#500).',
               'beam_response (called as shared_beam calls it, and checked equal), shared_beam, level_map, light_at;'
               ' gid.pinhole_patch (the joins)', pf.provenance(s['byqz'][0][0]))
    pf.save(fig, [], os.path.join(out, 'case14_the_fit.png'))


# ---- case 15: the checks -----------------------------------------------------------------------------------------

def synthetic_set(root, seed=1):
    """NX 11 + 12's layout with NX's beam (#500's set): Poisson counts with ``seed``, the expected counts with None."""
    from synthetic import gid_pinhole as gp
    from gid_defaults_483 import LEVEL_SCALES
    spec, truth = gp.make_set(root, levels=2, points=41, seed=seed, level_scales=list(LEVEL_SCALES),
                              beam=gp.NX_BEAM, stopped=gp.NX_STOPPED)
    s = patched_set(spec, truth.scan_numbers(), gm.GIDParams.for_detector((487, 195)))
    s.update(spec=spec, truth=truth)
    return s


def map_over_truth(syn, response):
    """The patched map (``Experiment.gid``, the window's patch) summed over β, over the truth binned the same way
    (``GIDTruth.binned_map``), median 1: (2θ of the map's columns, the ratio)."""
    from lss_core.experiment import Experiment
    res = Experiment(syn['spec']).gid(syn['truth'].scan_numbers(),
                                      params=replace(gm.GIDParams.for_detector((487, 195)), response=response))
    ref = syn['truth'].binned_map(res.x, res.y)
    dat = np.asarray(res.data, float)
    ok = np.isfinite(dat) & np.isfinite(ref)
    prof, tru = np.where(ok, dat, 0).sum(axis=0), np.where(ok, ref, 0).sum(axis=0)
    m = tru > 0
    q = prof[m] / tru[m]
    return np.asarray(res.x, float)[0][m], q / np.median(q)


def case15(out):
    from matplotlib import colors as mcolors, ticker
    from synthetic import gid_pinhole as gp
    s = nx()
    gp_ = s['gp']
    lv = s['byqz'][0]
    light = s['light']
    fig = pf.new_fig()
    gs = fig.add_gridspec(2, 1, left=0.06, right=0.97, top=0.88, bottom=0.11, hspace=0.45)
    top = gs[0].subgridspec(1, 3, width_ratios=(1.3, 0.85, 1.2), wspace=0.42)
    bot = gs[1].subgridspec(1, 2, wspace=0.26)
    # (a) what the model leaves, every frame in the (2θ, x) plane
    a = fig.add_subplot(top[0])
    tt, x, N, W, model = per_column(s, 0, light)
    pk, rod = rod_by_frame(s, light)
    lo_q = 0.6
    norm = mcolors.LogNorm(vmin=lo_q, vmax=1 / lo_q)
    qs, ns = [], []
    for k in range(len(lv)):
        with np.errstate(invalid='ignore', divide='ignore'):
            q = N[k] / np.where(W[k] > 0, W[k], np.nan) / model[k]
        ok = np.isfinite(tt[k]) & np.isfinite(x[k]) & np.isfinite(q) & (q > 0)
        scat = a.scatter(tt[k][ok], x[k][ok], c=np.clip(q[ok], lo_q, 1 / lo_q), s=5, marker='s', lw=0,
                         cmap='RdBu_r', norm=norm)
        qs.append(q[ok])
        ns.append(N[k][ok] / q[ok])                     # the model's expected counts of the column
    qs, ns = np.concatenate(qs), np.concatenate(ns)
    BAND = 0.2
    share = float(np.mean(np.abs(qs - 1) < BAND))
    noise = float(np.mean([math.erf(BAND * math.sqrt(v) / math.sqrt(2)) for v in ns]))   # Poisson, Gaussian approx.
    within = '%.0f %% of its %d columns within ±%.0f %% of 1\n(counting noise alone: %.0f %%)' % (
        100 * share, len(qs), 100 * BAND, 100 * noise)
    cb = fig.colorbar(scat, ax=a, pad=0.02)
    cb.set_ticks([0.6, 0.8, 1, 1.25, 1.6])
    cb.ax.yaxis.set_major_formatter(ticker.FormatStrFormatter('%.2g'))
    cb.ax.yaxis.set_minor_formatter(ticker.NullFormatter())
    cb.set_label('N / (W·S·R): the frame over the model')
    far = rod[rod[:, 2] < 0.5]
    a.axvline(pk, color=C['beam'], lw=0.8, ls=':')
    xlo, xhi = np.nanmin(x), np.nanmax(tt)
    a.annotate('the rod (%.2f°)\nis missing where\nx > %.0f mm' % (pk, far[:, 1].min()), (pk + 0.05, far[:, 1].mean()),
               xytext=(xhi, xlo + 13), ha='right', va='bottom', fontsize=8.2, color=C['beam'],
               path_effects=pf.HALO, arrowprops=dict(arrowstyle='->', color=C['beam'], lw=0.8))
    a.annotate('the light\'s edge: sharper\nthan R\'s 1 mm bins', (pk - 0.6, xlo + 0.6), xytext=(xhi, xlo + 1),
               ha='right', va='bottom', fontsize=8.2, color=C['ray'], path_effects=pf.HALO,
               arrowprops=dict(arrowstyle='->', color=C['ray'], lw=0.8))
    a.set_xlabel('2θ of the column (deg)')
    a.set_ylabel('x, the footprint point it sees (mm)')
    a.set_title('(a) What the model leaves: level 1, %d frames' % len(lv), fontsize=10.5, loc='left')
    a.text(0, -0.2, within, transform=a.transAxes, fontsize=8.2, va='top')
    # (a') the rod frame by frame
    a2 = fig.add_subplot(top[1])
    a2.axhline(1, color='#999999', lw=0.8)
    a2.axhline(0, color='#cccccc', lw=0.6)
    a2.plot(rod[:, 1], rod[:, 3], 's', ms=3.4, color=C['arm'], label='its background (%.2f–%.2f° off)'
            % (BG_IN, BG_OUT))
    a2.plot(rod[:, 1], rod[:, 2], 'o', ms=4, color=C['beam'], label='the rod above it (±%.2f°)' % ROD_HALF)
    order = np.argsort(rod[:, 1])
    rx_, rd_ = rod[order, 1], rod[order, 0]
    sec = a2.secondary_xaxis('top', functions=(lambda v: np.interp(v, rx_, rd_),
                                                lambda v: np.interp(v, rd_[::-1], rx_[::-1])))
    sec.set_xticks([t for t in (15.5, 16.0, 16.5, 17.0) if rd_.min() <= t <= rd_.max()])
    sec.tick_params(labelsize=8.5)
    a2.invert_xaxis()                                                         # the scan's order, left to right
    a2.set_xlabel('x the rod\'s columns see (mm)')
    a2.set_ylabel('divided by R(x), over the same of S\n(1: the frame follows S·R)')
    a2.legend(fontsize=7.4, loc='upper left')
    yl = a2.get_ylim()
    a2.set_ylim(yl[0] - 0.75 * (yl[1] - yl[0]), yl[1] + 0.3 * (yl[1] - yl[0]))
    a2.set_yticks([t for t in np.arange(-0.5, 2.51, 0.5) if yl[0] - 0.1 <= t <= yl[1] + 0.3 * (yl[1] - yl[0])])
    a2.text(0.03, 0.03, 'the rod: %.2f to %.2f in the %d first frames\n(Det_Th ≤ %.1f°), %.2f to %.2f after;\n'
            'its background %.2f to %.2f in all.\nx, column and time move together\nin one scan: this set can\'t say\n'
            'which the rod follows.'
            % (far[:, 2].min(), far[:, 2].max(), len(far), far[:, 0].max(), rod[rod[:, 2] >= 0.5, 2].min(),
               rod[rod[:, 2] >= 0.5, 2].max(), rod[:, 3].min(), rod[:, 3].max()), transform=a2.transAxes,
            fontsize=7.6, va='bottom')
    a2.set_title('(a\') The rod, frame by frame\n(top axis: the frame\'s Det_Th, deg)', fontsize=10.5, loc='left')
    # (b) the frames' agreement, response by response
    b = fig.add_subplot(top[2])
    rows = []
    for name, kw in (('none', dict(response='none')), ('fit: a factor\nper column', dict(response='fit')),
                     ('beam: each\nlevel\'s light', dict(response='beam')),
                     ('beam: one\nlight (default)', dict(response='beam', beam_light=light))):
        rows.append((name, [ph.level_map(l, gp_.row_min, gp_.row_max, edges=s['edges'], **kw)[4]['consistency_chi2']
                            for l in s['byqz']]))
    wbar = 0.38
    for k, col in enumerate(LEVEL_COL):
        vals = [v[k] for _, v in rows]
        xs_ = np.arange(len(rows)) + (k - 0.5) * wbar
        b.bar(xs_, vals, wbar, color=col, alpha=0.85, label='level %d (%d frames)' % (k + 1, len(s['byqz'][k])))
        for xv, v in zip(xs_, vals):
            b.text(xv, v * 1.08, '%.2f' % v, ha='center', fontsize=7.8, color=col)
    b.axhline(1, color='#999999', lw=0.8, ls='--')
    b.set_yscale('log')
    b.set_xticks(range(len(rows)))
    b.set_xticklabels([n for n, _ in rows], fontsize=8)
    b.set_ylabel('χ²/dof of the frames about the level\'s map')
    b.set_ylim(0.5, max(max(v) for _, v in rows) * 6)
    b.legend(fontsize=7.8, loc='upper right', bbox_to_anchor=(1.0, 0.8))
    b.text(0.03, 0.97, 'Level 2\'s 4 frames at one Det_Th agree with\na light of their own by construction; "fit"\n'
           'frees ~100 column factors, "beam" ~%d bins of x.' % len(lit(light)[0]), transform=b.transAxes,
           fontsize=7.8, va='top')
    b.set_title('(b) How well the frames agree (1: counting noise)', fontsize=10.5, loc='left')
    # (c), (d): synthetic sets with a known light
    tmp = tempfile.mkdtemp(prefix='case15_')
    try:
        syn = synthetic_set(os.path.join(tmp, 'set'))
        c = fig.add_subplot(bot[0])
        xl, rl = lit(syn['light'])
        cen, fw = gp.NX_BEAM
        truth = np.exp(-4 * math.log(2) * ((xl - cen) / fw) ** 2)
        truth = truth / truth.mean()
        gq = syn['gp']
        own2 = ph.level_map(syn['byqz'][1], gq.row_min, gq.row_max, response='beam', edges=syn['edges'])[4]['beam']
        x2, r2 = lit((own2['x_mm'], own2['response']))
        c.plot(xl, truth, color=C['det'], lw=2.4, alpha=0.6, label='the truth: the generator\'s Gaussian, centre %.1f '
               'mm, FWHM %.0f mm (mean 1 here)' % (cen, fw))
        c.step(xl, rl, where='mid', color=C['ray'], lw=1.4, label='one light for the set: rms %.3f from the truth'
               % float(np.sqrt(np.mean((rl - truth) ** 2))))
        t2 = np.exp(-4 * math.log(2) * ((x2 - cen) / fw) ** 2)
        t2 = t2 / t2.mean()
        c.step(x2, r2, where='mid', color=LEVEL_COL[1], lw=1.0, ls=(0, (3, 1.5)),
               label='level 2 on its own (%d frames): rms %.3f' % (len(syn['byqz'][1]),
                                                                   float(np.sqrt(np.mean((r2 - t2) ** 2)))))
        c.set_xlabel('x, the point on the beam axis (mm)')
        c.set_ylabel('R(x)')
        c.legend(fontsize=7.6, loc='lower center')
        yl = c.get_ylim()
        c.set_ylim(yl[0] - 0.45 * (yl[1] - yl[0]), yl[1])
        c.set_yticks([t for t in np.arange(0, 2.01, 0.25) if t <= yl[1]])
        c.set_title('(c) Known truth (synthetic, NX 11 + 12\'s layout and beam): the light found', fontsize=10.5,
                    loc='left')
        # (d) the patched map against the truth, response by response: no counting noise, and with it
        exact = synthetic_set(os.path.join(tmp, 'exact'), seed=None)
        d = fig.add_subplot(bot[1])
        pct = lambda v: tuple(np.percentile(v, [5, 95]))                             # noqa: E731
        for name, resp, col, ls in (('none', 'none', C['approx'], ':'), ('fit', 'fit', C['comp'], '--'),
                                    ('beam, one light', 'beam', C['ray'], '-')):
            xx, q = map_over_truth(exact, resp)
            _, qn = map_over_truth(syn, resp)
            d.plot(xx, q, color=col, ls=ls, lw=1.4, label='%s: %.3f–%.3f (counted: %.3f–%.3f)' % (
                name, *pct(q), *pct(qn)))
        for rd in syn['truth'].truth.rods:
            if xx.min() <= rd.centre_deg <= xx.max():
                d.axvline(rd.centre_deg, color=C['det'], lw=0.8, ls=':')
                d.annotate('a rod of the truth', (rd.centre_deg, 0), xycoords=('data', 'axes fraction'),
                           textcoords='offset points', xytext=(-4, 6), ha='right', fontsize=8, color=C['det'])
        d.axhline(1, color='#999999', lw=0.8)
        d.set_xlim(xx.min() - 0.05, xx.max() + 0.05)
        d.set_xlabel('2θ (deg; the patch spans what both levels see, %.1f–%.1f°)' % (xx.min(), xx.max()))
        d.set_ylabel('the map summed over β / the truth\'s (median 1)')
        d.legend(fontsize=7.8, loc='upper left', title='5–95 % of the ratio, expected counts', title_fontsize=7.8)
        yl = d.get_ylim()
        d.set_ylim(yl[0], yl[1] + 0.45 * (yl[1] - yl[0]))
        d.set_title('(d) Known truth: the patched map, light divided out or not', fontsize=10.5, loc='left')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    pf.caption(fig, 'Case 15 — The checks: the frames over the model, and a known light found again',
               'Divided by R(x), the frames follow one S(2θ), all but a rod the scan\'s first frames miss; on a synthetic '
               'set with a known beam the light found is the generator\'s, and the map its truth.',
               'level_map (consistency_chi2; response \'none\', \'fit\', \'beam\'), shared_beam, light_at; '
               'Experiment.gid; tests/synthetic/gid_pinhole.py (make_set, binned_map)', pf.provenance(lv[0]))
    pf.save(fig, [], os.path.join(out, 'case15_the_checks.png'))


CASES = (case12, case13, case14, case15)
