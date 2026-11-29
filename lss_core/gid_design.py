"""Designing a patched GID scan (F32, issue #150): the Det_Th positions that cover a 2θ range.

F32 asks for a tool that takes the detector, its distance and the slits and proposes the detector positions,
and their overlaps, for a patched GID map. Through the pinhole (F45, ``lss_core.pinhole``) every usable column
of a frame sees its own in-plane angle, so one frame covers a band of 2θ:
``2θ_c = Det_Th + atan((c − c0) p / D_p)`` over the columns inside the S5 window and the footprint window
(``pinhole.usable_columns``). The band is about 2.4–2.9° wide on NX school scan 11, and it widens with Det_Th
as the footprint window does.

**Looks.** A 2θ bin is seen by every frame whose band holds it. The number of looks matters for more than
counts: the column response (``pinhole.column_response``) is estimated from frames that see the same 2θ with
different columns, so one look per bin leaves nothing to estimate it from. NX scan 11 steps 0.1° (41 frames
over Det_Th 14–18°), about 24 looks per bin. ``design`` takes the looks wanted, ``L``, and steps Det_Th
uniformly by the narrowest band over the positions used divided by L. With ``ends='full'`` (the default) every
bin of the target range is seen at least L times: the frames start where a band just reaches the range's low end
and stop where one just leaves its high end. With ``ends='inside'`` the first frame starts at the low end and
the last ends at the high end, so the looks ramp up from 1 at the ends (fewer frames).

**What it does not do.** The vertical (Qz) side: frames at raised arm angles for higher Qz (the GID levels)
are designed one level at a time with a template frame of that level. Counting time per frame is the user's.
It reads the template frame's slits, distances and incidence and changes only Det_Th, so the footprint window
is recomputed at every Det_Th (``pinhole.usable_columns``).

The SPEC line ``ascan dth start finish intervals time`` is SPEC's standard absolute scan
(https://certif.com/spec_manual/ (ascan)); the counting time is left to the user.
"""
import dataclasses
import math
from dataclasses import dataclass, field

import numpy as np

LOOKS = 24              # NX school scan 11's: 0.1° steps over a band of about 2.4°
ENDS = ('full', 'inside')
MAX_FRAMES = 2000


def band(template, dth_deg, ncols=None, nrows=None):
    """(low, high) 2θ in degrees seen by a frame like ``template`` (a ``pinhole.PinholeFrame``) at Det_Th
    ``dth_deg``: its usable columns over all its rows (``pinhole.frame_range``)."""
    from . import pinhole
    g = dataclasses.replace(template.geom, dth=math.radians(float(dth_deg)))
    f = dataclasses.replace(template, geom=g)
    shape = np.shape(template.counts)
    ncols = shape[1] if ncols is None else int(ncols)
    if not len(pinhole.frame_columns(f, ncols)):
        raise ValueError('no usable column at Det_Th %.3f° (S5 and footprint windows do not meet)' % dth_deg)
    return pinhole.frame_range(f, ncols)


def qxy(two_theta_deg, alpha, beta, wavelength):
    """Qxy (1/Å) at in-plane angle 2θ (degrees), incidence ``alpha`` and exit ``beta`` (radians):
    (2π/λ) √(cos²α + cos²β − 2 cos α cos β cos 2θ)."""
    t = np.radians(np.asarray(two_theta_deg, float))
    ca, cb = math.cos(alpha), math.cos(beta)
    return 2 * math.pi / wavelength * np.sqrt(np.clip(ca * ca + cb * cb - 2 * ca * cb * np.cos(t), 0.0, None))


@dataclass
class ScanDesign:
    """Det_Th positions (degrees, uniform ``step``), each frame's 2θ ``ranges`` (n, 2), the target, the looks
    wanted, the looks per bin on ``grid`` (bin centres, degrees, one column wide), the frames' Qxy ranges at the
    direct-beam row (n, 2; 1/Å) and notes."""
    dth: np.ndarray
    step: float
    ranges: np.ndarray
    target: tuple
    looks_wanted: int
    ends: str
    grid: np.ndarray
    looks: np.ndarray
    qxy: np.ndarray
    notes: list = field(default_factory=list)

    @property
    def frames(self):
        return int(len(self.dth))

    def looks_in_target(self):
        k = (self.grid >= self.target[0]) & (self.grid <= self.target[1])
        return self.looks[k]

    def spec_line(self, seconds='<time>'):
        """``ascan dth start finish intervals time`` for the design (SPEC's absolute scan)."""
        return 'ascan dth %.3f %.3f %d %s' % (self.dth[0], self.dth[-1], self.frames - 1, seconds)

    def summary(self):
        lk = self.looks_in_target()
        return ('%d frames, Det_Th %.3f–%.3f° in steps of %.4f° (%s); 2θ %.3f–%.3f° seen %d–%d times (median %d; '
                '%d wanted, ends %s)' % (self.frames, self.dth[0], self.dth[-1], self.step, self.spec_line(),
                                        self.target[0], self.target[1], int(lk.min()), int(lk.max()),
                                        int(np.median(lk)), self.looks_wanted, self.ends))

    def table(self):
        """Rows: Det_Th, 2θ low, 2θ high, Qxy low, Qxy high."""
        return np.column_stack([self.dth, self.ranges, self.qxy])


def _solve(template, target_edge, which, start):
    """Det_Th (degrees) whose band's ``which`` edge (0 low, 1 high) is at ``target_edge``: a fixed point, the
    edge's offset from Det_Th changing slowly with Det_Th."""
    d = float(start)
    for _ in range(6):
        e = band(template, d)[which]
        nd = d + (target_edge - e)
        if abs(nd - d) < 1e-7:
            return nd
        d = nd
    return d


def looks_per_bin(ranges, grid):
    """How many of the frames' 2θ ``ranges`` (n, 2) hold each bin centre of ``grid``."""
    r = np.asarray(ranges, float).reshape(-1, 2)
    g = np.asarray(grid, float)[:, None]
    return np.sum((g >= r[:, 0][None, :]) & (g <= r[:, 1][None, :]), axis=1)


def design(template, two_theta, looks=LOOKS, ends='full', max_frames=MAX_FRAMES):
    """``ScanDesign`` of Det_Th positions covering ``two_theta`` = (low, high) degrees with frames like
    ``template`` (a ``pinhole.PinholeFrame``: its slits, distances, incidence, direct-beam pixel and shape),
    each bin seen at least ``looks`` times (``ends`` 'full') or from the low end up (``ends`` 'inside')."""
    from . import pinhole
    lo, hi = float(two_theta[0]), float(two_theta[1])
    if not hi > lo:
        raise ValueError('the 2θ range must go up')
    if int(looks) < 1:
        raise ValueError('looks: at least 1')
    if ends not in ENDS:
        raise ValueError('ends: %s' % ', '.join(ENDS))
    looks = int(looks)
    if ends == 'full':        # from the frame whose band ends at the range's low end to the one that starts at its high end
        d_start, d_end = _solve(template, lo, 1, lo), _solve(template, hi, 0, hi)
    else:                     # from the frame that starts at the low end to the one that ends at the high end
        d_start, d_end = _solve(template, lo, 0, lo), max(_solve(template, hi, 1, hi), _solve(template, lo, 0, lo))
    spans = []
    for d in np.linspace(d_start, d_end, 9):      # the narrowest band over the positions used sets the step
        a, b = band(template, d)
        spans.append(b - a)
    step = min(spans) / looks
    dth = [d_start + k * step for k in range(int(math.floor((d_end - d_start) / step + 1e-9)) + 1)]
    if ends == 'inside' and dth[-1] < d_end - 1e-9:
        dth.append(dth[-1] + step)               # the last frame reaches the range's high end
    if len(dth) > max_frames:
        raise ValueError('more than %d frames: the step %.4f° is too small' % (max_frames, step))
    col = math.degrees(pinhole.PIXEL_MM / template.geom.d_pinhole)

    def coverage(ds):
        r = np.array([band(template, d) for d in ds])
        gr = np.arange(r.min() + col / 2, r.max(), col)
        return r, gr, looks_per_bin(r, gr)

    ranges, grid, lk = coverage(dth)
    if ends == 'full':        # a bin at either end can fall one look short of the grid's phase: add a frame there
        for _ in range(looks):
            k = (grid >= lo) & (grid <= hi)
            short = grid[k][lk[k] < looks]
            if not short.size:
                break
            if short.min() < 0.5 * (lo + hi):
                dth.insert(0, dth[0] - step)
            if short.max() >= 0.5 * (lo + hi):
                dth.append(dth[-1] + step)
            ranges, grid, lk = coverage(dth)
    dth = np.array(dth)
    g = template.geom
    q = np.column_stack([qxy(ranges[:, 0], g.alpha, g.beta0, g.wavelength),
                         qxy(ranges[:, 1], g.alpha, g.beta0, g.wavelength)])
    out = ScanDesign(dth, step, ranges, (lo, hi), looks, ends, grid, lk, q)
    lk = out.looks_in_target()
    if ends == 'full' and lk.size and lk.min() < looks:
        out.notes.append('%d bin(s) of the range are seen fewer than %d times' % (int(np.sum(lk < looks)), looks))
    return out


def from_experiment(exp, scan, params=None):
    """The template frame of GID ``scan`` of ``exp`` (``lss_core.experiment.Experiment``): its first frame of
    the lowest Qz level, as the pinhole map reads it (``gid.pinhole_frames``)."""
    from . import gid
    frames, _ = exp.gid_frames([scan])
    if not frames:
        raise ValueError('scan %d has no frames' % scan)
    gp = params or gid.GIDParams.for_detector(np.shape(frames[0].data))
    return gid.pinhole_frames(frames, gp)[0][0]
