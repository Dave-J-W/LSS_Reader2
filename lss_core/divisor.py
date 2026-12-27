"""What every experiment divides by (#921; the owner, 2026-12-26).

The owner: "Yes, everything follows monitors tab. But allow users to not use monc at all"; "Add a monp option";
"Monp gain should also have gain correction but it almost never changes. Monp error can be the same 0.04 percent";
"[if you can't find Monp's gain] leave a note in dialog as greyed out for monp gain". The Experiment layout's
"Monitors and detectors" dialog (#918) holds the choice for every page; a reduction takes it as ``divide_by``.

``divide_by``:

- ``'Monc'`` (the default, and what ``None`` means): each frame or spectrum over its Monc reading, as always. With the
  reduction's ``monitor_gain``, times S_ref/S from ``#M Monc Gain`` (lss_core.monitor); with ``per_photon``, per
  incident photon (lss_core.flux.photon_factor; the dialog's "Monc Photons").
- ``'Monp'``: over the Monp reading. Monp sits upstream of S1 and Monc downstream (``monitordoubt``), so it does not
  follow what happens between them (on the NX file Monc falls with Qz along a reflectivity scan while Monp stays flat;
  ``docs/physics_notes.md``). Its gain correction needs ``#M Monp Gain`` in the scan header; the files read so far
  record only Monc's, so without it no factor is applied and ``gain`` says it is unknown. Its error is the monitor
  model's, as Monc's (0.04 % by default).
- ``'time'``: over the counting time, so counts per second: a scan's ``Seconds`` column for a Pilatus frame, the
  spectrum's own real time for an MCA spectrum. Exact: no monitor error.
- ``'none'``: over nothing, so counts per frame or spectrum. Exact: no monitor error.

Whatever is divided by, the absorbers are taken out as each experiment does (``docs/notes/2026-12-26-absorbers-
across-the-reader.md``), and a detector's own corrections (an MCA's real/live) stay. Without a monitor nothing follows
the beam's own changes. The monitor rule (#601) keeps judging Monc against Monp whatever is divided by.

The legacy error model (per-pixel I/M^2 + I^2/M^3) takes the monitor as Poisson counts, so it cannot divide by the
counting time or nothing: ``error_model`` refuses that pair.
"""
import dataclasses

import numpy as np

from .monitor import gain_factor

DIVIDE_BY = ('Monc', 'Monp', 'time', 'none')
TIME_COLUMN = 'Seconds'          # a SPEC scan's counting time per point
LABELS = {'Monc': 'Monc', 'Monp': 'Monp', 'time': 'count time', 'none': 'nothing'}
LEGACY_EXACT = ('the legacy error model takes the monitor as Poisson counts (I^2/M^3): it cannot divide by %s; '
                'choose the budget error model')


def check(divide_by):
    """``divide_by`` as one of DIVIDE_BY (None: 'Monc'); ValueError otherwise."""
    d = 'Monc' if divide_by is None else divide_by
    if d not in DIVIDE_BY:
        raise ValueError('divide_by must be one of %s, not %r' % (', '.join(DIVIDE_BY), divide_by))
    return d


def is_default(divide_by):
    """True for 'Monc' (or None): the reductions as they always were."""
    return check(divide_by) == 'Monc'


def exact(divide_by):
    """True where the divisor carries no error of its own: the counting time, or nothing."""
    return check(divide_by) in ('time', 'none')


def monitor_name(divide_by):
    """The monitor divided by ('Monc' or 'Monp'), or None for the counting time and nothing."""
    d = check(divide_by)
    return d if d in ('Monc', 'Monp') else None


def scan_values(columns, divide_by, npts=None):
    """The divisor of each point of a SPEC scan, from its ``columns`` ({name: values}): its Monc (or 'monc'), Monp
    or Seconds column, or ones ('none', ``npts`` long, default the first column's length). ValueError naming the
    column a scan lacks."""
    d = check(divide_by)
    if d == 'none':
        n = npts if npts is not None else len(next(iter(columns.values()), ()))
        return np.ones(int(n))
    name = TIME_COLUMN if d == 'time' else d
    v = columns.get(name, columns.get(name.lower()))
    if v is None:
        raise ValueError('no %s column: cannot divide by %s' % (name, LABELS[d]))
    v = np.asarray(v, float)
    if d == 'time' and not np.all(v > 0):
        raise ValueError('a counting time of 0 s or less in the %s column: cannot divide by it' % name)
    return v


def gain(params, divide_by, monitor_gain=True, per_photon=False, rate_hz=None):
    """(factor, known) on a value divided by ``divide_by``:

    - Monc: as ``experiment.monitor_factor``: S_ref/S with ``monitor_gain``, per incident photon with ``per_photon``
      (which includes the gain); not known (factor 1) when the header gives no usable gain or energy;
    - Monp: S_ref/S from ``#M Monp Gain`` (``params['MonpGain']``) with ``monitor_gain``; not known (factor 1) without
      it, as in every file read so far; ``per_photon`` refused (Monp has no photon calibration);
    - the counting time or nothing: 1, known.
    """
    d = check(divide_by)
    if d == 'Monc':
        from .experiment import monitor_factor          # here, not at the top: experiment imports this module
        return monitor_factor(params, monitor_gain, per_photon, rate_hz)
    if per_photon:
        raise ValueError('per incident photon needs Monc: Monp, the counting time and nothing have no photon '
                         'calibration')
    if d == 'Monp' and monitor_gain:
        s = params.get('MonpGain')
        return (1.0, False) if s is None else (gain_factor(s), True)
    return 1.0, True


def error_model(model, divide_by):
    """The error model ``model`` (an ``errors.ErrorModel``) with the monitor's part as ``divide_by`` needs it: as
    given for Monc and Monp (the owner: Monp's error is Monc's, 0.04 % by default), none for the counting time and
    nothing (a Gaussian of sigma 0, so that every monitor amplitude is zero). ValueError for the legacy model with an
    exact divisor (``LEGACY_EXACT``)."""
    if not exact(divide_by):
        return model
    if not model.budget:
        raise ValueError(LEGACY_EXACT % LABELS[check(divide_by)])
    from .errors import MonitorModel
    return dataclasses.replace(model, monitor=MonitorModel('gaussian', sigma=0.0))


def script_kw(divide_by):
    """The keyword a recipe line needs: '' for Monc (so that every recipe written before reads as it did), else
    ``divide_by='Monp'`` and so on."""
    d = check(divide_by)
    return '' if d == 'Monc' else 'divide_by=%r' % d


def describe(divide_by, monitor_gain=True, per_photon=False, gain_known=True):
    """The norm badge's words: '/ Monc / gain', '/ Monc photons', '/ Monc', '/ Monp', '/ Monp / gain', '/ s' or
    'counts'. ``gain_known``: False where the gain asked for is not in the file (Monp's, so far): no '/ gain'."""
    d = check(divide_by)
    if d == 'none':
        return 'counts'
    if d == 'time':
        return '/ s'
    if d == 'Monc' and per_photon:
        return '/ Monc photons'
    return '/ %s%s' % (d, ' / gain' if monitor_gain and gain_known else '')
