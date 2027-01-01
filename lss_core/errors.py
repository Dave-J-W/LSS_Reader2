"""Error models: how the uncertainty of a reduced value is put together.

Two models, chosen per reduction (``ErrorModel.mode``):

``'legacy'``
    What the program has always done, kept byte for byte so that the
    legacy export files do not change: every pixel (or MCA channel) gets
    σ² = I/M² + I²/M³ after division by the monitor, and sums add these in
    quadrature. The monitor term is then Σ r_i²·(1/M) instead of (Σ r_i)²·u_M²
    (``docs/reports/error_propagation.md`` §4).

``'budget'``  (accepted by the owner, 2026-11-17)
    The variance of a reduced value is carried in two parts:

    * counting: the detector's variance, Σ σ_i² / M² (σ_i² = I_i, Poisson,
      unless a detector model says otherwise), adding in quadrature;
    * monitor: one amplitude per frame, value_k · u_M,k, where value_k is
      what that frame contributes to the result. Amplitudes of the same
      frame add **linearly** (its monitor error moves every pixel of the
      frame together); amplitudes of different frames add in quadrature.

    So for one frame, var(S/M) = Σσ_i²/M² + (S/M)²·u_M², and for a
    background-subtracted box var = [σ_S² + (σ_L²+σ_R²)/4]/M² + (N/M)²·u_M².

    ``counting_scale`` (budget only; 1 changes nothing): multiplies the
    counting part of a reflectivity point's error, s² ×
    [σ_S² + (σ_L²+σ_R²)/4]/M². ``excess_fraction`` X (budget only; 0 changes
    nothing): adds (X · net)² to the point's variance, a scatter of a fixed
    fraction of each point's net, independent from point to point. Together
    they are the within-scan excess of real data: var ln R = s² (σ/R)² + X²
    per point (C112's model (c), calibrated against counting-only replays).
    History: s = 1.12 alone was the default from 2026-11-28 (C63, C64, the
    real split tests: DATA_NEEDS 17a, #204). **Since 2026-12-08** (the owner
    on #457: "the new numbers should be used by default to replace the
    1.12"; then "use the median R error for now") ``DEFAULT`` is the budget
    model with s = 1.08 and X = 0.135 %, the median of 17 beamtimes' X. On
    real windows of beamtimes it was not fitted to, pull SD 0.98-0.99 up to
    1e5 counts per point, 0.93 at 1e5-1e6 and 0.80 above: honest, then
    erring high (the owner prefers that side). s = 1.12 alone gave 1.08 at
    1e5-1e6 and 1.32 above (too small errors), 0.95 below 1e4; the pooled
    X = 0.10 % was honest from 1e4 up. X varies between beamtimes (0 to
    0.47 %), so one constant is a compromise; it was measured at
    Qz >= 0.04 1/Å and signal-to-noise >= 5 only. 'legacy' and
    'budget' (s = 1, X = 0) stay choices. **Reflectivity only** (#264): both
    were measured on reflectivity ROI counts, so an MCA channel
    (``fluorescence.normalise_spectrum``) and a GID bin keep their counting
    error unscaled under the default; only its monitor term applies there.

The monitor's relative uncertainty per frame, u_M = σ_M / M, comes from
``MonitorModel``, of one of three kinds:

``'gaussian'``  (the default; owner, 2026-11-17)
    A fixed relative σ, the same at every monitor count: σ = 0.04 %. The
    owner's value from an analysis of many data sets; it describes the
    present `Monc` electronics (SR570 current amplifier + V2F converter).
``'student_t'``  (owner and a separate analysis, 2026-11-17)
    A frame's monitor error is σ_scan · w · t_ν: a Student t with ν = 4
    degrees of freedom and scale s = w·σ_scan, where σ_scan is the scan's
    own `Monc` scatter (0.039 % when unknown) and the width w is about 0.94
    (0.86 to 1.01 across data sets), so s ≈ 0.037 % per frame. An upper
    bound: the analysis compared with `Monp`, which carries source
    fluctuations of its own. Propagation uses the t's standard deviation,
    u_M = s·√(ν/(ν−2)) (finite for ν > 2; √2·s for ν = 4); the shape is kept
    with the model for anything downstream that uses a likelihood. Like the
    Gaussian value, it belongs to the SR570 + V2F electronics.
    "width" is the t's scale parameter, not its standard deviation (owner,
    2026-11-17). The separate analysis estimated σ_scan as a robust standard
    deviation of the point-to-point changes of each scan; the owner prefers
    a fixed t, so σ_scan is a fixed value (0.039 %), not estimated per scan.
``'counting'``
    u_M² = f² + (σ_dark / M)² + 1 / (g · M): a fractional floor f, the
    scatter σ_dark of the dark counts in a frame, and g quanta per recorded
    count (g = 1: Poisson on the counts, the legacy assumption).

Method: first-order propagation, JCGM 100:2008 (GUM) §5.2,
https://www.bipm.org/en/doi/10.59161/JCGM100-2008E.

Absorbers: a nominal absorber factor a = absfac**n, where the window
applies one, multiplies value, counting and monitor parts alike; it
carries no uncertainty of its own (the scale between scans is measured in
patching; owner, 2026-11-17).
"""
from dataclasses import dataclass

import numpy as np

MODES = ('legacy', 'budget')


KINDS = ('gaussian', 'student_t', 'counting')
ELECTRONICS = 'SR570 current amplifier + V2F converter'
# the fields each kind of monitor model uses (``MonitorModel.script``, ``ErrorModel.terms``)
MONITOR_FIELDS = {'gaussian': ('sigma',), 'student_t': ('sigma_scan', 'width', 'nu'),
                  'counting': ('f', 'sigma_dark', 'g')}


@dataclass
class MonitorModel:
    kind: str = 'gaussian'
    sigma: float = 4e-4      # gaussian: relative σ
    sigma_scan: float = 3.9e-4   # student_t: the scan's own relative Monc scatter
    width: float = 0.94      # student_t: scale = width · sigma_scan
    nu: float = 4.0          # student_t degrees of freedom
    f: float = 0.0           # counting: fractional floor
    sigma_dark: float = 0.0  # counting: dark-count scatter per frame, counts
    g: float = 1.0           # counting: quanta per recorded monitor count

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError('monitor model must be one of %s, not %r' % (KINDS, self.kind))
        if self.kind == 'student_t' and not self.nu > 2:
            raise ValueError('a Student t monitor model needs nu > 2 for a finite variance')
        if min(self.sigma, self.sigma_scan, self.width, self.f, self.sigma_dark) < 0 or not self.g > 0:
            raise ValueError('monitor model parameters must be >= 0 (g > 0)')

    def relative(self, monitor):
        """u_M = σ_M / M (a standard deviation) for monitor reading(s) ``monitor``."""
        m = np.asarray(monitor, dtype=float)
        if self.kind == 'gaussian':
            return np.zeros(np.shape(m)) + self.sigma
        if self.kind == 'student_t':
            return np.zeros(np.shape(m)) + self.scale * np.sqrt(self.nu / (self.nu - 2.0))
        return np.sqrt(self.f ** 2 + (self.sigma_dark / m) ** 2 + 1.0 / (self.g * m))

    @property
    def scale(self):
        """Scale of the Student t: width · sigma_scan."""
        return self.width * self.sigma_scan

    def describe(self):
        if self.kind == 'gaussian':
            return 'Monc Gaussian, sigma %.4g %% (%s)' % (100 * self.sigma, ELECTRONICS)
        if self.kind == 'student_t':
            return ('Monc Student t, nu %g, scale %g x %.4g %% = %.4g %% (SD %.4g %%; %s; an upper bound)'
                    % (self.nu, self.width, 100 * self.sigma_scan, 100 * self.scale,
                       100 * self.scale * np.sqrt(self.nu / (self.nu - 2.0)), ELECTRONICS))
        return 'Monc u_M^2 = %g^2 + (%g/M)^2 + 1/(%g M)' % (self.f, self.sigma_dark, self.g)

    def script(self):
        """The model as a dict literal for ``errors=``, only the fields its kind uses."""
        return '{' + ', '.join(["'mode': 'budget'", "'kind': %r" % self.kind]
                               + ['%r: %r' % (k, getattr(self, k)) for k in MONITOR_FIELDS[self.kind]]) + '}'


# #448 (owner, 2026-12-04: "threshold the background and use the best method for it"): below this many
# background counts per box (the mean of the two background boxes, raw counts, frames summed), a reflectivity
# point's counting error adds one count's variance to each of its three boxes, sqrt(S+1 + (L+1 + R+1)/4) in
# counts (the flat-prior posterior mean n+1 for each box's rate). Budget model only; the legacy numbers never
# change. Measured on synthetic Poisson counts (tests/tools/ref_low_counts.py, docs/studies/ref_low_counts): with
# today's sqrt(S + (L+R)/4) the worst coverage of net +- sigma over the signal is 30-60 % below 1 count per box,
# 64 % at 3, 67 % at 5 (aim 68.27 %); with one count added it is 65-69 % up to 3, never 0, and a bright point
# on a dark background moves by under 1 % once its signal box holds 100 counts.
# 3.5, not 3 (owner, 2026-12-04: "3 counts inclusive (actually something like 3.5?)"): the mean of two boxes
# of whole counts moves in half counts, so '< 3.5' takes a mean of 3 and leaves 3.5. A preference
# ('ref_low_background') and ErrorModel.low_background; 0 turns the rule off.
LOW_BACKGROUND = 3.5


@dataclass
class ErrorModel:
    mode: str = 'legacy'
    monitor: MonitorModel = None
    counting_scale: float = 1.0
    low_background: float = LOW_BACKGROUND   # #448: budget only, background counts per box below which +1 count
    excess_fraction: float = 0.0             # #457: budget only, X: (X · net)² added to a reflectivity point's variance

    def __post_init__(self):
        self.low_background = float(self.low_background)
        if not self.low_background >= 0:
            raise ValueError('low_background must be >= 0, not %r' % self.low_background)
        if self.mode not in MODES:
            raise ValueError('error model must be one of %s, not %r' % (MODES, self.mode))
        if self.monitor is None:
            self.monitor = MonitorModel()
        self.counting_scale = float(self.counting_scale)
        if not self.counting_scale > 0:
            raise ValueError('counting_scale must be positive, not %r' % self.counting_scale)
        if self.mode == 'legacy' and self.counting_scale != 1.0:
            raise ValueError('counting_scale applies to the budget model only (the legacy numbers never change)')
        self.excess_fraction = float(self.excess_fraction)
        if not 0.0 <= self.excess_fraction < 1.0:
            raise ValueError('excess_fraction must be in [0, 1), not %r' % self.excess_fraction)
        if self.mode == 'legacy' and self.excess_fraction != 0.0:
            raise ValueError('excess_fraction applies to the budget model only (the legacy numbers never change)')

    @property
    def budget(self):
        return self.mode == 'budget'

    def describe(self):
        if not self.budget:
            return 'legacy (per-pixel I/M^2 + I^2/M^3, summed in quadrature)'
        scale = '' if self.counting_scale == 1.0 else '; counting part x %g' % self.counting_scale
        if self.excess_fraction:
            scale += '; + %g %% of the net per point' % (100.0 * self.excess_fraction)
        if self.low_background != LOW_BACKGROUND:
            scale += ('; one count per box below %g background counts' % self.low_background
                      if self.low_background > 0 else '; no count added on a dark background')
        return 'budget (monitor on whole sums; %s%s)' % (self.monitor.describe(), scale)

    def terms(self):
        """The model's terms, every one named, as the dict ``as_model`` reads back (#961: what a provenance sidecar
        records): {'mode': 'legacy'}, or the budget model's monitor kind and the fields that kind uses, its counting
        scale, low-background count and X."""
        if not self.budget:
            return {'mode': 'legacy'}
        d = {'mode': 'budget', 'kind': self.monitor.kind}
        d.update((k, float(getattr(self.monitor, k))) for k in MONITOR_FIELDS[self.monitor.kind])
        d.update(counting_scale=self.counting_scale, low_background=self.low_background,
                 excess_fraction=self.excess_fraction)
        return d


LEGACY = ErrorModel('legacy')
DEFAULT_COUNTING_SCALE = 1.08   # #457, C112 (c) calibrated: the within-scan scale beside X (1.12 alone until 12-08)
DEFAULT_EXCESS_FRACTION = 0.00135  # #457, C112 (c): X = 0.135 % of each point's net, the median of 17 beamtimes
# The reduction's default (the owner): budget errors since 2026-11-28, the counting part x 1.12 until 2026-12-08,
# then x 1.08 plus X = 0.135 % (#457). Before 11-28 the default was LEGACY (D20); the legacy export fixtures are
# made with errors='legacy' explicitly.
DEFAULT = ErrorModel('budget', MonitorModel(), DEFAULT_COUNTING_SCALE, LOW_BACKGROUND, DEFAULT_EXCESS_FRACTION)


def as_model(errors):
    """Accept None (``DEFAULT``: budget, counting part x 1.08 and X 0.135 %,
    since 2026-12-08), 'legacy', 'budget' (counting scale 1, X 0), an
    ErrorModel, or a dict such as {'mode': 'budget', 'kind': 'gaussian',
    'sigma': 0.0004} (counting scale 1 and X 0 unless it says
    'counting_scale' or 'excess_fraction')."""
    if errors is None:
        return DEFAULT
    if isinstance(errors, ErrorModel):
        return errors
    if isinstance(errors, dict):
        d = dict(errors)
        mode = d.pop('mode', 'budget')
        scale = d.pop('counting_scale', 1.0)
        low = d.pop('low_background', LOW_BACKGROUND)
        x = d.pop('excess_fraction', 0.0)
        return ErrorModel(mode, MonitorModel(**d), scale, low, x)
    return ErrorModel(str(errors))


def script_kw(model):
    """The ``errors=`` keyword a script needs for ``model``: always given,
    since a script without it gets ``DEFAULT`` (legacy: errors='legacy')."""
    if not model.budget:
        return "errors='legacy'"
    lit = model.monitor.script()
    if model.counting_scale != 1.0:
        lit = lit[:-1] + ", 'counting_scale': %r}" % model.counting_scale
    if model.low_background != LOW_BACKGROUND:
        lit = lit[:-1] + ", 'low_background': %r}" % model.low_background
    if model.excess_fraction != 0.0:
        lit = lit[:-1] + ", 'excess_fraction': %r}" % model.excess_fraction
    return 'errors=' + lit


class MonitorTerms:
    """The monitor parts of a value built linearly from raw frames.

    Each term is (key, counts, coefficient): the value contains
    coefficient · counts, and the monitor amplitude of frame ``key`` over a
    region is coefficient · u_M,key · Σ_region counts. ``coefficient``
    already holds 1/M, the absorber factor and any averaging weight; its
    sign follows the value (negative for a subtracted background).
    """

    def __init__(self):
        self.terms = []          # (key, counts array, coefficient · u_M)

    def add(self, key, counts, coefficient, u):
        self.terms.append((key, counts, coefficient * u))

    def extend(self, other, scale=1.0):
        for key, counts, cu in other.terms:
            self.terms.append((key, counts, cu * scale))

    def __len__(self):
        return len(self.terms)

    def amplitudes(self, region=np.s_[...], axis=None):
        """{key: amplitude}, the amplitude of each frame for the sum of the
        value over ``region`` (along ``axis`` if given, giving profiles)."""
        out = {}
        for key, counts, cu in self.terms:
            a = cu * np.sum(counts[region], axis=axis)
            out[key] = out[key] + a if key in out else a
        return out

    def variance(self, region=np.s_[...], axis=None):
        """Monitor variance of the sum over ``region`` (profile if ``axis``)."""
        amps = self.amplitudes(region, axis)
        if not amps:
            return 0.0
        return np.sum([np.square(a) for a in amps.values()], axis=0)


def combine_amplitudes(parts):
    """Monitor variance of a linear combination. ``parts``: list of
    (weight, {key: amplitude}). Same keys add linearly, then square."""
    total = {}
    for w, amps in parts:
        for key, a in amps.items():
            total[key] = total.get(key, 0.0) + w * a
    return float(np.sum([a * a for a in total.values()])) if total else 0.0
