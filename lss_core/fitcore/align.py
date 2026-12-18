"""The detector's elements put on one energy scale before they are summed (LSS_Reader2 #766, a control of #738's Fit
setup panel; the owner, 2026-12-17: "add it as a control. It would be an obvious improvement when the summed elements
are fit").

Each element of a multi-element detector reads its own energies a little high or low, by an offset of its own and a
shift that grows with its own input count rate (gidder's private card s53: offsets of +9 to +19 eV, falling by about
20 eV at 0.5 Mcps). Added channel by channel, the elements lay their lines side by side. Given each element's shift at
each point (keV: nominal = true + shift), this module moves them:

- **an element's own spectrum** keeps its counts and gets the moved energy axis (``moved_axis``): exact;
- **the sum** adds the elements' counts moved by the nearest whole number of channels (``aligned_counts``), so its
  counts stay whole and Poisson. Moving them by a fraction of a channel (cumulative-count interpolation) correlates
  neighbouring channels and fakes a better fit: card s89 saw the sum's chi2/dof fall from 0.94 to 0.58 with the line
  unchanged. Whole channels leave each count at most half a channel from its place (5 eV at 10 eV a channel).

Where the shifts come from (a table, the scan's own points, or the fit) is the caller's; card s89 found that what is
moved matters less than how each element's line shape is then held (LSS_Reader2 #773). Only numpy.
"""
import numpy as np


def whole_channels(shift_kev, lin_kev):
    """The nearest whole number of channels to ``shift_kev`` (channels ``lin_kev`` keV wide), as an int; a NaN shift
    is 0 (the element is left where it is)."""
    s = float(shift_kev)
    if not np.isfinite(s):
        return 0
    if not lin_kev > 0:
        raise ValueError('lin_kev %r: the channel width must be positive' % (lin_kev,))
    return int(np.round(s / float(lin_kev)))


def aligned_counts(counts, lin_kev, shift_kev):
    """``counts`` per channel (channels ``lin_kev`` keV wide), read as ``shift_kev`` keV lower (true = nominal -
    shift), moved by the nearest whole number of channels: channel c takes channel c + n's counts, and the channels
    left at an end are 0. The total is kept unless counts move past an end. A zero (or NaN) shift returns a copy."""
    c = np.asarray(counts)
    n = whole_channels(shift_kev, lin_kev)
    out = np.zeros_like(c)
    if n == 0:
        out[...] = c
    elif n > 0:
        out[..., :c.shape[-1] - n] = c[..., n:]
    else:
        out[..., -n:] = c[..., :n]
    return out


def moved_axis(spectrum, shift_kev):
    """An (N, 3) energy keV / value / sigma spectrum on its true energies: a copy with the energy column less
    ``shift_kev`` and its values untouched (exact). A NaN shift leaves the energies as they are."""
    d = np.array(spectrum, float, copy=True)
    s = float(shift_kev)
    if np.isfinite(s):
        d[:, 0] -= s
    return d
