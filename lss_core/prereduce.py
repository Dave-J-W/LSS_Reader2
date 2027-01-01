"""The pre-reduction settings: what every experiment's data is divided by, its absorbers, and each detector's own
corrections, in one object that every reduction takes as ``pre=`` (#929 stage 1, #933).

The owner, 2026-12-27: "This is the global normalization, let's make it global. No exceptions. It's honestly kind of
simple, there's really only three kinds of data: monitors, pilatus, vortex"; "Is that because we have spaghetti
code? ... Even though we only have a few things (pilatus images, vortex spectra, counts from a monitor) to do the
basic pre-reduction modifications to (monitors, absorbers, flatfield, deadtime), it seems the code is more
complicated than that, and perhaps it should not be." 2026-12-31: "Let's implement everything you've just said to
me, in a methodical fashion." (``docs/notes/2026-12-27-should-pre-reduction-be-centralised.md`` and
``docs/notes/2026-12-27-pre-reduction-walkthrough.md``.)

``PreReduction`` has one section per kind of data:

- **what is divided by** (the norm badge's dropdown, ``lss_core.divisor``): ``by`` is 'Monc', 'photons' (Monc per
  incident photon, its gain included), 'Monp', 'time' (counts per second) or 'none' (counts); ``gain`` is Monc's gain
  correction S_ref/S, ``gain_monp`` Monp's, applied where a scan's header records Monp's gain;
- **the absorbers** (the absorbers badge): ``absorbers`` divides every detector's data (Pilatus frames, Vortex
  spectra, a detector's SPEC column) by the absorbers' transmission, 1/T(n), never a monitor (Monc and Monp sit
  upstream of them); ``absfac`` is the factor per setting where a script gives one (a number per unit or
  ``absorbers.Foils``), None for each scan's own model at its energy (``Experiment.absorber_model``);
  ``calibrated_foils`` takes the calibrated foils where they are known (the preference);
- **Pilatus frames:** ``flat_field``, 'exact' (camserver's flat field applied exactly, #390, the default since
  2026-12-03) or 'stored' (the values as camserver stored them); None follows ``images.FLAT_FIELD_EXACT``, which the
  old GUI sets from its preference; ``bad_pixel_iterations`` and ``bad_pixel_factor``, the bad-pixel pass
  (``TwoDDetector.removeBadPix``; 0 iterations: none);
- **Vortex spectra:** ``dead_time``, 'real/live' (each spectrum times its real over live time; the Xspress3 corrects
  its own).

The Experiment layout's ``settings['divide']`` keys are these fields (``expgui.divide``: the norm badge, the absorbers
badge and the Pilatus and SDD/Vortex tabs of "Monitors and detectors"), so its value makes an object as it is:
``PreReduction(**expgui.divide.value_of(value))``. Reductions keep their old keywords
(``absfac``, ``monitor_gain``, ``per_photon``, ``divide_by``, ``absorbers_out``, ...) as aliases: ``of`` makes the
object from them where no ``pre`` is given, at each reduction's own defaults, so no recipe, script or test changes.

**Provenance** (#938, stage 6 item 4; the owner: "Every result records the settings and the factors it was made with
(per frame, spectrum or point)"): every reduction sets its result's ``provenance``, a ``Provenance``: the resolved
object, the kind of data, and a ``Factors`` row per frame, spectrum or point (its divisor, gain, per-photon factor,
absorber setting and factor, and a Vortex spectrum's real/live), worked out by the functions the reduction uses
(``frame_factors`` for a frame). ``describe()``, ``to_dict()`` and ``save(name)`` (``<name>.provenance.json``, which
the Experiment layout's File › Export… writes beside each run's files; no data file changes).
"""
import dataclasses
import os
from dataclasses import dataclass, field

import numpy as np

from . import divisor

BYS = ('Monc', 'photons', 'Monp', 'time', 'none')
FLAT_FIELDS = ('exact', 'stored')
DEAD_TIMES = ('real/live',)
# The old keywords at the values that leave a reduction as it was: any of them away from these, with ``pre`` given
# too, is a contradiction (``of``). Reductions differ in a few defaults (Reflectivity keeps the absorbers in,
# absorbers_out=False; a burn's None means "the cut's default"), so each keyword lists every such value.
NEUTRAL = {'absfac': (None,), 'monitor_gain': (True, None), 'per_photon': (False, None),
           'divide_by': (None, 'Monc'), 'absorbers_out': (False, None), 'calibrated_foils': (True, None),
           'bad_pixel_iterations': (0, None), 'bad_pixel_factor': (1, None), 'flat_field': (None,)}
SLOW_CPS = 2000.0      # Monc counts per second of real time below which a Vortex point is slow (the owner, #531)
# #961 (the labels audit): Monp's gain tick applies a factor only where a scan's header records Monp's gain (no file
# read so far does), so a setting says where, and a result whose rows all have a factor of 1 says that
MONP_GAIN_WHERE_RECORDED = ', with its gain correction where recorded'
MONP_GAIN_ONE = 'divided by Monp, its gain factor 1 on every row (no Monp gain recorded, or the reference gain)'
PHOTONS_NEED_MONC = ('per incident photon needs Monc: Monp, the counting time and nothing have no photon '
                     'calibration')


def _is_one(absfac):
    """True for a factor of exactly 1 per setting (a number, not a bool): the absorbers kept in."""
    return isinstance(absfac, (int, float)) and not isinstance(absfac, bool) and absfac == 1


@dataclass(frozen=True, repr=False)
class PreReduction:
    by: str = 'Monc'
    gain: bool = True
    gain_monp: bool = True
    absorbers: bool = True
    absfac: object = None
    calibrated_foils: bool = True
    flat_field: object = None
    bad_pixel_iterations: int = 0
    bad_pixel_factor: float = 1
    dead_time: str = 'real/live'
    # #936 (the owner, 2026-12-31: decisions become options, in the data type's tab or with their experiment)
    photons_dark: bool = True           # per incident photon: Monc's dark rate subtracted (the Monitors tab)
    slow_points_out: bool = True        # Vortex: points whose Monc counted below SLOW_CPS left out, said
    empty_window_one_count: bool = True     # Vortex: an empty window's counting error is one count

    def __post_init__(self):
        if self.by not in BYS:
            raise ValueError('by: one of %s, not %r' % (', '.join(BYS), self.by))
        if self.flat_field is not None and self.flat_field not in FLAT_FIELDS:
            raise ValueError('flat_field: one of %s or None, not %r' % (', '.join(FLAT_FIELDS), self.flat_field))
        if self.dead_time not in DEAD_TIMES:
            raise ValueError('dead_time: one of %s, not %r' % (', '.join(DEAD_TIMES), self.dead_time))
        if int(self.bad_pixel_iterations) != self.bad_pixel_iterations or self.bad_pixel_iterations < 0:
            raise ValueError('bad_pixel_iterations: a whole number, 0 or more, not %r' % (self.bad_pixel_iterations,))

    # ---- the core's keywords, as each reduction reads them ----
    @property
    def divide_by(self):
        """The core's ``divide_by``: None for Monc (with or without photons), else 'Monp', 'time' or 'none'."""
        return None if self.by in ('Monc', 'photons') else self.by

    @property
    def per_photon(self):
        return self.by == 'photons'

    @property
    def monitor_gain(self):
        """The gain asked for, for what is divided by: Monc's tick (per photon includes it), Monp's, none for the
        counting time and nothing."""
        if self.by in ('Monc', 'photons'):
            return bool(self.gain) or self.by == 'photons'
        if self.by == 'Monp':
            return bool(self.gain_monp)
        return False

    @property
    def frame_absfac(self):
        """The ``absfac`` of a reduction that takes the absorbers out by default (the cut, GIXOS, GISAXS, the tracks,
        Fluorescence, EXAFS): None for each scan's own model, the factor given, or 1.0 to keep them in."""
        return self.absfac if self.absorbers else 1.0

    @property
    def exact_flat_field(self):
        """``images.read_pilatus``'s ``exact_flat_field``: True, False, or None (``images.FLAT_FIELD_EXACT``)."""
        return None if self.flat_field is None else self.flat_field == 'exact'

    def divisor_kw(self):
        """The divisor's keywords away from the reductions' defaults (``divide_by`` None, ``per_photon`` False,
        ``monitor_gain`` True): ``divide_by``, and ``per_photon`` or ``monitor_gain``."""
        kw = {}
        if self.divide_by is not None:
            kw['divide_by'] = self.divide_by
        if self.per_photon:
            kw['per_photon'] = True
        elif not self.monitor_gain:
            kw['monitor_gain'] = False
        return kw

    def frame_kw(self):
        """The keywords of a reduction that takes the absorbers out by default (``cut``, ``gioxs``, ``gisaxs``, the
        tracks, ``fluorescence``, ``exafs``, Dynamics' runs), only those away from its defaults: ``divisor_kw`` and
        ``absfac`` (None by default); the bad-pixel pass and the flat field are not among them."""
        kw = self.divisor_kw()
        if self.frame_absfac is not None:
            kw['absfac'] = self.frame_absfac
        return kw

    def reflectivity_kw(self):
        """``Experiment.reflectivity``'s keywords away from its defaults: ``divide_by`` (not Monc) and
        ``absorbers_out`` (True where they are taken out; its patch takes the gain and per photon out with each
        scan's level, so neither is passed)."""
        kw = {}
        if self.divide_by is not None:
            kw['divide_by'] = self.divide_by
        if self.absorbers:
            kw['absorbers_out'] = True
        return kw

    def curve_kw(self):
        """``Experiment.curve``'s keywords (Alignment's curves): the monitor column divided by (None for nothing),
        its gain, per photon, and the absorbers out of a detector's column."""
        column = {'Monc': 'Monc', 'photons': 'Monc', 'Monp': 'Monp', 'time': divisor.TIME_COLUMN,
                  'none': None}[self.by]
        return {'monitor': column, 'monitor_gain': bool(self.monitor_gain) and not self.per_photon,
                'per_photon': self.per_photon, 'absorbers_out': bool(self.absorbers)}

    def gid_params(self):
        """GIDParams' normalisation (``normalise``, ``gain``, and ``absfac`` where needed): per incident photon,
        else the absorbers out or in, with the divisor's gain."""
        if self.per_photon:                        # per photon takes A(n) too: a factor of 1 keeps them in
            out = {'normalise': 'photons', 'gain': False}
            if not self.absorbers:
                out['absfac'] = 1.0
            elif self.absfac is not None:
                out['absfac'] = self.absfac
            if not self.calibrated_foils:
                out['calibrated_foils'] = False
            if not self.photons_dark:              # #936: GID's frame scale per photon follows it too
                out['photons_dark'] = False
            return out
        out = {'normalise': 'absorbers' if self.absorbers else 'monitor', 'gain': bool(self.monitor_gain)}
        if self.absorbers and self.absfac is not None:
            out['absfac'] = self.absfac
        if not self.calibrated_foils:              # #934: GID's absorber lookup follows the preference too
            out['calibrated_foils'] = False
        return out

    def keyword(self, name):
        """The old keyword ``name`` as this object amounts to it, for a reduction that takes the absorbers out by
        default (``absfac``: None, a factor, or 1.0 to keep them in) or one with ``absorbers_out``."""
        if name == 'absfac':
            return self.frame_absfac
        if name == 'absorbers_out':
            return bool(self.absorbers)
        if name in ('divide_by', 'per_photon', 'monitor_gain'):
            return getattr(self, name)
        if name in ('calibrated_foils', 'bad_pixel_iterations', 'bad_pixel_factor', 'flat_field'):
            return getattr(self, name)
        raise KeyError(name)

    def __repr__(self):
        return self.script()            # what a recipe writes with %r: the fields away from their defaults

    def call_kw(self, kind='frame'):
        """The keywords a page passes to a reduction of ``kind`` (#933): its old keywords where they say all of this
        object (``keywords_say_all``), so that its recipe reads as before, else ``{'pre': self}``. ``kind``:
        'frame' (``frame_kw``), 'divisor' (``divisor_kw``), 'reflectivity' (``reflectivity_kw``) or 'burn'
        (``Experiment.burn``'s: the frame keywords for its GID geometry and ``absorbers_out`` for its reflectivity
        geometry, so that both follow the absorbers switch; the frame keywords' ``absfac`` until 2026-12-31 left the
        reflectivity geometry's absorbers in, and the divisor's alone left the GID geometry's out)."""
        if not self.keywords_say_all():
            return {'pre': self}
        if kind == 'burn':
            return dict(self.frame_kw(), **({'absorbers_out': True} if self.absorbers else {}))
        return {'frame': self.frame_kw, 'divisor': self.divisor_kw, 'reflectivity': self.reflectivity_kw}[kind]()

    def keywords_say_all(self):
        """True where the old keywords say all of it: the calibrated foils, the flat field as the global has it, no
        bad-pixel pass, real/live and the #936 options at their defaults (what a recipe written with the keywords alone
        remakes)."""
        return (self.calibrated_foils and self.flat_field is None and not self.bad_pixel_iterations
                and self.dead_time == 'real/live' and self.photons_dark and self.slow_points_out
                and self.empty_window_one_count)

    def is_default(self):
        return self == PreReduction()

    def changes(self):
        """{field: value} of the fields away from their defaults, in field order."""
        base = PreReduction()
        return {f.name: getattr(self, f.name) for f in dataclasses.fields(self)
                if getattr(self, f.name) != getattr(base, f.name)}

    def script(self):
        """The object as a recipe writes it: 'PreReduction()' or 'PreReduction(by='Monp', absorbers=False)', the
        fields away from their defaults only."""
        return 'PreReduction(%s)' % ', '.join('%s=%r' % kv for kv in self.changes().items())

    def describe(self):
        """One sentence: what is divided by, the absorbers, and the detectors' settings away from their defaults."""
        first, rest = self.phrases()
        return '; '.join([first] + rest) + '.'

    def phrases(self):
        """(what is divided by, [the absorbers, then each other setting away from its default]): the parts of
        ``describe``, which a result's ``Provenance.describe`` words its own way where it divided by something else."""
        words = {'Monc': 'Monc', 'photons': 'Monc per incident photon', 'Monp': 'Monp',
                 'time': 'the counting time (counts per second)', 'none': 'nothing (counts)'}[self.by]
        gain = ''
        if self.by == 'Monp' and self.monitor_gain:     # #961: Monp's gain is applied only where a header records it
            gain = MONP_GAIN_WHERE_RECORDED
        elif self.by in ('Monc', 'Monp'):
            gain = ', with its gain correction' if self.monitor_gain else ', without the gain correction'
        parts = ['the absorbers out (over T(n))' if self.absorbers else 'the absorbers kept in']
        if self.absfac is not None:
            parts.append('absorber factor %r' % (self.absfac,))
        if not self.calibrated_foils:
            parts.append('50 um Al per unit in place of the calibrated foils')
        if self.flat_field is not None:
            parts.append('Pilatus flat field %s' % self.flat_field)
        if self.bad_pixel_iterations:
            parts.append('bad-pixel pass %d x %r' % (self.bad_pixel_iterations, self.bad_pixel_factor))
        if self.per_photon and not self.photons_dark:
            parts.append("per photon without Monc's dark rate subtracted")
        if not self.slow_points_out:
            parts.append('Vortex points of a slow Monc kept')
        if not self.empty_window_one_count:
            parts.append('an empty window with error 0')
        return 'divided by %s%s' % (words, gain), parts

    @classmethod
    def from_keywords(cls, absfac=None, monitor_gain=True, per_photon=False, divide_by=None, absorbers_out=None,
                      calibrated_foils=True, bad_pixel_iterations=0, bad_pixel_factor=1, flat_field=None):
        """The object the old keywords describe, each read as the reductions read it: ``per_photon`` (None: False)
        makes 'photons' and needs Monc; ``monitor_gain`` None is True (the cut's default, which a burn's None
        means); ``absorbers_out`` (Reflectivity's, the curves' and the burns': False keeps the absorbers in) where it
        is given, else ``absfac`` (1: kept in; None: each scan's own model; a factor: as given)."""
        d = divisor.check(divide_by)
        if per_photon:
            if d != 'Monc':
                raise ValueError(PHOTONS_NEED_MONC)
            by = 'photons'
        else:
            by = d
        g = True if monitor_gain is None else bool(monitor_gain)
        if absorbers_out is not None:
            absorbers, fac = bool(absorbers_out), (None if _is_one(absfac) else absfac)
        else:
            absorbers = not _is_one(absfac)
            fac = absfac if absorbers else None
        return cls(by=by, gain=g, gain_monp=g, absorbers=absorbers, absfac=fac,
                   calibrated_foils=True if calibrated_foils is None else bool(calibrated_foils),
                   flat_field=flat_field,
                   bad_pixel_iterations=0 if bad_pixel_iterations is None else int(bad_pixel_iterations),
                   bad_pixel_factor=1 if bad_pixel_factor is None else bad_pixel_factor)


@dataclass(frozen=True)
class FrameFactors:
    """What one Pilatus frame is divided and multiplied by (#934, stage 2): ``divisor``, what it is divided by (its
    Monc, Monp, counting time or 1: ``Experiment.frames`` reads it); ``gain``, that divisor's gain factor (S_ref/S, or
    per incident photon); ``absfac``, the absorber factor model (a factor per unit or ``Foils``; 1.0 keeps the
    absorbers in); ``absorber``, the frame's setting n. A reduction applies them its own way (``normalise_frame``:
    counts x attenuation(absfac, n) / divisor x gain), so that the numbers stay as they were."""
    divisor: object
    gain: float
    absfac: object
    absorber: int


def frame_factors(exp, frame, pre):
    """The ``FrameFactors`` of ``frame`` (a Frame of ``exp.frames``, listed with ``pre``'s divisor) under ``pre``: the
    one place a Pilatus frame's factors are worked out (``Experiment._scan_gain``, ``Experiment._frame_absfac``)."""
    return FrameFactors(frame.monitor, exp._scan_gain(frame.scan, pre), exp._frame_absfac(frame.scan, pre),
                        frame.absorber)


# ---- provenance: what a result was made with (#938, stage 6 item 4)
#
# The owner, 2026-12-31: "Every result records the settings and the factors it was made with (per frame, spectrum or
# point). Exports and recipes carry them, as Mantid's NormaliseToMonitor can return its normalisation factors."

KINDS = ('pilatus', 'vortex', 'columns')          # the kinds of data (lss_core.chains.CHAINS)
KIND_WORDS = {'pilatus': ('Pilatus frame', 'Pilatus frames'), 'vortex': ('Vortex spectrum', 'Vortex spectra'),
              'columns': ('SPEC point', 'SPEC points')}
DIVIDED_BY = {'Monc': 'Monc', 'photons': 'Monc', 'Monp': 'Monp', 'time': 'Seconds', 'none': 'nothing'}
PROVENANCE_FORMAT = 'lss_reader-provenance'
PROVENANCE_VERSION = 4       # 2 (2027-01-01, #960): the flat-field reading, the error model and the derivation;
#                              3 (2027-01-01, #961 rows 2 and 9): the recipe, the error model's terms, the monitor rule
#                              and the rows left out; 4 (2027-01-01, #969 item 24): ``results``, what the reduction
#                              found and used downstream (a GID map's S4-detector distance)
# #961 row 9: a reason a row was left out (its ``why`` before ' (' or ' at'), as ``describe`` counts it
LEFT_OUT_WORDS = {'monitor rule': 'by the monitor rule'}
PROVENANCE_ENDING = '.provenance.json'
BACKGROUND = 'background'    # the reduction of a background part (#961 row 4, ``background_part``)


def divided_by(pre, kind='pilatus'):
    """What each frame, spectrum or point of ``kind`` is divided by under ``pre``: 'Monc' (per incident photon too),
    'Monp', the counting time ('Seconds' for a frame or a SPEC point, 'real time' for a Vortex spectrum) or
    'nothing'."""
    return 'real time' if pre.by == 'time' and kind == 'vortex' else DIVIDED_BY[pre.by]


def _plain(v):
    """``v`` as a Python number (an int or a float, numpy's as Python's), None and a bool as they are."""
    if v is None or isinstance(v, bool):
        return v
    if isinstance(v, (int, np.integer)):
        return int(v)
    return float(v)


def _num(v):
    """``v`` as JSON takes it: None, a bool, an int or a float (``_plain``); NaN and infinities as None."""
    v = _plain(v)
    return None if isinstance(v, float) and not np.isfinite(v) else v


def _json(v):
    """A setting's value as JSON takes it: a number (``_num``), a name, or the text a script rebuilds it from (an
    ``absorbers.Foils``: 'absorbers.calibrated(10.0)')."""
    if v is None or isinstance(v, (bool, int, float, np.integer, np.floating)):
        return _num(v)
    return v if isinstance(v, str) else repr(v)


def as_json(v):
    """``v`` as JSON keeps it, so that a record reads back equal (#961): a dict with its keys as text, a tuple or an
    array as a list, numpy's numbers and bools as Python's, a number that is not finite as None, anything else as the
    text a recipe rebuilds it from (its repr: 'FitOptions(...)', 'PreReduction(...)')."""
    if isinstance(v, dict):
        return {str(k): as_json(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, np.ndarray)):
        return [as_json(x) for x in v]
    if isinstance(v, np.bool_):
        return bool(v)
    if v is None or isinstance(v, (bool, str)):
        return v
    if isinstance(v, (int, float, np.integer, np.floating)):
        return _num(v)
    return repr(v)


def error_record(errors):
    """The error model ``errors`` (an ``errors.ErrorModel``, a dict or a name ``errors.as_model`` reads; None: the
    reductions' default, ``errors.DEFAULT``) as a provenance keeps it (#961 row 2): its name ('budget' or 'legacy'),
    its terms, every one named, as the dict ``errors.as_model`` reads back (the budget model's monitor kind and fields,
    counting scale, low-background count and X), and its sentence."""
    from . import errors as errmod
    m = errmod.as_model(errors)
    return {'name': m.mode, 'terms': as_json(m.terms()), 'describe': m.describe()}


@dataclass(frozen=True)
class Factors:
    """One frame's, spectrum's or point's factors, as its reduction applied them (#938): its value is the counts over
    ``divisor``, times ``gain``, ``photons`` (where used), ``absorber_factor`` and ``real_live`` (where applied), so the
    counts are the value times ``n``.

    - ``scan``, ``point``: where it is (the point numbered from 0 in its scan, as ``Frame.index``; None where not
      known);
    - ``divisor``: what it was divided by (its Monc, Monp, counting time or 1), None where nothing was (raw counts);
    - ``gain``: that divisor's gain factor S_ref/S (Monc's, or Monp's where its header records it), 1 where none
      applies or it is not known;
    - ``photons``: per incident photon, Monc's counts per incident photon M/N (lss_core.flux.photon_factor), which
      takes Monc's gain in, so ``gain`` is 1 there; None where per photon is not used;
    - ``absorber``: the absorber setting n (None where not known); ``absorber_factor``: A(n) = 1/T(n) as applied, 1
      with the absorbers kept in;
    - ``real_live``: a Vortex spectrum's real over live time as applied (``fitcore.fluorescence.real_live``), None
      where none is."""
    scan: int
    point: int
    divisor: object = None
    gain: float = 1.0
    photons: object = None
    absorber: object = None
    absorber_factor: float = 1.0
    real_live: object = None

    @classmethod
    def of(cls, scan, point, divisor, gain=1.0, absorber=None, absorber_factor=1.0, real_live=None, photons=False):
        """A row from what a reduction worked out: ``gain`` the factor it multiplied by for the divisor, which with
        ``photons`` True is Monc's counts per incident photon (its gain included), so it goes in ``photons`` and the
        gain is 1."""
        g, n = _plain(gain), _num(absorber)
        return cls(int(scan), None if point is None else int(point), _plain(divisor), 1.0 if photons else g,
                   g if photons else None, None if n is None else int(round(n)), _plain(absorber_factor),
                   _plain(real_live))

    @property
    def scale(self):
        """What a count over the divisor was multiplied by: A(n) × gain (× photons) (× real/live)."""
        g = self.gain if self.photons is None else self.gain * self.photons
        s = self.absorber_factor * g
        return s if self.real_live is None else s * self.real_live

    @property
    def n(self):
        """The normalisation number: the counts per unit of the value, divisor / ``scale`` (1 / ``scale`` where
        nothing was divided), what Mantid's NormaliseToMonitor calls a normalisation factor; NaN for a scale of 0."""
        s = self.scale
        return (1.0 if self.divisor is None else self.divisor) / s if s else float('nan')

    def to_dict(self):
        """The row as JSON takes it, with its ``n`` (a value that is not a finite number as None)."""
        d = {f.name: _num(getattr(self, f.name)) for f in dataclasses.fields(self)}
        d['n'] = _num(self.n)
        return d


def _scans_text(scans):
    if not scans:
        return 'no scan'
    if len(scans) == 1:
        return 'scan %d' % scans[0]
    if scans == list(range(scans[0], scans[-1] + 1)):
        return 'scans %d–%d' % (scans[0], scans[-1])
    return 'scans %s' % ', '.join(str(s) for s in scans)


@dataclass(frozen=True, repr=False)
class Provenance:
    """What a result was made with (#938): the settings and, per frame, spectrum or point, the factors.

    - ``pre``: the resolved PreReduction (the one given, or the one the old keywords make);
    - ``kind``: 'pilatus', 'vortex' or 'columns' (``KINDS``), '' for a record of ``parts``;
    - ``rows``: a ``Factors`` per frame, spectrum or point, in the result's order;
    - ``reduction``: what made it ('Experiment.cut'); ``divided_by``: what each row's divisor is ('Monc', 'Monp',
      'Seconds', 'real time', 'nothing', or the monitor a Fluorescence call was given); ``notes``: what else a reader
      needs (why a factor is not applied);
    - ``gain_applied``: False where the reduction applies no gain and no per-photon factor whatever ``pre`` says
      (Reflectivity: its patch takes each scan's level out), so that every row's gain is 1;
    - ``parts``: a result that gathers several kinds of data (a Dynamics run: its frames and its spectra) holds one
      record of each here; a background subtracted from a result's frames is a part of its own (#961 row 4,
      ``background_part``: reduction 'background', its frames' rows, and ``background_factor``, the factor it was
      taken off at; None in every other record);
    - ``flat_field_reading``: Pilatus frames' reading as resolved when the result was made, 'exact' or 'stored' (a
      ``flat_field`` of None follows ``images.FLAT_FIELD_EXACT``, the old GUI's preference, which ``pre`` alone does
      not say; the black-box audit, #961), '' where not recorded; ``errors``: the error model's name, 'budget' or
      'legacy', '' where not recorded (#960);
    - ``left_out``: ((scan, point, why), ...) of the rows read that the result does not use, each with its reason
      ('masked', 'saturated', 'monitor rule (step)', 'dropped at join 2'; #961 row 9: Reflectivity's rows are every
      frame read, before its mask, its saturated exclusion, the monitor rule and the drops), () where all are used;
    - how it was made (#961 row 2; the owner: "We must make the reduction less black-boxed in all cases"), each a
      dict as JSON keeps it (``as_json``), None where not recorded: ``error_model``, the model that made the error
      column, by name and terms (``error_record``; {'name': 'none', 'why': ...} where the reduction takes none);
      ``monitor_rule``, the monitor rule's settings as the reduction took them and what it left out, or why it took
      none ('taken', 'applied', 'settings', 'left_out', 'notes', 'why'); ``recipe``, the call that made it, its
      'text' as the Script pane shows it and its 'calls', each reduction's structured form as ``lss_core.live`` reads
      it. The Experiment layout's File › Export… records them (``expgui.madewith``);
    - ``results`` (#969 item 24): what the reduction found and then used, a dict as JSON keeps it, {} where it found
      nothing the record needs: a pinhole GID map's S4–detector distance, ``distance_mm``, ``distance_error_mm`` (None
      where not calibrated) and ``distance_source`` ('calibrated', 'set' for a distance typed, 'header'; the map's
      ``info['join']['distance']``, ``lss_core.gid.provenance``).

    ``describe()`` says it in a sentence, ``to_dict()`` gives it for JSON and ``from_dict`` reads that back,
    ``derivation()`` gives the mathematics performed (``lss_core.derivation``), ``save(name)`` writes
    ``<name>.provenance.json`` with both. The Experiment layout's File › Export… writes that beside each run's
    files; a result's own ``save`` writes none, so no file changes. A recipe carries the settings
    (``pre=PreReduction(...)`` where its keywords cannot say them), and a remake works the factors out again."""
    pre: PreReduction
    kind: str
    rows: tuple = ()
    reduction: str = ''
    divided_by: str = ''
    notes: tuple = ()
    parts: tuple = ()
    gain_applied: bool = True
    flat_field_reading: str = ''
    errors: str = ''
    error_model: object = field(default=None, hash=False)      # #961 row 2: dicts as JSON keeps them (as_json)
    monitor_rule: object = field(default=None, hash=False)
    recipe: object = field(default=None, hash=False)
    left_out: tuple = ()
    background_factor: object = None       # #961 row 4: a background part's factor; by keyword, as from_dict reads it
    results: dict = field(default_factory=dict, hash=False)     # #969 item 24: last, as from_dict reads them

    def __repr__(self):
        return '<Provenance: %s>' % self.describe()

    def derivation(self):
        """The mathematical operations performed on the data, in order (``lss_core.derivation.derive``, #960)."""
        from . import derivation
        return derivation.derive(self)

    def scans(self):
        """The scans of its rows (its parts' too), sorted."""
        return sorted({r.scan for r in self.rows} | {s for p in self.parts for s in p.scans()})

    def _what(self):
        one, many = KIND_WORDS.get(self.kind, ('row', 'rows'))
        n = len(self.rows)
        if not n:
            what = 'no %s' % many
        else:
            what = '%d %s of %s' % (n, one if n == 1 else many, _scans_text(sorted({r.scan for r in self.rows})))
            if self.left_out:                      # #961 row 9: '96 Pilatus frames of scans 6–9 (94 used; 2 masked)'
                counts = {}
                for _s, _p, why in self.left_out:
                    word = str(why).split(' (')[0].split(' at ')[0]
                    counts[word] = counts.get(word, 0) + 1
                what += ' (%d used; %s)' % (n - len(self.left_out), ', '.join(
                    '%d %s' % (c, LEFT_OUT_WORDS.get(w, w)) for w, c in counts.items()))
        if self.reduction == BACKGROUND:
            return 'the background (%s) × %g subtracted' % (what, self.background_factor or 0.0)
        return what

    def describe(self):
        """One sentence: what made it, how many frames, spectra or points of which scans, and what they were divided
        by and multiplied by."""
        what = ' and '.join(p._what() for p in self.parts) if self.parts else self._what()
        first, rest = self.pre.phrases()
        if self.rows and all(r.divisor is None for r in self.rows):
            first, rest = 'raw counts, nothing divided or multiplied', []
        elif not self.gain_applied:
            first = 'divided by %s, without a gain or per-photon factor' % (
                self.divided_by or divided_by(self.pre, self.kind or 'pilatus'))
        elif self.divided_by and self.kind in KINDS and self.divided_by != divided_by(self.pre, self.kind):
            first = 'divided by %s' % self.divided_by
        elif self._monp_gain_one():
            first = MONP_GAIN_ONE
        return '%s: %s; %s.' % (self.reduction or 'a result', what, '; '.join([first] + rest))

    def _all_rows(self):
        return list(self.rows) + [r for p in self.parts for r in p._all_rows()]

    def _monp_gain_one(self):
        """True where it divides by Monp with the gain asked for and every row's gain factor is 1 (#961): no Monp gain
        recorded (every file read so far), or the reference gain; the rows cannot tell which, and the numbers are the
        same."""
        rows = self._all_rows()
        return (self.pre.by == 'Monp' and self.pre.monitor_gain and self.gain_applied and bool(rows)
                and all(r.gain == 1 for r in rows))

    def unit(self):
        """What its values are in, in the norm badge's and the absorbers badge's words (#961, for a label such as a
        burn panel's): (what they are divided by, the absorbers), ('/ Monc / gain', 'absorbers out'), ('/ Monc
        photons', ...), ('/ Monp', ...), ('/ s', ...), ('counts', 'absorbers in'); ('counts', 'as recorded') where
        nothing was divided or multiplied. Reflectivity's (``gain_applied`` False) without a gain or per photon; Monp's
        gain only where a row has one (``_monp_gain_one``); a Fluorescence call's own monitor by its name."""
        rows = self._all_rows()
        if rows and all(r.divisor is None for r in rows):
            return 'counts', 'as recorded'
        p = self.pre
        by = 'Monc' if p.by == 'photons' else p.by
        if by == 'Monc' and self.divided_by not in ('', 'Monc'):
            words = '/ %s' % self.divided_by
        elif not self.gain_applied:
            words = divisor.describe(by, False)
        elif by == 'Monp':
            words = divisor.describe(by, p.monitor_gain, False, not self._monp_gain_one())
        else:
            words = divisor.describe(by, p.monitor_gain, p.per_photon)
        return words, 'absorbers out' if p.absorbers else 'absorbers in'

    def to_dict(self):
        """The record as JSON takes it (numbers, names and lists; NaN as null): its format and version, what made
        it, the sentence, the settings (the script a recipe writes, the sentence, every field), what was divided by,
        the error model (its name, then its terms), the monitor rule, the recipe, the notes, the rows (each with its
        ``n``), the rows left out (each with why), what the reduction found (``results``) and the parts."""
        d = {'format': PROVENANCE_FORMAT, 'version': PROVENANCE_VERSION, 'reduction': self.reduction,
             'kind': self.kind, 'describe': self.describe(),
             'pre': {'script': self.pre.script(), 'describe': self.pre.describe(),
                     'fields': {f.name: _json(getattr(self.pre, f.name)) for f in dataclasses.fields(self.pre)}},
             'divided_by': self.divided_by, 'gain_applied': self.gain_applied,
             'flat_field_reading': self.flat_field_reading, 'errors': self.errors,
             'error_model': self.error_model, 'monitor_rule': self.monitor_rule, 'recipe': self.recipe,
             'notes': list(self.notes), 'rows': [r.to_dict() for r in self.rows],
             'left_out': [{'scan': _num(sc), 'point': _num(pt), 'why': why} for sc, pt, why in self.left_out],
             'results': as_json(dict(self.results or {}))}                    # 4 since #969 item 24
        if self.background_factor is not None:             # a background part (#961 row 4); no other record has it
            d['background_factor'] = _num(self.background_factor)
        if self.parts:
            d['parts'] = [p.to_dict() for p in self.parts]
        return d

    @classmethod
    def from_dict(cls, d):
        """The record ``to_dict()`` gave, or the sidecar ``save`` wrote, read back (#961): the settings from their
        script (``PreReduction(...)``, read as a recipe's arguments are, never executed: ``lss_core.live.value``),
        each row without its ``n`` (worked out again), the parts in turn; the sentence, the producer, the files and the
        derivation are worked out or written, not read. A number that was not finite reads back as None; a record of
        an earlier version reads with the keys it lacks at their defaults (before version 4, ``results`` empty)."""
        from . import live
        names = [f.name for f in dataclasses.fields(Factors)]
        script = (d.get('pre') or {}).get('script')
        return cls(live.value(script) if script else PreReduction(), d.get('kind', ''),
                   tuple(Factors(**{k: r[k] for k in names if k in r}) for r in d.get('rows') or ()),
                   d.get('reduction', ''), d.get('divided_by', ''), tuple(d.get('notes') or ()),
                   tuple(cls.from_dict(p) for p in d.get('parts') or ()), bool(d.get('gain_applied', True)),
                   d.get('flat_field_reading', ''), d.get('errors', ''), d.get('error_model'), d.get('monitor_rule'),
                   d.get('recipe'), tuple((x['scan'], x['point'], x['why']) for x in d.get('left_out') or ()),
                   background_factor=d.get('background_factor'),          # a background part's (#961 row 4)
                   results=dict(d.get('results') or {}))                  # 4 since #969 item 24

    def save(self, name, files=()):
        """Write ``<name>.provenance.json``: ``to_dict()``, with the reader that made it and the names of the data
        ``files`` it goes with. Returns the path. It is a sidecar: no data file changes (AGENTS.md rule 3)."""
        import json
        from . import buildinfo
        d = self.to_dict()
        out = {k: d.pop(k) for k in ('format', 'version')}
        out['producer'] = {'name': 'LSS_Reader', 'version': buildinfo.describe() or 'unknown'}
        if files:
            out['files'] = [os.path.basename(str(p)) for p in files]
        out.update(d)
        out['derivation'] = self.derivation().to_dict()          # #960: the mathematics performed, in order
        path = str(name) + PROVENANCE_ENDING
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(out, f, indent=1, ensure_ascii=False, allow_nan=False)
            f.write('\n')
        return path

    def select(self, idx):
        """The record of the rows ``idx`` (indices, in that order): a result that keeps only some of its spectra."""
        return self.with_rows(self.rows[int(k)] for k in idx)

    def with_rows(self, rows):
        """The record of ``rows``, with those of its rows left out that are among them."""
        rows = tuple(rows)
        at = {(r.scan, r.point) for r in rows}
        return dataclasses.replace(self, rows=rows, left_out=tuple(x for x in self.left_out if x[:2] in at))

    @classmethod
    def combined(cls, records, reduction=''):
        """One record of several (None left out; None for none): of one kind, PreReduction and divisor, their rows in
        turn (a curve per scan, a cut per scan); else a record of parts, one per such group. ``reduction``: what made
        the whole (default the first record's). A background part (#961 row 4) stays a part of its own, one per
        factor, each of its frames once (a track's frames had the one background taken off each)."""
        flat = [p for r in records if r is not None for p in (r.parts or (r,))]
        if not flat:
            return None
        groups = []                                # [(key, [records])], by equality (a setting need not hash)
        for p in flat:
            key = (p.kind, p.pre, p.divided_by, p.gain_applied, p.reduction == BACKGROUND, p.background_factor)
            for k, members in groups:
                if k == key:
                    members.append(p)
                    break
            else:
                groups.append((key, [p]))
        first = flat[0]
        if len(groups) == 1:
            notes = tuple(dict.fromkeys(n for p in flat for n in p.notes))
            rows = tuple(row for p in flat for row in p.rows)
            if first.reduction == BACKGROUND:
                rows = tuple(dict.fromkeys(rows))
            return dataclasses.replace(first, rows=rows, reduction=reduction or first.reduction, notes=notes,
                                       left_out=tuple(x for p in flat for x in p.left_out))
        parts = tuple(cls.combined(members) for _key, members in groups)
        return cls(first.pre, '', (), reduction or first.reduction, '', (), parts,
                   all(p.gain_applied for p in parts))


def _model_name(errors):
    """The error model's name, 'budget' or 'legacy', from a model (its ``budget``), a dict (its 'mode') or a name; ''
    for None."""
    if errors is None:
        return ''
    if isinstance(errors, str):
        return errors
    if isinstance(errors, dict):
        return str(errors.get('mode', ''))
    budget = getattr(errors, 'budget', None)
    return '' if budget is None else ('budget' if budget else 'legacy')


def flat_field_reading(pre):
    """'exact' or 'stored': how Pilatus frames are read under ``pre`` now, a ``flat_field`` of None resolved by
    ``images.FLAT_FIELD_EXACT`` (the old GUI's preference)."""
    from . import images
    exact = pre.exact_flat_field
    return 'exact' if (images.FLAT_FIELD_EXACT if exact is None else exact) else 'stored'


BACKGROUND_NOTE = ("background × %g subtracted: B, the mean of these frames each over its n (their absorbers at the "
                   "first background scan's factor, as Experiment._background_image takes them), times %g, taken off "
                   "each frame")


def background_part(exp, frames, pre, factor=1.0, errors=None):
    """The record of the Background frames ``frames`` (Frames of ``exp.frames``, listed with ``pre``'s divisor, as
    ``Experiment._background_frames`` lists them) that a reduction subtracted at ``factor`` (#961 row 4; before, a
    background-subtracted result's record was the unsubtracted one's): reduction 'background', kind 'pilatus', a row
    per frame with the factors ``Experiment._background_image`` applied (``frame_factors``, the absorber factor the
    first frame's scan's for every frame, as it takes it), so that B, their image, is the mean of their counts over
    their n; ``background_factor`` the factor and a note saying so. ``errors``: the error model B was made in."""
    from .absorbers import attenuation
    frames = list(frames)
    af = exp._frame_absfac(frames[0].scan, pre) if frames else None
    rows = []
    for f in frames:
        ff = dataclasses.replace(frame_factors(exp, f, pre), absfac=af)
        rows.append(Factors.of(f.scan, f.index, ff.divisor, ff.gain, ff.absorber,
                               float(attenuation(ff.absfac, ff.absorber)), photons=pre.per_photon))
    factor = float(factor)
    return Provenance(pre, 'pilatus', tuple(rows), BACKGROUND, divided_by(pre, 'pilatus'),
                      (BACKGROUND_NOTE % (factor, factor),), flat_field_reading=flat_field_reading(pre),
                      errors=_model_name(errors), background_factor=factor)


def with_background(prov, part):
    """``prov`` with the background ``part`` (``background_part``) beside it (#961 row 4): a record of parts, the
    result's own first (its parts, where it has some), then the background, under ``prov``'s settings and reduction.
    ``prov`` as it is where ``part`` is None (nothing subtracted), and None where ``prov`` is."""
    if part is None or prov is None:
        return prov
    return Provenance(prov.pre, '', (), prov.reduction, '', (), (prov.parts or (prov,)) + (part,),
                      prov.gain_applied and part.gain_applied)


def frame_provenance(exp, frames, pre, reduction, raw=False, absorber_factors=None, notes=(), errors=None,
                     background=None, background_factor=1.0):
    """The ``Provenance`` of Pilatus ``frames`` (Frames of ``exp.frames``, listed with ``pre``'s divisor) reduced under
    ``pre`` by ``reduction``: each row from ``frame_factors``, the one place a frame's factors are worked out.
    ``raw``: the frames taken as read, nothing divided or multiplied (GISAXS's raw counts). ``absorber_factors``:
    {scan: A(n)} a reduction applied itself with no gain or per-photon factor (Reflectivity, whose patch takes each
    scan's level out: ``gain_applied`` False; a scan not in it kept its absorbers in). ``errors``: the error model the
    reduction used (a model, a dict or a name), recorded by name. The flat-field reading is recorded as it resolves
    now (``flat_field_reading``), so a reading a default followed is said (#960, #961). ``background``: the Background
    frames subtracted from them at ``background_factor`` (Frames, as ``Experiment._background_frames`` lists them;
    #961 row 4): the record is then one of parts, the frames' and the background's (``background_part``,
    ``with_background``); None or empty: none, the frames' record alone, as before."""
    from .absorbers import attenuation
    rows = []
    for f in frames:
        if raw:
            rows.append(Factors.of(f.scan, f.index, None, absorber=f.absorber))
        elif absorber_factors is not None:
            rows.append(Factors.of(f.scan, f.index, f.monitor, absorber=f.absorber,
                                   absorber_factor=absorber_factors.get(f.scan, 1.0)))
        else:
            ff = frame_factors(exp, f, pre)
            rows.append(Factors.of(f.scan, f.index, ff.divisor, ff.gain, ff.absorber,
                                   float(attenuation(ff.absfac, ff.absorber)), photons=pre.per_photon))
    prov = Provenance(pre, 'pilatus', tuple(rows), reduction, 'nothing' if raw else divided_by(pre, 'pilatus'),
                      tuple(notes), gain_applied=absorber_factors is None, flat_field_reading=flat_field_reading(pre),
                      errors=_model_name(errors))
    if background:
        prov = with_background(prov, background_part(exp, background, pre, background_factor, errors))
    return prov


def recipe(pre, **given):
    """(keywords, extra) a recipe writes for a reduction called with ``pre`` (as given, None or a PreReduction) and the
    old keywords ``given``: with no ``pre``, the keywords as given and no extra, so that every recipe reads as before;
    with ``pre``, its own keywords (``PreReduction.keyword``) where they say all of it (``keywords_say_all``), else the
    keywords at their defaults and extra 'pre=PreReduction(...)' (``script``), which a remake reads back."""
    if pre is None:
        return dict(given), ''
    if pre.keywords_say_all():
        return {k: pre.keyword(k) for k in given}, ''
    return {k: NEUTRAL[k][0] for k in given}, 'pre=%s' % pre.script()


def _neutral(key, value):
    """Whether the old keyword ``key`` at ``value`` leaves a reduction as it was (``NEUTRAL``): the same object (None,
    True, False), or an equal number or name (1.0 for 1, 'Monc'); a bool never equals a number here."""
    for n in NEUTRAL[key]:
        if value is n:
            return True
        if (n is not None and value is not None and not isinstance(n, bool) and not isinstance(value, bool)
                and value == n):
            return True
    return False


def of(pre, **given):
    """The ``PreReduction`` a reduction works with: ``pre`` where given, else one made from the old keywords
    ``given`` (``PreReduction.from_keywords``). With ``pre`` given, every keyword in ``given`` must be at a value that
    leaves a reduction as it was (``NEUTRAL``): ValueError naming the others, so that a setting is never dropped
    silently."""
    if pre is None:
        return PreReduction.from_keywords(**given)
    if not isinstance(pre, PreReduction):
        raise TypeError('pre: a PreReduction, not %r' % (type(pre).__name__,))
    clash = sorted(k for k, v in given.items() if not _neutral(k, v))
    if clash:
        raise ValueError('give the normalisation as pre= or as keywords, not both: %s' % ', '.join(clash))
    return pre
