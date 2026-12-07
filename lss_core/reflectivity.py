"""Specular reflectivity from Pilatus frames, without the window.

This reproduces the window's "Ref Patch" workflow (``pilRefPatchData`` ->
patch dialog -> ``updateRefPlotData`` -> ``saveRefData``) step for step,
so that a script gives the same numbers as the GUI — byte for byte in the
saved files (``tests/test_api.py`` checks that against the legacy export
fixtures). Known questionable behaviour is kept (see PHYSICS_ISSUES.md).

Per frame (the window's ``pilRefPatchData``):

1. the frame is divided by its monitor count; σ² = I/M² + I²/M³;
2. the reflected beam is looked for near the beam position from the SPEC
   header (x mirrored: NCOLS − X − 1), by the intensity-weighted centre of
   a 5 × 5 box around the brightest pixel within ±3 pixels;
3. a signal box of (slit − 2) pixels per side is summed around it, and two
   background boxes of the same size, offset by ``bg_offset`` degrees
   converted to pixels at the sample–detector distance, either side
   (direction 'H') or above and below ('V');
4. the row is [Qz, S − (B1 + B2)/2, σ, S, σ_S, B1, B2], with
   σ = √(σ_S² + (σ_B1² + σ_B2²)/4) in the legacy error model; in the budget
   model (``detector.errors``, lss_core.errors) σ² = counting part
   + (net · u_M)², the monitor term applied once to the net signal.

**The Pilatus 1M** (#238): its frames are turned 90° from the 100K's in the reader, so the reflection moves along
the beam's row (``frame_row(axis='columns')`` turns the slit and the background direction with the frame; the slit
is given as for the 100K, across the reflection then along it, and 'H' still means beside the spot). Where along
the row is not fixed (real frames, #236, #335): with the detector still, the spot sits D tan 2α / p from the beam
(``spot_shift``), at smaller column index in a 2026 run (742–758 px per Å⁻¹) but at larger index and 450 px per
Å⁻¹, drifting sideways, in a run before 2019; in specular scans above Qz 0.2 the 1M's stage follows the
reflection and the spot stays 3–4 px from the beam, except on the first frame (about 144 px out, the stage not yet
moved). SPEC does not say which. So ``SpotTrack`` finds the spot on every frame of a scan, seeded by the frames
before it: it searches from the beam pixel to where the spot would be if it went on as before, ``SEARCH_1M``
pixels beyond, for the brightest 3 × 3 box, and peakLocate centres the box there.
"""
import math

import numpy as np

from . import stitching

from .images import PIXEL_MM                    # noqa: E402  Pilatus pixel (mm), written once there


def bad_pixel_pass(data, iterations=1, factor=1.0, region=None):
    """``TwoDDetector.removeBadPix``'s test and replacement, restricted to
    ``region`` (a boolean mask of ``data``'s shape; None: the whole frame,
    the same numbers as removeBadPix). The neighbours and the floor
    (√mean + 2)² are the whole frame's, so a pixel at a box's edge is
    tested against its real neighbours (C62). A pixel above
    (2 + 2/iterations) × ``factor`` × the mean of its four neighbours (edges
    replicated) and above the floor takes that mean. Returns (the corrected
    array, a boolean mask of the pixels replaced)."""
    data = np.asarray(data, float).copy()
    avg = (np.sqrt(np.average(data)) + 2) ** 2
    tre = (2 + 2 * iterations) / iterations
    changed = np.zeros(data.shape, bool)
    for _ in range(int(iterations)):
        big = np.pad(data, 1, mode='edge')
        nb = 0.25 * (big[:-2, 1:-1] + big[2:, 1:-1] + big[1:-1, :-2] + big[1:-1, 2:])
        bad = (data > tre * nb * float(factor)) & (data > avg)
        if region is not None:
            bad &= region
        data = np.where(bad, nb, data)
        changed |= bad
    return data, changed


def roi_bad_pixel_pass(image, centre, slit, bg, direction, factor, iterations=1):
    """A bad-pixel pass over the ROI's three boxes only (F95 B3; owner,
    Q-UI-B3: "a separate threshold for the ROI"), on a frame's counts, by
    the arithmetic main man's study measured (C62,
    ``docs/studies/roi_bad_pixels``): ``bad_pixel_pass`` with the region the
    signal and background boxes ``sumROI`` sums
    (``lss_core.display.roi_boxes``). A hot pixel in the signal box adds to
    the point and one in a background box takes half its counts away, so
    both kinds are cleared together. Returns (the corrected counts, the
    pixels replaced as (column, row)).

    Off unless asked (the reader's default): C62 found factor 10 on the
    three boxes a candidate default (90 % of hot pixels removed on sparse
    frames, no clean frame touched in 21,702 synthetic and 96 NX frames) that
    still waits for the owner's sparse frames (DATA_NEEDS 16) before rule 12.
    """
    from .display import roi_boxes
    data = np.asarray(image, float)
    mask = np.zeros(data.shape, bool)
    for _name, (r0, r1, c0, c1) in roi_boxes(slit, centre, bg=bg, direction=direction):
        mask[max(r0, 0):max(r1, 0), max(c0, 0):max(c1, 0)] = True
    data, changed = bad_pixel_pass(data, iterations, factor, mask)
    rows, cols = np.nonzero(changed)
    return data, [(int(c), int(r)) for r, c in zip(rows, cols)]


AXES = ('rows', 'columns')

MASKED_WARN = 0.25      # #463: a signal box with this fraction of its pixels left out (tiers 0-1) is listed: its
#                         sum over the rest times n / m assumes the light is as bright under the gap (assumption)
SEARCH_1M = 15        # pixels searched beyond the 1M spot's possible span (#238; it fell up to 13 px short, #236)
SPOT_SIGN_1M = -1     # a 2026 run's 1M spot sat at smaller column index than the beam (#236); before 2019, larger
SPOT_BOX = 3          # the box summed to find a 1M spot: one hot pixel can't outshine a spot 1-2 px wide
SPOT_SIGMAS = 5.0     # a frame's brightest box must be as unlikely as this many sigma (one-sided) of a Poisson draw
SPOT_FLOOR = 1.0      # ... about the region's mean box away from it, taken as at least this many counts (#464)


def spot_shift(qz, wavelength, distance, sign=SPOT_SIGN_1M):
    """Pixels from the direct beam to the specular spot on a detector that does not follow the reflection (the
    Pilatus 1M, #238): sign · D tan 2α / p, α = asin(Qz λ / 4π), D the sample–detector distance (mm)."""
    alpha = math.asin(min(max(float(qz) * float(wavelength) / (4 * math.pi), -1.0), 1.0))
    return sign * float(distance) * math.tan(2 * alpha) / PIXEL_MM


def beam_pixel(image, beam_xy):
    """The direct beam's (column, row) in the reader's frame: the header's X mirrored, NCOLS − X − 1."""
    return [image.shape[1] - beam_xy[0] - 1, beam_xy[1]]


def spot_beats(sums, r, c, box, sigmas=SPOT_SIGMAS, floor=SPOT_FLOOR):
    """Whether the box sum ``sums[r, c]`` is a spot (``SpotTrack``'s found test, #464): less likely than the
    ``sigmas`` one-sided tail of a Poisson draw about the mean of the boxes that don't overlap it (at least
    ``floor`` counts)."""
    from scipy.stats import norm, poisson
    far = np.ones(np.shape(sums), bool)
    far[max(r - box + 1, 0):r + box, max(c - box + 1, 0):c + box] = False
    lam = float(np.mean(sums[far])) if far.any() else float(np.median(sums))
    lam = max(lam, float(floor))
    k = float(sums[r, c])
    return bool(k > lam and poisson.sf(math.ceil(k) - 1, lam) < norm.sf(sigmas))


class SpotTrack:
    """The specular spot found frame by frame through one scan on the Pilatus 1M (#238), whose spot may move
    either way along the beam's row, by an amount set by the run's geometry, or stay by the beam when the 1M's
    stage follows the reflection, and SPEC does not say which (module docstring).

    One track per scan, fed its frames in order (``frame_row(track=…)`` or ``follow``). On each frame:

    - **predict:** the spot's offset from the beam pixel, the last frame's scaled by Qz / its Qz (a moving spot's
      offset, along the row and sideways, goes as Qz; a followed one stays within a pixel or two of where it was);
      on the first frame, the beam pixel;
    - **search:** the brightest ``SPOT_BOX`` × ``SPOT_BOX`` sum of counts (masked pixels as 0) in a rectangle
      covering the beam pixel, the last frame's spot and the prediction, ``margin`` pixels beyond. On the first
      frame it covers D tan 2α / p either way along the row (a detector that partly follows moves the spot less):
      that holds the first frame of a scan whose stage has not moved yet, and the later frames come back to the
      beam within the rectangle;
    - **found:** that box's counts are less likely than the ``SPOT_SIGMAS`` one-sided tail of a Poisson draw about
      the rectangle's mean box, the boxes overlapping the brightest left out, and at least ``SPOT_FLOOR`` (#464: the
      median box plus 5 sqrt(median) asked for only 5 counts on a dark frame, so noise of 2-count pixels was
      "found"; on a dark region a box now needs 11). Then peakLocate
      centres the ROI there, and the frame's spot seeds the next. Otherwise (a dark frame) the ROI goes to the
      prediction and the track keeps its last spot.

    A brighter thing in the rectangle than the reflection (a direct beam passing the sample) would be taken for
    it; ``frame_row``'s info says where it looked ('search') and whether it found ('found')."""

    def __init__(self, wavelength, distance, margin=SEARCH_1M, box=SPOT_BOX, sigmas=SPOT_SIGMAS):
        self.wavelength, self.distance = float(wavelength), float(distance)
        self.margin, self.box, self.sigmas = int(margin), int(box), float(sigmas)
        self.history = []          # (qz, dcol, drow): each found spot's offset from the beam pixel, in order

    def predict(self, qz):
        """The spot's expected (dcol, drow) from the beam pixel at ``qz``."""
        if not self.history:
            return 0.0, 0.0
        q0, dc, dr = self.history[-1]
        k = float(qz) / q0 if q0 > 0 and qz > 0 else 1.0
        return dc * k, dr * k

    def region(self, beam, qz, shape):
        """The rectangle searched, (col0, col1, row0, row1) inclusive, within a frame of ``shape`` (rows, cols)."""
        pc, pr = self.predict(qz)
        if self.history:
            _, lc, lr = self.history[-1]
            cs, rs = (0.0, lc, pc), (0.0, lr, pr)
        else:
            s = abs(spot_shift(qz, self.wavelength, self.distance)) if self.distance > 0 else 0.0
            cs, rs = (-s, s), (0.0,)
        m = self.margin
        c0 = max(int(math.floor(beam[0] + min(cs))) - m, 0)
        c1 = min(int(math.ceil(beam[0] + max(cs))) + m, shape[1] - 1)
        r0 = max(int(math.floor(beam[1] + min(rs))) - m, 0)
        r1 = min(int(math.ceil(beam[1] + max(rs))) + m, shape[0] - 1)
        return c0, c1, r0, r1

    def seed(self, image, beam, qz):
        """(col, row) where peakLocate starts on this frame, whether the spot was found there, and the region."""
        pc, pr = self.predict(qz)
        guess = [int(round(beam[0] + pc)), int(round(beam[1] + pr))]
        c0, c1, r0, r1 = reg = self.region(beam, qz, image.shape)
        b = self.box
        sub = np.nan_to_num(np.asarray(image[r0:r1 + 1, c0:c1 + 1], float), nan=0.0, posinf=0.0, neginf=0.0)
        sub[sub < 0] = 0.0                                   # the 1M's gaps and bad pixels (-1, -2)
        if sub.shape[0] < b or sub.shape[1] < b:
            return guess, False, reg
        cum = np.zeros((sub.shape[0] + 1, sub.shape[1] + 1))
        cum[1:, 1:] = sub.cumsum(0).cumsum(1)
        sums = cum[b:, b:] - cum[:-b, b:] - cum[b:, :-b] + cum[:-b, :-b]
        r, c = np.unravel_index(int(np.argmax(sums)), sums.shape)
        if not spot_beats(sums, r, c, b, self.sigmas):
            return guess, False, reg
        return [c0 + int(c) + b // 2, r0 + int(r) + b // 2], True, reg

    def add(self, qz, centre, beam, shape=None):
        """Record this frame's spot (reader col, row) as the next frame's seed. ``shape`` (rows, cols): a centre
        outside the frame, or not finite, is not recorded (#464: one would make the next search cover half the
        frame); returns whether it was."""
        c, r = float(centre[0]), float(centre[1])
        if not (math.isfinite(c) and math.isfinite(r)):
            return False
        if shape is not None and not (0 <= c < shape[1] and 0 <= r < shape[0]):
            return False
        self.history.append((float(qz), c - beam[0], r - beam[1]))
        return True

    def follow(self, detector, image, error, monitor, beam_xy, qz, search=3):
        """Find this frame's spot and record it, without summing an ROI (to bring a track up to a later frame):
        the centre peakLocate gives, or None when the frame had no spot."""
        beam = beam_pixel(image, beam_xy)
        start, found, _ = self.seed(image, beam, qz)
        if not found:
            return None
        cen = detector.peakLocate(image, error, cen=start, mon=monitor, window=search)
        return cen if self.add(qz, cen, beam, np.shape(image)) else None


def frame_row(detector, image, error, monitor, beam_xy, qz, slit, bg_offset_deg,
              direction, distance, low_qz_slit, roi_bad_pixel_factor=None, axis='rows', shift=0.0, search=3,
              track=None, saturated=None, tiers='detector', sigma_rate=None):
    """One reflectivity point from one frame (see module docstring).

    Returns (row, info); info holds the beam centre found, the expected
    one, the slit and background offset (pixels) used, and the offset.

    ``detector`` is a TwoDDetector('Pilatus'); its peakLocate and sumROI do
    the arithmetic, as in the window. ``beam_xy`` is (X, Y) from the SPEC
    header. ``low_qz_slit``: use a slit height of 5 pixels for
    0.02 < Qz < 0.03. ``axis``: the image axis the reflection moves along,
    'rows' (the 100K, whose arm follows it: the spot at the beam pixel) or
    'columns' (the Pilatus 1M, #238: the spot ``shift`` pixels from the beam
    along the row, ``spot_shift``; the slit and direction turned with the
    frame); ``search``: the half-width searched for the spot. ``track``: a
    ``SpotTrack`` (axis 'columns'), which finds the spot from the scan's earlier
    frames instead of ``shift`` (#238; the 1M's scans in ``Experiment.reflectivity``
    and the window's Ref Patch): 'expected' is then its prediction, and info
    adds 'found' and 'search' (the rectangle searched). ``saturated``: the
    frame's full counters (a boolean array, ``pilatus3.PixelErrors.saturated``;
    #388); info then adds 'saturated', the number of them in the signal box and
    in the two background boxes. A box holding one is a lower bound.
    ``tiers``: the frame's pixel tiers (#391, ``TwoDDetector.pixelTiers`` of the
    frame; None: every pixel summed), for a caller whose ``detector`` last opened
    another frame (the window); 'detector' (default) keeps the detector's. Tiers 0
    and 1 never enter a box, tier 2 not a background box; info adds
    'chip_boundary' when the signal box touches tier 3, and 'masked', the fraction of the signal box's pixels
    left out (#463: the 1M's gaps and bad pixels; ``MASKED_WARN``). ``sigma_rate``: the
    frame's rate-correction error per pixel (``pilatus3.PixelErrors.sigma_rate``,
    #388); info then adds 'sigma_rate', its sum over the signal box (fully
    correlated, and the background's left out: conservative), and 'rate_rel',
    that over the net signal (NaN where the net is not positive).
    """
    if not isinstance(tiers, str):
        detector.pixelTiers = tiers
    if axis not in AXES:
        raise ValueError('axis: %s' % ', '.join(AXES))
    if track is not None and axis != 'columns':
        raise ValueError("a SpotTrack follows the 1M's spot: axis='columns'")
    beam = beam_pixel(image, beam_xy)
    scen = list(beam)
    start, found, region = scen, None, None
    if axis == 'columns':
        slit = (slit[1], slit[0])
        direction = 'V' if direction == 'H' else 'H'
        if track is None:
            scen = start = [int(round(scen[0] + shift)), scen[1]]
        else:
            pc, pr = track.predict(qz)
            scen = [int(round(beam[0] + pc)), int(round(beam[1] + pr))]
            start, found, region = track.seed(image, beam, qz)
    cenx, ceny = detector.peakLocate(image, error, cen=start, mon=monitor, window=search)
    slitx, slity = slit
    if direction == 'H':
        bg = bg_offset_deg * distance * np.pi / 180 / PIXEL_MM / slitx
    else:
        bg = bg_offset_deg * distance * np.pi / 180 / PIXEL_MM / slity
    low = low_qz_slit and 0.02 < qz < 0.03
    use = ([5, slity] if axis == 'columns' else [slitx, 5]) if low else [slitx, slity]
    corrected = []
    if roi_bad_pixel_factor:                # F95 B3: the frame's counts corrected in the three boxes, then the sums
        image, corrected = roi_bad_pixel_pass(image, (cenx, ceny), use, bg, direction, roi_bad_pixel_factor)
        if corrected:
            error = np.array(error, float, copy=True)
            for c, r in corrected:
                error[r, c] = np.sqrt(max(image[r, c], 0.0))
            cenx, ceny = detector.peakLocate(image, error, cen=start, mon=monitor, window=search)   # detector's arrays from the corrected frame
    sig, sigerr, lbg, lbgerr, rbg, rbgerr = detector.sumROI(slit=use, cen=[cenx, ceny],
                                                           dir=direction, bg=bg)
    net, neterr = detector.netROI()     # legacy: sqrt(sigerr² + (lbgerr² + rbgerr²)/4)
    row = np.array([qz, net, neterr, sig, sigerr, lbg, rbg])
    info = {'centre': (cenx, ceny), 'expected': tuple(scen), 'slit': use, 'bg': bg,
            'offset': (cenx - scen[0], ceny - scen[1]), 'roi_corrected': corrected,
            'parts': error_parts(detector, monitor)}
    tiers = getattr(detector, 'pixelTiers', None)
    if tiers is not None:                   # #391: a signal box on a chip boundary (larger pixels, charge sharing)
        b = detector.roiParts['boxes'][0]
        info['chip_boundary'] = bool(np.any(tiers[b] == 3))
        from .pilatus3 import excluded
        ex = excluded(tiers[b], 'signal')
        info['masked'] = float(ex.sum()) / ex.size if ex.size else 0.0
    if saturated is not None:
        boxes = (detector.roiParts or {}).get('boxes', [])[:3]
        info['saturated'] = tuple(int(np.sum(saturated[b])) for b in boxes) + (0,) * (3 - len(boxes))
    if sigma_rate is not None:              # #388: the rate correction's own error, kept apart from the column
        p = detector.roiParts or {}
        use = p.get('use') or [(b, 1.0) for b in p.get('boxes', [])]
        counts = np.asarray(image, float)              # the frame's counts: sigma_rate's units (net is per monitor)
        sums = [float(np.sum(counts[ix]) * f) for ix, f in use]
        raw_net = sums[0] - (sum(sums[1:3]) / 2.0 if len(sums) >= 3 else 0.0)
        ix, f = use[0]
        sr = float(np.nansum(np.asarray(sigma_rate, float)[ix]) * f)
        info['sigma_rate'] = sr
        info['rate_rel'] = sr / raw_net if raw_net > 0 else float('nan')
    if track is not None:
        info.update(found=found, search=region)
        if found:
            track.add(qz, (cenx, ceny), beam, np.shape(image))
    return row, info


def error_parts(detector, monitor):
    """The net signal's error of the last ``sumROI``/``netROI`` of
    ``detector``, split into its parts (#213; lss_core.error_budget), in the
    same units: (counting in the signal box, counting in the background
    boxes, the counting scale's excess, the monitor). Their squares add to
    netROI's error squared. Budget: the counting parts unscaled, the excess
    sqrt(s² - 1) times their sum, the monitor amplitudes on the net signal.
    Legacy: each pixel's I/M² is counting and its I²/M³ is the monitor, in
    each box as netROI combines them; no excess."""
    p = detector.roiParts
    if p['budget']:
        cS, cL, cR = detector.countingParts()        # #448: one count more per box on a dark background
        s = float(detector.errors.counting_scale)
        amps = dict(p['monitor'][0])
        for k in (1, 2):
            for key, a in p['monitor'][k].items():
                amps[key] = amps.get(key, 0.0) - a / 2.0
        mon = float(np.sum([a * a for a in amps.values()])) if amps else 0.0
    else:
        img, err = detector.imageData, detector.errorData
        cnt, mvar = [], []
        for b, f in p.get('use', [(b, 1.0) for b in p.get('boxes', [])])[:3]:   # #391: the pixels summed, n / m
            m = float(np.sum(img[b] ** 2)) / float(monitor) * f * f  # sum of I²/M³ over the box, as R = I/M
            cnt.append(math.sqrt(max(float(np.sum(err[b] ** 2)) * f * f - m, 0.0)))
            mvar.append(m)
        cnt += [0.0] * (3 - len(cnt))
        mvar += [0.0] * (3 - len(mvar))
        cS, cL, cR = cnt
        s = 1.0
        mon = mvar[0] + (mvar[1] + mvar[2]) / 4.0
    bgc = math.sqrt((cL ** 2 + cR ** 2) / 4.0)
    excess = math.sqrt(max(s * s - 1.0, 0.0)) * math.sqrt(cS ** 2 + bgc ** 2)
    return (float(cS), float(bgc), float(excess), math.sqrt(mon))


def order_scans(per_scan):
    """Scan numbers sorted by their (first Qz, last Qz), as the window does."""
    if len(per_scan) < 2:
        return list(per_scan)
    ranges = {k: sorted([v[0][0], v[-1][0]]) for k, v in per_scan.items()}
    return [k for k, _ in sorted(ranges.items(), key=lambda t: t[1])]


def identical_groups(per_scan):
    """Groups of scans with the same first and last Qz (3 decimals) and the
    same number of points: repeats, offered for merging by the window."""
    groups = {}
    for k, v in per_scan.items():
        groups.setdefault('%.3f_%.3f_%d' % (v[0][0], v[-1][0], len(v)), []).append(k)
    return [g for g in groups.values() if len(g) > 1]


def merge_identical(per_scan, group, monitors=None):
    """Merge a group of repeated scans into its first scan (columns Qz, R,
    σ; the window's "Merge").

    With ``monitors`` ({scan: monitor of each point}): the repeats' counts
    and monitors summed, then normalised once, R = Σ M R / Σ M and
    σ = √Σ(M σ)² / Σ M. That is ΣN/ΣM point by point, the Poisson
    maximum-likelihood rate (F81, the default since 2026-11-23;
    physics_notes, I32). ``monitors`` is kept up to date: the first scan's
    become the sums, so merging again goes on in the same way.

    Without ``monitors``: the legacy mean, R = mean and σ = √(Σσ²)/n."""
    first = per_scan[group[0]]
    if monitors is not None:
        m = [np.asarray(monitors[k], float) for k in group]
        if any(len(mk) != len(per_scan[k]) for mk, k in zip(m, group)):
            raise ValueError('a monitor for every point of every repeat is needed')
        msum = np.sum(m, axis=0)
        y = sum(mk * per_scan[k][:, 1] for mk, k in zip(m, group)) / msum
        err = np.sqrt(sum((mk * per_scan[k][:, 2]) ** 2 for mk, k in zip(m, group))) / msum
        for k in group[1:]:
            del per_scan[k]
            monitors.pop(k, None)
        monitors[group[0]] = msum
        per_scan[group[0]] = np.vstack((first[:, 0], y, err)).T
        return
    y = first[:, 1].copy()
    var = first[:, 2] ** 2
    for k in group[1:]:
        y = y + per_scan[k][:, 1]
        var = var + per_scan[k][:, 2] ** 2
        del per_scan[k]
    n = len(group)
    per_scan[group[0]] = np.vstack((first[:, 0], y / n, np.sqrt(var) / n)).T


def apply_drops(data1, data2, drops):
    """The patch dialog's "Drop": indices >= 0 remove points of the new scan
    (``data2``), negative ones remove points of the data so far (``data1``),
    farthest from zero first. Returns new arrays."""
    for d in sorted(drops, key=abs, reverse=True):
        if d >= 0:
            data2 = np.delete(data2, d, axis=0)
        else:
            data1 = np.delete(data1, d, axis=0)
    return data1, data2


def _drop_actions(drops, j):
    acts = (drops or {}).get(j)
    if not acts:
        return []
    return [acts] if not isinstance(acts[0], (list, tuple)) else acts


def drop_points(per_scan, order, points, drops):
    """The raw points the patch dialog's drops remove, and where every row
    of the patched curve comes from (F92: drops kept as a mask).

    ``per_scan``: {scan: rows} (Qz first) as ``patch`` takes them; ``points``:
    {scan: [point number of each row]}; ``drops`` as for ``patch``. Each
    row of the curve joined so far sits at the Qz of one raw point:
    ``stitching.join`` keeps the earlier curve's points through the overlap
    (averaged there with the new scan, interpolated) and the new scan's
    beyond it. So a drop of row k of either is a drop of that row's point.

    Returns (removed, origins): the (scan, point) of every dropped row, in
    the order of the presses, and the (scan, point) of each row of the
    patched curve. Masking ``removed`` from the start gives the same curve
    as the drops wherever a dropped point had not yet been used at an
    earlier join (every drop of the new scan, and of the first scan at the
    first join); a point dropped from the curve joined so far at a later
    join was used by the earlier joins' fits, and the mask leaves it out of
    those too (D2: the mask is over the raw data)."""
    def rows(k):
        q = np.atleast_2d(np.asarray(per_scan[k], float))[:, 0]
        o = [(int(k), int(p)) for p in points[k]]
        if len(o) != len(q):
            raise ValueError('scan %s: %d points for %d rows' % (k, len(o), len(q)))
        return q, o
    data_q, data_o = rows(order[0])
    removed = []
    for j, key in enumerate(order[1:]):
        new_q, new_o = rows(key)
        for action in _drop_actions(drops, j):
            for d in sorted(action, key=abs, reverse=True):
                if d >= 0:
                    removed.append(new_o.pop(d))
                    new_q = np.delete(new_q, d)
                else:
                    removed.append(data_o.pop(d))
                    data_q = np.delete(data_q, d)
        o1 = np.where(data_q >= new_q[0])[0]
        o2 = np.where(new_q <= data_q[-1])[0]
        if not o1.size or not o2.size:
            raise ValueError('join %d: scan %s does not overlap the curve so far' % (j, key))
        if data_q[-1] >= new_q[-1]:
            tail_q, tail_o = data_q[o1[-1] + 1:], data_o[o1[-1] + 1:]
        else:
            tail_q, tail_o = new_q[o2[-1] + 1:], new_o[o2[-1] + 1:]
        data_q = np.concatenate([data_q[:o1[-1] + 1], tail_q])
        data_o = data_o[:o1[-1] + 1] + list(tail_o)
    return removed, data_o


PATCH_METHODS = ('joint', 'legacy')
DEFAULT_PATCH_METHOD = 'joint'     # 2026-11-22, the gauntlet (OUTPUT_DECISIONS, COMPARISONS C36)


def join_factor(old, new, method=DEFAULT_PATCH_METHOD):
    """(factor, error, note) for scan ``new`` against the curve ``old``
    (columns Qz, R, σ): what ``patch`` uses at a join. 'legacy': the
    window's original fit (``stitching.fitted_factor``: scan b spline-
    interpolated at a's overlap points, one ratio fitted). 'joint' (the
    default since 2026-11-22): one smooth curve in ln(R/R_F) fitted through
    both scans with the factor (``lss_core.patching.joint_factor``; the
    guard tries larger windows first and raises the order until χ² is
    adequate). Where the joint fit is impossible (too few usable points),
    the legacy fit is used and ``note`` says so (and, for a new scan of fewer
    than 4 points, that it was interpolated linearly, ``stitching.spline``);
    ``note`` is '' otherwise, or the joint fit's flags."""
    old, new = np.atleast_2d(np.asarray(old, float)), np.atleast_2d(np.asarray(new, float))
    if method == 'legacy':
        f, e = stitching.fitted_factor(old, new)
        return float(f), float(e), ''
    if method != 'joint':
        raise ValueError('patch method %r: one of %s' % (method, ', '.join(PATCH_METHODS)))
    from . import patching
    try:
        j = patching.joint_factor(patching.Scan(old[:, 0], old[:, 1], old[:, 2]),
                                  patching.Scan(new[:, 0], new[:, 1], new[:, 2]))
    except (ValueError, np.linalg.LinAlgError) as err:
        f, e = stitching.fitted_factor(old, new)
        short = ('; the new scan has %d point%s, interpolated %s (#461)'
                 % (len(new), 's' if len(new) > 1 else '', 'linearly' if len(new) > 1 else 'at its own Qz')
                 if len(new) < stitching.SPLINE_POINTS else '')
        return float(f), float(e), 'joint fit impossible (%s): the legacy fit used%s' % (err, short)
    return j.factor, j.factor * j.err, '; '.join(j.flags)


def join_fit_residuals(old, new, points=200):
    """F74 at a join: the joint fit as ``join_factor`` makes it
    (``patching.joint_factor`` with its guard), with the chosen rung fitted
    alone for its curve (``patching.rung_fit``, the same δ). Returns a dict:
    ``q`` and ``mu_a``, the fitted curve over the window on scan a's scale
    (scan b × factor lies on it); ``a`` and ``b``, each scan's (Qz,
    residual) at the points the fit used, the residual (y − μ)/√var with the
    fit's own variance (Poisson likelihood: var = σ²μ/max(|y|, σ); log:
    var = σ²), so that the squares add up to the χ² the fit reports;
    ``factor``, ``chi2``, ``dof``, ``order``, ``n_ext``. None where
    ``join_factor`` would fall back on the legacy fit (too few points)."""
    from . import patching
    old, new = np.atleast_2d(np.asarray(old, float)), np.atleast_2d(np.asarray(new, float))
    a = patching.Scan(old[:, 0], old[:, 1], old[:, 2])
    b = patching.Scan(new[:, 0], new[:, 1], new[:, 2])
    try:
        j = patching.joint_factor(a, b)
        rf = patching.rung_fit(a, b, j.order, j.n_ext, space=j.space, likelihood=j.likelihood)
    except (ValueError, np.linalg.LinAlgError):
        return None

    def mu(q, on_b):
        base = np.log(patching.fresnel(q, patching.QC)) if rf.space == 'rrf' else 0.0
        return np.exp(base + rf.curve(q) - (rf.delta if on_b else 0.0))
    out = {}
    for key, sc, idx, on_b in (('a', a, rf.ia, False), ('b', b, rf.ib, True)):
        q, y, sg = sc.q[idx], sc.y[idx], sc.sigma[idx]
        m = mu(q, on_b)
        if j.likelihood == 'poisson':
            r = (y - m) / np.sqrt(sg ** 2 / np.maximum(np.abs(y), sg) * m)
        else:                                   # the log fit: its χ² is in ln y, weights (y/σ)²
            r = (np.log(np.where(y > 0, y, np.nan)) - np.log(m)) * y / sg
        out[key] = (q, r)
    lo = min(a.q[rf.ia].min(), b.q[rf.ib].min())
    hi = max(a.q[rf.ia].max(), b.q[rf.ib].max())
    qq = np.linspace(lo, hi, int(points))
    return dict(q=qq, mu_a=mu(qq, False), a=out['a'], b=out['b'], factor=j.factor, chi2=j.chi2, dof=j.dof,
                order=j.order, n_ext=j.n_ext)


def with_step_term(factor, x):
    """(factor, error) with the relative step error ``x`` added in quadrature (``patching.between_scan_term``)."""
    f, e = float(factor[0]), float(factor[1])
    if not x:
        return (f, e)
    return (f, abs(f) * math.sqrt((e / f) ** 2 + float(x) ** 2) if f else e)


FOIL_PRIOR_Z_MAX = 3.0      # fit and foils further apart than this: the foils don't describe the join (patching.prior_mask)


def foil_prior(fit, known, monitor, z_max=FOIL_PRIOR_Z_MAX, tol=None):
    """The foil prior at one join (#395, on by default since 2026-12-02): the fitted factor and the calibrated
    foils' ratio combined in ln, each weighted by 1/σ², as ``patching.chain(prior=...)`` combines them, join by
    join (each join's own prior; the prior's correlation between joins does not move the estimate here, and
    ``covariance_export`` carries it into Σ).

    ``fit``: (factor, error) fitted at the join; ``known``: (ratio, relative error) on the factor's scale (the
    earlier scan's level × the foil step, as the window's "Known ratio"), or None; ``monitor``:
    ``monitor_change()``, or None. Refused, so that the fit is used alone, as ``patching.prior_mask``: no known
    ratio; Monc/Monp unknown or changed by more than ``tol`` (``MONITOR_TOLERANCE``: a slit change, P29); or fit
    and foils more than ``z_max`` σ apart. Returns a dict: use, factor ((f, e) to join with: the fit's where
    refused), w (the fit's weight in ln, 1 where refused), z, why ('' where used)."""
    tol = MONITOR_TOLERANCE if tol is None else tol
    f, e = float(fit[0]), float(fit[1])
    out = dict(use=False, factor=(f, e), w=1.0, z=None, why='')
    if known is None:
        out['why'] = 'no known ratio at this energy and setting'
        return out
    k, k_rel = float(known[0]), float(known[1])
    s_f = abs(e / f) if f else math.inf
    if not (f > 0 and k > 0 and math.isfinite(s_f) and s_f > 0 and k_rel > 0):
        out['why'] = 'no usable fit or known ratio'
        return out
    z = math.log(f / k) / math.hypot(s_f, k_rel)
    out['z'] = z
    if monitor is None or not math.isfinite(monitor):
        out['why'] = 'monitor ratio unknown (no Monp): a slit change cannot be ruled out'
    elif abs(monitor - 1) > tol:
        out['why'] = 'Monc/Monp changed x%.3f across the join (slits?): the foil ratio does not apply' % monitor
    elif abs(z) > z_max:
        out['why'] = 'fit and foils disagree by %.1f sigma' % z
    else:
        w = k_rel ** 2 / (s_f ** 2 + k_rel ** 2)
        d = w * math.log(f) + (1 - w) * math.log(k)
        s = 1 / math.sqrt(1 / s_f ** 2 + 1 / k_rel ** 2)
        out.update(use=True, factor=(math.exp(d), math.exp(d) * s), w=w)
    return out


def foil_priors(order, foils, settings, monitors, first_qz):
    """{join: (foil step, its relative error, Monc/Monp across the join)} for ``patch(prior=)``: the calibrated
    foils' step between consecutive scans of ``order`` (``Foils.step`` at the later scan's first Q_z, as the
    window's "Known ratio"). ``settings``: {scan: absorber setting}; ``monitors``: {join: ``monitor_change()``};
    ``first_qz``: {scan: its lowest Q_z}. Joins whose settings are not known integers are left out."""
    out = {}
    if foils is None:
        return out
    for j in range(len(order) - 1):
        na, nb = settings.get(order[j]), settings.get(order[j + 1])
        if not all(isinstance(n, (int, np.integer)) and not isinstance(n, bool) for n in (na, nb)):
            continue
        try:
            r, rel = foils.step(int(na), int(nb), qz=float(first_qz[order[j + 1]]))
        except (ValueError, IndexError, KeyError):
            continue
        out[j] = (float(r), float(rel), monitors.get(j))
    return out


def patch(per_scan, order, drops=None, factors=None, method=DEFAULT_PATCH_METHOD, notes=None, step_terms=None,
          prior=None, joins=None):
    """Join the scans in ``order`` (legacy chain: each scan against
    everything joined so far, the overlap averaged, the factor's error
    folded into the points, P4). ``drops`` maps the join number (0 for the
    first pair) to a list of drop indices, or to a list of such lists for
    several successive "Drop" presses. ``factors`` maps a join number to
    the (factor, error) to use there instead of the fitted one (the known
    absorber ratio, see ``patch_choice``). ``method``: how the factor is
    fitted where ``factors`` gives none (``join_factor``; 'legacy'
    reproduces the window's files before 2026-11-22 byte for byte).
    ``notes``: a list that receives (join, note) where the fit left one.
    ``step_terms``: {join number: X}, an extra relative error between the two
    scans added in quadrature to the factor's error before it is folded into
    the points (DATA_NEEDS 17c; ``patching.between_scan_term``); None or {}
    changes nothing. Not with the 'legacy' method (its files never change).
    ``prior``: {join number: (foil step, relative error, Monc/Monp)} (``foil_priors``): where the factor is
    fitted, it is combined with the foils' ratio (``foil_prior``: the earlier scan's level × the step) before the
    step term; None or {} changes nothing. The joint patch only.
    ``joins``: a list that receives one dict per join (the reflectivity atlas, owner 2026-12-04): ``join`` (0-based),
    ``scan`` (the new scan), ``a`` (the curve joined so far) and ``b`` (the new scan), each (N, 3) Qz, R, σ as the
    join saw them after its drops, ``fitted`` (factor, error) from the fit or None, ``factor`` (factor, error) used
    before any step term (None: the legacy fit inside the join), ``source`` ('fit', 'known', 'fit + foil prior',
    'legacy'), ``note``, ``step`` (the step term or None). Changes nothing of the curve."""
    drops = drops or {}
    factors = factors or {}
    step_terms = step_terms or {}
    prior = prior or {}
    if step_terms and method == 'legacy':
        raise ValueError('a between-scan step error needs the joint patch (the legacy files never change)')
    if prior and method == 'legacy':
        raise ValueError('the foil prior needs the joint patch (the legacy files never change)')
    data = np.array(per_scan[order[0]], dtype=float)
    level = 1.0                      # the level of the scan before the join, on the first scan's scale
    for j, key in enumerate(order[1:]):
        new = np.array(per_scan[key], dtype=float)
        if j in drops:
            actions = drops[j]
            if actions and not isinstance(actions[0], (list, tuple)):
                actions = [actions]
            for action in actions:
                data, new = apply_drops(data, new, action)
        factor = factors.get(j)
        rec = dict(join=j, scan=key, a=data[:, :3].copy(), b=new[:, :3].copy(), fitted=None,
                   factor=None if factor is None else tuple(factor), source='known' if factor is not None else
                   ('legacy' if method == 'legacy' else 'fit'), note='', step=step_terms.get(j))
        if factor is None and method != 'legacy':
            f, e, note = join_factor(data[:, :3], new[:, :3], method)
            factor = (f, e)
            rec['fitted'] = (float(f), float(e))
            if j in prior and not note.startswith('joint fit impossible'):
                r, rel, mon = prior[j]
                pr = foil_prior(factor, (level * r, rel), mon)
                if pr['use']:
                    factor = pr['factor']
                    note = '; '.join(filter(None, [note, 'foil prior (fit weight %.2f)' % pr['w']]))
                    rec['source'] = 'fit + foil prior'
            if note and notes is not None:
                notes.append((j, note))
            rec['factor'], rec['note'] = (float(factor[0]), float(factor[1])), note
        if joins is not None:
            joins.append(rec)
        level = factor[0] if factor is not None else level
        if step_terms.get(j):
            factor = with_step_term(factor, step_terms[j])
        data = stitching.join(data, new, mtype='merge', factor=factor)
    return data


MONITOR_TOLERANCE = 0.03     # |Monc/Monp of scan b over scan a - 1| below this: no slit change


def monitor_change(qz_a, monc_a, monp_a, qz_b, monc_b, monp_b):
    """Median Monc/Monp of scan b over that of scan a, each over its points
    in the overlap (P29: where it is not 1, something upstream of Monc
    changed and the scale is not the foils alone). None without Monp."""
    try:
        qa, qb = np.asarray(qz_a, float), np.asarray(qz_b, float)
        ra = np.asarray(monc_a, float) / np.asarray(monp_a, float)
        rb = np.asarray(monc_b, float) / np.asarray(monp_b, float)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    ia, ib = qa >= qb.min() - 1e-6, qb <= qa.max() + 1e-6
    if not ia.any() or not ib.any():
        return None
    ma, mb = np.median(ra[ia]), np.median(rb[ib])
    if not (np.isfinite(ma) and np.isfinite(mb)) or ma <= 0:
        return None
    return float(mb / ma)


def patch_choice(patch, known, monitor, auto=True, threshold=0.03):
    """Patch factor or known absorber ratio for one join.

    ``patch``: (factor, error) fitted at the overlap; ``known``: (ratio,
    relative error) from the foils, or None; ``monitor``: monitor_change(),
    or None. The known ratio is suggested when its error is smaller than
    the patch's, the monitor shows no slit change and the two agree within
    3 combined sigma. It is used automatically (``auto``) when the patch's
    relative error is also above ``threshold`` and at least twice the
    known one. Returns a dict: use, suggest, patch_rel, known_rel, why."""
    fac, err = patch
    p_rel = abs(err / fac) if fac else float('inf')
    out = dict(use=False, suggest=False, patch_rel=p_rel, known_rel=None, why='')
    if known is None:
        out['why'] = 'no known ratio at this energy and setting'
        return out
    ratio, k_rel = known
    out['known_rel'] = k_rel
    if p_rel <= k_rel:
        out['why'] = 'the patch is more precise'
        return out
    if monitor is None:
        out['why'] = 'no Monp: a slit change cannot be ruled out'
        return out
    if abs(monitor - 1) >= MONITOR_TOLERANCE:
        out['why'] = 'Monc/Monp changed x%.2f: slits changed, keep the patch' % monitor
        return out
    sigmas = abs(math.log(fac / ratio)) / math.hypot(p_rel, k_rel) if fac > 0 else float('inf')
    if sigmas > 3:
        out['why'] = 'known ratio is %.1f sigma from the patch: keep the patch' % sigmas
        return out
    out['suggest'] = True
    out['use'] = bool(auto and p_rel > threshold and k_rel <= p_rel / 2)
    out['why'] = 'known ratio is more precise'
    return out


def finish(data, qc, qoff=0.0, norm_factor=None, rrf=True):
    """The window's ``updateRefPlotData`` for patched data.

    Returns (ref, rrf): ``ref`` normalised to the highest point below Qc
    (σ divided by the same number) and by ``norm_factor`` if given, sorted
    by Qz; ``rrf`` the same divided by the Fresnel reflectivity at Qz +
    ``qoff`` (in the order of the patched data, as the window writes it),
    or None when ``rrf`` is False.
    """
    data = np.array(data, dtype=float)
    if data.ndim != 2 or len(data) == 0:
        raise ValueError('the patched curve has no point to normalise (every point was dropped or excluded)')
    if data[0, 0] < qc:
        norm = np.max(data[np.where(data[:, 0] < qc)][:, 1])
        data[:, 1] = data[:, 1] / norm
        data[:, 2] = np.sqrt(data[:, 2] ** 2 / norm ** 2 + 0 ** 2 * data[:, 1] ** 2 / norm ** 2)
    if norm_factor is not None:
        data[:, 1] = data[:, 1] / norm_factor
        data[:, 2] = data[:, 2] / norm_factor
    ref = data[np.argsort(data[:, 0])]
    out_rrf = None
    if rrf:
        data[:, 0] = data[:, 0] + qoff
        f = stitching.fresnel(data[:, 0], qc)
        data[:, 1] = data[:, 1] / f
        data[:, 2] = data[:, 2] / f
        out_rrf = data.copy()
    return ref, out_rrf


def save(name, ref, rrf=None):
    """Write <name>_ref.txt and, if given, <name>_rrf.txt exactly as the
    window does (three tab-separated columns, %.4e)."""
    np.savetxt(name + '_ref.txt', ref, fmt='%.4e\t%.4e\t%.4e')
    if rrf is not None:
        np.savetxt(name + '_rrf.txt', rrf, fmt='%.4e\t%.4e\t%.4e')
