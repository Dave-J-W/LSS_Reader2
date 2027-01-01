"""How a result was made (#960): its derivation, the mathematical operations performed on its data, in order.

The owner, 2027-01-01: "Lay the groundwork for flowcharts and auto-generated latex and other provenance metadata that
fully explain the mathematical operations performed on the data. But leave the GUI for later, it will need
brainstorming."

A derivation is built from a result's ``Provenance`` (``lss_core.prereduce``: the settings resolved, a ``Factors`` row
per frame, spectrum or point) and the chains (``lss_core.chains``: each kind of data's steps, and where each experiment
leaves its chain for steps of its own). Each step of the chain says its mathematics under the result's settings:

- ``Math``: the value's equation and σ's propagation (LaTeX, amsmath), the symbols, whether it applied and, where
  not, why; ``by`` says who did it ('reader', or upstream: 'camserver', 'Xspress3');
- ``MATH``: {(kind, step name): function(Context) -> Math}, one for every step of ``chains.CHAINS``
  (tests/test_derivation.py keeps them together, as tests/test_chains.py keeps the chains and the code);
- ``Operation``: one step of a result: the chain step, its ``Math``, the settings that chose it and the values it used
  (from the rows: the divisors, gains, absorber factors, normalisation numbers);
- ``Derivation``: a result's operations (its parts' for a result of several kinds of data) and notes, rendered by
  ``to_latex()`` (a fragment, or a document with ``standalone=True``), ``mermaid()`` and ``dot()`` (flow charts: the
  steps that did not apply dashed, with why), ``to_dict()`` and ``from_dict()`` (JSON) and ``text()``.

``derive(provenance)`` makes one; ``Provenance.derivation()`` calls it, and ``Provenance.save`` writes it into the
``.provenance.json`` sidecar. ``python -m lss_core.derivation NAME.provenance.json --latex OUT.tex --mermaid OUT.mmd
--dot OUT.dot`` renders a sidecar's. An experiment's own steps after its chain carry no formula yet ("formula to
come"): they get theirs one experiment at a time (#960 item 5), each with a test tying its formula to its numbers.

The check that the mathematics is the code's: on real frames, a value times the normalisation number the derivation
writes down is the frame's counts (tests/test_derivation.py; the invariant table of docs/physics_notes.md).
"""
import argparse
import dataclasses
import json
import sys
from dataclasses import dataclass

from . import chains

DERIVATION_FORMAT = 'lss_reader-derivation'
DERIVATION_VERSION = 1
TO_COME = 'formula to come (#960 item 5)'

# a result's reduction -> the experiment of lss_core.chains.EXPERIMENTS whose steps follow its chain
EXPERIMENT_OF = {
    'Experiment.reflectivity': 'Reflectivity',
    'Experiment.gid': 'GID',
    'Experiment.gioxs': 'GIXOS and the diffuse track',
    'Experiment.gioxs_frame': 'GIXOS and the diffuse track',
    'Experiment.diffuse_track': 'GIXOS and the diffuse track',
    'Experiment.gisaxs': 'GISAXS',
    'Experiment.gisaxs_frame': 'GISAXS',
    'Experiment.gisaxs_track': 'GISAXS',
    'Experiment.cut': 'Line cuts',
    'Experiment.fluorescence': 'Fluorescence (XFNTR)',
    'Experiment.exafs': 'EXAFS',
    'Experiment.curve': 'Alignment',
    'Experiment.burn': 'Dynamics and burns',
    'Experiment.burn_fluorescence': 'Dynamics and burns',
    'Experiment.dynamics': 'Dynamics and burns',
}


@dataclass(frozen=True)
class Math:
    """One step's mathematics under one setting: ``value`` (LaTeX of what it computes, amsmath, no $), ``error`` (how
    σ goes through it; '' where σ is untouched), ``symbols`` ((symbol, meaning), ...), ``applied`` (False where the
    settings make it the identity or leave it out), ``why`` (the setting that chose this, or why it did not apply) and
    ``by`` (who does it: 'reader', or upstream 'camserver' or 'Xspress3')."""
    value: str = ''
    error: str = ''
    symbols: tuple = ()
    applied: bool = True
    why: str = ''
    by: str = 'reader'


@dataclass(frozen=True)
class Context:
    """What a step's mathematics depends on: the resolved ``pre`` (a PreReduction), the ``kind`` of data, its ``rows``
    (Factors), the flat-field ``reading`` resolved at reduction time ('exact', 'stored', '' not recorded), the error
    ``model`` ('budget', 'legacy', '' not recorded), what it was ``divided_by`` and whether a gain was applied."""
    pre: object
    kind: str
    rows: tuple = ()
    reading: str = ''
    model: str = ''
    divided_by: str = ''
    gain_applied: bool = True


MATH = {}


def _math(kind, step):
    def put(fn):
        MATH[(kind, step)] = fn
        return fn
    return put


# ---------------------------------------------------------------- shared pieces
_M = {'Monc': r'\mathrm{Monc}_k', 'photons': r'\mathrm{Monc}_k', 'Monp': r'\mathrm{Monp}_k', 'time': r't_k',
      'none': '1'}
_M_WORDS = {'Monc': 'the point\'s Monc count', 'photons': 'the point\'s Monc count (its photons are in the gain)',
            'Monp': 'the point\'s Monp count', 'time': 'the point\'s counting time (SPEC Seconds, s)',
            'none': 'nothing: counts'}
_U_M = r'u_M'


def _model_words(ctx):
    return {'budget': 'the budget error model', 'legacy': 'the legacy error model'}.get(ctx.model, 'the error model')


def _divisor_math(ctx, k='k', time_words='the counting time (SPEC Seconds, s)'):
    by = ctx.pre.by
    m = _M[by].replace('_k', '_' + k)
    words = dict(_M_WORDS, time=time_words)[by]
    return Math(r'M_{%s} = %s' % (k, m), '', ((r'M_{%s}' % k, words),),
                why='the norm badge: %s' % {'Monc': 'Monc', 'photons': 'Monc per incident photon', 'Monp': 'Monp',
                                            'time': 'the counting time', 'none': 'nothing'}[by])


def _monitor_error_math(ctx):
    by = ctx.pre.by
    if ctx.model == 'legacy':
        if by in ('time', 'none'):
            return Math(r'\sigma_M = 0', '', (), why='the legacy model refuses the counting time and nothing')
        return Math(r'\sigma_M = \sqrt{M}', r'\sigma_M^2 = M', ((r'\sigma_M', 'the monitor count\'s error: Poisson'),),
                    why='the legacy error model')
    if by in ('time', 'none'):
        return Math(r'u_M = 0', '', ((_U_M, 'the divisor\'s relative error'),),
                    why='the counting time and nothing carry no error of their own')
    return Math(r'u_M = 4\times10^{-4}', '', ((_U_M, 'the monitor\'s relative error (0.04 %%, %s)' % _model_words(ctx)),),
                why='%s: the monitor\'s own term' % _model_words(ctx))


def _gain_math(ctx, where='the scan', k='s'):
    pre = ctx.pre
    if not ctx.gain_applied:
        return Math(r'g_{%s} = 1' % k, '', (), applied=False,
                    why='the reduction takes each scan\'s level out itself, so no gain or per-photon factor applies')
    if pre.by == 'photons':
        dark = (r",\quad \dot M_{\mathrm{dark}}\ \text{subtracted at %s's median rate}" % where
                if pre.photons_dark else '')
        return Math(r'g_{%s} = \phi_{%s} = \frac{M}{N_\gamma}%s' % (k, k, dark), '',
                    ((r'\phi_{%s}' % k, 'Monc\'s counts per incident photon at %s\'s energy (lss_core.flux.photon_factor),'
                                        ' its gain included' % where),
                     (r'N_\gamma', 'the incident photons')),
                    why='per incident photon' + (', the dark rate subtracted' if pre.photons_dark else
                                                  ', the dark rate kept (the Monitors tab)'))
    if pre.by == 'Monc':
        if not pre.gain:
            return Math(r'g_{%s} = 1' % k, '', (), applied=False, why='Monc\'s gain correction off (the Monitors tab)')
        return Math(r'g_{%s} = \frac{S_{\mathrm{ref}}}{S_{%s}}' % (k, k), '',
                    ((r'S_{%s}' % k, 'Monc\'s gain setting of %s (#M Monc Gain)' % where),
                     (r'S_{\mathrm{ref}}', 'the reference gain setting')),
                    why='Monc with its gain correction (the default)')
    if pre.by == 'Monp':
        if not pre.gain_monp:
            return Math(r'g_{%s} = 1' % k, '', (), applied=False, why='Monp\'s gain correction off (the Monitors tab)')
        if ctx.rows and all(r.gain == 1.0 for r in ctx.rows):
            return Math(r'g_{%s} = 1' % k, '', (), applied=False,
                        why='no Monp gain recorded for these scans (or the reference setting): 1 on every row')
        return Math(r'g_{%s} = \frac{S^{\mathrm{Monp}}_{\mathrm{ref}}}{S^{\mathrm{Monp}}_{%s}}' % (k, k), '',
                    ((r'S^{\mathrm{Monp}}_{%s}' % k, 'Monp\'s gain setting where the header records it, else no factor'),),
                    why='Monp with its gain correction, where recorded')
    return Math(r'g_{%s} = 1' % k, '', (), applied=False,
                why='%s: no gain' % ('the counting time' if pre.by == 'time' else 'nothing divided by'))


def _absorber_math(ctx, k='k', per='setting'):
    pre = ctx.pre
    if not pre.absorbers:
        return Math(r'A(n_{%s}) = 1' % k, '', (), applied=False, why='the absorbers kept in (the absorbers badge)')
    if pre.absfac is not None:
        return Math(r'A(n_{%s}) = a^{\,n_{%s}}' % (k, k), '',
                    ((r'a', 'the factor per absorber unit given (absfac = %r)' % (pre.absfac,)),
                     (r'n_{%s}' % k, 'the absorber setting (#A, or the Absorber column)')),
                    why='a factor given')
    foils = ('the calibrated foils where they are known at the energy, else 50 µm Al per unit'
             if pre.calibrated_foils else '50 µm Al per unit')
    return Math(r'A(n_{%s}) = \frac{1}{T(n_{%s}, E)}' % (k, k), '',
                ((r'n_{%s}' % k, 'the absorber %s (#A, or the Absorber column)' % per),
                 (r'T(n, E)', 'the absorbers\' transmission at the energy E (#W): %s' % foils)),
                why='the absorbers out (the absorbers badge, the default)')


# ---------------------------------------------------------------- Pilatus frames
@_math('pilatus', 'Upstream in camserver')
def _p_camserver(ctx):
    return Math(r'N^{\mathrm{st}}_{ij} = \min\!\Big(\mathrm{round}\big(q_{ij}\,\tau(N^{\mathrm{c}}_{ij})\big),\ C-1\Big),'
                r'\qquad N^{\mathrm{st}}_{ij} = -2\ \text{(masked)}', '',
                ((r'N^{\mathrm{c}}_{ij}', 'the counts pixel (i, j) saw'),
                 (r'\tau', 'camserver\'s rate correction'),
                 (r'q_{ij}', 'the flat field, quantised to 1/1024'),
                 (r'C', 'Count_cutoff (the header)')),
                why='done by camserver before the file is written', by='camserver')


@_math('pilatus', 'Read the frame')
def _p_read(ctx):
    if ctx.reading == 'stored':
        return Math(r'N_{ij} = N^{\mathrm{st}}_{ij}', '', ((r'N_{ij}', 'the frame\'s value, as camserver stored it'),),
                    why='the flat field as stored (%s)' % _reading_source(ctx))
    why = 'the flat field exact (%s)' % _reading_source(ctx) if ctx.reading else 'the reading was not recorded'
    return Math(r'N_{ij} = \mathrm{FF}_{ij}\,\mathrm{round}\!\left(\frac{N^{\mathrm{st}}_{ij}}{q_{ij}}\right)', '',
                ((r'\mathrm{FF}_{ij}', 'camserver\'s flat field, exact'),
                 (r'q_{ij}', 'the same, quantised as camserver applied it')),
                why=why)


def _reading_source(ctx):
    return ('the Pilatus tab' if ctx.pre.flat_field is not None
            else 'the Pilatus tab at its default, which follows the old GUI\'s preference')


@_math('pilatus', 'Bad-pixel pass')
def _p_bad(ctx):
    i, f = ctx.pre.bad_pixel_iterations, ctx.pre.bad_pixel_factor
    if not i:
        return Math(r'N_{ij} \leftarrow N_{ij}', '', (), applied=False, why='0 iterations (the default)')
    return Math(r'N_{ij} \leftarrow \bar N^{(4)}_{ij}\quad\text{if}\quad N_{ij} > \frac{2+2i}{i}\,f\,\bar N^{(4)}_{ij}'
                r'\ \text{and}\ N_{ij} > \big(\sqrt{\langle N\rangle}+2\big)^2,\qquad i = %d,\ f = %g' % (i, f),
                r'\sigma_{ij} \leftarrow \sqrt{\bar N^{(4)}_{ij}}\ \text{for a pixel replaced}',
                ((r'\bar N^{(4)}_{ij}', 'the mean of the pixel\'s four neighbours'),
                 (r'\langle N\rangle', 'the frame\'s mean'), (r'i', 'the iterations'), (r'f', 'the factor')),
                why='the Pilatus tab: %d iteration%s at factor %g' % (i, '' if i == 1 else 's', f))


@_math('pilatus', 'Pixel errors')
def _p_errors(ctx):
    if ctx.reading == 'stored':
        return Math(r'\sigma_{ij} = \sqrt{N_{ij}}', r'\sigma_{ij}^2 = N_{ij}', (),
                    why='the flat field as stored: Poisson on the value')
    return Math(r'\sigma_{ij} = \mathrm{FF}_{ij}\,\sigma\!\left(n_{ij}\right) \oplus \delta_{ij}',
                r"\sigma_{ij} = \sqrt{N_{ij}}\ \text{where camserver's arithmetic cannot be used}",
                ((r'n_{ij}', 'the counts the counter saw'),
                 (r'\sigma(n)', 'their counting error, g√n with camserver\'s rate correction (pilatus3.pixel_uncertainty)'),
                 (r'\delta_{ij}', 'camserver\'s roundings')),
                why='the flat field exact: camserver\'s arithmetic (conservative)')


@_math('pilatus', 'Pixel quality')
def _p_tiers(ctx):
    if ctx.reading == 'stored':
        return Math(r'w_{ij} = 1', '', (), applied=False, why='no tiers with the flat field as stored')
    return Math(r"w_{ij} = 0\ \text{for camserver's }-2\text{ and the module edge; the edge ramp kept out of background"
                r' boxes}', '', ((r'w_{ij}', 'whether pixel (i, j) is summed'),),
                why='the flat field exact: camserver\'s masks (pilatus3.mask_tiers)')


@_math('pilatus', 'Divisor')
def _p_divisor(ctx):
    return _divisor_math(ctx)


@_math('pilatus', 'Monitor error model')
def _p_monitor_model(ctx):
    return _monitor_error_math(ctx)


@_math('pilatus', 'Gain')
def _p_gain(ctx):
    return _gain_math(ctx)


@_math('pilatus', 'Absorber factor')
def _p_absorbers(ctx):
    return _absorber_math(ctx)


@_math('pilatus', 'Normalise the frame')
def _p_normalise(ctx):
    n = r'n_k = \frac{M_k}{A(n_k)\,g_s}'
    if ctx.model == 'legacy':
        return Math(n + r',\qquad R_{ij} = \frac{N_{ij}}{n_k}',
                    r'\sigma_{R,ij}^2 = \frac{\sigma_{ij}^2}{n_k^2} + N_{ij}^2\,\frac{\big(A(n_k)\,g_s\big)^2}{M_k^3}',
                    ((r'n_k', 'frame k\'s normalisation number: its counts per unit of the value'),
                     (r'R', 'the value')),
                    why='the legacy error model: pixel by pixel, the monitor\'s Poisson term on each')
    return Math(n + r',\qquad R = \frac{\sum N}{n_k},\qquad R_{\Sigma} = \frac{\sum_k \sum N_k}{\sum_k n_k}',
                r'\sigma_R = \frac{\sigma_{\sum N}}{n_k}',
                ((r'n_k', 'frame k\'s normalisation number: its counts per unit of the value'),
                 (r'\sum N', 'the counts a reduction uses: a cut\'s sums, a band, a whole frame'),
                 (r'R_{\Sigma}', 'frames combined')),
                why='%s: the counts divided once' % (_model_words(ctx) if ctx.model else 'the budget error model'))


@_math('pilatus', 'Monitor term')
def _p_monitor_term(ctx):
    if ctx.model == 'legacy':
        return Math(r'\text{(in the legacy model, on each pixel: see the normalisation)}', '', (), applied=False,
                    why='the legacy error model puts the monitor\'s term on each pixel')
    if ctx.pre.by in ('time', 'none'):
        return Math(r'u_M = 0', '', (), applied=False, why='no monitor error to carry')
    return Math(r'\sigma_{\sum R,\,M} = \frac{u_M}{n_k}\sum N',
                r'\sigma^2_{\sum R} = \sigma^2_{\sum R,\,\mathrm{counting}} + \Big(\frac{u_M}{n_k}\sum N\Big)^2', (),
                why='the budget model: the monitor\'s term added to whole sums, not pixel by pixel')


# ---------------------------------------------------------------- Vortex spectra
@_math('vortex', 'Read the spectra')
def _v_read(ctx):
    return Math(r'S_{p,c} = \sum_{e} S_{p,e,c}', '',
                ((r'S_{p,e,c}', 'element e\'s counts in channel c of point p (the Xspress3 applied its own dead-time '
                                'factor before writing)'),),
                why='the elements summed on the first one\'s energy axis')


@_math('vortex', 'Divisor')
def _v_divisor(ctx):
    return _divisor_math(ctx, 'p', time_words='the spectrum\'s real time (s)')


@_math('vortex', 'Monitor error model')
def _v_monitor_model(ctx):
    return _monitor_error_math(ctx)


@_math('vortex', 'Absorber factor')
def _v_absorbers(ctx):
    return _absorber_math(ctx, 's', per='setting of the scan')


@_math('vortex', 'Gain')
def _v_gain(ctx):
    return _gain_math(ctx, where='the spectrum (its own Monc over real time)')


@_math('vortex', 'Real/live')
def _v_real_live(ctx):
    return Math(r'\rho_p = \frac{t^{\mathrm{real}}_p}{t^{\mathrm{live}}_p}', '',
                ((r'\rho_p', 'point p\'s dead-time factor (#@CTIME)'),),
                why='dead time: %s' % ctx.pre.dead_time)


@_math('vortex', 'Normalise')
def _v_normalise(ctx):
    value = r'I_{p,c} = \frac{S_{p,c}\,\rho_p\,A(n_s)\,g_s}{M_p}'
    if ctx.model == 'legacy':
        return Math(value, r'\sigma^2_{I} = \Big(\frac{\rho A g}{M}\Big)^2\Big(S + \frac{S^2}{M}\Big)', (),
                    why='the legacy error model: Poisson on both')
    return Math(value, r'\sigma_{I} = \frac{\sqrt{S_{p,c}}\,\rho_p\,A(n_s)\,g_s}{M_p}', (),
                why='the budget error model: the counting part here, the monitor\'s term on the sum')


@_math('vortex', 'Window sum')
def _v_window(ctx):
    one = ctx.pre.empty_window_one_count
    return Math(r'W_p = \sum_{c\,\in\,[E_1, E_2]} I_{p,c}',
                r'\sigma^2_{W} = \sum_c \sigma^2_{I_c}' + (r',\qquad \sigma_W = \frac{\rho_p A g}{M_p}\ \text{(one count) for'
                                                          r' an empty window}' if one else ''),
                ((r'[E_1, E_2]', 'the window (keV), clipped to the spectrum'),),
                why='an empty window\'s error one count (the SDD/Vortex tab)' if one else
                'an empty window\'s error zero (the SDD/Vortex tab)')


@_math('vortex', 'Slow points out')
def _v_slow(ctx):
    if not ctx.pre.slow_points_out:
        return Math(r'\text{every point kept}', '', (), applied=False, why='kept (the SDD/Vortex tab)')
    return Math(r'p\ \text{left out if}\ \frac{\mathrm{Monc}_p}{t^{\mathrm{real}}_p} < 2000\ \mathrm{s}^{-1}', '', (),
                why='the SDD/Vortex tab: slow points out (the default)')


# ---------------------------------------------------------------- SPEC columns
@_math('columns', 'Read the SPEC file')
def _c_read(ctx):
    return Math(r'y_k', '', ((r'y_k', 'a column\'s value at point k'),), why='as recorded')


@_math('columns', 'Divisor')
def _c_divisor(ctx):
    by = ctx.pre.by
    if by == 'none':
        return Math(r'Y_k = y_k', r'\sigma_{Y} = \sqrt{y_k}', (), applied=False, why='nothing divided by')
    if by == 'time':
        return Math(r'Y_k = \frac{y_k}{t_k}', r'\sigma_{Y} = \frac{\sqrt{y_k}}{t_k}', ((r't_k', 'SPEC Seconds'),),
                    why='the counting time, which carries no error of its own')
    return Math(r'Y_k = \frac{y_k}{M_k}', r'\sigma^2_{Y} = \frac{y_k}{M_k^2} + \frac{y_k^2}{M_k^3}',
                ((r'M_k', _M_WORDS[by]),), why='Poisson on both')


@_math('columns', 'Gain')
def _c_gain(ctx):
    return _gain_math(ctx)


@_math('columns', 'Columns the absorbers reach')
def _c_which(ctx):
    return Math(r'\text{Mon\ldots, Seconds, Epoch and time never pass the absorbers}', '', (),
                why='Monc and Monp sit upstream of them')


@_math('columns', 'Absorbers out')
def _c_absorbers(ctx):
    m = _absorber_math(ctx)
    if not m.applied:
        return m
    return dataclasses.replace(m, value=r'Y_k \leftarrow Y_k\,A(n_k),\qquad ' + m.value)


# ---------------------------------------------------------------- the records
@dataclass(frozen=True)
class Operation:
    """One step of a result: its chain (``kind``: 'pilatus', 'vortex', 'columns', or the experiment's name for its own
    steps), the ``step``'s name, the ``function`` that does it, what it ``gives`` (words), its ``math``, the
    ``settings`` that chose it ((field, value), ...) and the ``values`` it used ((name, text), ...)."""
    kind: str
    step: str
    function: str
    gives: str
    math: Math
    settings: tuple = ()
    values: tuple = ()

    def to_dict(self):
        return {'kind': self.kind, 'step': self.step, 'function': self.function, 'gives': self.gives,
                'math': dataclasses.asdict(self.math), 'settings': [list(s) for s in self.settings],
                'values': [list(v) for v in self.values]}

    @classmethod
    def from_dict(cls, d):
        m = dict(d['math'])
        m['symbols'] = tuple(tuple(s) for s in m.get('symbols', ()))
        return cls(d['kind'], d['step'], d['function'], d['gives'], Math(**m),
                   tuple(tuple(s) for s in d.get('settings', ())), tuple(tuple(v) for v in d.get('values', ())))


@dataclass(frozen=True)
class Derivation:
    """A result's derivation: what made it (``reduction``), its kind of data, its provenance's sentence
    (``describe``), its ``operations`` in order, its ``parts`` (one Derivation per kind of data, for a result of
    several), its ``notes`` and how many frames, spectra or points it has (``rows``)."""
    reduction: str
    kind: str
    describe: str = ''
    operations: tuple = ()
    parts: tuple = ()
    notes: tuple = ()
    rows: int = 0

    # ---- JSON
    def to_dict(self):
        d = {'format': DERIVATION_FORMAT, 'version': DERIVATION_VERSION, 'reduction': self.reduction,
             'kind': self.kind, 'describe': self.describe, 'rows': self.rows, 'notes': list(self.notes),
             'operations': [o.to_dict() for o in self.operations]}
        if self.parts:
            d['parts'] = [p.to_dict() for p in self.parts]
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d.get('reduction', ''), d.get('kind', ''), d.get('describe', ''),
                   tuple(Operation.from_dict(o) for o in d.get('operations', ())),
                   tuple(cls.from_dict(p) for p in d.get('parts', ())), tuple(d.get('notes', ())), d.get('rows', 0))

    def walk(self):
        """Every operation, its parts' in turn."""
        for p in self.parts:
            yield from p.walk()
        yield from self.operations

    # ---- text
    def text(self):
        lines = ['How %s was made: %s' % (self.reduction or 'this result', self.describe)]
        for p in self.parts:
            lines += ['  ' + line for line in p.text().splitlines()]
        for k, o in enumerate(self.operations, 1):
            tag = '' if o.math.applied else ' (not applied: %s)' % o.math.why
            if o.math.applied and not o.math.value and o.math.why == TO_COME:
                tag = ' (%s; whether it applied is not recorded yet)' % TO_COME
            lines.append('%d. [%s] %s%s' % (k, o.kind, o.step, tag))
            if o.math.value and o.math.applied:
                lines.append('   %s' % o.math.value)
            for name, text in o.values:
                lines.append('   %s: %s' % (name, text))
        lines += ['Note: %s' % n for n in self.notes]
        return '\n'.join(lines)

    # ---- LaTeX
    def to_latex(self, standalone=False):
        """The derivation as LaTeX (amsmath): a section with one item per step, its equation, σ's propagation, the
        symbols, the values used; a step that did not apply is listed with why. ``standalone``: a whole document."""
        body = [r'\section*{How %s was made}' % tex(self.reduction or 'this result'), tex(self.describe), '']
        for p in self.parts:
            body += [p.to_latex().replace(r'\section*', r'\subsection*'), '']
        if self.operations:
            body.append(r'\begin{enumerate}')
            for o in self.operations:
                body += _latex_item(o)
            body.append(r'\end{enumerate}')
        for n in self.notes:
            body.append(r'\paragraph{Note.} %s' % tex(n))
        text = '\n'.join(body)
        if not standalone:
            return text
        return '\n'.join([r'\documentclass[11pt]{article}', r'\usepackage{amsmath,amssymb}',
                          r'\usepackage[T1]{fontenc}', r'\usepackage[utf8]{inputenc}', r'\usepackage{lmodern}',
                          r'\usepackage[margin=2cm]{geometry}', r'\begin{document}', text, r'\end{document}', ''])

    # ---- flow charts
    def mermaid(self):
        """A Mermaid flow chart: the data, each step (dashed where it did not apply, with why), the result."""
        lines = ['flowchart TD', '    classDef skipped stroke-dasharray: 5 5,color:#777',
                 '    classDef upstream fill:#eef,stroke:#669']
        _mermaid_body(self, lines, 'd')
        return '\n'.join(lines) + '\n'

    def dot(self):
        """A Graphviz (dot) flow chart of the same."""
        lines = ['digraph derivation {', '  rankdir=TB;', '  node [shape=box, fontname="Helvetica", fontsize=10];']
        _dot_body(self, lines, 'd')
        lines.append('}')
        return '\n'.join(lines) + '\n'


def _latex_item(o):
    title = r'\item \textbf{%s} \emph{(%s; %s)}' % (tex(o.step), tex(o.kind), tex(o.function))
    out = [title]
    if o.math.by != 'reader':
        out.append(r'\\ Upstream, by %s.' % tex(o.math.by))
    if not o.math.applied:
        out.append(r'\\ Not applied: %s.' % tex(o.math.why))
        return out
    if o.gives:
        out.append(r'\\ %s.' % tex(o.gives.rstrip('.')))
    if o.math.value:
        out += [r'\begin{align*}', o.math.value, r'\end{align*}']
    else:
        out.append(r'\\ \emph{%s; whether it applied is not recorded yet}' % tex(TO_COME))
        return out
    if o.math.error:
        out += [r'Errors: \begin{align*}', o.math.error, r'\end{align*}']
    if o.math.why:
        out.append(r'Chosen by: %s.' % tex(o.math.why))
    if o.math.symbols:
        out.append(r'\\ where ' + '; '.join(r'$%s$ %s' % (s, tex(m)) for s, m in o.math.symbols) + '.')
    if o.values:
        out.append(r'\\ Values used: ' + '; '.join(r'%s: %s' % (tex(n), tex(v)) for n, v in o.values) + '.')
    return out


def _node_label(o):
    bits = [o.step]
    if not o.math.applied:
        bits.append('(not applied: %s)' % o.math.why)
    elif o.math.by != 'reader':
        bits.append('(upstream: %s)' % o.math.by)
    return bits


def _mermaid_body(d, lines, prefix):
    start = '%s_in' % prefix
    lines.append('    %s["%s"]' % (start, chains.mermaid_text('%s: %d row%s' % (
        d.kind or 'data', d.rows, '' if d.rows == 1 else 's'))))
    prev = start
    for p_i, p in enumerate(d.parts):
        lines.append('    subgraph %s_p%d["%s"]' % (prefix, p_i, chains.mermaid_text(p.kind)))
        _mermaid_body(p, lines, '%s_p%d' % (prefix, p_i))
        lines.append('    end')
        lines.append('    %s --> %s_p%d_out' % (prev, prefix, p_i))
    for k, o in enumerate(d.operations):
        node = '%s_%d' % (prefix, k)
        lines.append('    %s["%s"]' % (node, chains.mermaid_text('<br/>'.join(_node_label(o)))))
        lines.append('    %s %s %s' % (prev, '-.->' if not o.math.applied else '-->', node))
        if not o.math.applied:
            lines.append('    class %s skipped' % node)
        elif o.math.by != 'reader':
            lines.append('    class %s upstream' % node)
        prev = node
    end = '%s_out' % prefix
    lines.append('    %s(["%s"])' % (end, chains.mermaid_text(d.reduction or 'result')))
    lines.append('    %s --> %s' % (prev, end))


def _dot_text(text):
    return text.replace('\\', '\\\\').replace('"', '\\"')


def _dot_body(d, lines, prefix):
    start = '%s_in' % prefix
    lines.append('  %s [label="%s", shape=folder];' % (start, _dot_text('%s: %d rows' % (d.kind or 'data', d.rows))))
    prev = start
    for p_i, p in enumerate(d.parts):
        sub = '%s_p%d' % (prefix, p_i)
        lines.append('  subgraph cluster_%s { label="%s";' % (sub, _dot_text(p.kind)))
        _dot_body(p, lines, sub)
        lines.append('  }')
        lines.append('  %s -> %s_out;' % (prev, sub))
    for k, o in enumerate(d.operations):
        node = '%s_%d' % (prefix, k)
        style = ', style=dashed, fontcolor=gray40' if not o.math.applied else (
            ', style=filled, fillcolor="#eeeeff"' if o.math.by != 'reader' else '')
        lines.append('  %s [label="%s"%s];' % (node, _dot_text('\\n'.join(_node_label(o))), style))
        lines.append('  %s -> %s%s;' % (prev, node, ' [style=dashed]' if not o.math.applied else ''))
        prev = node
    end = '%s_out' % prefix
    lines.append('  %s [label="%s", shape=oval];' % (end, _dot_text(d.reduction or 'result')))
    lines.append('  %s -> %s;' % (prev, end))


_TEX = {'\\': r'\textbackslash{}', '&': r'\&', '%': r'\%', '$': r'\$', '#': r'\#', '_': r'\_', '{': r'\{',
        '}': r'\}', '~': r'\textasciitilde{}', '^': r'\textasciicircum{}', '<': r'\textless{}', '>': r'\textgreater{}',
        # what the chains' words use beyond Latin-1, which T1 and utf8 cannot set as text
        '\u2212': r'$-$', '\u00d7': r'$\times$', '\u221a': r'$\surd$', '\u00b5': r'$\mu$', '\u2264': r'$\leq$',
        '\u2265': r'$\geq$', '\u2248': r'$\approx$', '\u00b1': r'$\pm$', '\u2192': r'$\to$', '\u2190': r'$\leftarrow$',
        '\u00b0': r'$^\circ$', '\u00b2': r'$^2$', '\u00b3': r'$^3$', '\u2211': r'$\Sigma$', '\u2026': r'\ldots{}',
        '\u2022': r'$\bullet$', '\u2032': r"$'$", '\u00b7': r'$\cdot$', '\u2080': r'$_0$', '\u2081': r'$_1$',
        '\u2082': r'$_2$', '\u27e8': r'$\langle$', '\u27e9': r'$\rangle$', '\u221e': r'$\infty$'}
_GREEK_UPPER = {'Gamma', 'Delta', 'Theta', 'Lambda', 'Xi', 'Pi', 'Sigma', 'Upsilon', 'Phi', 'Psi', 'Omega'}


def _tex_char(ch):
    if ch in _TEX:
        return _TEX[ch]
    if ord(ch) <= 0xFF:
        return ch
    import unicodedata
    name = unicodedata.name(ch, '')
    for case, prefix in (('lower', 'GREEK SMALL LETTER '), ('upper', 'GREEK CAPITAL LETTER ')):
        if name.startswith(prefix):
            word = name[len(prefix):].lower()
            word = {'lamda': 'lambda', 'final sigma': 'varsigma'}.get(word, word)
            if case == 'upper':
                word = word.capitalize()
                if word not in _GREEK_UPPER:                  # Α, Β, ...: the Latin letters
                    return {'Alpha': 'A', 'Beta': 'B', 'Epsilon': 'E', 'Zeta': 'Z', 'Eta': 'H', 'Iota': 'I',
                            'Kappa': 'K', 'Mu': 'M', 'Nu': 'N', 'Omicron': 'O', 'Rho': 'P', 'Tau': 'T',
                            'Chi': 'X'}.get(word, '?')
            return r'$\%s$' % word.replace(' ', '')
    return '?'


def tex(text):
    """``text`` as LaTeX text: its special characters escaped, the symbols beyond Latin-1 the chains' words use set
    in math mode (a Greek letter as its command), anything else as '?'."""
    return ''.join(_tex_char(ch) for ch in str(text or ''))


# ---------------------------------------------------------------- building one
def _values(kind, step, rows):
    """((name, text), ...): the values a step used, from the rows (ranges and distinct values, few words each)."""
    if not rows:
        return ()

    def span(xs, fmt='%.6g'):
        xs = [x for x in xs if x is not None]
        if not xs:
            return None
        lo, hi = min(xs), max(xs)
        return fmt % lo if lo == hi else '%s to %s' % (fmt % lo, fmt % hi)
    out = []
    if step == 'Divisor':
        s = span([r.divisor for r in rows])
        if s:
            out.append(('M', s))
    elif step == 'Gain':
        s = span([r.gain * (r.photons if r.photons is not None else 1.0) for r in rows])
        if s:
            out.append(('g', s))
    elif step in ('Absorber factor', 'Absorbers out'):
        pairs = sorted({(r.absorber, r.absorber_factor) for r in rows}, key=lambda p: (p[0] is None, p[0] or 0))
        out.append(('A(n)', ', '.join('n=%s: %.6g' % (n, a) for n, a in pairs[:12]) +
                    (', …' if len(pairs) > 12 else '')))
    elif step == 'Real/live':
        s = span([r.real_live for r in rows])
        if s:
            out.append(('ρ', s))
    elif step in ('Normalise the frame', 'Normalise'):
        s = span([r.n for r in rows])
        if s:
            out.append(('n', s))
    return tuple(out)


def _settings(step, pre):
    return tuple((f, _plain(getattr(pre, f))) for f in step.reads)


def _plain(v):
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    return repr(v)


def _chain_steps(kind, experiment):
    """The steps of ``kind``'s chain a result of ``experiment`` went through: up to the one it leaves from (its
    ``after``), every one where it leaves at the end ('') or has no experiment."""
    steps = chains.CHAINS[kind]
    red = chains.EXPERIMENTS.get(experiment)
    if red is None or not red.after or kind not in red.chains:
        return steps
    names = [s.name for s in steps]
    if red.after not in names:
        return steps
    return steps[:names.index(red.after) + 1]


def derive(prov, experiment=None):
    """The ``Derivation`` of a result from its ``Provenance``: each step of its chain with its mathematics under the
    resolved settings and the values its rows used, then the experiment's own steps (``EXPERIMENT_OF``; their
    formulas to come). A record of parts gives one Derivation per part."""
    experiment = experiment or EXPERIMENT_OF.get(prov.reduction, '')
    if prov.parts:
        parts = tuple(derive(p, experiment) for p in prov.parts)
        return Derivation(prov.reduction, '', prov.describe(), _own(experiment, prov), parts, tuple(prov.notes),
                          sum(p.rows for p in parts))
    ctx = Context(prov.pre, prov.kind, tuple(prov.rows), getattr(prov, 'flat_field_reading', '') or '',
                  getattr(prov, 'errors', '') or '', prov.divided_by, prov.gain_applied)
    ops = []
    # a background part (#961 row 4): B is made by the whole chain (Experiment._background_image), and no more
    background = prov.reduction == 'background'
    for step in chains.CHAINS[prov.kind] if background else _chain_steps(prov.kind, experiment):
        m = MATH[(prov.kind, step.name)](ctx)
        ops.append(Operation(prov.kind, step.name, step.function, step.gives, m, _settings(step, prov.pre),
                             _values(prov.kind, step.name, prov.rows)))
    if not background:
        ops += _own(experiment, prov)
    return Derivation(prov.reduction, prov.kind, prov.describe(), tuple(ops), (), tuple(prov.notes), len(prov.rows))


def _own(experiment, prov):
    red = chains.EXPERIMENTS.get(experiment)
    if red is None:
        return ()
    return tuple(Operation(experiment, s.name, s.function, s.gives, Math(why=TO_COME), _settings(s, prov.pre))
                 for s in red.steps)


# ---------------------------------------------------------------- the command line
def main(argv=None):
    """Render a sidecar's derivation: ``python -m lss_core.derivation NAME.provenance.json [--latex OUT.tex]
    [--mermaid OUT.mmd] [--dot OUT.dot]``; with none of them, the text."""
    ap = argparse.ArgumentParser(prog='python -m lss_core.derivation', description=main.__doc__)
    ap.add_argument('sidecar', help='a .provenance.json written by File > Export... or Provenance.save')
    ap.add_argument('--latex', help='write a standalone LaTeX document here')
    ap.add_argument('--mermaid', help='write a Mermaid flow chart here')
    ap.add_argument('--dot', help='write a Graphviz flow chart here')
    a = ap.parse_args(argv)
    with open(a.sidecar, encoding='utf-8') as f:
        d = json.load(f)
    if 'derivation' not in d:
        print('%s holds no derivation (written before #960): export the result again' % a.sidecar, file=sys.stderr)
        return 2
    der = Derivation.from_dict(d['derivation'])
    wrote = False
    for path, text in ((a.latex, lambda: der.to_latex(standalone=True)), (a.mermaid, der.mermaid), (a.dot, der.dot)):
        if path:
            with open(path, 'w', encoding='utf-8', newline='\n') as f:
                f.write(text())
            wrote = True
    if not wrote:
        print(der.text())
    return 0


if __name__ == '__main__':
    sys.exit(main())
