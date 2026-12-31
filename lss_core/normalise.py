"""Monitor (and absorber) normalisation of a detector frame.

The first reduction step (PROJECT_CONTEXT.md): counts divided by the
monitor count and multiplied by the absorber transmission factor
``absfac ** absnum``, with Poisson errors on counts and monitor:

    R = I · a / M,   σ_R² = (σ_I²/M² + I²/M³) · a²,   a = absfac ** absnum

Bit for bit what ``TwoDDetector.sumFiles`` does for one frame. (How the
monitor's uncertainty should really be treated is open:
PHYSICS_ISSUES P2/P3.)

In the budget error model (lss_core.errors) σ_R is the counting part only,
σ_I·a/M, and the monitor part is returned separately as MonitorTerms, to
be applied to whole sums (``frame_terms``).

**The counts form** (#935, stage 3 of the pre-reduction refactor #929; the
owner, 2026-12-27: bit-for-bit relaxed for this refactor to 1e-12 relative).
In the budget model the line cuts, GIOXS and GISAXS divide once: a frame's
counts (or the pixels a reduction sums, or Σ counts over frames summed) by
its normalisation number n = M / (a · gain) (``counts_per_unit``), or by Σ n
(``divide_counts``; ``lss_core.cuts.CountSum``), instead of normalising every
pixel of every frame first. The monitor terms then hold the raw counts with
the coefficient u_M / n (``frame_terms(..., scale=1/n)``), the same amplitudes.
``normalise_frame`` stays for the legacy error model, whose per-pixel I²/M³
term is not a rounding, for the legacy mean and for the old GUI.
"""
import numpy as np

from .absorbers import attenuation
from .errors import as_model, MonitorTerms


def normalise_frame(counts, errors, monitor, absfac=1.0, absnum=0, model=None, gain=1.0):
    """(R, sigma_R) for one frame; same operations, in the same order, as
    TwoDDetector.sumFiles with a single frame. ``model``: error model;
    in budget mode sigma_R is the counting part only. ``gain``: monitor-gain
    factor S_ref/S (lss_core.monitor), on value and error."""
    value, error = _normalise_frame(counts, errors, monitor, absfac, absnum, model)
    if gain != 1.0:
        value, error = value * gain, error * gain
    return value, error


def _normalise_frame(counts, errors, monitor, absfac, absnum, model):
    value = np.array(np.zeros(np.shape(counts)) + counts * attenuation(absfac, absnum) / monitor) / 1
    if as_model(model).budget:
        error = np.sqrt(np.zeros(np.shape(counts)) + errors ** 2 / monitor ** 2
                        * attenuation(absfac, absnum, 2.0)) / 1
        return value, error
    error = np.sqrt(np.zeros(np.shape(counts)) + (errors ** 2 / monitor ** 2 + counts ** 2 / monitor ** 3)
                    * attenuation(absfac, absnum, 2.0)) / 1
    return value, error


def counts_per_unit(monitor, absfac=1.0, absnum=0, gain=1.0):
    """Raw counts per unit of a frame normalised as ``normalise_frame`` does: M / (a · gain). The frame's normalisation
    number n of the counts form (``divide_counts``), and its weight in Sum All (``cuts.frame_normaliser``)."""
    return float(monitor) / (float(attenuation(absfac, absnum)) * float(gain))


def divide_counts(counts, errors, normaliser):
    """(counts / n, errors / n): raw counts and their counting σ divided once by a normalisation number n (#935). For
    one frame n = M / (a · gain) (``counts_per_unit``); for frames summed n = Σ n_i (``cuts.CountSum``). The budget
    model's frame normalisation: R = I · a · gain / M and σ_R = σ_I · a · gain / M as ``normalise_frame`` gives them,
    to rounding (the owner's 1e-12 relative for this refactor), applied to the pixels or sums a reduction uses rather
    than to every pixel of the frame first. ``counts`` and ``errors`` may be whole frames, a region or a cut's sums."""
    n = float(normaliser)
    return np.true_divide(counts, n), np.true_divide(errors, n)


def unnormalise_frame(value, error, monitor, absfac=1.0, absnum=0, model=None, gain=1.0):
    """The inverse of ``normalise_frame``: (counts, errors) of the frame that gives (R, σ_R) (#466; the window
    keeps a background-subtracted frame's normalised copy only). counts = R · c, c = ``counts_per_unit``; the
    errors σ_R · c in budget mode, √((σ_R · c)² − counts²/M) otherwise (the monitor's Poisson part taken out,
    at least 0). Equal to the frame read to rounding (one part in 1e15)."""
    c = counts_per_unit(monitor, absfac, absnum, gain)
    counts = np.asarray(value, float) * c
    err = np.asarray(error, float) * c
    if as_model(model).budget:
        return counts, err
    return counts, np.sqrt(np.clip(err ** 2 - counts ** 2 / float(monitor), 0.0, None))


def frame_terms(key, normalised, monitor, model, scale=1.0):
    """MonitorTerms of one normalised frame (budget mode): every sum over
    it carries the amplitude scale · Σ normalised · u_M(monitor). In the
    counts form (#935) ``normalised`` is the frame's raw counts and ``scale``
    1/n (1/Σn for frames summed; 1 for a cut of raw counts divided afterwards):
    the same amplitudes."""
    t = MonitorTerms()
    t.add(key, normalised, scale, float(as_model(model).monitor.relative(monitor)))
    return t


def subtract_background(data, error, bg, bg_error, factor=1.0, ignore_negative=False, terms=None, bg_terms=None):
    """(data − factor · B, σ, terms): a normalised frame minus ``factor`` times the background image B (``bg``, σ_B
    ``bg_error``), as the main window subtracts its Background frames from each frame it reads (its Line/Area Cuts and
    images) and ``Experiment.cut(background=...)`` does: σ = √(σ² + factor² σ_B²); ``ignore_negative`` (the
    window's "ignore negative" box) then sets negative pixels to 0. In the budget error model ``terms`` (the frame's
    MonitorTerms) gains B's monitor terms ``bg_terms`` at −factor, in place, since B's monitor moves the difference
    the other way; ``terms`` None (other models) is left None. One implementation for the window and the core."""
    if terms is not None and bg_terms is not None:
        terms.extend(bg_terms, -factor)
    d = data - factor * bg
    if ignore_negative:
        d = np.where(d < 0, 0, d)
    return d, np.sqrt(error ** 2 + factor ** 2 * bg_error ** 2), terms
