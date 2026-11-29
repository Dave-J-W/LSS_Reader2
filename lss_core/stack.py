"""Outliers in a stack of frames taken at the same conditions (F40, issue #150).

F40 asks for several exposures at the same conditions, so that a cosmic-ray hit or any other spike can be left
out pixel by pixel before the frames are summed. Today "Sum" adds every frame (``cuts.sum_frames``: ΣN/ΣM,
F91).

**The test.** A pixel's counts over the stack, ``T = Σ N_j``, are shared among the frames in proportion to what
each frame collects: its weight ``w`` (its monitor over the factors it was multiplied by,
``cuts.frame_normaliser``) times its own scale. Given T, frame i's count is then binomial,
``N_i ~ Binomial(T, p_i)``, with ``p_i`` the frame's share. This is the exact conditional test for Poisson
counts with a common rate (two Poisson counts given their sum are binomial). It needs no estimate of the rate,
which fails at low counts: when every other frame reads 0, a rate estimate of 0 makes any count "impossible".
The share defaults to each frame's fraction of the stack's total counts over the pixels kept
(``scale_frames``). That absorbs a frame-wide change the monitor missed (beam, a slow burn), so it is not read
as spikes. Without ``scale_frames`` the share is ``w_i / Σ w``. The pixel of frame i is an outlier when a
binomial count reaches ``N_i`` with probability below α. α is the stack's false-alarm budget ``p_false``
shared over every pixel tested (Bonferroni). With the default 1e-3, a stack of pure Poisson frames loses a
pixel once in a thousand stacks, and α is about 2e-9 (6 σ) for five Pilatus 100K frames. So a spike is seen
when it stands about 6 σ above the others: a few counts on a background of 2, more on a peak. Only excesses
are tested: a deficit (a dead pixel, a gap) is the detector's, for the bad-pixel correction. The test is
repeated without the pixels found, until nothing changes (at most ``iterations`` passes), so that one hit does
not hide another.

**What it can see.** Counts that Poisson cannot explain from the other frames. What a cosmic ray leaves depends on
the detector: a spike of many counts on a charge-integrating detector; on a photon-counting detector with a
threshold (the Pilatus), at most about one count per pixel it crosses (reading of how such detectors count, not
measured here). There, the test removes what is improbable whatever its cause (a flash of a hot pixel, a
spurious frame, a zinger). It needs at least two frames; with two, a hit in one is seen against the other.
It assumes the frames see the same thing: a sample that changes locally during the stack (a burn) is read as
outliers where it changes most. NX school scan 15, a GID burn of 21 frames: one pixel of 2 × 10⁶ tested, in the
first frame, a pixel that fades from 102 to 26 counts over the burn (``tests/test_stack_outliers.py``).

**The sum.** Pixel by pixel over the frames kept: Σ_kept w_i d_i / Σ_kept w_i, with the errors
√Σ_kept (w_i σ_i)² / Σ_kept w_i, the same as ``cuts.sum_frames`` where nothing is left out. With nothing
rejected the result is ``cuts.sum_frames``'s, bit for bit.

Invariant (``tests/test_stack_outliers.py``): with no outlier found, the masked sum equals ``cuts.sum_frames``
exactly.
"""
import math
from dataclasses import dataclass, field

import numpy as np

P_FALSE = 1e-3          # the stack's false-alarm budget, shared over every pixel and frame tested
ITERATIONS = 3


@dataclass
class Rejection:
    """``mask``: (frames, *shape) bool, True where a pixel of a frame is left out; ``scale``: each frame's share
    over its weight's share (1 when the monitor accounts for everything);
    ``alpha``: the per-pixel threshold; ``tested``: pixels × frames tested; ``passes``: the passes made;
    ``notes``."""
    mask: np.ndarray
    scale: np.ndarray
    alpha: float
    tested: int
    passes: int
    notes: list = field(default_factory=list)

    @property
    def n_rejected(self):
        return int(self.mask.sum())

    def per_frame(self):
        """Pixels left out per frame."""
        return [int(m.sum()) for m in self.mask]

    def summary(self):
        n = self.n_rejected
        if not n:
            return 'no outlier in %d frames (%d pixel tests, threshold %.1e)' % (len(self.mask), self.tested,
                                                                                 self.alpha)
        per = ', '.join('%d' % k for k in self.per_frame())
        return ('%d pixel%s left out of %d frames (per frame: %s; %d pixel tests, threshold %.1e)'
                % (n, '' if n == 1 else 's', len(self.mask), per, self.tested, self.alpha))


def find(counts, weights, p_false=P_FALSE, iterations=ITERATIONS, scale_frames=True):
    """``Rejection`` of the pixels of ``counts`` (a list of frames of raw counts, one shape) that Poisson cannot
    explain from the other frames, with the frames' ``weights`` (their monitors over the factors applied,
    ``cuts.frame_normaliser``). Pixels negative or not finite in any frame are not tested; counts are rounded to
    whole numbers for the test (a bad-pixel correction can leave fractions). ``scale_frames``: each frame's share
    from its total counts (default), else from its weight alone."""
    from scipy.stats import binom
    n = np.stack([np.asarray(c, float) for c in counts])
    w = np.asarray(weights, float)
    if n.shape[0] < 2:
        raise ValueError('a stack needs at least two frames')
    if w.shape != (n.shape[0],) or not np.all(np.isfinite(w)) or np.any(w <= 0):
        raise ValueError('every frame needs a positive weight')
    valid = np.all(np.isfinite(n) & (n >= 0), axis=0)
    tested = int(valid.sum()) * n.shape[0]
    alpha = p_false / max(tested, 1)
    wshape = (-1,) + (1,) * (n.ndim - 1)
    k_all = np.where(valid, np.round(n), 0.0)
    mask = np.zeros(n.shape, bool)
    share = w / w.sum()
    notes = []
    passes = 0
    for passes in range(1, int(iterations) + 1):
        keep = ~mask & valid
        if scale_frames:
            # each frame's share over the pixels where every frame is kept (a pixel left out does not bias them)
            full = np.all(keep | ~valid, axis=0) & valid
            tot = np.array([float(np.sum(k_all[i][full])) for i in range(n.shape[0])])
            share = tot / tot.sum() if tot.sum() > 0 and np.all(tot > 0) else w / w.sum()
        sb = share.reshape(wshape)
        T = np.sum(np.where(keep, k_all, 0.0), axis=0)
        S = np.sum(np.where(keep, sb, 0.0), axis=0)
        with np.errstate(invalid='ignore', divide='ignore'):
            p_i = np.where(keep & (S > 0), sb / S, np.nan)
        test = keep & (k_all > 0) & np.isfinite(p_i) & (k_all > p_i * T)
        p = np.ones(n.shape)
        Tb = np.broadcast_to(T, n.shape)
        p[test] = binom.sf(k_all[test] - 1, Tb[test], np.clip(p_i[test], 0.0, 1.0))
        new = test & (p < alpha)
        if not new.any():
            break
        mask |= new
    else:
        notes.append('still finding outliers after %d passes' % passes)
    whole = np.all(mask | ~valid, axis=0) & valid
    if whole.any():          # cannot happen (the last frame kept has share 1 and is never above it), a guard
        mask[:, whole] = False
        notes.append('%d pixel(s) rejected in every frame were kept' % int(whole.sum()))
    return Rejection(mask, share / (w / w.sum()), alpha, tested, passes, notes)


def masked_sum(data, errors, weights, mask=None):
    """The frames ``data`` (normalised, errors ``errors``) summed pixel by pixel over the frames not in ``mask``,
    weighted by ``weights``: Σ_kept w d / Σ_kept w, errors √Σ_kept (w σ)² / Σ_kept w. With no mask (or nothing
    masked) this is ``cuts.sum_frames`` bit for bit."""
    from .cuts import sum_frames
    if mask is None or not np.any(mask):
        return sum_frames(data, errors, weights)
    w = np.asarray(weights, float)
    keep = ~np.asarray(mask, bool)
    num = sum(np.where(keep[i], w[i] * np.asarray(d, float), 0.0) for i, d in enumerate(data))
    den = sum(np.where(keep[i], w[i], 0.0) for i in range(len(data)))
    var = sum(np.where(keep[i], (w[i] * np.asarray(e, float)) ** 2, 0.0) for i, e in enumerate(errors))
    return num / den, np.sqrt(var) / den


def bonferroni_z(alpha):
    """The one-sided Gaussian z of a tail probability ``alpha`` (for the text: 1e-9 is about 6.0 σ)."""
    from scipy.stats import norm
    return float(norm.isf(alpha)) if 0 < alpha < 1 else math.nan
