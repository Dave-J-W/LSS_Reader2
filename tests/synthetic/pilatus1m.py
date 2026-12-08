"""Synthetic Pilatus 1M reflectivity scans (#338, F17, F18, #238): a SPEC file and its TIFF frames in ``pilatus1m/``.

These are test data for the reader's 1M boxes: mainly one bright specular spot on a low, flat background. The
spot either moves across the detector with Qz or is held still because the detector follows it. Nothing here is a
real pixel. The shapes and rates were measured on real 1M frames, and only those parameters are written here
(``CALIBRATION``, measured 2026-12-01 by the data session on the owner's PC).

**Three kinds of scan** (``PRESETS``), the three seen on real frames:

- ``'moving'``: a low-angle specular scan with the 1M held still (as in a 2026 run's low-angle scans). The spot
  leaves the beam pixel along the file's rows by D tan 2α / p, toward larger file rows (smaller reader columns).
  Real: 742-758 px per Å⁻¹, which D 2000 mm and λ 0.4 Å give.
- ``'following'``: a specular scan above Qz 0.2 in which the 1M's stage (``PD1M_X``, ``PD1M_Z``) follows the
  reflection, so the spot stays 3-4 px from the beam pixel (as hand-off 12 measured; on one newer run that was most
  likely a spot by the beam pixel that is not the reflection, which sat 12-20 px out: #464,
  ``docs/notes/2026-12-07-1m-reflection-is-the-moving-spot.md``). Optionally (the default) the first frame sits where a
  still detector would put it (about 148 px out at Qz 0.2), as on real data where the stage had not yet moved.
- ``'reversed'``: a reflectivity series with the arm set for each point (as in a run before 2019). The spot walks
  the other way, toward smaller file rows (larger reader columns), by 450 px per Å⁻¹, and drifts sideways by
  47 px per Å⁻¹. The owner says the sideways drift matches the geometry.

**Two more, made by the exact geometry** (#464; ``ray_hit``, ``Kind.coupling``): ``'tilted'``, a still 1M on a
plane tilted 4° with the sample rolled 1.5° and the header's beam pixel off by (2, -3) px; ``'lagging'``, a
followed scan whose stage starts on the fourth frame, with 70 % of the spot in a streak along the row, a brighter
patch 39 px from the beam and a spot too faint to find by Qz 1.2.

The SPEC file does not say which kind a scan is. Real files give ``PD1M_X`` and ``PD1M_Z`` only at a scan's
start (``#P8`` there; here in the ``#P0`` block) and never record whether tracking was on. So the generator
writes them the same way, and the kind lives only in the truth (``Frame.kind``, ``Frame.tracking``).

**Each frame, in the TIFF's own orientation** (1043 rows × 981 columns, int32, as the detector writes it):

- the spot: a 2-D Gaussian, σ along the motion and σ across it, normalised over a 41 × 41 window;
- a streak on the beam's side of the spot, along the motion: an exponential of length ``streak_px``, from 4 px
  out, holding ``streak_share`` of the spot's counts;
- a flat background, ``background`` counts per pixel per second;
- optionally (``band``, #506) a flat band along the beam's row, narrow across it, which the reader's background
  boxes (across the row) leave in the net;
- Poisson noise on everything, with a fixed seed;
- the 1M's module gaps at -1, as in the real files: five modules of 195 rows with 17-row gaps, two of 487
  columns with a 7-column gap, and two dead single columns. Also ``bad_pixels`` scattered pixels at -2. These
  are drawn from the seed; they are not the real detector's.

The spot's net counts per second follow an effective power law in Qz, N0 (q0 / Qz)^p, fitted to the real frames
(absorbers included): an assumption, not reflectivity physics. For physics, use ``xrr_scans``.

The reader rotates the TIFF by 270° (``lss_core.images.read_pilatus``): reader row = file column, reader
column = 1042 - file row. ``#B5 x y D 0`` gives the beam pixel as file column x and file row y.

    from synthetic import pilatus1m as p1m
    spec, truth = p1m.make_run(tmp_path)              # one SPEC file, scans 1-3: moving, following, reversed
    spec, truth = p1m.make_run(tmp_path, kinds=('following',), first_frame_lag=False, seed=4)
    truth[0].reader_col, truth[0].counts              # where the spot is, and its expected net counts
"""
import math
import os
from dataclasses import dataclass, replace

import numpy as np
from PIL import Image

import synth

H, W = 1043, 981                 # the TIFF: rows x columns (the reader presents it as 981 x 1043)
PIXEL_MM = 0.172                 # the Pilatus pixel (lss_core.images.PIXEL_MM; kept apart on purpose)
GAP_ROWS = [(195, 211), (407, 423), (619, 635), (831, 847)]     # inclusive, file rows (measured on real files)
GAP_COLS = [(487, 493), (243, 243), (737, 737)]                 # inclusive, file columns
STREAK_START_PX = 4.0
WINDOW = 20                      # the spot's half window (pixels)

# What was measured on real 1M frames (2026-12-01), per kind: the medians and ranges behind the presets. Only
# parameters are published; the frames stay private, except the three pre-2019 ones in sample_data/pilatus1m_released/.
CALIBRATION = {
    'moving': dict(frames=28, sigma_along=(1.06, 1.69), sigma_across=(1.41, 1.55), streak_share=(0.05, 0.44),
                   background_per_px_s=0.67, net_over_bg_px=(5.3e4, 8.1e5), px_per_inv_A=(742, 758),
                   power=(0.65, 1.45)),
    'following': dict(frames=22, sigma_along=(1.54, 1.98), sigma_across=(0.77, 1.32), streak_share=(0.17, 0.77),
                      background_per_px_s=(1.0, 63.0), net_over_bg_px=(193, 6.1e5), offset_px=(3, 4),
                      first_frame_px=144, power=5.1),
    'reversed': dict(frames=22, sigma_along=(0.69, 1.49), sigma_across=(1.53, 1.87), streak_share=(0.0, 0.16),
                     background_per_px_s=(0.53, 0.60), net_over_bg_px=(303, 5.2e5), px_per_inv_A=450,
                     sideways_px_per_inv_A=47, power=2.0),
}


@dataclass(frozen=True)
class Kind:
    """One kind of 1M scan. Positions are in the TIFF's own pixels: ``beam`` is (file column x, file row y)."""
    name: str
    qz: tuple                    # Å⁻¹, one frame per point
    seconds: float
    beam: tuple = (600, 500)
    distance: float = 2000.0     # mm, #B5's third number
    wavelength: float = 0.4      # Å, #W
    rows_per_q: float = None     # file-row offset per Å⁻¹; None: + D tan 2α / p (a still detector)
    cols_per_q: float = 0.0      # sideways (file columns) per Å⁻¹
    fixed_rows: float = None     # a following detector: the spot sits this many file rows from the beam
    first_frame_lag: bool = False
    sigma_along: tuple = (1.3, 0.0)    # px: a + b Qz
    sigma_across: float = 1.6
    streak_share: float = 0.08
    streak_px: float = 20.0
    background: float = 0.67           # counts per pixel per second
    n0: float = 1.6e5                  # net counts per second at qz[0]
    power: float = 1.0
    bad_pixels: int = 200
    # The exact geometry (#464), when ``coupling`` is set: the specular ray, turned ``roll`` degrees about the beam,
    # meets the detector's plane, tilted ``tilt`` degrees about the horizontal (``ray_hit``), and the stage moves the
    # plane up by ``coupling`` x D tan 2α (0 still, 1 followed), except on the first ``lag`` frames (not yet moved)
    coupling: float = None
    roll: float = 0.0
    tilt: float = 0.0
    lag: int = 0
    beam_error: tuple = (0.0, 0.0)   # file (rows, cols) from the header's beam pixel to the true one
    patch: tuple = None          # a brighter rectangle: (file row, file col, rows, cols, counts per pixel per second)
    band: tuple = None           # #506: a flat band along the beam's row, (counts per pixel per second on its centre
    #                              line, σ across the row in px, half-length along the row in px), on the beam's line


PRESETS = {
    # up to Qz 0.15: at 0.17 the spot (file row 626) falls in the gap of rows 619-635
    'moving': Kind('moving', tuple(np.round(np.linspace(0.04, 0.15, 6), 4)), 3.0),
    'following': Kind('following', tuple(np.round(np.linspace(0.2, 0.6, 9), 4)), 7.0, fixed_rows=3.5,
                      first_frame_lag=True, sigma_along=(1.85, 0.0), sigma_across=0.9, streak_share=0.3,
                      background=1.3, n0=1.0e6, power=5.0),
    'reversed': Kind('reversed', tuple(np.round(np.linspace(0.025, 0.30, 12), 4)), 60.0, beam=(300, 820),
                     distance=2800.0, wavelength=1.24, rows_per_q=-450.0, cols_per_q=47.0,
                     sigma_along=(0.62, 2.9), sigma_across=2.0, streak_share=0.1, background=0.6, n0=3.8e4,
                     power=2.0),
    # the exact geometry (#464): a still 1M on a plane tilted 4° with the sample rolled 1.5°, up to Qz 0.15 as above
    'tilted': Kind('tilted', tuple(np.round(np.linspace(0.04, 0.15, 8), 4)), 3.0, coupling=0.0, roll=1.5, tilt=4.0,
                   beam_error=(2.0, -3.0)),
    # a followed scan whose stage starts on the fourth frame, with a strong streak along the row (as at Qz above
    # 0.3) and a brighter patch whose corner is 39 px from the beam (as at Qz 0.8-1.2; #464 items 3 and 4)
    'lagging': Kind('lagging', tuple(np.round(np.linspace(0.2, 1.2, 21), 4)), 7.0, coupling=1.0, lag=3,
                    beam_error=(3.5, 0.0),
                    sigma_along=(1.85, 0.0), sigma_across=0.9, streak_share=0.7, streak_px=25.0, background=1.3,
                    n0=1.0e6, power=6.0, patch=(542, 560, 60, 60, 2.0)),
}


@dataclass
class Frame:
    """The truth of one frame."""
    scan: int
    point: int
    kind: str
    tracking: bool               # the 1M's stage followed the reflection for this point
    qz: float
    seconds: float
    file_row: float
    file_col: float
    counts: float                # expected net counts of the spot (streak included)
    background: float            # expected counts per pixel
    path: str

    @property
    def reader_row(self):
        return self.file_col

    @property
    def reader_col(self):
        return H - 1 - self.file_row


def still_shift(qz, wavelength, distance):
    """File rows from the beam to the spot on a detector that does not follow: D tan 2α / p, α = asin(Qz λ / 4π)."""
    a = math.asin(qz * wavelength / (4 * math.pi))
    return distance * math.tan(2 * a) / PIXEL_MM


def ray_hit(qz, wavelength, distance, roll_deg=0.0, tilt_deg=0.0):
    """(file rows, file columns) in pixels from the beam pixel where the specular ray meets the detector's plane,
    solved as three linear equations s d = P0 + u a + v b (the ray from the sample; the plane through the beam's
    point P0 = (D, 0, 0) along its axes a, b), written apart from the reader's closed form on purpose
    (``lss_core.reflectivity.specular_hit``), so that a test can hold one against the other. The beam along x, z up;
    the ray at 2α from it, turned ``roll_deg`` about it from the vertical; the plane tilted ``tilt_deg`` about y."""
    a2 = 2 * math.asin(qz * wavelength / (4 * math.pi))
    phi, tau = math.radians(roll_deg), math.radians(tilt_deg)
    d = np.array([math.cos(a2), math.sin(a2) * math.sin(phi), math.sin(a2) * math.cos(phi)])
    across = np.array([0.0, 1.0, 0.0])
    up = np.array([-math.sin(tau), 0.0, math.cos(tau)])
    s, u, v = np.linalg.solve(np.column_stack([d, -across, -up]), np.array([distance, 0.0, 0.0]))
    return v / PIXEL_MM, u / PIXEL_MM


def positions(kind):
    """(file row, file column, tracking) of the spot for each point of ``kind``."""
    y0, x0 = kind.beam[1], kind.beam[0]
    out = []
    for j, q in enumerate(kind.qz):
        if kind.coupling is not None:
            dy, dx = ray_hit(q, kind.wavelength, kind.distance, kind.roll, kind.tilt)
            moved = j >= kind.lag
            if moved:
                dy -= kind.coupling * kind.distance * math.tan(2 * math.asin(q * kind.wavelength / (4 * math.pi)))                     / PIXEL_MM
            out.append((y0 + kind.beam_error[0] + dy, x0 + kind.beam_error[1] + dx, moved and kind.coupling > 0))
        elif kind.fixed_rows is not None and not (kind.first_frame_lag and j == 0):
            out.append((y0 + kind.fixed_rows, x0, True))
        elif kind.fixed_rows is not None:
            out.append((y0 + still_shift(q, kind.wavelength, kind.distance), x0, False))
        elif kind.rows_per_q is None:
            out.append((y0 + still_shift(q, kind.wavelength, kind.distance), x0, False))
        else:
            out.append((y0 + kind.rows_per_q * q, x0 + kind.cols_per_q * q, False))
    return out


def mask(rng, bad_pixels=200):
    """The 1M's gaps (-1) and ``bad_pixels`` scattered bad pixels (-2), as a (H, W) array of 0, -1, -2."""
    m = np.zeros((H, W), np.int32)
    for a, b in GAP_ROWS:
        m[a:b + 1, :] = -1
    for a, b in GAP_COLS:
        m[:, a:b + 1] = -1
    free = np.flatnonzero(m.ravel() == 0)
    m.ravel()[rng.choice(free, size=bad_pixels, replace=False)] = -2
    return m


def spot_image(row, col, sigma_along, sigma_across, streak_share, streak_px, toward):
    """The spot's shape on a (2 WINDOW + 1) square about its nearest pixel, summing to 1, and that window's origin.
    ``toward`` is +1 or -1: the side (file rows) the streak goes to, the beam's side."""
    r0, c0 = int(round(row)) - WINDOW, int(round(col)) - WINDOW
    rr, cc = np.mgrid[r0:r0 + 2 * WINDOW + 1, c0:c0 + 2 * WINDOW + 1].astype(float)
    dr, dc = rr - row, cc - col
    core = np.exp(-0.5 * (dr / sigma_along) ** 2 - 0.5 * (dc / sigma_across) ** 2)
    core /= core.sum()
    d = dr * toward
    tail = np.where(d >= STREAK_START_PX, np.exp(-(d - STREAK_START_PX) / streak_px), 0.0) \
        * np.exp(-0.5 * (dc / sigma_across) ** 2)
    shape = (1 - streak_share) * core
    if streak_share > 0 and tail.sum() > 0:
        shape = shape + streak_share * tail / tail.sum()
    return shape, (r0, c0)


def band_image(kind):
    """#506: the expected counts per second of ``kind.band`` on the whole frame (zeros without one): along the file
    rows (the reader's row), centred on the true beam's file column, Gaussian across it."""
    out = np.zeros((H, W))
    if kind.band is None:
        return out
    level, sigma, half = kind.band
    y0 = kind.beam[1] + kind.beam_error[0]
    x0 = kind.beam[0] + kind.beam_error[1]
    cols = np.arange(W) - x0
    a, b = max(int(round(y0 - half)), 0), min(int(round(y0 + half)) + 1, H)
    out[a:b, :] = level * np.exp(-0.5 * (cols / sigma) ** 2)
    return out


def expected_parts(kind, j, row, col):
    """(spot, band, flat background) expected counts of point ``j`` with its spot at (row, col), each (H, W): what
    ``frame`` draws its Poisson counts from (the patch is in the background), for a test's truth (#506)."""
    q = kind.qz[j]
    t = kind.seconds
    n = kind.n0 * (kind.qz[0] / q) ** kind.power * t
    sa = kind.sigma_along[0] + kind.sigma_along[1] * q
    toward = 1 if kind.beam[1] > row else -1
    shape, (r0, c0) = spot_image(row, col, sa, kind.sigma_across, kind.streak_share, kind.streak_px, toward)
    spot = np.zeros((H, W))
    rs, cs = slice(max(r0, 0), min(r0 + shape.shape[0], H)), slice(max(c0, 0), min(c0 + shape.shape[1], W))
    spot[rs, cs] = n * shape[rs.start - r0:rs.stop - r0, cs.start - c0:cs.stop - c0]
    bg = np.full((H, W), kind.background * t)
    if kind.patch is not None:
        pr, pc, ph, pw, level = kind.patch
        bg[pr:pr + ph, pc:pc + pw] += level * t
    return spot, band_image(kind) * t, bg


def frame(kind, j, row, col, rng, m, noise=True):
    """One frame of ``kind`` at point ``j`` with its spot at (row, col): int32 counts with the mask applied, and
    the expected net counts (the spot's; a band is not in them)."""
    spot, band, bg = expected_parts(kind, j, row, col)
    lam = spot + band + bg
    n = kind.n0 * (kind.qz[0] / kind.qz[j]) ** kind.power * kind.seconds
    img = rng.poisson(lam).astype(np.int32) if noise else np.round(lam).astype(np.int32)
    img[m < 0] = m[m < 0]
    return img, n


def make_run(root, name='p1m', kinds=('moving', 'following', 'reversed'), seed=0, noise=True, **override):
    """Write one SPEC file (scans 1, 2, ... one per kind) and its frames in ``root/pilatus1m/``.

    ``override`` replaces fields of every kind (e.g. ``first_frame_lag=False``). Returns (SPEC path, [Frame])."""
    os.makedirs(os.path.join(root, 'pilatus1m'), exist_ok=True)
    rng = np.random.default_rng(seed)
    m = mask(rng)
    text, truth = '', []
    for num, kname in enumerate(kinds, start=1):
        kind = replace(PRESETS[kname], **override) if override else PRESETS[kname]
        pos = positions(kind)
        rows = []
        for j, (row, col, track) in enumerate(pos):
            img, n = frame(kind, j, row, col, rng, m, noise=noise)
            path = os.path.join(root, 'pilatus1m', '%s_SCAN-%d_%04d.tif' % (name, num, j))
            Image.fromarray(img).save(path)
            truth.append(Frame(num, j, kname, track, kind.qz[j], kind.seconds, row, col, n,
                               kind.background * kind.seconds, path))
            rows.append([0, 0, kind.qz[j], kind.seconds, synth.MONITOR * kind.seconds, n])
        # the 1M's stage at the scan's start, as real files give it: a following scan whose stage is already in
        # place shows the height of the first point's reflection (D tan 2α); otherwise 0. It cannot tell the kinds
        # apart, as on real files: the truth does.
        z0 = still_shift(kind.qz[0], kind.wavelength, kind.distance) * PIXEL_MM \
            if kind.fixed_rows is not None and not kind.first_frame_lag else 0.0
        motors = {'PD1M_X': 0.0, 'PD1M_Z': round(z0, 4)}
        cmd = 'hklscan 0 0 0 0 %g %g %d %g' % (kind.qz[0], kind.qz[-1], len(kind.qz) - 1, kind.seconds)
        head = synth._header(num, cmd, name, kind.qz[0], image=False, motors=motors)
        head = [('#W x %g' % kind.wavelength) if h.startswith('#W ') else h for h in head]
        head += ['#B0 %s_SCAN-%d_0000.tif' % (name, num),
                 '#B5 %d %d %g 0' % (kind.beam[0], kind.beam[1], kind.distance)]
        cols = ['H', 'K', 'L', 'Seconds', 'Monc', 'Pilatus1M']
        text += '\n'.join(head + ['#N %d' % len(cols), '#L ' + '  '.join(cols)]
                          + [' '.join('%.6g' % v for v in r) for r in rows]) + '\n\n'
    path = os.path.join(root, name)
    synth.write_spec(path, text)
    return path, truth
