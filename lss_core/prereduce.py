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
"""
import dataclasses
from dataclasses import dataclass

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
        words = {'Monc': 'Monc', 'photons': 'Monc per incident photon', 'Monp': 'Monp',
                 'time': 'the counting time (counts per second)', 'none': 'nothing (counts)'}[self.by]
        gain = ''
        if self.by in ('Monc', 'Monp'):
            gain = ', with its gain correction' if self.monitor_gain else ', without the gain correction'
        parts = ['divided by %s%s' % (words, gain),
                 'the absorbers out (over T(n))' if self.absorbers else 'the absorbers kept in']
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
        return '; '.join(parts) + '.'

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
