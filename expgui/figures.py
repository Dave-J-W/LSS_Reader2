"""Mock figures for the experiment-layout prototype (``expgui/window.py``): one small drawing per figure kind of
``expgui/layout.CELLS``. The curves are illustrative (smooth shapes and seeded noise), not data; every figure says
"mockup" in its corner. Drawn with matplotlib on first show, so a page costs nothing until it is opened."""
import numpy as np

MUTED = '0.45'


def _rng(seed):
    return np.random.default_rng(seed)


def _mock(ax):
    ax.text(0.99, 0.01, 'mockup', transform=ax.transAxes, ha='right', va='bottom', fontsize='xx-small', color='0.6')


def _fresnel(q, qc=0.0217):
    q = np.maximum(q, 1e-6)
    k = np.sqrt((q ** 2 - qc ** 2).astype(complex))
    return np.abs((q - k) / (q + k)) ** 2


def _refl(q, d=25.0, rough=3.0):
    return _fresnel(q) * (1 + 0.6 * np.cos(q * d * 2) * np.exp(-(q * rough) ** 2)) * np.exp(-(q * rough) ** 2)


def _image(ax, img, extent=None, log=True, cmap='viridis'):
    from matplotlib.colors import LogNorm
    ax.imshow(img, origin='lower', aspect='auto', cmap=cmap, extent=extent,
              norm=LogNorm(vmin=max(img.min(), 1e-3), vmax=img.max()) if log else None)


def frame(ax, seed=0):
    y, x = np.mgrid[0:195, 0:487]
    img = 5 + 4e4 * np.exp(-((x - 240) ** 2 / 18 + (y - 98) ** 2 / 10)) + 60 * np.exp(-((x - 240) ** 2 / 4000))
    img = _rng(seed).poisson(img).astype(float) + 0.5
    _image(ax, img)
    from matplotlib.patches import Rectangle
    for x0, c in ((228, 'w'), (200, '#ff9'), (256, '#ff9')):
        ax.add_patch(Rectangle((x0, 88), 24 if c == 'w' else 22, 20, fill=False, ec=c, lw=1.2))
    ax.set_xlim(150, 330)
    ax.set_ylim(55, 140)
    ax.set_xlabel('pixel')
    ax.set_ylabel('pixel')


def roi_profile(ax, seed=1):
    x = np.arange(190, 290)
    y = 5 + 4e4 * np.exp(-(x - 240) ** 2 / 18) + 60 * np.exp(-(x - 240) ** 2 / 4000)
    ax.semilogy(x, _rng(seed).poisson(y) + 0.5, 'o-', ms=2, lw=0.8)
    for a, b, c in ((228, 252, 'tab:blue'), (200, 222, 'tab:orange'), (256, 278, 'tab:orange')):
        ax.axvspan(a, b, color=c, alpha=0.15)
    ax.set_xlabel('pixel')
    ax.set_ylabel('counts')


def roi_counts(ax, seed=2):
    q = np.linspace(0.01, 0.5, 60)
    r = _refl(q) * 3e8
    ax.semilogy(q, r, 'o', ms=3, label='ROI')
    ax.semilogy(q, 30 + 0 * q + 2e2 * np.exp(-q / 0.1), 's', ms=3, mfc='none', label='background')
    ax.set_xlabel('Qz (1/Å)')
    ax.set_ylabel('counts')
    ax.legend(fontsize='x-small', frameon=False)


def monitor(ax, seed=3):
    i = np.arange(60)
    ax.plot(i, 2e5 * (1 + 0.01 * _rng(seed).standard_normal(60)), '-', label='Monc')
    ax2 = ax.twinx()
    ax2.step(i, np.minimum(i // 12, 4), where='post', color='tab:orange', label='absorber')
    ax2.set_ylabel('absorber', color='tab:orange')
    ax.set_xlabel('point')
    ax.set_ylabel('Monc')


def refl(ax, seed=4):
    q = np.linspace(0.012, 0.6, 140)
    r = _refl(q) * np.exp(0.02 * _rng(seed).standard_normal(len(q)))
    ax.semilogy(q, r, 'o', ms=2.5, label='S# 6–9, joint fit')
    for qj in (0.05, 0.12, 0.25, 0.4):
        ax.axvline(qj, color=MUTED, ls=':', lw=0.8)
    ax.set_xlabel('Qz (1/Å)')
    ax.set_ylabel('R')
    ax.legend(fontsize='x-small', frameon=False)


def rrf(ax, seed=5):
    q = np.linspace(0.025, 0.6, 140)
    y = _refl(q) / _fresnel(q)
    ax.semilogy(q, y * np.exp(0.03 * _rng(seed).standard_normal(len(q))), 'o', ms=2.5)
    ax.set_xlabel('Qz (1/Å)')
    ax.set_ylabel('R/RF')


def joins(ax, seed=6):
    j = np.arange(1, 6)
    f = np.array([1.43, 1.41, 1.44, 1.39, 1.42]) * (1 + 0.01 * _rng(seed).standard_normal(5))
    ax.errorbar(j, f, 0.015 + 0 * j, fmt='o')
    ax.axhline(1.4247, color='k', ls='--', lw=0.9, label='known foil ratio')
    ax.set_xlabel('join')
    ax.set_ylabel('factor')
    ax.legend(fontsize='x-small', frameon=False)


def pulls(ax, seed=7):
    x = np.linspace(0, 1, 80)
    ax.plot(x, _rng(seed).standard_normal(80), 'o', ms=2.5)
    ax.axhline(0, color=MUTED, lw=0.8)
    ax.set_ylim(-4, 4)
    ax.set_xlabel('Qz in the overlap')
    ax.set_ylabel('(y − fit)/σ')


def burn_trend(ax, seed=8):
    t = np.linspace(0, 400, 40)
    y = 1 - 0.00012 * t + 0.004 * _rng(seed).standard_normal(40)
    ax.errorbar(t, y, 0.004, fmt='o', ms=3)
    ax.plot(t, 1 - 0.00012 * t, 'k-', lw=1.2, label='linear')
    ax.fill_between(t, 0.95 + 0 * t, 1.05, color='tab:green', alpha=0.08, label='±5 %')
    ax.set_xlabel('time (s) or dose')
    ax.set_ylabel('relative intensity')
    ax.legend(fontsize='x-small', frameon=False)


def fixedq_time(ax, seed=9):
    t = np.linspace(0, 60, 12)
    for k, q in enumerate((0.05, 0.15, 0.3)):
        ax.plot(t, 1 - 0.002 * k * t / 10 + 0.01 * _rng(seed + k).standard_normal(12), 'o-', ms=3, label='Qz %.2f' % q)
    ax.set_xlabel('time (min)')
    ax.set_ylabel('R / R(first)')
    ax.legend(fontsize='x-small', frameon=False)


def verdict(ax, seed=0):
    ax.axis('off')
    ax.text(0.03, 0.75, 'No change over 400 s', fontsize='large', weight='bold', color='tab:green',
            transform=ax.transAxes)
    ax.text(0.03, 0.45, 'best model: linear, −0.012 %/s ± 0.004\ntime to a 5 % change: 410 s\nabsorber 0, '
                        'dose 3.1e9 photons/mm²', fontsize='small', transform=ax.transAxes, va='top')


def overlay_refl(ax, seed=10):
    q = np.linspace(0.012, 0.6, 120)
    for k, lab in enumerate(('R0003 v1 · 09:41 · sx 2.0', 'R0007 v2 · 11:05 · sx 3.1', 'R0011 v1 · 14:32 · sx 3.1')):
        ax.semilogy(q, _refl(q, d=25 + 1.5 * k) * 10 ** (-k), '-', lw=1.2, label=lab)
    ax.set_xlabel('Qz (1/Å)')
    ax.set_ylabel('R (offset)')
    ax.legend(fontsize='x-small', frameon=False)


def ratio(ax, seed=11):
    q = np.linspace(0.02, 0.6, 120)
    for k in (1, 2):
        ax.plot(q, _refl(q, d=25 + 1.5 * k) / _refl(q, d=25), '-', lw=1.0)
    ax.axhline(1, color=MUTED, lw=0.8)
    ax.set_ylim(0, 3)
    ax.set_xlabel('Qz (1/Å)')
    ax.set_ylabel('ratio to the first')


def frame_gid(ax, seed=12):
    y, x = np.mgrid[0:195, 0:487]
    img = 3 + 400 * np.exp(-((x - 160) ** 2 / 30)) * np.exp(-y / 120) + 250 * np.exp(-((x - 330) ** 2 / 40)) \
        * np.exp(-((y - 60) ** 2) / 3000) + 20 * np.exp(-y / 15)
    _image(ax, _rng(seed).poisson(img).astype(float) + 0.5)
    ax.set_xlabel('pixel (2θ fixed)')
    ax.set_ylabel('pixel')


def pinhole(ax, seed=13):
    for k in range(8):
        ax.axvspan(20 + 58 * k, 50 + 58 * k, color='tab:green', alpha=0.15)
    ax.set_xlim(0, 487)
    ax.set_ylim(0, 195)
    ax.set_xlabel('pixel')
    ax.set_ylabel('pixel')
    ax.text(0.5, 0.5, 'column groups of the pinhole', transform=ax.transAxes, ha='center', color=MUTED)


def gid_map(ax, seed=14):
    qxy, qz = np.meshgrid(np.linspace(1.2, 1.7, 200), np.linspace(0, 0.8, 120))
    img = 1 + 300 * np.exp(-(qxy - 1.38) ** 2 / 2e-4) * np.exp(-qz / 0.5) + 150 * np.exp(-(qxy - 1.52) ** 2 / 3e-4) \
        * np.exp(-(qz - 0.35) ** 2 / 0.02)
    _image(ax, img, extent=(1.2, 1.7, 0, 0.8))
    ax.set_xlabel('Qxy (1/Å)')
    ax.set_ylabel('Qz (1/Å)')


def gid_cut(ax, seed=15):
    q = np.linspace(1.2, 1.7, 250)
    y = 20 + 300 * np.exp(-(q - 1.38) ** 2 / 2e-4) + 120 * np.exp(-(q - 1.52) ** 2 / 3e-4)
    ax.plot(q, _rng(seed).poisson(y), 'o', ms=2)
    ax.plot(q, y, 'k-', lw=1.6, label='fit, 2 peaks')
    ax.set_xlabel('Qxy (1/Å)')
    ax.set_ylabel('counts / Monc')
    ax.legend(fontsize='x-small', frameon=False)


def gid_rod(ax, seed=16):
    qz = np.linspace(0, 0.8, 80)
    y = 10 + 150 * np.exp(-(qz - 0.35) ** 2 / 0.02)
    ax.plot(qz, _rng(seed).poisson(y), 'o', ms=2.5)
    ax.plot(qz, y, 'k-', lw=1.4)
    ax.set_xlabel('Qz (1/Å)')
    ax.set_ylabel('counts / Monc')


def gid_params(ax, seed=17):
    ax.axis('off')
    rows = [('peak', 'Qxy (1/Å)', 'd (Å)', 'L (Å)'), ('1', '1.380', '4.553', '310 ± 12'), ('2', '1.520', '4.134', '220 ± 15')]
    for i, r in enumerate(rows):
        for j, c in enumerate(r):
            ax.text(0.05 + 0.24 * j, 0.8 - 0.22 * i, c, transform=ax.transAxes, fontsize='small',
                    weight='bold' if i == 0 else 'normal')


def cut_time_map(ax, seed=18):
    q = np.linspace(1.2, 1.7, 200)
    t = np.linspace(0, 60, 40)
    Q, T = np.meshgrid(q, t)
    img = 1 + 300 * np.exp(-(Q - 1.38 - 0.0004 * T) ** 2 / (2e-4 * (1 + T / 40))) * np.exp(-T / 120)
    _image(ax, img, extent=(1.2, 1.7, 0, 60))
    ax.set_xlabel('Qxy (1/Å)')
    ax.set_ylabel('time (min)')


def peak_vs_time(ax, seed=19):
    t = np.linspace(0, 60, 20)
    r = _rng(seed)
    ax.plot(t, 1 - t / 200 + 0.01 * r.standard_normal(20), 'o-', ms=3, label='area')
    ax.plot(t, 1 + t / 800 + 0.003 * r.standard_normal(20), 's-', ms=3, label='centre')
    ax.plot(t, 1 + t / 150 + 0.01 * r.standard_normal(20), '^-', ms=3, label='FWHM')
    ax.set_xlabel('time (min)')
    ax.set_ylabel('relative to first')
    ax.legend(fontsize='x-small', frameon=False)


def overlay_cuts(ax, seed=20):
    q = np.linspace(1.2, 1.7, 250)
    for k in range(3):
        ax.plot(q, 20 + 300 * np.exp(-(q - 1.38 - 0.004 * k) ** 2 / 2e-4) + 80 * k, '-', lw=1.1,
                label='C00%d v1' % (k + 3))
    ax.set_xlabel('Q (1/Å)')
    ax.set_ylabel('intensity (offset)')
    ax.legend(fontsize='x-small', frameon=False)


def peak_positions(ax, seed=21):
    sx = np.array([1.0, 2.0, 3.1, 4.0, 5.2])
    ax.errorbar(sx, 1.380 + 0.002 * _rng(seed).standard_normal(5), 0.001, fmt='o')
    ax.set_xlabel('sample position sx (mm)')
    ax.set_ylabel('peak Qxy (1/Å)')


def mca_spectra(ax, seed=22):
    e = np.linspace(1000, 11000, 900)
    for k in range(3):
        y = 1e-5 + 3e-3 * np.exp(-(e - 8640) ** 2 / 2 / 90 ** 2) * (1 + 0.3 * k) + 4e-4 * np.exp(-(e - 9572) ** 2 / 2 / 95
                                                                                            ** 2) \
            + 1e-2 * np.exp(-(e - 10000) ** 2 / 2 / 110 ** 2) + 2e-3 * np.exp(-(e - 9800) ** 2 / 2 / 200 ** 2)
        ax.semilogy(e, y, '-', lw=0.9, label='%d Qz=0.0%d' % (k + 3, 18 + 3 * k))
    for x, lab in ((8639, 'Zn Kα'), (9572, 'Zn Kβ'), (10000, 'elastic'), (8260, 'elastic esc')):
        ax.axvline(x, color='#7b3294', ls=':', lw=0.8)
        ax.text(x, 1.5e-2, lab, rotation=90, fontsize='xx-small', color='#7b3294', va='top')
    ax.set_xlabel('Energy (eV)')
    ax.set_ylabel('counts / Monc')
    ax.legend(fontsize='x-small', frameon=False, loc='lower left')


def mca_fit(ax, seed=23):
    e = np.linspace(8200, 9100, 120)
    y = 1e-4 + 3e-3 * np.exp(-(e - 8640) ** 2 / 2 / 90 ** 2)
    ax.errorbar(e, y * (1 + 0.04 * _rng(seed).standard_normal(len(e))), 0.04 * y, fmt='o', ms=2.5, elinewidth=0.6)
    ax.plot(e, y, 'k-', lw=1.6, label='fit, χ²/dof 1.04')
    ax.plot(e, 1e-4 + 0 * e, '--', color='0.4', lw=1.2, label='background')
    ax.set_xlabel('Energy (eV)')
    ax.set_ylabel('counts / Monc')
    ax.legend(fontsize='x-small', frameon=False)
    ax.set_title('spectrum 5 of 9, as it comes in', fontsize='small')


def _xfntr(q, qc=0.0217):
    return np.where(q < qc, 0.2 + 0.8 * (q / qc) ** 2 * 1.9, 0.2 + 1.5 * np.exp(-(q - qc) / 0.008))


def xfntr(ax, seed=24):
    q = np.linspace(0.008, 0.05, 25)
    y = _xfntr(q)
    r = _rng(seed)
    ax.errorbar(q, y, 0.03, fmt='o', ms=4, label="reader's fit")
    ax.plot(q, y * (1 + 0.02 * r.standard_normal(len(q))), 'x', label='XeRay')
    ax.plot(q, y * (1 + 0.02 * r.standard_normal(len(q))), '+', ms=7, label='window − side bands')
    ax.axvline(0.0217, color='0.3', ls=':', label='Qc')
    ax.set_xlabel('Qz (1/Å)')
    ax.set_ylabel('line intensity')
    ax.legend(fontsize='x-small', frameon=False)


def kbka(ax, seed=25):
    q = np.linspace(0.008, 0.05, 25)
    ax.errorbar(q, 0.137 + 0.006 * _rng(seed).standard_normal(len(q)), 0.008, fmt='o', ms=3)
    ax.axhline(0.137, color='k', ls='--', lw=1.0, label='table 0.137 (PyMca)')
    ax.set_xlabel('Qz (1/Å)')
    ax.set_ylabel('Kβ / Kα')
    ax.legend(fontsize='x-small', frameon=False)


def line_vs_time(ax, seed=26):
    t = np.linspace(0, 60, 25)
    ax.errorbar(t, 1 + 0.002 * t + 0.01 * _rng(seed).standard_normal(len(t)), 0.012, fmt='o', ms=3)
    ax.set_xlabel('time (min) or dose')
    ax.set_ylabel('intensity / first')


def overlay_xfntr(ax, seed=27):
    q = np.linspace(0.008, 0.05, 40)
    for k in range(3):
        ax.plot(q, _xfntr(q) * (1 + 0.1 * k), '-', lw=1.2, label='F000%d v1' % (k + 2))
    ax.axvline(0.0217, color='0.3', ls=':')
    ax.set_xlabel('Qz (1/Å)')
    ax.set_ylabel('line intensity')
    ax.legend(fontsize='x-small', frameon=False)


def frame_gixos(ax, seed=28):
    y, x = np.mgrid[0:195, 0:487]
    img = 2 + 2e4 * np.exp(-((x - 240) ** 2 / 10 + (y - 120) ** 2 / 8)) + 40 * np.exp(-(x - 240) ** 2 / 200) \
        * np.exp(-np.abs(y - 120) / 40) + 25 * np.exp(-(y - 40) ** 2 / 30)
    _image(ax, _rng(seed).poisson(img).astype(float) + 0.5)
    ax.axhspan(110, 130, color='w', alpha=0.15)
    ax.set_xlabel('pixel')
    ax.set_ylabel('pixel (β)')


def diffuse_cut(ax, seed=29):
    b = np.linspace(-1.0, 1.5, 120)
    for k, q in enumerate((0.1, 0.2, 0.3)):
        ax.semilogy(b, (1e-3 / (k + 1)) * (1 / (1 + (b / 0.2) ** 2)) + 1e-6 * np.exp(-(b - 0.9) ** 2 / 0.02), '-',
                    label='Qz %.1f' % q)
    ax.set_xlabel('β − α (°)')
    ax.set_ylabel('I (1/Monc)')
    ax.legend(fontsize='x-small', frameon=False)


def diffuse_qz(ax, seed=30):
    q = np.linspace(0.05, 0.5, 60)
    ax.semilogy(q, 1e-4 * q ** -2 * np.exp(-(q * 3) ** 2) * (1 + 0.05 * _rng(seed).standard_normal(60)), 'o', ms=3)
    ax.set_xlabel('Qz (1/Å)')
    ax.set_ylabel('diffuse at β − α = 0.3°')


def frame_gisaxs(ax, seed=31):
    y, x = np.mgrid[0:195, 0:487]
    img = 2 + 300 * np.exp(-((y - 50) ** 2) / 20) * (1 + np.cos((x - 240) / 9) ** 2) * np.exp(-np.abs(x - 240) / 120) \
        + 60 * np.exp(-(x - 240) ** 2 / 30)
    img[40:60, 232:248] = 1
    _image(ax, _rng(seed).poisson(img).astype(float) + 0.5)
    ax.set_xlabel('qy (pixel)')
    ax.set_ylabel('qz (pixel)')


def qy_cut(ax, seed=32):
    q = np.linspace(-0.2, 0.2, 200)
    y = 5 + 300 * (1 + np.cos(q / 0.012) ** 2) * np.exp(-np.abs(q) / 0.08)
    ax.semilogy(q, _rng(seed).poisson(y) + 0.5, '-', lw=0.9)
    ax.set_xlabel('qy (1/Å)')
    ax.set_ylabel('I at the Yoneda band')


def qz_cut(ax, seed=33):
    q = np.linspace(0, 0.3, 150)
    y = 5 + 300 * np.exp(-(q - 0.03) ** 2 / 2e-5) + 80 * np.exp(-q / 0.05)
    ax.semilogy(q, _rng(seed).poisson(y) + 0.5, '-', lw=0.9)
    ax.set_xlabel('qz (1/Å)')
    ax.set_ylabel('I along the rod')


def scan_plot(ax, seed=34):
    x = np.linspace(-0.2, 0.2, 41)
    for k in range(2):
        y = 1e5 * 0.5 * (1 - np.tanh((x - 0.01 * k) / 0.02))
        ax.plot(x, y, 'o-', ms=3, label='S# %d sh' % (20 + k))
    ax.set_xlabel('sh (mm)')
    ax.set_ylabel('counts / Monc')
    ax.legend(fontsize='x-small', frameon=False)


def sh_check(ax, seed=35):
    x = np.linspace(-0.2, 0.2, 41)
    y = 1e5 * np.exp(-x ** 2 / 2 / 0.028 ** 2)
    ax.plot(x, y * (1 + 0.02 * _rng(seed).standard_normal(41)), 'o', ms=3)
    ax.plot(x, y, 'k-', lw=1.4, label='FWHM 66 µm (65 µm expected)')
    ax.set_xlabel('sh (mm)')
    ax.set_ylabel('counts / Monc')
    ax.legend(fontsize='x-small', frameon=False)


def beam_size(ax, seed=36):
    x = np.linspace(-0.1, 0.1, 41)
    ax.plot(x, 0.5 * (1 - np.tanh(x / 0.012)), 'o-', ms=3)
    ax.set_xlabel('sh (mm)')
    ax.set_ylabel('transmitted / full')


def sh_drift(ax, seed=37):
    t = np.linspace(0, 8, 30)
    ax.plot(t, 0.002 * t + 0.003 * _rng(seed).standard_normal(30), 'o-', ms=3)
    ax.axvline(3.2, color='tab:red', ls='--', lw=0.9, label='set zero')
    ax.set_xlabel('time (h)')
    ax.set_ylabel('sh − first (mm)')
    ax.legend(fontsize='x-small', frameon=False)


def overlay_scans(ax, seed=38):
    sh_check(ax, seed)


def timeline(ax, seed=39):
    lanes = ['Alignment', 'Reflectivity', 'GID', 'Fluorescence', 'GIXOS', 'GISAXS']
    r = _rng(seed)
    for i, lane in enumerate(lanes):
        t = 0.0
        while t < 8:
            dt = r.uniform(0.1, 0.6)
            if r.random() < 0.45:
                ax.barh(i, dt, left=t, color='C%d' % i, alpha=0.7)
            t += dt + r.uniform(0.1, 0.8)
    ax.set_yticks(range(len(lanes)))
    ax.set_yticklabels(lanes)
    ax.set_xlabel('time (h)')
    ax.invert_yaxis()


def curve(ax, seed=40):
    x = np.linspace(0, 1, 50)
    ax.plot(x, np.sin(6 * x), 'o-', ms=2)


DRAW = {name: f for name, f in globals().items() if callable(f) and not name.startswith('_')
        and name not in ('DRAW', 'draw') and f.__module__ == __name__}


def draw(ax, kind, seed=0):
    """Draw the mock figure ``kind`` on ``ax`` (an unknown kind: a plain curve)."""
    DRAW.get(kind, curve)(ax)
    _mock(ax)
