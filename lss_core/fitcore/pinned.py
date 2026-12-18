"""From file or pinned (LSS_Reader2 #738, the MCA tab's Fit setup sub-tab; task A1c of its plan): the presets' rows
that depend on the file (``presets.Option.filed``: the window's range, the centres, the elements summed and the
calibration; Target with A2) each store a mode.

The owner, 2026-12-17, after review: "Target, centres, range, element ticks and calibration each store a mode: from
file / suggested, or pinned: value". Built-in presets keep every such row on the file; a user's preset may pin a value.
A pinned value that does not fit the file is flagged in place and in the model line, and the fit goes on with it (a
fit never refuses, the owner's rule).

A stored value is ``{'mode': 'file'}`` or ``{'mode': 'pinned', 'value': v}``; a pinned calibration also keeps the
``detector_id`` it was pinned on. ``FileFacts`` are what the window knows of the file in hand. ``resolve`` gives the
value a row takes, ``misfit`` the reason a pinned value does not fit the file (None where it fits).
"""
import math
from collections import namedtuple

FILE = {'mode': 'file'}
MODES = ('file', 'pinned')

FileFacts = namedtuple('FileFacts', 'families elements_present calibration detector_id spectrum_kev suggested')
FileFacts.__doc__ = """What the window knows of the file in hand: ``families`` (the line families the line table has,
'Cu K'), ``elements_present`` (the detector's elements, ints), ``calibration`` ((con, lin, qua), keV), ``detector_id``
(text naming the detector: its element count and model, never a file name), ``spectrum_kev`` ((low, high) of the
spectra) and ``suggested`` ({path: the value the file suggests for a filed row}: the Range field's window, the line's
centres, None for all elements, the file's calibration)."""
FileFacts.__new__.__defaults__ = ((), (), None, '', None, {})


def pinned(value, detector_id=None):
    """The stored form of a pinned ``value`` (a calibration also keeps the ``detector_id`` it was pinned on)."""
    out = {'mode': 'pinned', 'value': value}
    if detector_id is not None:
        out['detector_id'] = str(detector_id)
    return out


def mode(stored):
    """'file' or 'pinned' for a stored value; a plain value (a preset written before the modes) is 'file' where it
    is None or blank, else 'pinned'."""
    if isinstance(stored, dict) and stored.get('mode') in MODES:
        return stored['mode']
    return 'file' if stored in (None, '') else 'pinned'


def value_of(stored):
    """The pinned value of a stored value (None for 'file')."""
    if mode(stored) == 'file':
        return None
    return stored.get('value') if isinstance(stored, dict) else stored


def resolve(row, stored, facts=None):
    """The value ``row`` (a ``presets.Option``) takes for ``stored``: for 'file', ``facts.suggested``'s value for the
    row (None without facts or a suggestion: the window's own, as before the modes); for 'pinned', the pinned value."""
    if mode(stored) == 'pinned':
        return value_of(stored)
    if facts is None:
        return None
    return (facts.suggested or {}).get(row.path)


def _numbers(v):
    if v is None:
        return None
    if isinstance(v, str):
        parts = [t for t in v.replace(';', ',').split(',') if t.strip()]
    else:
        parts = list(v) if isinstance(v, (list, tuple)) else [v]
    try:
        out = [float(t) for t in parts]
    except (TypeError, ValueError):
        return None
    return out if all(math.isfinite(t) for t in out) else None


def misfit(row, stored, facts):
    """Why a pinned value of ``row`` does not fit the file (``facts``, a ``FileFacts``), or None where it fits, is
    on 'file', or nothing is known to compare it with: elements the detector lacks, a range or centre outside the
    spectra, a calibration pinned on another detector, a family the line table lacks. The fit goes on with the pinned
    value; the window flags it in place and in the model line."""
    if mode(stored) != 'pinned' or facts is None:
        return None
    v = value_of(stored)
    path = row.path
    if path == 'strip.elements':
        nums = _numbers(v)
        if nums is None:
            return 'the elements %r are not numbers' % (v,)
        if facts.elements_present:
            have = set(int(e) for e in facts.elements_present)
            missing = [int(n) for n in nums if int(n) not in have or n != int(n)]
            if missing:
                return 'this detector has no element %s (it has %s)' % (
                    ', '.join(str(n) for n in missing), ', '.join(str(e) for e in sorted(have)))
        return None
    if path in ('window.range_kev', 'peaks.centres_kev'):
        nums = _numbers(v)
        if nums is None:
            return 'the %s %r are not numbers' % ('range' if path == 'window.range_kev' else 'centres', v)
        if facts.spectrum_kev:
            lo, hi = sorted(float(t) for t in facts.spectrum_kev)
            out = [t for t in nums if not lo <= t <= hi]
            if out:
                return '%s %s keV lie%s outside the spectra (%g to %g keV)' % (
                    'the range' if path == 'window.range_kev' else 'the centre' + ('s' if len(out) > 1 else ''),
                    ', '.join('%g' % t for t in out), '' if len(out) > 1 else 's', lo, hi)
        return None
    if path == 'strip.calibration':
        nums = _numbers(v)
        if nums is None or len(nums) != 3:
            return 'the calibration %r is not three numbers (constant, linear, quadratic)' % (v,)
        was = stored.get('detector_id') if isinstance(stored, dict) else None
        if was and facts.detector_id and was != facts.detector_id:
            return 'the calibration was pinned on another detector (%s; this file: %s)' % (was, facts.detector_id)
        return None
    if path.startswith('target.') and facts.families:
        if v not in facts.families:
            return 'the line table has no family %r' % (v,)
    return None
