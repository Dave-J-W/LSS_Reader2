"""How a result was made (#960): its derivation, the mathematical operations performed on its data, in order.

The owner, 2027-01-01: "Lay the groundwork for flowcharts and auto-generated latex and other provenance metadata that
fully explain the mathematical operations performed on the data. But leave the GUI for later, it will need
brainstorming."

A derivation is built from a result's ``Provenance`` (``lss_core.prereduce``: the settings resolved, a ``Factors`` row
per frame, spectrum or point) and the chains (``lss_core.chains``: each kind of data's steps, and where each experiment
leaves its chain for steps of its own). Each step of the chain says its mathematics under the result's settings:

- ``Math``: the value's equation and σ's propagation (LaTeX, amsmath), the symbols, whether it applied and, where
  not, why; ``by`` says who did it ('reader', or upstream: 'camserver', 'Xspress3');
- ``MATH``: {(kind, step name): function(Context) -> Math}, one for every step of ``chains.CHAINS``, and, keyed
  (experiment, step name), for the own steps of each experiment written (``DONE``; tests/test_derivation.py keeps
  them together, as tests/test_chains.py keeps the chains and the code);
- ``Operation``: one step of a result: the chain step, its ``Math``, the settings that chose it and the values it used
  (from the rows: the divisors, gains, absorber factors, normalisation numbers);
- ``Derivation``: a result's operations (its parts' for a result of several kinds of data) and notes, rendered by
  ``to_latex()`` (a fragment, or a document with ``standalone=True``), ``mermaid()`` and ``dot()`` (flow charts: the
  steps that did not apply dashed, with why), ``to_dict()`` and ``from_dict()`` (JSON) and ``text()``.

``derive(provenance)`` makes one; ``Provenance.derivation()`` calls it, and ``Provenance.save`` writes it into the
``.provenance.json`` sidecar. ``python -m lss_core.derivation NAME.provenance.json --latex OUT.tex --mermaid OUT.mmd
--dot OUT.dot`` renders a sidecar's. An experiment's own steps after its chain get their formulas one experiment at a
time (#960 item 5), each with a test tying its formula to its numbers (``DONE``; ``PARTLY`` holds one being written,
step by step); they read the recipe's call where
the record keeps it and the background part's factor (``own_context``), and the others say "formula to come". In a
record of parts the own steps are written once, after the parts, where they act on what the parts' chains gave.

The check that the mathematics is the code's: on real frames, a value times the normalisation number the derivation
writes down is the frame's counts, and each experiment's values are its formulas of the frames' counts, n and the
recipe's settings (tests/test_derivation.py; the invariant table of docs/physics_notes.md).
"""
import argparse
import dataclasses
import json
import sys
from dataclasses import dataclass, field

from . import chains, prereduce
from .images import PIXEL_MM           # the pixel size, written once (tests/test_detector_sizes)

DERIVATION_FORMAT = 'lss_reader-derivation'
DERIVATION_VERSION = 2       # 2 (2027-01-01, #960 item 5): the experiments' own formulas, each step's ``refs``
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
    'Experiment.exafs, fitted': 'EXAFS',          # exafs.fitted's record (#960 item 5: its own steps, not the chain's)
    'Experiment.curve': 'Alignment',
    'Experiment.burn': 'Dynamics and burns',
    'Experiment.burn_fluorescence': 'Dynamics and burns',
    'Experiment.dynamics': 'Dynamics and burns',
}


@dataclass(frozen=True)
class Math:
    """One step's mathematics under one setting: ``value`` (LaTeX of what it computes, amsmath, no $), ``error`` (how
    σ goes through it; '' where σ is untouched), ``symbols`` ((symbol, meaning), ...), ``applied`` (False where the
    settings make it the identity or leave it out), ``why`` (the setting that chose this, or why it did not apply),
    ``by`` (who does it: 'reader', or upstream 'camserver' or 'Xspress3') and ``refs`` (the sources of the formula, a
    book or paper each, given only where the formula is theirs; #960 item 5)."""
    value: str = ''
    error: str = ''
    symbols: tuple = ()
    applied: bool = True
    why: str = ''
    by: str = 'reader'
    refs: tuple = ()


@dataclass(frozen=True)
class Context:
    """What a step's mathematics depends on: the resolved ``pre`` (a PreReduction), the ``kind`` of data, its ``rows``
    (Factors), the flat-field ``reading`` resolved at reduction time ('exact', 'stored', '' not recorded), the error
    ``model`` ('budget', 'legacy', '' not recorded), what it was ``divided_by`` and whether a gain was applied.

    An experiment's own steps (#960 item 5) also read: the ``reduction`` that made the result; ``call``, the recipe's
    call that made it (a dict of 'method', 'args' and 'kwargs' as ``Provenance.recipe`` keeps it; None where no recipe
    is recorded, as in a script's own result); ``background_factor``, the factor of the record's background part
    (None: nothing subtracted) and ``background_rows`` its rows; ``error_terms``, the error model's terms where the
    record keeps them (``Provenance.error_model``); ``left_out``, the rows read and not used; ``calls``, every call of
    the recipe that makes the reduction (``calls_of``: a GID map's and those of its cut and rod); ``monitor_rule``,
    the monitor rule as the reduction took it (``Provenance.monitor_rule``, a dict; None where not recorded);
    ``results``, what the reduction found and used downstream (``Provenance.results``, #969 item 24: a GID map's
    S4–detector distance; {} where the record keeps none)."""
    pre: object
    kind: str
    rows: tuple = ()
    reading: str = ''
    model: str = ''
    divided_by: str = ''
    gain_applied: bool = True
    reduction: str = ''
    call: object = field(default=None, compare=False, hash=False)
    background_factor: object = None
    background_rows: tuple = ()
    error_terms: object = field(default=None, compare=False, hash=False)
    left_out: tuple = ()
    calls: tuple = field(default=(), compare=False, hash=False)
    monitor_rule: object = field(default=None, compare=False, hash=False)      # after calls: built positionally
    results: object = field(default=None, compare=False, hash=False)           # last, given by keyword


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


# ---------------------------------------------------------------- the experiments' own steps (#960 item 5)
#
# "One experiment at a time, each with a test tying its formula to its numbers": each written step is registered as
# the chains' are, keyed (experiment, step name), and tests/test_derivation.py recomputes the values the reduction
# gives from the formula's ingredients on the public NX file (the invariants table of docs/physics_notes.md). A
# step's mathematics reads the recipe's call where the record keeps it (``Provenance.recipe``: File › Export… and the
# saves record it, a script's own result does not) and the factor of the record's background part; where a value is
# not recorded, the formula stays symbolic and its ``why`` says so. The formulas are the code's, as it computes them
# (docs/notes/2027-01-01-experiment-formulas.md and 2027-01-01-fluorescence-exafs-formulas.md list where the code's
# words say otherwise).

# with formulas; the others' to come
DONE = ('Line cuts', 'GIXOS and the diffuse track', 'GISAXS', 'Reflectivity', 'GID', 'EXAFS', 'Fluorescence (XFNTR)',
        'Alignment', 'Dynamics and burns')
# an experiment being written step by step: the steps that have their formulas so far (the others say "formula to
# come"; tests/test_derivation.py keeps MATH to DONE's steps and these)
PARTLY = {}
# the recipe calls that make each reduction's result (lss_core.live's methods)
CALLS = {'Experiment.cut': ('cut',), 'Experiment.gioxs': ('gioxs',), 'Experiment.gioxs_frame': ('gioxs',),
         'Experiment.diffuse_track': ('diffuse_track',), 'Experiment.gisaxs': ('gisaxs', 'gisaxs_cut'),
         'Experiment.gisaxs_frame': ('gisaxs', 'gisaxs_cut'), 'Experiment.gisaxs_track': ('gisaxs_track',),
         'Experiment.reflectivity': ('reflectivity',), 'Experiment.gid': ('gid',), 'Experiment.exafs': ('exafs',),
         'Experiment.exafs, fitted': ('exafs',), 'Experiment.fluorescence': ('fluorescence',),
         'Experiment.curve': ('curve',), 'Experiment.burn': ('burn',),
         'Experiment.burn_fluorescence': ('burn_fluorescence',), 'Experiment.dynamics': ('dynamics',)}
# each method's positional arguments by name, and the defaults of the keywords the formulas read: the signatures of
# lss_core.experiment.Experiment's methods (tests/test_derivation.py checks them against the code)
POSITIONAL = {'cut': ('scans', 'direction', 'range'), 'gioxs': ('scans',), 'diffuse_track': ('scans', 'band'),
              'gisaxs': ('scans',), 'gisaxs_cut': ('scans', 'direction', 'range'),
              'gisaxs_track': ('scans', 'direction', 'range', 'time'), 'reflectivity': ('scans',), 'gid': ('scans',),
              'exafs': ('scans', 'window', 'fitted', 'line_kev'), 'fluorescence': ('scans', 'window', 'monitor'),
              'curve': ('scan', 'x', 'y'), 'burn': ('scan', 'points', 'time', 'qxy_range', 'rows', 'fit'),
              'burn_fluorescence': ('scans', 'window', 'options', 'channels', 'monitor', 'errors', 'threshold',
                                    'confidence'),
              'dynamics': ('scans',)}
DEFAULTS = {'cut': dict(axes='Pixels', summed=False, sum_mode='monitors', reject=False, background=None,
                        background_factor=1.0, ignore_negative=False),
            'gioxs': dict(background=None, band=None, aveframe=None, avepoint=1),
            'diffuse_track': dict(band=None, background=None, direction='Pix V', time='clock', background_factor=1.0,
                                  ignore_negative=False),
            'gisaxs': dict(raw_counts=False, pinhole=True, background=None, background_factor=1.0,
                           ignore_negative=False)}
DEFAULTS['reflectivity'] = dict(slit=(21, 11), bg_offset=0.5, direction='H', qc=0.0217, qoff=0.0, norm_factor=None,
                                rrf=True, drops=None, factors=None, method='joint', foil_prior=True, between_scans=None,
                                output=None, step_error=None, rf_smear=None, low_qz_slit=False)
# EXAFS: Experiment.exafs' own, and the keywords it hands to lss_core.exafs.exafs (exafs.fitted takes the same)
DEFAULTS['exafs'] = dict(window=None, fitted=False, line_kev=None, monitor='Monc', monitor_gain=True,
                         absorbers='point', absfac=None, errors=None, min_monitor_cps=2000.0, witness_sigma=None,
                         monc_level=None, drift_cut=None, monitor_doubt=None, divide_by=None, per_photon=False)
DEFAULTS['fluorescence'] = dict(window=(1, 1000), monitor='Monc', errors=None, elements=False, monitor_doubt=None)
DEFAULTS['gisaxs_cut'] = DEFAULTS['gisaxs']
DEFAULTS['gid'] = dict(params=None, axes='Q', relax=False, background=None, background_factor=1.0)
DEFAULTS['gisaxs_track'] = dict(DEFAULTS['gisaxs'], time='clock')
DEFAULTS['curve'] = dict(monitor=None, monitor_gain=True, per_photon=False, fit=False, absorbers_out=False)
DEFAULTS['burn'] = dict(points=None, time='clock', qxy_range=None, rows='mean', fit=None, threshold=0.05,
                        confidence=0.95, overdispersion=True, estimator='separated', trend_errors=None, axis='time',
                        dose_unit='photons', beam_mm=None, shutter='closed', companion=True)
DEFAULTS['burn_fluorescence'] = dict(window=None, options=None, channels=None, monitor='Monc', errors=None,
                                     threshold=0.05, confidence=0.95)
# Experiment.dynamics hands its keywords to lss_core.dynamics.run
DEFAULTS['dynamics'] = dict(rows='mean', fit=None, mca_options=None, channels=None, monitor='Monc', errors=None,
                            dose=None, beam_mm=None, line_kw=None)
NOT_RECORDED = 'not recorded (the record holds no recipe)'
BEVINGTON = ('P. R. Bevington and D. K. Robinson, Data Reduction and Error Analysis for the Physical Sciences, '
             '3rd ed., McGraw-Hill, 2003 (least squares and its error matrix)')


def call_of(prov):
    """The recipe's call that made ``prov`` (``Provenance.recipe``'s 'calls', #961 row 2): the first whose method makes
    its reduction (``CALLS``), a dict of 'method', 'args' and 'kwargs' as JSON keeps it; None where none is
    recorded."""
    rec = getattr(prov, 'recipe', None)
    if not isinstance(rec, dict):
        return None
    want = CALLS.get(prov.reduction, ())
    for c in rec.get('calls') or ():
        if isinstance(c, dict) and c.get('method') in want:
            return c
    return None


def calls_of(prov):
    """Every call of ``prov``'s recipe whose method makes its reduction (``CALLS``), in order: ``call_of``'s first, and
    the others (a GID map's recipe, then its cut's and its rod's, each the map's call with its ``gid_cut``)."""
    rec = getattr(prov, 'recipe', None)
    if not isinstance(rec, dict):
        return ()
    want = CALLS.get(prov.reduction, ())
    return tuple(c for c in rec.get('calls') or () if isinstance(c, dict) and c.get('method') in want)


def _arg(ctx, name):
    """(recorded, value) of the recipe call's argument ``name``: as given (by position or keyword), else the method's
    default (``DEFAULTS``); (False, None) where the record holds no call."""
    c = ctx.call
    if not isinstance(c, dict):
        return False, None
    method = c.get('method')
    args, kwargs = c.get('args') or [], c.get('kwargs') or {}
    pos = POSITIONAL.get(method, ())
    if name in kwargs:
        return True, kwargs[name]
    if name in pos and pos.index(name) < len(args):
        return True, args[pos.index(name)]
    return True, DEFAULTS.get(method, {}).get(name)


def _rows(*pieces):
    """LaTeX pieces on lines of their own in the align* a step's formula is set in (the empty ones left out)."""
    return r' \\ '.join(p for p in pieces if p)


def _num(v):
    """A number as LaTeX: '%g', its exponent as a power of ten."""
    s = '%g' % float(v)
    if 'e' in s:
        m, e = s.split('e')
        return r'%s\times 10^{%d}' % (m, int(e))
    return s


def _span(xs, fmt='%.6g'):
    """The range of ``xs`` as text ('a' or 'a to b'), None for none."""
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    lo, hi = min(xs), max(xs)
    return fmt % lo if lo == hi else '%s to %s' % (fmt % lo, fmt % hi)


def _said(v):
    """A recorded argument as text."""
    if isinstance(v, (list, tuple)):
        return '(%s)' % ', '.join(_said(x) for x in v)
    if isinstance(v, float):
        return '%g' % v
    return str(v)


# the recipe's arguments each step shows among its values, where recorded
SHOWN = {('Line cuts', 'Background subtracted'): ('ignore_negative',),
         ('Line cuts', 'Sum All'): ('summed', 'sum_mode', 'reject'),
         ('Line cuts', 'Cut'): ('direction', 'range', 'axes'),
         ('GIXOS and the diffuse track', 'Mean frame of each group'): ('aveframe',),
         ('GIXOS and the diffuse track', 'Qz profile of the band'): ('band',),
         ('GIXOS and the diffuse track', 'Background and neighbours'): ('avepoint',),
         ('GIXOS and the diffuse track', 'Diffuse track'): ('band', 'direction', 'time', 'ignore_negative'),
         ('GISAXS', 'Frames summed'): ('raw_counts', 'ignore_negative'), ('GISAXS', 'q map'): ('pinhole',),
         ('GISAXS', 'Cuts'): ('direction', 'range'), ('GISAXS', 'Track'): ('direction', 'range', 'time'),
         ('Reflectivity', 'ROI boxes'): ('slit', 'bg_offset', 'direction', 'low_qz_slit'),
         ('Reflectivity', 'Patch'): ('method', 'output', 'step_error', 'foil_prior', 'between_scans', 'factors',
                                     'drops'),
         ('Reflectivity', 'R and R/R_F'): ('qc', 'qoff', 'norm_factor', 'rrf', 'rf_smear'),
         ('EXAFS', 'Beam off or slow'): ('min_monitor_cps', 'monitor'),
         ('EXAFS', 'Absorbers at the point'): ('absorbers',),
         ('EXAFS', 'μ at the point'): ('window', 'fitted', 'line_kev', 'errors'),
         ('EXAFS', 'Monitor rule'): ('monc_level', 'drift_cut', 'witness_sigma'),
         ('Fluorescence (XFNTR)', 'Monitor rule'): ('monitor_doubt',), ('Fluorescence (XFNTR)', 'Per-element fits'):
         ('elements',)}
BACKGROUND_STEPS = {('Line cuts', 'Background subtracted'),
                    ('GIXOS and the diffuse track', 'Background and neighbours'),
                    ('GIXOS and the diffuse track', 'Diffuse track'), ('GISAXS', 'Frames summed'),
                    ('GISAXS', 'Track'), ('GID', 'Background in counts')}
# GID's settings each step shows among its values, read from the recipe's params (GIDParams), where recorded
GID_SHOWN = {'Per-frame weights': ('area_correction', 'polarisation', 'angles', 'footprint', 'arm_correction',
                                   'row_min', 'row_max'),
             'Pinhole map': ('response', 'beam_levels', 'distance', 'pinhole_distance_mm', 'join_estimator',
                             'join_method', 'apply_joins', 'min_frames', 'transverse', 'qz_decimals')}


def _own_values(experiment, step, ctx):
    """((name, text), ...): the values an experiment's step used: the background's factor and frames where it takes
    them, and the recipe's arguments it reads (``SHOWN``) where recorded."""
    out = []
    if (experiment, step) in BACKGROUND_STEPS and ctx.background_factor is not None:
        out += [('f', '%g' % ctx.background_factor), ('K_B', str(len(ctx.background_rows)))]
        s = _span([r.n for r in ctx.background_rows])
        if s:
            out.append(('n^B', s))
    if (experiment, step) == ('Reflectivity', 'Absorbers out') and ctx.rows:
        by_scan = {r.scan: r.absorber_factor for r in ctx.rows}
        out.append(('A(n)', ', '.join('scan %s: %.6g' % (k, v) for k, v in sorted(by_scan.items()))))
    if (experiment, step) == ('GID', 'Frame scale') and ctx.rows:
        spans = (('s_k', _span([r.scale for r in ctx.rows])), ('n_k', _span([r.n for r in ctx.rows])))
        out += [(k, s) for k, s in spans if s]
    if (experiment, step) == ('GID', 'Cuts and rods') and ctx.calls:
        try:
            for direction, rng, fitted, fit in _gd_cut_calls(ctx):
                out.append(('cut', '%s %s' % (direction, _said(rng))))
                if fitted:
                    out.append(('fit', str(fit or 'FitOptions()')))
        except (TypeError, ValueError, KeyError, IndexError, AttributeError):
            pass
    if (experiment, step) == ('GID', 'Pinhole map'):           # #969 item 24: the distance the map was made at
        source, d_mm, d_err = _gd_recorded(ctx.results)
        if source is not None:
            said = "each frame's header" if d_mm is None else '%.6g%s mm' % (d_mm, '' if d_err is None else
                                                                             ' ± %.3g' % d_err)
            out.append(('D_p', '%s (%s)' % (said, source)))
    if experiment == 'GID' and step in GID_SHOWN and ctx.call is not None:
        try:                           # a recipe is a file a user can edit: its values never stop a derivation
            p = _gd_params(ctx)[1]
        except (TypeError, ValueError, KeyError, IndexError, AttributeError):
            p = None
        if p is not None:
            out += [(k, _said(getattr(p, k))) for k in GID_SHOWN[step]]
    out += _vortex_values(experiment, step, ctx)
    for name in SHOWN.get((experiment, step), ()):
        known, v = _arg(ctx, name)
        if known:
            out.append((name, _said(v)))
    return tuple(out)


def _vortex_values(experiment, step, ctx):
    """[(name, text), ...]: the values Fluorescence's and EXAFS's steps used, from the rows (each point's factors,
    #938) and the monitor rule's record (the points it left out, where it says them)."""
    rows, out = ctx.rows, []
    if (experiment, step) == ('EXAFS', 'Absorbers at the point') and rows:
        out += [(k, v) for k, v in (('n_s', _span([r.absorber for r in rows], '%d')),
                                    ('A_p', _span([r.absorber_factor for r in rows]))) if v]
    elif (experiment, step) == ('EXAFS', 'μ at the point') and rows:
        g = [r.gain * (r.photons if r.photons is not None else 1.0) for r in rows]
        out += [(k, v) for k, v in (('D_p', _span([r.divisor for r in rows])), ('g', _span(g)),
                                    ('ρ_p', _span([r.real_live for r in rows]))) if v]
    elif (experiment, step) == ('EXAFS', 'Scans merged') and rows:
        out.append(('scans', ', '.join(str(k) for k in sorted({r.scan for r in rows}))))
    elif (experiment, step) == ('Fluorescence (XFNTR)', 'Fit lines') and isinstance(ctx.call, dict):
        lines = ctx.call.get('lines') if isinstance(ctx.call.get('lines'), dict) else {}
        out += [(k, _said(v)) for k, v in sorted(lines.items()) if k != 'preset']
    elif (experiment, step) == ('Fluorescence (XFNTR)', 'Repeats merged') and isinstance(ctx.call, dict):
        for k, m in enumerate(ctx.call.get('merges') or ()):
            out.append(('merge %d' % (k + 1), ', '.join('%s=%s' % (a, _said(v)) for a, v in sorted(m.items()))
                        or 'the defaults'))
    elif step == 'Monitor rule' and isinstance(ctx.monitor_rule, dict):
        gone = ctx.monitor_rule.get('left_out')
        if isinstance(gone, list):
            said = ['scan %s point %s (%s)' % (x.get('scan'), x.get('point'), x.get('why')) for x in gone
                    if isinstance(x, dict)]
            out.append(('left out', ', '.join(said[:12]) + (', ...' if len(said) > 12 else '') if said else 'none'))
    return out


def _legacy(ctx):
    return ctx.model == 'legacy'


def _background_image(ctx):
    """(B's value, its variance, its monitor amplitude: '' in the legacy model) in LaTeX, as
    ``Experiment._background_image`` makes B (TwoDDetector.sumFiles of the Background frames)."""
    value = r'B_{ij} = \frac{1}{K_B}\sum_{l=1}^{K_B} \frac{N^{B}_{l,ij}}{n^{B}_{l}}'
    if _legacy(ctx):
        return value, (r'\sigma^2_{B,ij} = \frac{1}{K_B^2}\sum_{l} \Big(\frac{(\sigma^{B}_{l,ij})^2}{M_l^2} + '
                       r'\frac{(N^{B}_{l,ij})^2}{M_l^3}\Big)\big(A(n_l)\,g_l\big)^2'), ''
    return (value, r'\sigma^2_{B,ij} = \frac{1}{K_B^2}\sum_{l} \frac{(\sigma^{B}_{l,ij})^2}{(n^{B}_{l})^2}',
            r'a^{B}_{l} = \frac{u_M}{K_B\,n^{B}_{l}}\sum N^{B}_{l}')


_B_SYMBOLS = ((r'B_{ij}', "the Background frames' image: each frame over its n, their absorbers at the first "
                          "background scan's factor, averaged (Experiment._background_image)"),
              (r'K_B', 'the Background frames'),
              (r'n^{B}_{l}', "background frame l's normalisation number (the background part's rows)"),
              (r'f', 'the background factor'),
              (r'a^{B}_{l}', "background frame l's monitor amplitude on a sum of B's pixels (budget model)"))


# ---- Line cuts (Experiment.cut)
CUT_DIRECTIONS = ('Q H', 'Q V', 'Pix H', 'Pix V')     # lss_core.cuts.DIRECTIONS


def _cut_paths(ctx):
    """(recorded, summed, clipped, per-pixel) of a cut: whether the recipe is recorded, whether the frames were summed
    and a background clipped by ignore negative, and whether ``Experiment.cut`` took its per-pixel path
    (``_cut_pixels``: the legacy model, the legacy mean, a clipped background) rather than the counts form."""
    known, summed = _arg(ctx, 'summed')
    _, clip = _arg(ctx, 'ignore_negative')
    _, mode = _arg(ctx, 'sum_mode')
    clip = bool(clip) and ctx.background_factor is not None
    return known, summed, clip, _legacy(ctx) or clip or (bool(summed) and mode == 'mean')


@_math('Line cuts', 'Background subtracted')
def _lc_background(ctx):
    f = ctx.background_factor
    if f is None:
        return Math(r"R'_{k,ij} = R_{k,ij}", '', (), applied=False,
                    why='no Background frames subtracted (the record has no background part)')
    known, summed, clip, per_pixel = _cut_paths(ctx)
    bval, bvar, bamp = _background_image(ctx)
    fv = r'f = %s' % _num(f)
    amp = bamp + r',\ \text{taken at } -f' if bamp else ''
    if per_pixel:              # B off each normalised frame, pixel by pixel (normalise.subtract_background)
        value = _rows(bval, r"R'_{k,ij} = R_{k,ij} - f\,B_{ij}",
                      r"R'_{k,ij} \leftarrow \max(R'_{k,ij},\,0)" if clip else '', fv)
        error = _rows(r"\sigma'^2_{k,ij} = \sigma^2_{R,k,ij} + f^2\,\sigma^2_{B,ij}", bvar, amp)
        why = ('B taken off each normalised frame before any sum%s (%s)'
               % (', its negative pixels then set to 0 (ignore negative)' if clip else '',
                  'the legacy error model' if _legacy(ctx) else
                  'ignore negative' if clip else "the legacy mean"))
    else:                      # the counts form (Experiment._cut_counts, cuts.CountSum.result)
        one = r"R'_{k,ij} = \frac{N_{k,ij}}{n_k} - f\,B_{ij}"
        one_e = r"\sigma'^2_{k,ij} = \frac{\sigma^2_{k,ij}}{n_k^2} + f^2\,\sigma^2_{B,ij}"
        many = r"D_{ij} = \frac{\sum_k N_{k,ij}}{\sum_k n_k} - f\,B_{ij}"
        many_e = (r'\sigma^2_{D,ij} = \frac{\sum_k \sigma^2_{k,ij}}{\big(\sum_k n_k\big)^2} + f^2\,'
                  r'\frac{\sum_k n_k^2}{\big(\sum_k n_k\big)^2}\,\sigma^2_{B,ij}')
        if known and summed:
            value, error = many, many_e
        elif known:
            value, error = one, one_e
        else:
            value, error = _rows(one, r'\text{or, frames summed: }' + many), _rows(one_e, many_e)
        value = _rows(bval, value, fv)
        error = _rows(bvar, error, amp)
        why = ('factor × B off each frame (its cut off each frame\'s cut, by linearity)' if known and not summed else
               'factor × B off the frames\' sum (cuts.CountSum.result)' if known else
               'factor × B off each frame, or off the frames\' sum where they were summed (whether they were is %s;'
               ' with ignore negative, also not recorded, B comes off each normalised frame and its negative pixels'
               ' are set to 0 first)' % NOT_RECORDED)
    return Math(value, error, _B_SYMBOLS + ((r'R_{k,ij}', "frame k's normalised value, N/n, with its σ in the "
                                                          "error model"),),
                why='the record\'s background part at f = %g: %s' % (f, why))


@_math('Line cuts', 'Sum All')
def _lc_sum(ctx):
    known, summed, clip, per_pixel = _cut_paths(ctx)
    if known and not summed:
        return Math(r'R_{k,ij}\ \text{cut frame by frame}', '', (), applied=False, why='each frame cut alone '
                                                                                       '(summed=False)')
    _, mode = _arg(ctx, 'sum_mode')
    _, reject = _arg(ctx, 'reject')
    syms = ((r'K', 'the frames summed'),)
    if known and mode == 'mean':
        value = r'\bar R_{ij} = \frac{1}{K}\sum_{k=1}^{K} R_{k,ij}'
        error = r'\sigma_{\bar R,ij} = \frac{1}{K}\sqrt{\sum_k \sigma^2_{R,k,ij}}'
        why = "the old GUI's mean of the normalised frames (sum_mode='mean'; cuts.mean_frame)"
    elif per_pixel:
        value = r'R_{\Sigma,ij} = \frac{\sum_k n_k\,R_{k,ij}}{\sum_k n_k}'
        error = r'\sigma_{R_\Sigma,ij} = \frac{\sqrt{\sum_k n_k^2\,\sigma^2_{R,k,ij}}}{\sum_k n_k}'
        why = ('the normalised frames weighted by their n (cuts.sum_frames), Σ N / Σ n before a background: '
               + ('the legacy error model' if _legacy(ctx) else 'a background clipped by ignore negative'))
    else:
        value = r'R_{\Sigma,ij} = \frac{\sum_k N_{k,ij}}{\sum_k n_k}'
        error = _rows(r'\sigma_{R_\Sigma,ij} = \frac{\sqrt{\sum_k \sigma^2_{k,ij}}}{\sum_k n_k}',
                      r'a_{k,ij} = \frac{u_M\,N_{k,ij}}{\sum_{l} n_{l}}')
        syms += ((r'a_{k,ij}', "frame k's monitor amplitude on pixel (i, j) (budget model)"),)
        why = "the owner's Sum All (F91): the counts summed and divided once by Σ n (cuts.CountSum)"
    if reject:
        value += r',\qquad k \in \mathcal{K}_{ij}'
        syms += ((r'\mathcal{K}_{ij}', "the frames whose pixel (i, j) Poisson can explain from the others "
                                       "(stack.find): the sums are over them, pixel by pixel"),)
        why += '; with reject, the pixels Poisson cannot explain left out first'
    if not known:
        why = 'whether the frames were summed is %s; where they were: %s' % (NOT_RECORDED, why)
    return Math(value, error, syms, why=why)


def _axis_tex(direction, axes):
    """The x of a cut's points (cuts.frame_cut, cuts.axis_values; TwoDDetector.plotHint and plotVint): a row i or
    column j, or its angle or Q at the frame's geometry."""
    beta = r'\beta_i = \arctan\frac{(i - i_0)\,p}{D} + \arcsin(2\sin\alpha - \sin\alpha_t)'
    tth = r'2\theta_j = \Delta + \arctan\frac{(j - j_0)\,p}{D_h}'
    if direction in ('Pix V', 'Q V'):
        if axes == 'Pixels' and direction == 'Pix V':
            return r'x_i = i'
        if axes in ('Angles', 'beta'):
            return r'x_i = \beta_i\ (\mathrm{deg}),\quad ' + beta
        if axes == 'beta-alpha':
            return r'x_i = \beta_i - \alpha\ (\mathrm{deg}),\quad ' + beta
        return r'x_i = Q_{z,i} = \frac{2\pi}{\lambda}\big(\sin\beta_i + \sin\alpha_t\big),\quad ' + beta
    if axes == 'Pixels' and direction == 'Pix H':
        return r'x_j = j'
    if axes == 'Angles' and direction == 'Pix H':
        return r'x_j = 2\theta_j\ (\mathrm{deg}),\quad ' + tth
    if axes == 'Qxy':
        return (r'x_j = \mathrm{sgn}(2\theta_j)\,\frac{2\pi}{\lambda}\sqrt{\cos^2\alpha_t + \cos^2\beta - '
                r'2\cos\alpha_t\cos\beta\cos 2\theta_j},\quad ' + tth + r",\ \beta\ \text{at the band's middle row}")
    return r'x_j = \frac{4\pi}{\lambda}\sin\frac{2\theta_j}{2},\quad ' + tth


_GEOMETRY_SYMBOLS = ((r'i_0, j_0', "the direct beam's row and column"), (r'p', 'the pixel size (mm)'),
                     (r'D', 'the sample-detector distance S2D_Dist (mm)'),
                     (r'D_h', 'the distance of the horizontal angle: S2D_Dist, or the S4-detector (pinhole) distance '
                              'above Det_Th 1° on the angle and Q axes'),
                     (r'\alpha, \alpha_t', 'the incidence from Qz and the true incidence'),
                     (r'\Delta', 'Det_Th'), (r'\lambda', 'the wavelength'))


@_math('Line cuts', 'Cut')
def _lc_cut(ctx):
    known, direction = _arg(ctx, 'direction')
    _, rng = _arg(ctx, 'range')
    _, axes = _arg(ctx, 'axes')
    budget = not _legacy(ctx)
    mon = r' + \sum_{q}\Big(\sum_{y} a_{q,xy}\Big)^2' if budget else ''
    syms = ((r'R_{ij}', 'the value the cut is made of: a frame (background subtracted), or the frames summed'),)
    if budget:
        syms += ((r'a_{q,xy}', 'the monitor amplitudes of frame (or background frame) q on the band\'s pixels: '
                               'each frame\'s summed linearly over the band, then in quadrature'),)
    if not known or direction not in CUT_DIRECTIONS:
        return Math(r'I_x = \sum_{y\,\in\,[y_1,\,y_2]} R_{xy}', r'\sigma^2_{I_x} = \sum_{y} \sigma^2_{xy}' + mon,
                    syms + ((r'x, y', 'along the cut and across its band'),),
                    why='a band of pixels summed across, both ends included; the direction and the range are %s'
                        % NOT_RECORDED)
    lo, hi = (float(rng[0]), float(rng[1])) if isinstance(rng, (list, tuple)) and len(rng) == 2 else (None, None)
    vertical = direction in ('Pix V', 'Q V')
    sumover = 'j' if vertical else 'i'
    if direction.startswith('Pix'):
        ends = (r'%s_1 = %d,\ %s_2 = %d' % (sumover, int(lo), sumover, int(hi))) if lo is not None else ''
        band = r'\sum_{%s=%s_1}^{%s_2}' % (sumover, sumover, sumover)
    elif vertical:
        ends = (r'j(Q) = \operatorname{int}\Big(\big(2\arcsin\frac{Q\lambda}{4\pi} - \Delta\big)\frac{D_h}{p}\Big) + '
                r'j_0,\ Q \in [%s,\ %s]' % (_num(lo), _num(hi)))
        band = r'\sum_{j=j(Q_1)}^{j(Q_2)}'
    else:
        ends = (r'i(Q) = \operatorname{int}\Big(\tan\big(\arcsin(\tfrac{Q\lambda}{2\pi} - \sin\alpha) - '
                r'\arcsin(2\sin\alpha - \sin\alpha_t)\big)\frac{D}{p}\Big) + i_0,\ Q_z \in [%s,\ %s]'
                % (_num(lo), _num(hi)))
        band = r'\sum_{i=i(Q_1)}^{i(Q_2)}'
    idx = 'i' if vertical else 'j'
    value = _rows(r'I_{%s} = %s R_{ij}' % (idx, band), ends, _axis_tex(direction, axes))
    error = (r'\sigma^2_{I_{%s}} = %s \sigma^2_{ij}' % (idx, band)) + (
        r' + \sum_{q}\Big(%s a_{q,ij}\Big)^2' % band if budget else '')
    on = axes if axes in ('beta', 'beta-alpha', 'Qz', 'Qxy') or direction.startswith('Pix') else 'Q'
    return Math(value, error, syms + _GEOMETRY_SYMBOLS,
                why="the recipe's %r over %s, both ends included (their int, clipped to the detector), x on %r"
                    % (direction, _said(rng), on))


_SHAPES = {'gaussian': r'P(x;c,w) = \exp\!\Big(-4\ln 2\,\frac{(x-c)^2}{w^2}\Big)',
           'lorentzian': r'P(x;c,w) = \Big(1 + \frac{4\,(x-c)^2}{w^2}\Big)^{-1}',
           'pseudo-voigt': (r'P(x;c,w,\eta) = \eta\Big(1 + \frac{4\,(x-c)^2}{w^2}\Big)^{-1} + (1-\eta)\,'
                            r'\exp\!\Big(-4\ln 2\,\frac{(x-c)^2}{w^2}\Big)')}
_AREAS = {'gaussian': r'A = h\,w\sqrt{\pi/(4\ln 2)}', 'lorentzian': r'A = \pi h\,w/2',
          'pseudo-voigt': r'A = \eta\,\pi h\,w/2 + (1-\eta)\,h\,w\sqrt{\pi/(4\ln 2)}'}


def _fit_options(text):
    """(shape, background words) of a recorded ``FitOptions(...)`` text (its repr), read, never executed."""
    import re
    shape = re.search(r"shape='([^']*)'", str(text or ''))
    back = re.search(r"background='([^']*)'", str(text or ''))
    terms = re.search(r'terms=(\([^)]*\)|\[[^\]]*\])', str(text or ''))
    return ((shape.group(1) if shape else 'gaussian'),
            ('terms %s' % terms.group(1) if terms else (back.group(1) if back else 'linear')))


def peak_fit_math(shape, background, why, values='I_i'):
    """The mathematics of ``fitcore.peaks.fit_all`` (a cut's or a GID cut's peaks): weighted least squares, the errors
    from the fit's covariance, never scaled by √(χ²/ν) (#739, the owner 2026-12-18)."""
    shape = shape if shape in _SHAPES else 'gaussian'
    value = _rows(r'\hat\theta = \arg\min_{\theta}\ \chi^2(\theta),\qquad \chi^2(\theta) = \sum_{i\,\in\,w} '
                  r'\frac{\big(%s - F(x_i;\theta)\big)^2}{s_i^2}' % values,
                  r'F(x;\theta) = \sum_m h_m\,P(x;c_m,w_m) + \sum_k b_k\,u^k,\quad u = \frac{x - x_0}{x_s}',
                  _SHAPES[shape])
    error = _rows(r'\mathrm{Cov}(\hat\theta) = \big(J^{\top} S^{-2} J\big)^{-1},\quad J_{im} = \frac{\partial F(x_i;'
                  r'\hat\theta)}{\partial\theta_m},\quad S = \mathrm{diag}(s_i),\qquad \sigma_{\theta_m} = '
                  r'\sqrt{\mathrm{Cov}_{mm}}',
                  _AREAS[shape] + r',\qquad \sigma_A = |A|\sqrt{(\sigma_h/h)^2 + (\sigma_w/w)^2}')
    syms = ((r's_i', "point i's σ where it is positive, else the median of the positive ones (peaks.noise_sigma)"),
            (r'w', "the window: each peak's centre ± 3 FWHM (at least 6 points), or the window given; peaks "
                   "closer than that share one window and one background"),
            (r'h_m, c_m, w_m', 'height (at least 0), centre (inside the window) and FWHM (between half the points\' '
                               'spacing and twice the window) of peak m'),
            (r'b_k', 'the background\'s coefficients: %s' % background),
            (r'x_0, x_s', "the window's middle and half width"),
            (r'\sigma_A', "the area's error from those of h and w, their covariance left out"))
    return Math(value, error, syms, why=why, refs=(BEVINGTON,))


@_math('Line cuts', 'Peak fits')
def _lc_fits(ctx):
    c = ctx.call
    if isinstance(c, dict) and not c.get('fitted'):
        return Math(r'\text{no peak fitted}', '', (), applied=False, why='the recipe fits no peaks')
    shape, background = _fit_options(c.get('fit') if isinstance(c, dict) else None)
    how = ("weighted least squares (scipy's curve_fit with the σ absolute, started from an unweighted fit); the "
           "errors are the covariance's own, not scaled by √(χ²/ν) (#739)")
    why = ("the recipe's %s: %s" % (c.get('fit') or 'FitOptions()', how) if isinstance(c, dict) else
           'whether peaks were fitted is %s; where they were (CutResult.fit): %s' % (NOT_RECORDED, how))
    return peak_fit_math(shape, background, why)


# ---- GIXOS and the diffuse track (Experiment.gioxs, gioxs_frame, diffuse_track; lss_core.gioxs)
GX = 'GIXOS and the diffuse track'
_GX_PROFILES = ('Experiment.gioxs',)


def _gx_not(ctx, value, words):
    """The Math of a GIXOS step its reduction does not take."""
    return Math(value, '', (), applied=False, why='%s: %s' % (ctx.reduction or 'this result', words))


_QZ_ROW = (r'Q_{z,i} = \frac{2\pi}{\lambda}\Big(\sin\big(\arctan\frac{(i - i_0)\,p}{D} + '
           r'\arcsin(2\sin\alpha - \sin\alpha_t)\big) + \sin\alpha_t\Big)')


@_math(GX, 'Mean frame of each group')
def _gx_mean(ctx):
    if ctx.reduction == 'Experiment.diffuse_track':
        return _gx_not(ctx, r'R_{k,ij}', 'each frame is cut alone (no mean frame)')
    frame = ctx.reduction == 'Experiment.gioxs_frame'
    legacy = _legacy(ctx)
    value = _rows(r'\bar R_{g,ij} = \frac{1}{m_g}\sum_{k\in g} R_{k,ij}',
                  r'R_{k,ij} = \frac{N_{k,ij}}{n_k}' if not legacy else
                  r'R_{k,ij} = \frac{N_{k,ij}}{n_k}\ \text{(normalised pixel by pixel)}')
    error = r'\sigma_{\bar R,g,ij} = \frac{1}{m_g}\sqrt{\sum_{k\in g}\sigma^2_{R,k,ij}}'
    if not legacy:
        error = _rows(error + r',\qquad \sigma_{R,k,ij} = \frac{\sigma_{k,ij}}{n_k}',
                      r'a_{k,ij} = \frac{u_M\,N_{k,ij}}{m_g\,n_k}')
    syms = ((r'g', 'a group of frames: aveframe frames each, in order, the remainder last (all in one by default)'),
            (r'm_g', 'the frames in group g'))
    if not legacy:
        syms += ((r'a_{k,ij}', "frame k's monitor amplitude in the mean (budget model), kept apart from σ"),)
    if frame:
        why = 'the Raw data\'s mean frame: every frame in one group, the whole frame (gioxs.mean_frame)'
    else:
        known, avef = _arg(ctx, 'aveframe')
        why = ('%s; only the band\'s columns are read on (#935)'
               % (('aveframe = %s' % avef if avef is not None else 'all the frames in one group (aveframe None)')
                  if known else 'the groups (aveframe) are %s' % NOT_RECORDED))
    return Math(value, error, syms, why=why + ('; the legacy error model' if legacy else ''))


def _gx_band(ctx):
    """(the band's columns as LaTeX, the words): the recipe's band, or the direct beam's column ± 4 by default."""
    known, band = _arg(ctx, 'band')
    if known and isinstance(band, (list, tuple)) and len(band) == 2:
        return r'j_1 = %d,\ j_2 = %d' % (int(band[0]), int(band[1])), 'the band %s' % _said(band)
    if known:
        return r'j_{1,2} = \operatorname{int}(j_0 \mp 4)', "the direct beam's column ± 4 (band None)"
    return r'j_{1,2}\ \text{the band (by default } \operatorname{int}(j_0 \mp 4))', 'the band is %s' % NOT_RECORDED


@_math(GX, 'Qz profile of the band')
def _gx_profile(ctx):
    if ctx.reduction not in _GX_PROFILES:
        return _gx_not(ctx, r'P_{g,i}', 'no profile' + (' (the mean frame alone)' if
                                                        ctx.reduction == 'Experiment.gioxs_frame' else
                                                        ' (the track cuts each frame)'))
    ends, words = _gx_band(ctx)
    value = _rows(r'P_{g,i} = \sum_{j=j_1}^{j_2} \bar R_{g,ij},\qquad ' + ends, _QZ_ROW)
    error = r'\sigma^2_{P,g,i} = \sum_{j=j_1}^{j_2} \sigma^2_{\bar R,g,ij}'
    if not _legacy(ctx):
        error += r',\qquad A_{k,i} = \sum_{j=j_1}^{j_2} a_{k,ij}'
    return Math(value, error, ((r'i, j', 'row and column'), (r'A_{k,i}', "frame k's monitor amplitude on row i, kept "
                                                                          "apart (budget model)")) + _GEOMETRY_SYMBOLS,
                why='%s, both ends included (their int), summed on every row; every group at the first frame\'s '
                    'geometry (D the header\'s S2D_Dist)' % words)


@_math(GX, 'Background and neighbours')
def _gx_background(ctx):
    if ctx.reduction not in _GX_PROFILES:
        return _gx_not(ctx, r'y_{g,i}', 'no profile' + (' (the track takes the background off in its cut)' if
                                                        ctx.reduction == 'Experiment.diffuse_track' else ''))
    known, ave = _arg(ctx, 'avepoint')
    back = ctx.background_factor is not None
    budget = not _legacy(ctx)
    mon = (r' + \sum_{k}\Big(\frac{1}{|G|}\sum_{i\in G} A_{k,i}\Big)^2' if budget else '')
    if back:
        bval, bvar, bamp = _background_image(ctx)
        value = _rows(bval, r'P^{B}_{i} = \sum_{j=j_1}^{j_2} B_{ij},\qquad y_{g,i} = P_{g,i} - P^{B}_{i}',
                      r'\bar y_{g,G} = \frac{1}{|G|}\sum_{i\in G} y_{g,i},\qquad \bar Q_{z,G} = \frac{1}{|G|}'
                      r'\sum_{i\in G} Q_{z,i}')
        error = _rows(bvar + r',\qquad \sigma^2_{P^B,i} = \sum_{j=j_1}^{j_2} \sigma^2_{B,ij}',
                      r'\sigma^2_{\bar y,G} = \frac{1}{|G|^2}\sum_{i\in G}\big(\sigma^2_{P,g,i} + \sigma^2_{P^B,i}'
                      r'\big)' + mon + (r' + \sum_{l}\Big(\frac{1}{|G|}\sum_{i\in G} A^{B}_{l,i}\Big)^2' if budget
                                        else ''),
                      r'A^{B}_{l,i} = \frac{u_M}{K_B\,n^{B}_{l}}\sum_{j=j_1}^{j_2} N^{B}_{l,ij}' if budget else '')
        syms = _B_SYMBOLS[:3] + ((r'G', 'a group of avepoint neighbouring rows, in order, the last fewer'),
                                 (r'A^{B}_{l,i}', "background frame l's monitor amplitude on row i (budget model)"))
        why = ("the background's profile on the sample's rows and Qz, taken off row by row at factor %g (GIXOS "
               "takes it at 1), then neighbours averaged, the errors exact (#448)" % ctx.background_factor)
    else:
        value = (r'\bar y_{g,G} = \frac{1}{|G|}\sum_{i\in G} P_{g,i},\qquad \bar Q_{z,G} = \frac{1}{|G|}'
                 r'\sum_{i\in G} Q_{z,i}')
        error = r'\sigma^2_{\bar y,G} = \frac{1}{|G|^2}\sum_{i\in G}\sigma^2_{P,g,i}' + mon
        syms = ((r'G', 'a group of avepoint neighbouring rows, in order, the last fewer'),)
        why = 'no background (the record has no background part): the neighbours averaged only'
    why += '; avepoint = %s' % ave if known else '; avepoint is %s' % NOT_RECORDED
    return Math(value, error, syms, why=why)


def _track_time(known, time):
    """A track's times (Experiment._track_times): the clock's, the middle of each exposure since the first began, or
    the exposure's, the counting time accumulated; both where the axis is not recorded."""
    clock = r't_k = t^{0}_k + \tfrac{1}{2}\Delta t_k - \min_{k\prime} t^{0}_{k\prime}'
    exposure = r't_k = \sum_{k\prime < k}\Delta t_{k\prime} + \tfrac{1}{2}\Delta t_k'
    if known:
        return exposure if time == 'exposure' else clock
    return clock + r'\quad\text{or}\quad ' + exposure


@_math(GX, 'Diffuse track')
def _gx_track(ctx):
    if ctx.reduction != 'Experiment.diffuse_track':
        return _gx_not(ctx, r'y_k', 'not a track')
    known, direction = _arg(ctx, 'direction')
    _, band = _arg(ctx, 'band')
    _, time = _arg(ctx, 'time')
    _, clip = _arg(ctx, 'ignore_negative')
    f = ctx.background_factor
    budget = not _legacy(ctx)
    inner = r'\frac{N_{k,xy}}{n_k}' + (r' - f\,B_{xy}' if f is not None else '')
    value = _rows(r'y_k = \sum_{x}\sum_{y\in\mathrm{band}}\Big(%s\Big)' % inner, _track_time(known, time))
    if budget:
        error = _rows(r'\sigma^2_{y_k} = \sum_{x}\Big(\sigma^2_{I_{k,x}} - \sum_{q} a^2_{q,x}\Big) + \sum_{q}\Big('
                      r'\sum_{x} a_{q,x}\Big)^2',
                      (r'\sigma^2_{\mathrm{frame},k} = \sigma^2_{y_k} - s^2,\qquad s^2\ \text{the same of } f\,B'
                       r'\text{\ cut alone}') if f is not None else '')
    else:
        error = _rows(r'\sigma^2_{y_k} = \sum_{x} \sigma^2_{I_{k,x}}',
                      (r'\sigma^2_{\mathrm{frame},k} = \sigma^2_{y_k} - s^2') if f is not None else '')
    syms = ((r'y_k', "frame k's cut (Line cuts: that frame alone, the background off it) summed over its points"),
            (r'I_{k,x}', "the cut's point x and its error"),
            (r'a_{q,x}', "the monitor amplitudes of frame k and of each background frame on point x: each key's "
                         "summed over the points first, as they move every point together (gioxs.cut_total)"),
            (r's', "the part every frame shares, from the one background subtracted: given to none of the trend's "
                   "tests (trends.compare gets sigma_frame)"),
            (r't^{0}_k, \Delta t_k', "frame k's start (the scan's point times) and counting time (Seconds): on the "
                                      "clock, the middle of each exposure since the first began; on 'exposure', the "
                                      "counting time accumulated (Experiment._track_times; the clock falls back to "
                                      "it where it cannot be read)"))
    if known:
        where = "the recipe's %s over %s, time %r" % (direction, _said(band) if band is not None else
                                                      "the direct beam's column ± 4", time)
    else:
        where = 'the direction, band and time are %s' % NOT_RECORDED
    why = where + ('; background at f = %g' % f if f is not None else '; no background')
    if clip:
        why += "; ignore negative: the shared part is that of B before the clamp (approximate)"
    return Math(value, error, syms + (_B_SYMBOLS[:1] + _B_SYMBOLS[3:4] if f is not None else ()), why=why)


# ---- GISAXS (Experiment.gisaxs_frame, gisaxs, gisaxs_cut, gisaxs_track; lss_core.gisaxs)
GS = 'GISAXS'
_GS_MAPS = ('Experiment.gisaxs', 'Experiment.gisaxs_track')


def _gs_raw(ctx):
    """Whether the frames were taken as read (the raw-counts preference): every row with no divisor, or the
    recipe's raw_counts."""
    known, raw = _arg(ctx, 'raw_counts')
    return bool(raw) if known else (bool(ctx.rows) and all(r.divisor is None for r in ctx.rows))


@_math(GS, 'Frames summed')
def _gs_frames(ctx):
    track = ctx.reduction == 'Experiment.gisaxs_track'
    one = track or len(ctx.rows) == 1
    f = ctx.background_factor
    if _gs_raw(ctx):
        return Math(r'D_{ij} = \frac{1}{K}\sum_{k=1}^{K} N_{k,ij}', r'\sigma_{D,ij} = \frac{1}{K}\sqrt{\sum_k '
                                                                    r'\sigma^2_{k,ij}}',
                    ((r'K', 'the frames'),), why='the raw counts (a preference): the frames as read, before the '
                                                 'divisor, their mean where several (cuts.mean_frame); no background')
    _, clip = _arg(ctx, 'ignore_negative')
    clip = bool(clip) and f is not None
    back = r' - f\,B_{ij}' if f is not None else ''
    if _legacy(ctx) or clip:        # each frame normalised pixel by pixel (Experiment._frame_normalised)
        value = _rows(r"R'_{k,ij} = R_{k,ij}" + back + (r",\qquad R'_{k,ij} \leftarrow \max(R'_{k,ij},\,0)"
                                                        if clip else ''),
                      '' if one else r"D_{ij} = \frac{\sum_k n_k\,R'_{k,ij}}{\sum_k n_k}")
        error = _rows(r"\sigma'^2_{k,ij} = \sigma^2_{R,k,ij}" + (r' + f^2\,\sigma^2_{B,ij}' if f is not None else ''),
                      '' if one else r"\sigma_{D,ij} = \frac{\sqrt{\sum_k n_k^2\,\sigma'^2_{k,ij}}}{\sum_k n_k}")
        why = ('each frame normalised pixel by pixel (%s)%s' % ('the legacy error model' if _legacy(ctx) else
                                                               'ignore negative', '' if one else
                                                               ', then weighted by its n (cuts.sum_frames)'))
    elif one:
        value = r'D_{k,ij} = \frac{N_{k,ij}}{n_k}' + back
        error = r'\sigma^2_{D,k,ij} = \frac{\sigma^2_{k,ij}}{n_k^2}' + (r' + f^2\,\sigma^2_{B,ij}' if f is not None
                                                                        else '')
        why = ("each frame alone (a track's map is of one frame)" if track else 'one frame, divided as it is')
    else:
        value = r'D_{ij} = \frac{\sum_k N_{k,ij}}{\sum_k n_k}' + back
        error = (r'\sigma^2_{D,ij} = \frac{\sum_k \sigma^2_{k,ij}}{\big(\sum_k n_k\big)^2}' +
                 (r' + f^2\,\frac{\sum_k n_k^2}{\big(\sum_k n_k\big)^2}\,\sigma^2_{B,ij}' if f is not None else ''))
        why = "the window's Sum All: the counts summed and divided once by Σ n (cuts.CountSum, #935)"
    syms = ((r'D_{ij}', 'the frame the map is made of'),)
    if f is not None:
        bval, bvar, _ = _background_image(ctx)
        value, error = _rows(bval, value), _rows(bvar, error)
        syms += _B_SYMBOLS[:4]
        why += '; the background at f = %g' % f
    return Math(value, error, syms, why=why + '; no monitor term: the map carries the counting part only')


_GS_PIXEL = _rows(r'\beta_i = \arctan\frac{(i - i_0)\,p}{D} + \arcsin(2\sin\alpha - \sin\alpha_t),\qquad '
                  r'2\theta_j = \Delta + \arctan\frac{(j - j_0)\,p}{D_h}',
                  r'Q_{xy,ij} = \frac{2\pi}{\lambda}\sqrt{\max\big(0,\ \cos^2\alpha_t + \cos^2\beta_i - 2\cos\alpha_t'
                  r'\cos\beta_i\cos 2\theta_j\big)},\qquad Q_{z,i} = \frac{2\pi}{\lambda}\big(\sin\alpha_t + '
                  r'\sin\beta_i\big)')


@_math(GS, 'q map')
def _gs_map(ctx):
    if ctx.reduction not in _GS_MAPS:
        return Math(r'M_c', '', (), applied=False, why='%s: the frame alone, not regridded' % (ctx.reduction or
                                                                                              'this result'))
    value = _rows(_GS_PIXEL,
                  r"M_c = \sum_{p} W_{cp}\,D_p\ \ (c\ \text{inside the pixels' hull}),\qquad M_c = 10^{-10}\ "
                  r'\text{outside}',
                  r'Q_{xy}\ \text{bins: } n_{xy} = \max\Big(2,\ \operatorname{int}\frac{N_{\mathrm{col}}\,'
                  r'(\max Q_{xy} - \min Q_{xy})}{|Q_{xy,0,N_{\mathrm{col}}-1} - Q_{xy,0,0}|}\Big)\ \text{from } '
                  r"\min\ \text{to}\ \max,\qquad Q_z\ \text{bins: the rows' } Q_{z,i}")
    error = r'\sigma_{M,c} = \sum_{p} W_{cp}\,\sigma_p'
    return Math(value, error,
                ((r'W_{cp}', "the linear regridding: the barycentric coordinates of cell c in the Delaunay triangle of "
                             "the pixels' (Qxy, Qz) that holds it, three per cell, summing to 1 (scipy's griddata; "
                             "GISAXSMap.W)"),
                 (r'D_p', "pixel p of the frame; the pixels whose value or σ is not finite are left out of the "
                          "triangulation (#840)"),
                 (r'\sigma_{M,c}', "the map's own σ: the pixels' σ regridded as the values are (the window's), not "
                                   "the variance of M_c, which the cuts take exactly")) + _GEOMETRY_SYMBOLS,
                why=('each frame\'s own map, at its own geometry' if ctx.reduction == 'Experiment.gisaxs_track' else
                     "the first frame's geometry") + '; D_h the S4-S5 pinhole distance above Det_Th 1° with the '
                                                    'pinhole box, else D')


@_math(GS, 'Cuts')
def _gs_cuts(ctx):
    if ctx.reduction not in _GS_MAPS:
        return Math(r'I_x', '', (), applied=False, why='%s: no map, no cut' % (ctx.reduction or 'this result'))
    known, method = ctx.call is not None, (ctx.call or {}).get('method')
    if known and method == 'gisaxs':
        return Math(r'I_x', '', (), applied=False, why='the map alone (the recipe cuts nothing)')
    _, direction = _arg(ctx, 'direction')
    _, rng = _arg(ctx, 'range')
    if not (isinstance(rng, (list, tuple)) and len(rng) == 2):
        direction = None
    if direction == 'H':
        band = r'c \in \mathrm{band}_x = \{(Q_{z,i}, Q_{xy,x}) : %s \le Q_{z,i} \le %s\}' % (_num(rng[0]),
                                                                                             _num(rng[1]))
        words = "a qy cut: along Qxy, the band the Qz rows in %s" % _said(rng)
    elif direction == 'V':
        band = r'c \in \mathrm{band}_x = \{(Q_{z,x}, Q_{xy,b}) : %s \le Q_{xy,b} \le %s\}' % (_num(rng[0]),
                                                                                              _num(rng[1]))
        words = "a qz cut: along Qz, the band the Qxy bins in %s" % _said(rng)
    else:
        band = r'c \in \mathrm{band}_x'
        words = 'the direction and the band are %s' % NOT_RECORDED
    value = _rows(r'I_x = \sum_{c\,\in\,\mathrm{band}_x} M_c', band)
    error = r'\sigma^2_{I_x} = \sum_{p} a_{xp}^2\,\sigma_p^2,\qquad a_{xp} = \sum_{c\,\in\,\mathrm{band}_x} W_{cp}'
    return Math(value, error, ((r'a_{xp}', "pixel p's weight in point x: the cells of a band share pixels, so the "
                                          "error is exact through W, not the cells' σ in quadrature"),
                               (r'M_c', 'the map\'s cells, those outside the data adding 1e-10 each and nothing to '
                                        'the error')),
                why=words + ', every bin of it, both ends included')


@_math(GS, 'Track')
def _gs_track(ctx):
    if ctx.reduction != 'Experiment.gisaxs_track':
        return Math(r'y_k', '', (), applied=False, why='%s: not a track' % (ctx.reduction or 'this result'))
    f = ctx.background_factor
    known, time = _arg(ctx, 'time')
    value = _rows(r'y_k = \sum_{x} I_{k,x},\qquad \bar x_k = \frac{\sum_x x\,I_{k,x}}{y_k}\ \ (y_k > 0)',
                  _track_time(known, time))
    error = _rows(r'\sigma^2_{y_k} = \sum_{p}\Big(\sum_x a_{xp}\Big)^2\sigma_p^2,\qquad \sigma^2_{\bar x_k} = '
                  r'\sum_{p}\Big(\sum_x a_{xp}\,\frac{x - \bar x_k}{y_k}\Big)^2\sigma_p^2',
                  (r's_k^2 = \sum_{p}\Big(\sum_x a_{xp}\Big)^2 f^2\sigma^2_{B,p},\qquad \sigma^2_{\mathrm{frame},k} = '
                   r'\sigma^2_{y_k} - s_k^2') if f is not None else '')
    return Math(value, error, ((r'\bar x_k', "the band's intensity-weighted centroid along the cut's axis, NaN "
                                             "where y_k is not above 0; its error by the delta method"),
                               (r's_k', "the background's part of the error, common to the frames where they share "
                                        "a geometry (trends.compare gets sigma_frame)"),
                               (r't^{0}_k, \Delta t_k', "frame k's start and counting time, as the diffuse track's")),
                why=('time %r' % time if known else 'the time axis is %s' % NOT_RECORDED) +
                    ('; background at f = %g' % f if f is not None else '; no background'))


# ---- Reflectivity (Experiment.reflectivity; lss_core.reflectivity, patching, covariance_export)
RF = 'Reflectivity'
ALS_NIELSEN = ('J. Als-Nielsen and D. McMorrow, Elements of Modern X-ray Physics, 2nd ed., Wiley, 2011, ch. 3 '
               '(the Fresnel reflectivity of a sharp interface)')


def _terms_words(ctx):
    """The budget model's counting scale, excess fraction and low-background count as recorded, or their names."""
    t = ctx.error_terms if isinstance(ctx.error_terms, dict) else None
    if t and t.get('mode') == 'budget':
        return 's = %g, X = %g, b_0 = %g (the recorded error model)' % (
            t.get('counting_scale', 1.0), t.get('excess_fraction', 0.0), t.get('low_background', 3.5))
    return ("s, X and b_0 the error model's counting scale, excess fraction and low-background count (not recorded "
            "here; the default model's are 1.08, 0.00135 and 3.5)")


@_math(RF, 'ROI boxes')
def _rf_boxes(ctx):
    known, slit = _arg(ctx, 'slit')
    _, theta = _arg(ctx, 'bg_offset')
    _, direction = _arg(ctx, 'direction')
    if not (isinstance(slit, (list, tuple)) and len(slit) == 2):
        slit = None
    sizes = (r',\qquad s_x = %d,\ s_y = %d' % (int(slit[0]), int(slit[1]))) if slit else ''
    if direction == 'V':
        beside = (r'\square_{1,2}:\ \text{the same box at rows } i_c \pm \Delta,\quad \Delta = \frac{\pi}{180}\,'
                  r'\theta_{\mathrm{bg}}\,\frac{D}{p}\,\frac{s_y - 2}{s_y}\ \text{(as int)}')
    else:
        beside = (r'\square_{1,2}:\ \text{the same box at columns } j_c \mp \Delta,\quad \Delta = \frac{\pi}{180}\,'
                  r'\theta_{\mathrm{bg}}\,\frac{D}{p}\,\frac{s_x - 2}{s_x}\ \text{(as int)}')
    value = _rows(r'r_k = \frac{S_k - \tfrac{1}{2}\big(B_{1,k} + B_{2,k}\big)}{M_k},\qquad S_k = f_S\sum_{(i,j)'
                  r'\in\square_S} N_{k,ij},\quad B_{1,2,k} = f_B\sum_{(i,j)\in\square_{1,2}} N_{k,ij}',
                  r'\square_S = [i_c - h_y,\ i_c + h_y]\times[j_c - h_x,\ j_c + h_x],\quad h = \Big\lfloor\frac{s - 1}'
                  r'{2}\Big\rfloor' + sizes, beside)
    if _legacy(ctx):
        error = (r'\sigma^2_{r,k} = \sigma^2_S + \tfrac{1}{4}\big(\sigma^2_{B_1} + \sigma^2_{B_2}\big),\qquad '
                 r'\sigma^2_{\square} = \frac{f^2}{M_k^2}\sum_{\square}\Big(\sigma^2_{k,ij} + '
                 r'\frac{N^2_{k,ij}}{M_k}\Big)')
        terms = 'the legacy error model: the monitor\'s Poisson term on each pixel'
    else:
        error = _rows(r'\sigma^2_{r,k} = s^2\Big(c_S^2 + \tfrac{1}{4}\big(c_{B_1}^2 + c_{B_2}^2\big)\Big) + '
                      r'\big(u_M\,r_k\big)^2 + \big(X\,r_k\big)^2',
                      r'c^2_{\square} = \frac{f^2}{M_k^2}\sum_{\square}\sigma^2_{k,ij}\ \ \big(+\,(\kappa f)^2\ '
                      r'\text{each where the background boxes hold fewer than } b_0 \text{ counts each on average}'
                      r'\big)')
        terms = _terms_words(ctx)
    syms = ((r'(i_c, j_c)', "the spot: the intensity-weighted centre of the 5 × 5 box about the brightest pixel "
                            "within ± 3 of the beam pixel (the header's, x mirrored), rounded (TwoDDetector."
                            "peakLocate); on the 1M the spot is followed frame by frame (reflectivity.SpotTrack)"),
            (r's_x, s_y', 'the slit across and along the reflection (pixels); the first frame of each scan (or every '
                          'one with low_qz_slit) at 0.02 < Qz < 0.03 takes a height of 5'),
            (r'f_S, f_B', 'n / m, a box\'s pixels over those summed: camserver\'s −2 and the module edge never summed, '
                          'the edge ramp kept out of the background boxes (#391); 1 where none is left out'),
            (r'\theta_{\mathrm{bg}}', 'the background offset (degrees), at the sample-detector distance D'),
            (r'\kappa', "one count in the frame's units (TwoDDetector.countScale)"))
    words = ("the recipe's slit %s, background %s° %s" % (_said(slit), _said(theta), 'beside the spot'
                                                          if direction != 'V' else 'above and below')
             if known else 'the slit, the offset and the direction are %s (defaults: (21, 11), 0.5°, beside)'
             % NOT_RECORDED)
    used = len(ctx.rows) - len(ctx.left_out)
    left = ('; %d of %d frames used (the others left out: %s)' % (used, len(ctx.rows), ', '.join(sorted(
        {str(w).split(' (')[0] for _s, _p, w in ctx.left_out}))) if ctx.left_out else '')
    return Math(value, error, syms, why='%s; %s%s' % (words, terms, left))


@_math(RF, 'Absorbers out')
def _rf_absorbers(ctx):
    if not ctx.pre.absorbers:
        return Math(r'r_k \leftarrow r_k', '', (), applied=False,
                    why='the absorbers kept in (the absorbers badge): R and R/R_F are the same either way (I57)')
    value = _rows(r'r_k \leftarrow A(n_s)\,r_k,\qquad \sigma_{r,k} \leftarrow A(n_s)\,\sigma_{r,k},\qquad A(n_s) = '
                  r'\frac{1}{T(n_s, E)}',
                  r'\rho_j \leftarrow \rho_j\,\frac{A(n_a)}{A(n_b)}\ \ \text{(the step of the foils at join } j'
                  r'\text{, in the new units of the rows: 1 for the calibrated foils)}')
    foils = ('the calibrated foils where they are known at the energy, else 50 µm Al per unit'
             if ctx.pre.calibrated_foils else '50 µm Al per unit')
    return Math(value, '', ((r'n_s', "the scan's absorber setting (#A; 0 where missing)"),
                            (r'T(n, E)', "the absorbers' transmission at the scan's energy (#W): %s" % foils),
                            (r'\rho_j', "the foils' step between the two scans of join j (the prior of the patch)")),
                why="each scan's own model (absfac is not read here); a factor not known at the energy: kept in, "
                    "and the notes say so")


def _patch_options(ctx):
    """The patch's options as the recipe records them (the method, the output, the step errors, the foil prior, the
    between-scan term, typed factors), each at the method's default where not given."""
    known = ctx.call is not None
    get = {k: _arg(ctx, k)[1] for k in ('method', 'output', 'step_error', 'foil_prior', 'between_scans', 'factors',
                                        'drops')}
    method = get['method'] or 'joint'
    output = 'averaged' if method == 'legacy' or get['factors'] else (get['output'] or 'stitched')
    return known, method, output, get


@_math(RF, 'Patch')
def _rf_patch(ctx):
    known, method, output, opt = _patch_options(ctx)
    if known and method == 'legacy':
        return Math(_rows(r'\hat f_j = \text{the ratio of scan } b \text{ (interpolated at the overlap points of the '
                          r'curve) to the curve so far}',
                          r'\text{scan } b \times \hat f_j \text{ merged into the curve, the overlap averaged,}'
                          r'\text{ the error of the factor folded into its points}'), '',
                    ((r'b', 'the scan being joined'),),
                    why="the legacy patch (method='legacy', the window's files before 2026-11-22: "
                        "stitching.fitted_factor and stitching.join); no closed form is written here")
    fit = _rows(r'\hat\theta_j = \arg\max_{\theta}\ \ell_j(\theta),\qquad \ell_j = \sum_{i\in w_j}\frac{y_i\ln\mu_i - '
                r'\mu_i}{\kappa_i},\qquad \kappa_i = \frac{\sigma_i^2}{\max(|y_i|,\,\sigma_i)}',
                r'\mu_i = R_F(q_i)\,\exp\Big(\sum_{k=0}^{m} c_k u_i^k - \delta_j\,[i \in b]\Big),\qquad u = \frac{q - '
                r'\bar q}{\Delta q},\qquad \theta = (c_0,\dots,c_m,\delta_j)')
    prior = opt['foil_prior'] if known else True
    chain = _rows(r'\delta^{\mathrm{post}} = \big(C^{-1} + P^{-1}\big)^{-1}\big(C^{-1}\hat\delta + P^{-1}\delta_0\big)'
                  r'\ \ \text{(the joins where the prior is used)},\qquad \phi_m = \sum_{j<m}\delta^{\mathrm{post}}_j'
                  if prior else r'\phi_m = \sum_{j<m}\hat\delta_j')
    if output == 'averaged':
        out = (r'\text{scan } b \times e^{\hat\delta_j} \text{ merged into the curve so far, the overlap averaged, the '
               r'error of the factor folded into its points}')
    elif output == 'points':
        out = r'y_i = r_i\,e^{\phi_{m(i)}}\ \ \text{(every point kept)}'
    else:
        out = (r'y_i = r_i\,e^{\phi_{m(i)}},\qquad \bar y = \frac{\sum w\,y}{\sum w},\ w = \sigma_{\mathrm{meas}}^{-2}'
               r'\ \text{at coincident } Q_z')
    value = _rows(fit, chain, out)
    boot = (opt['step_error'] or 'bootstrap') == 'bootstrap' if known else None
    inflate = r'\max\Big(1,\ \sqrt{\chi^2_j/\nu_j}\Big)'
    by_boot = (r'\sigma_{\delta_j} = \mathrm{SD}\big(\hat\delta^{*}_j\big)\,' + inflate +
               r'\ \ \text{(the guard over parametric draws)}')
    by_fit = r'\sigma_{\delta_j} = \sqrt{\big[(J^{\top} V^{-1} J)^{-1}\big]_{\delta\delta}}\,' + inflate
    err = by_boot if boot else by_fit if known else by_boot + r'\quad\text{or}\quad ' + by_fit
    error = _rows(r'\chi^2_j = \sum_{i\in w_j}\frac{(y_i - \mu_i)^2}{\kappa_i\,\mu_i},\qquad V = \mathrm{diag}(\kappa_i'
                  r'\mu_i),\qquad ' + err,
                  r'C_{jj} = \sigma^2_{\delta_j} + X_j^2,\qquad \Sigma_\phi = L\,C^{\mathrm{post}}L^{\top}',
                  '' if output == 'averaged' else
                  r'\sigma_i^2 = \sigma^2_{\mathrm{meas},i} + y_i^2\,\big(W\Sigma_\phi W^{\top}\big)_{ii},\qquad '
                  r'\sigma_{\mathrm{meas},i} = \sigma_i\,e^{\phi_{m(i)}}')
    syms = ((r'w_j', "join j's window: the overlap [min q_b, max q_a] and n_ext points either side; the guard tries "
                     "2, 1 and 0 points either side, the order m rising from 4 (from 2 on the overlap alone), and "
                     "keeps the first fit with p(χ²) ≥ 0.7, else the best"),
            (r'y_i, \sigma_i', 'the rows (r, σ) of the two scans in the window, scan b the one being joined'),
            (r'R_F', "the Fresnel curve at patching's Qc (0.0217) and no Qoff, whatever the reduction's"),
            (r'\ell_j', "the quasi-Poisson log-likelihood: its score Σ J (y − μ)/(κμ) = 0 is solved by Gauss-Newton "
                        "from the weighted least squares in ln y"),
            (r'\hat\delta^{*}_j', 'the guard refitted on draws from its own curve with the variance law κμ '
                                  '(patching.bootstrap_step_error)'),
            (r'\delta_0, P', "the foils' steps and their covariance (shared foils correlate them), used at a join "
                             "where Monc/Monp moves less than 3 % and |z| ≤ 3, marginalised elsewhere"),
            (r'X_j', 'the between-scan step term (patching.between_scan_term; 0 where off)'),
            (r'L, W', "L: ones on and below the diagonal; W: each point's weight on the scans' log scales (one-hot, "
                      "split where coincident points are averaged)"))
    why = ("the joint fit (method 'joint'), output %r, step errors %s, foil prior %s, between-scan term %s; the "
           "fit's error is inflated by √(χ²/ν) where that is above 1 (patching's inflate-only rule)"
           % (output, boot and "'bootstrap'" or "'sandwich'", 'on' if prior else 'off',
              'on' if opt['between_scans'] is None or opt['between_scans'] else 'off')
           if known else "the default joint fit, stitched, with the foil prior and the between-scan term; the "
                         "options are %s" % NOT_RECORDED)
    if known and opt['factors']:
        why += '; typed join factors used as given (the averaged chain)'
    return Math(value, error, syms, why=why, refs=(BEVINGTON,))


@_math(RF, 'R and R/R_F')
def _rf_finish(ctx):
    known, qc = _arg(ctx, 'qc')
    _, qoff = _arg(ctx, 'qoff')
    _, nf = _arg(ctx, 'norm_factor')
    _, rrf = _arg(ctx, 'rrf')
    _, smear = _arg(ctx, 'rf_smear')
    nfac = r'\,N_f' if (not known or nf is not None) else ''
    norm = (r'R_i = \frac{y_i}{\nu%s},\qquad \nu = \max_{Q_{z,i} < Q_c} y_i\ \ (\text{where the first point of the '
            r'curve lies below } Q_c,\ \text{else } 1)' % nfac)
    fres = (r'\Big(\frac{R}{R_F}\Big)_i = \frac{R_i}{R_F(Q_{z,i} + Q_{\mathrm{off}})},\qquad R_F(q) = \Big(\frac{q - '
            r'\sqrt{q^2 - Q_c^2}}{q + \sqrt{q^2 - Q_c^2}}\Big)^2\ (q \ge Q_c),\quad 1\ (q < Q_c)')
    if known:
        fres += r',\qquad Q_c = %s,\ Q_{\mathrm{off}} = %s' % (_num(qc), _num(qoff))
    made = rrf or not known
    value = _rows(norm, fres if made else '')
    error = _rows(r'\sigma_{R,i} = \frac{\sigma_i}{\nu%s}' % nfac,
                  r'\sigma_{R/R_F,i} = \frac{\sigma_{R,i}}{R_F(Q_{z,i} + Q_{\mathrm{off}})}' if made else '')
    why = ("R sorted by Qz, on its raw Qz; R/R_F in the patch's order at Qz + Qoff (I55); ν's own error is not "
           "carried (a free overall scale: its relative error is in the covariance sidecar)")
    if known and nf is not None:
        why += '; the typed norm factor N_f = %g' % nf
    if known and not rrf:
        why += '; no R/R_F (rrf=False)'
    if smear:
        why += '; R_F smeared by the Qz resolution, with absorption (fresnel.rf_of): the formula above is the sharp one'
    if not known:
        why += '; Qc, Qoff and the norm factor are %s' % NOT_RECORDED
    return Math(value, error, ((r'y_i, \sigma_i', 'the patched curve and its error column'),
                               (r'N_f', 'a typed norm factor (1 where none)')),
                why=why, refs=(ALS_NIELSEN,) if made else ())


# ---- GID (Experiment.gid; lss_core.gid, lss_core.pinhole)
GD = 'GID'
COWAN = ('G. Cowan, Statistical Data Analysis, Oxford University Press, 1998, ch. 6 (the method of maximum '
         'likelihood: a Poisson rate shared by cells, and an estimator\'s variance from the curvature)')


def _gd_params(ctx):
    """(recorded, GIDParams) the map was made with: the recipe's ``params`` read, never executed (a GIDParams' text
    through lss_core.live.value; a dict of settings on the defaults, as Experiment.gid takes one), GIDParams' defaults
    where the call gives none; (False, the defaults) where the record holds no recipe."""
    from .gid import GIDParams
    known, p = _arg(ctx, 'params')
    if not known or p is None:
        return known, GIDParams()
    if isinstance(p, dict):
        return True, GIDParams(**p)
    from .live import value
    got = value(p)
    if not isinstance(got, GIDParams):
        raise ValueError('params %r is not a GIDParams' % (p,))
    return True, got


def _gd_legacy(ctx, value, words):
    """The Math of a pinhole step when the map is the legacy (slit) patch (GIDParams.pinhole False)."""
    return Math(value, '', (), applied=False, why='the legacy (slit) patch (pinhole False, gid.legacy_patch): %s'
                                                  % words)


_GD_FRAME_SYMBOLS = ((r'N_{k,ij}', "frame k's counts at row i, column j as read (the flat field applied; camserver's "
                                   "masked pixels −2)"),
                     (r'M_k', "frame k's divisor (the record's rows)"),
                     (r'n_k', "frame k's normalisation number, the record's n = M / s"))


@_math(GD, 'Frame scale')
def _gd_scale(ctx):
    pre = ctx.pre
    if pre.by == 'photons':
        s = r's_k = A(n_k)\,\pi_k' if pre.absorbers else r's_k = \pi_k'
        why = ("per incident photon ('photons'): %s × Monc's counts per incident photon, its gain in it, Monc's dark "
               "rate %s" % ('A(n)' if pre.absorbers else 'the absorbers kept in (A = 1)',
                            'subtracted at the scan\'s rate (photons_dark)' if pre.photons_dark else
                            'not subtracted'))
    elif pre.absorbers:
        s = r's_k = A(n_k)\,g_k' if pre.gain else r's_k = A(n_k)'
        why = "the absorbers out ('absorbers')" + (", with the divisor's gain" if pre.gain else ', no gain')
    else:
        s = r's_k = g_k' if pre.gain else r's_k = 1'
        why = ("per monitor count ('monitor'), the absorbers kept in" +
               (", with the divisor's gain" if pre.gain else ', as collected (no gain)'))
    value = _rows(s, r'R_{k,ij} = \frac{N_{k,ij}}{M_k}\,s_k = \frac{N_{k,ij}}{n_k},\qquad n_k = \frac{M_k}{s_k}')
    syms = _GD_FRAME_SYMBOLS + (
        (r's_k', "what frame k over its divisor is multiplied by (gid.frame_scale; the record's rows: A(n) × gain "
                 "× per photon)"),
        (r'g_k', "the divisor's gain S_ref/S (GIDParams.gain, Experiment._scan_gain)"),
        (r'A(n_k)', "the absorbers' factor 1/T(n, E) at the frame's setting and energy (absorbers.model_for, the "
                    "calibrated foils as preferred)"),
        (r'\pi_k', "Monc's counts per incident photon at the scan's energy (flux.photon_factor)"))
    return Math(value, '', syms, why=why + "; the map's counts are not divided: n_k enters the weights (Per-frame "
                                           "weights), so the map's σ stays in counts")


_GD_B_SYMBOLS = ((r'\tilde N_{k,ij}, V_{k,ij}', 'the counts the map bins and their variance'),
                 (r'\kappa_k', "frame k's raw counts per unit of B, the factor included: f M_k / (A'(n_k) g'_k), its "
                               "divisor, absorber factor and gain as the reduction's PreReduction gives them "
                               "(normalise.counts_per_unit)"))


@_math(GD, 'Background in counts')
def _gd_background(ctx):
    known, p = _gd_params(ctx)
    if known and not p.pinhole:
        return _gd_legacy(ctx, r'\tilde N_{k,ij} = N_{k,ij} - \kappa_k B_{ij}',
                          'gid.net_frame takes κB off the counts in the same way')
    f = ctx.background_factor
    if f is None:
        value = r'\tilde N_{k,ij} = \max(N_{k,ij},\,0),\qquad V_{k,ij} = \tilde N_{k,ij}'
        return Math(value, '', _GD_FRAME_SYMBOLS[:1] + _GD_B_SYMBOLS[:1],
                    why="no Background frames (the record has no background part): the counts as read, a masked "
                        "pixel (< 0) counting nothing; their variance the counts themselves (Poisson), not the chain's "
                        "pixel errors (pinhole.frame_counts)")
    bval, bvar, _ = _background_image(ctx)
    value = _rows(bval, r'\tilde N_{k,ij} = N_{k,ij} - \kappa_k B_{ij},\qquad V_{k,ij} = N_{k,ij} + \kappa_k^2\,'
                        r'\sigma^2_{B,ij}\qquad (N_{k,ij} \ge 0;\ \ \tilde N_{k,ij} = V_{k,ij} = 0\ \text{where } '
                        r'N_{k,ij} < 0)',
                  r"\kappa_k = f\,\frac{M_k}{A'(n_k)\,g'_k},\qquad f = %s" % _num(f))
    return Math(value, bvar, _GD_FRAME_SYMBOLS[:2] + _GD_B_SYMBOLS + _B_SYMBOLS[:4],
                why="the record's background part at f = %g: κB taken off each frame's counts, not clipped at 0 (a "
                    "cell with no signal averages to zero), its variance N + κ²σ_B² on the pixels counted (#466, "
                    "pinhole.frame_counts); the response is fitted to the counts as measured, N (#467), and the "
                    "distance calibrated on the frames without the background" % f)


_GD_ANGLES = _rows(
    r'w_x = -(j - c_0)\,p,\quad w_y = (i - r_0)\,p,\quad D_v = D_s + g_{l3}\Big(\frac{1}{\cos\beta_0} - 1\Big),\quad '
    r'\beta_0 = \arcsin(2\sin\alpha - \sin\alpha_t)',
    r"w_y \leftarrow w_y - (D_v - D'_p)\,\frac{w_x\sin\beta_0\cos\delta_k + w_y\sin\delta_k}{D_v\sin\delta_k - w_x"
    r"\cos\beta_0\cos\delta_k},\qquad D'_p = D_p\ \ (|\delta_k| > 1^{\circ},\ D_p > 0;\ \text{else } D_v)",
    r"u = w_x,\quad v = D'_p\cos\beta_0 - w_y\sin\beta_0,\quad w = D'_p\sin\beta_0 + w_y\cos\beta_0,\qquad "
    r"2\theta_{k,ij} = \delta_k - \operatorname{atan2}(u, v),\quad \beta_{k,ij} = \operatorname{atan2}\big(w,\ "
    r"\sqrt{u^2 + v^2}\big)")
_GD_GEOMETRY = ((r'\delta_k', "frame k's Det_Th"), (r'c_0, r_0', "the direct beam's column and row"),
                (r'p', 'the pixel size (%g mm)' % PIXEL_MM),
                (r'D_p', 'the S4–detector distance the map is made at (Pinhole map)'),
                (r'D_s, g_{l3}', "the sample–detector distance (#B1 3rd number) and the arm's g_l3 (#G0 8th; 0 "
                                 "without the arm correction)"),
                (r'\alpha, \alpha_t', 'the incidence from Qz and the true incidence'))


@_math(GD, 'Per-frame weights')
def _gd_weights(ctx):
    known, p = _gd_params(ctx)
    if known and not p.pinhole:
        return _gd_legacy(ctx, r'W_{k}', "its profiles are normalised frame by frame (monitor, footprint "
                                         "(cal_area) and polarisation) with no weights")
    phys = p.response.startswith('physical')
    area = p.area_correction and not phys
    pol = p.polarisation
    exact = p.angles != 'per_axis'
    value = _rows(
        r'W_{k,ij} = n_k\,%s%s,\qquad i_{\min} \le i \le i_{\max},\ \ j \in J_k'
        % (r'A_k(2\theta^{c}_{k,j})' if area else '', r'\,P(2\theta_{k,ij},\,\beta_{k,ij})' if pol else ''),
        r'2\theta^{c}_{k,j} = \delta_k + \arctan\frac{(j - c_0)\,p}{D_p}',
        (r'A_k(\theta) = \frac{\big|F_k \cap S(|\theta|)\big|}{|F_k|},\qquad F_k = \Big[-\frac{S_{1v}}{2\sin\alpha_t},'
         r'\ \frac{S_{1v}}{2\sin\alpha_t}\Big]\times\Big[-\frac{S_{1h}}{2},\ \frac{S_{1h}}{2}\Big]' if area else ''),
        (r'S(\theta) = \big\{(x, y):\ y\cos(\theta - \phi) - x\sin(\theta - \phi) \ge -d,\ \ x\sin(\theta + \phi) - '
         r'y\cos(\theta + \phi) \ge -d\big\},\quad \phi = \arcsin\frac{(S_{4h} + p)/2}{\Lambda},\quad d = \frac{S_{4h}'
         r'\,D_s + p\,(D_s - D_p)}{2\Lambda},\quad \Lambda = \sqrt{\tfrac{1}{4}(S_{4h} + p)^2 + D_p^2}' if area
         else ''),
        r'P(2\theta, \beta) = 1 - (\sin 2\theta\,\cos\beta)^2' if pol else '',
        _GD_ANGLES if exact else r'2\theta_{k,ij} = 2\theta^{c}_{k,j},\quad \beta_{k,ij} = \beta_0 + \arctan\frac{(i - '
                                 r'r_0)\,p}{D_v}',
        r'J_k = \big[\lceil\max(c_0 - S_{5L}\,\tfrac{\rho}{p},\ j_F^{-},\ 0)\rceil,\ \lfloor\min(c_0 + S_{5R}\,'
        r'\tfrac{\rho}{p},\ j_F^{+},\ n_c - 1)\rfloor\big],\qquad \rho = \frac{D_p}{D_p - 32\ \mathrm{mm}}')
    syms = ((r'W_{k,ij}', "pixel (i, j) of frame k's weight: what its counts are divided by in the map (before the "
                          "response and the joins)"),
            (r'i_{\min}, i_{\max}', "GIDParams' row_min and row_max (the rows used: %s to %s)"
             % ((p.row_min, p.row_max) if known else ('row_min', 'row_max, the frames\' last by default'))),
            (r'J_k', "frame k's usable columns (pinhole.frame_columns): those S5 passes from the pinhole and that see "
                     "the footprint through all of S4's opening (footprint 'exact': j_F the inner edges of the S4 "
                     "window, traced by pinhole.column_at_source, IDL's high edge kept with the arm raised above 1°; "
                     "'idl': PD_PIN_RANGE's window); elsewhere nothing is binned"),
            (r'S_{1h}, S_{1v}, S_{4h}, S_{5L}, S_{5R}', "the slits' openings (mm; S1 across and along, S4 across, S5 "
                                                          "towards low and high columns)"),
            (r'n_c', 'the columns of the frame')) + _GD_GEOMETRY
    if area:
        syms += ((r'A_k', "the fraction of the footprint F_k (S1v / sin α_t along the beam × S1h across) inside the "
                          "strip of rays through S4 (S4h wide, D_s − D_p from the sample) and the pixel (p wide, at "
                          "D_s), at the column's in-plane angle (pinhole.area_fractions, the window's calArea "
                          "arithmetic: the exact clip to 1e-9, tests/test_pinhole_area_symmetry.py)"),)
    words = ['n = M / s from the Frame scale']
    words.append('the footprint fraction at the column\'s 2θ through the pinhole' if area else
                 ('no footprint fraction (the physical response includes it)' if phys else
                  'no footprint fraction (area_correction False)'))
    words.append('the polarisation of a horizontally polarised beam at each pixel\'s angles' if pol else
                 'no polarisation (polarisation False)')
    words.append("each pixel's exact (2θ, β), IMG_COO_CONV ('exact')" if exact else
                 "the column's 2θ and the row's β ('per_axis', as before 2026-11-19)")
    if not known:
        words.append('the settings are %s (the defaults written)' % NOT_RECORDED)
    return Math(value, '', syms, why='; '.join(words) + "; the only place the normalisation enters the map")


_GD_CALIBRATION = _rows(
    r'\hat D_p = -\frac{b_1}{2 b_2},\qquad \chi^2_\nu(D) \approx b_2 D^2 + b_1 D + b_0\ \ \text{(least squares through the '
    r'five grid points about the least } \chi^2_\nu)',
    r'\chi^2_\nu(D) = \frac{1}{K_D - 1}\sum_{k}\frac{\big(c_k(D) - \bar c(D)\big)^2}{\sigma_{c_k}^2},\qquad \bar c = '
    r'\frac{\sum_k c_k/\sigma_{c_k}^2}{\sum_k 1/\sigma_{c_k}^2},\qquad D = 0.90\,D_p^{\mathrm{hdr}},\ 0.90\,'
    r'D_p^{\mathrm{hdr}} + 1\ \mathrm{mm},\ \dots,\ 1.06\,D_p^{\mathrm{hdr}}',
    r'c_k(D):\ \text{a Gaussian on a line fitted to } \Big(x_j = \frac{1}{n_r}\sum_i 2\theta_{k,ij}(D),\ \ y_j = '
    r'\frac{\sum_i \tilde N_{k,ij}}{M_k\,n_r\,L_{k,j}},\ \ e_j = \frac{\sqrt{\max(\sum_i V_{k,ij},\,1)}}{M_k\,n_r\,'
    r'L_{k,j}}\Big),\qquad |x_j - \theta_0| \le 0.4^{\circ},\ \ L_{k,j} \ge 0.05')
_GD_CALIBRATION_ERROR = _rows(
    r'\sigma_{\hat D_p} = \sqrt{\frac{\chi^2_{\nu,\min}}{b_2\,(K - 1)}}\ \ \text{(the } \chi^2 \text{ scaled to 1 per '
    r'degree of freedom at the least, where it rises by 1)},\qquad \chi^2_{\nu,\min} = b_0 - \frac{b_1^2}{4 b_2}',
    r"\sigma_{c_k} = \sqrt{\big[(J^{\top} S^{-2} J)^{-1}\big]_{cc}}\,\sqrt{\chi^2_k/\nu_k}\ \ \text{(each frame's "
    r"centre error scaled by its own fit's misfit, up or down)}")
_GD_CALIBRATION_SYMBOLS = (
    (r'D_p^{\mathrm{hdr}}', "the header's S4–detector distance (#B1 4th number)"),
    (r'\theta_0', "the peak calibrated on: the level's strongest narrow feature (its counts per monitor binned in 2θ, "
                  "less a running median over ± 1°, the largest among the bins whose ± 0.4° window 6 frames hold; up "
                  "to 5 candidates 0.8° apart, strongest first, the first that 5 single frames fit)"),
    (r'c_k, \sigma_{c_k}', "frame k's fitted centre and its error (pinhole.single_frame_peaks: the frame unbinned, each "
                           "column at its own mean 2θ; kept where σ_c < 0.02°, 0.02° < FWHM < 1.6° and the centre "
                           "within 0.4° of θ_0)"),
    (r'K_D, K', 'the frames kept at D, and at the grid point of the least χ²_ν'),
    (r'n_r', "the rows whose β at the direct-beam column lies in −0.1° to 2° (pinhole.rows_for_beta)"),
    (r'L_{k,j}', "the light column j of frame k received: the response 'beam' fitted on the level alone, its frames' "
                 "scale left out, at D_p^hdr, interpolated at the column's point on the beam axis; fitted again at the "
                 "calibrated D_p where that lies more than 0.5 mm from the header's, and the level calibrated once more "
                 "(gid.calibrate_level, #483); columns lit below 0.05 of it left out"),
    (r'\chi^2_k/\nu_k', "frame k's fit's own χ²/dof"))


def _gd_recorded(results):
    """(source, value, error) of the S4–detector distance the record keeps (``Provenance.results``, #969 item 24;
    gid.distance_results); (None, None, None) where it keeps none (a record made before it, or the legacy patch)."""
    r = results if isinstance(results, dict) else {}
    source = r.get('distance_source')
    if source not in ('calibrated', 'set', 'header'):
        return None, None, None
    value, error = r.get('distance_mm'), r.get('distance_error_mm')
    return source, None if value is None else float(value), None if error is None else float(error)


def _gd_distance(p, known, results=None):
    """(value, error, symbols, words) of the S4–detector distance the map was made at (gid.patch_distance): typed (or
    the worksheet's Fit), the header's, or calibrated from the set's single frames (gid.set_distance, calibrate_level,
    pinhole.calibrate_distance). Where the record keeps the distance the map used (``results``, #969 item 24), its
    value, and the calibration's error, are written; else it stays a symbol."""
    source, d_mm, d_err = _gd_recorded(results)
    if source == 'set' or (source is None and known and p.pinhole_distance_mm):
        typed = d_mm if source == 'set' and d_mm is not None else p.pinhole_distance_mm
        return (r'D_p = %s\ \mathrm{mm}' % _num(typed), '', (),
                'D_p typed (pinhole_distance_mm, or a reliable Fit of the worksheet): every frame at it')
    if source == 'header' or (source is None and known and p.distance == 'header'):
        at = r' = %s\ \mathrm{mm}' % _num(d_mm) if d_mm is not None else ''
        words = "D_p the header's (#B1 4th number) of each frame (distance 'header')"
        if source == 'header' and not (known and p.distance == 'header'):
            words = ("D_p the header's (#B1 4th number) of each frame: no Qz level calibrated reliably (distance "
                     "'calibrate', gid.set_distance)")
        if source == 'header' and d_mm is None:
            words += "; the frames' headers differ"
        return r'D_p = D_p^{\mathrm{hdr}}' + at, '', (), words
    got = ''
    if source == 'calibrated' and d_mm is not None:          # the value the map was made at, and its σ (#969 item 24)
        got = r',\qquad \hat D_p = %s%s\ \mathrm{mm}' % (_num(d_mm), '' if d_err is None else r' \pm %s' % _num(d_err))
    value = _rows(r'D_p = \hat D_p\ \ (\text{the first Qz level that calibrates reliably; } D_p^{\mathrm{hdr}} '
                  r'\text{ where none does})' + got, _GD_CALIBRATION)
    options = []
    if getattr(p, 'distance_per_monc', False):
        options.append('each frame per its Monc count, whatever the map divides by (distance_per_monc, #937)')
    if getattr(p, 'distance_peak_per_monitor', False):
        options.append("the peak found per monitor alone, the frames' scale left out (distance_peak_per_monitor, "
                       "#937)")
    words = ("D_p calibrated from the set's single frames (distance 'calibrate', gid.set_distance): a wrong distance "
             "stretches every column's offset, so a peak drifts with Det_Th; the level's frames as measured (a "
             "background left out, #467)%s; reliable where K ≥ 5, χ²_ν ≤ 25, the drift ≤ 0.01°/°, the calibrated D_p "
             "inside the range and σ < 5 mm (else the least grid point, σ 1 mm, where no parabola opens upwards inside it); "
             "both the code's misfit scalings: each frame's centre error by √(χ²/ν) of its fit (#799, kept until a "
             "statistics review decides) and the distance's error where the χ² scaled to 1 per dof rises by 1; "
             "%s"
             % ('; ' + '; '.join(options) if options else '',
                "the value and its σ are the record's results (#969 item 24; the map's info['join']['distance'])"
                if source == 'calibrated' else "the value is the result's info['join']['distance'], not in the "
                                               "record (made before #969 item 24)"))
    if not known:
        words += '; the distance mode is %s (%s)' % (NOT_RECORDED, 'the results say it was calibrated'
                                                     if source == 'calibrated' else 'the default written')
    return value, _GD_CALIBRATION_ERROR, _GD_CALIBRATION_SYMBOLS, words


def _gd_response(p):
    """(LaTeX, symbols, words) of the column response ``p.response`` (pinhole.level_map)."""
    if p.response == 'beam':
        shared = p.beam_levels == 'shared'
        value = _rows(
            r'W_{k,ij} \leftarrow W_{k,ij}\,R(x_{k,j}),\qquad x_{k,j} = \frac{\mathbf{m}\cdot\mathbf{L}}{m_x},\ \ '
            r'\mathbf{m} = (\mathbf{P}_{k,j} - \mathbf{L})\times\mathbf{e}_v,\ \ \mathbf{L} = (D_v - D_p)\,\mathbf{n}',
            r'R^{(t+1)}(x_m) = \frac{\sum_{x_{k,j}\in m} N^{\mathrm{m}}_{k,ij}}{\sum_{x_{k,j}\in m} W_{k,ij}\,'
            r'F_{s(k)}\,S^{(t)}_{%sb(k,ij)}},\qquad S^{(t)}_{%sb} = \frac{\sum_{%sb} N^{\mathrm{m}}_{k,ij}}'
            r'{\sum_{%sb} W_{k,ij}\,F_{s(k)}\,R^{(t)}(x_{k,j})},\qquad R^{(0)} = 1,\ \ t < 20'
            % (('\\ell,', '\\ell ', '\\ell,', '\\ell,') if shared else ('', '', '', '')))
        syms = ((r'x_{k,j}', "the point on the beam axis (mm) column j of frame k looks at through S4: the plane of "
                             "its pixel at the direct-beam row and the S4 line meets the axis there "
                             "(pinhole.source_positions, ray_geometry); P the pixel, n the arm, e_v the detector's "
                             "vertical"),
                (r'x_m', 'the beam axis in bins of 1 mm from the least x; R(x) scaled to mean 1 over its lit bins '
                         'after each step, 1 where a column\'s x falls in none'),
                (r'N^{\mathrm{m}}_{k,ij}', 'the counts as measured, max(N, 0) (with a background: not N − κB, #467)'),
                (r'F_s', "each scan's scale in the same alternation (the first 1), so that R does not take up a scale "
                         "between scans; not applied"))
        if shared:
            syms += ((r'S_{\ell b}', 'each Qz level its own S(2θ), one R(x) fitted over every level of the set at once '
                                     '(pinhole.shared_beam, #500)'),)
            words = "the response 'beam': one light R(x) along the beam axis for the whole set (beam_levels 'shared')"
        else:
            words = ("the response 'beam', each level its own R(x) (beam_levels 'each'), those after the first "
                     "scaled to the first's mean over the stretch every level lights, less 2 mm at each end, where it "
                     "is 5 mm or more (#489)")
        return value, syms, words
    if p.response in ('fit', 'physical+fit'):
        fit = _rows(
            r'W_{k,ij} \leftarrow W_{k,ij}\,R_j,\qquad R^{(t+1)}_j = \frac{\sum_{k,i} N^{\mathrm{m}}_{k,ij}}{\sum_{k,i} '
            r'W_{k,ij}\,F_{s(k)}\,S^{(t)}_{b(k,ij)}},\qquad S^{(t)}_b = \frac{\sum_{b} N^{\mathrm{m}}_{k,ij}}{\sum_{b} '
            r'W_{k,ij}\,F_{s(k)}\,R^{(t)}_j},\qquad R^{(0)} = 1,\ \ t < 20')
        syms = ((r'R_j', 'one factor per column, scaled to mean 1 over the columns with light after each step; 1 '
                         'where a column has none'),
                (r'N^{\mathrm{m}}_{k,ij}', 'the counts as measured, max(N, 0) (with a background: not N − κB, #467)'),
                (r'F_s', "each scan's scale in the same alternation (the first 1), so that R does not take up a scale "
                         "between scans (P42); not applied"))
        if p.response == 'fit':
            return fit, syms, "the response 'fit': one factor per column, fitted by alternation (the review's §7.3)"
    phys = _rows(
        r'W_{k,ij} \leftarrow W_{k,ij}\,R^{\mathrm{ph}}_{k,j},\qquad R^{\mathrm{ph}}_{k,j} = L\,\big\langle B(x + y\cot '
        r'2\theta_{k,j})\big\rangle,\qquad B(x) = \frac{\sin\alpha_t}{\Gamma\,\sigma_v\sqrt{2\pi}}\exp\Big(-\frac{((x '
        r'- x_0)\sin\alpha_t)^2}{2\sigma_v^2}\Big)\ \ (|x| \le L/2)',
        r'(\hat x_0, \hat\sigma_v) = \arg\min \sum_{k,j}\frac{\big(N^{\mathrm{m}}_{k,j} - W_{k,j} R^{\mathrm{ph}}_{k,j} '
        r'F_{s(k)} S_{b(k,j)}\big)^2}{\max\big(W_{k,j} R^{\mathrm{ph}}_{k,j} F_{s(k)} S_{b(k,j)},\ 1\big)}')
    psyms = ((r'\langle\cdot\rangle', "the mean over rays through 3 points across the pixel and 3 across S4's opening "
                                      "(to the beam axis, pinhole.source_x) and 5 Gauss–Hermite points y of the "
                                      "beam's horizontal profile (FWHM beam_h_fwhm_mm)"),
             (r'L, \Gamma', 'the footprint S1v / sin α_t and the fraction of the vertical profile S1 passes'),
             (r'x_0, \sigma_v', "the beam's centre on the sample and its vertical σ (FWHM / 2.355), fitted (Nelder–Mead, "
                                "from three starts) unless given, the rows summed; no error is carried into σ"),
             (r'N^{\mathrm{m}}_{k,j}, W_{k,j}', "the column's counts as measured and weights, its rows summed; S(2θ) "
                                                 "and F_s worked out for each trial (8 alternations)"))
    if p.response == 'physical':
        return phys, psyms, ("the response 'physical': the light of a Gaussian beam on the footprint, in absolute "
                             "terms (it includes the footprint fraction, and keeps the level's scale)")
    if p.response == 'physical+fit':
        return (_rows(phys, fit), psyms + syms,
                "the response 'physical+fit': the physical light, then one factor per column on top (what physics "
                "misses), its scale kept")
    return r'R = 1', (), "no response ('none')"


_GD_JOIN_SCORE = (r'\sum_{b}\Big(\frac{N_{a,b}}{f} - \frac{(N_{a,b} + N_{s,b})\,W_{a,b}}{f\,W_{a,b} + W_{s,b}}\Big) '
                  r'= 0')


@_math(GD, 'Pinhole map')
def _gd_map(ctx):
    known, p = _gd_params(ctx)
    if known and not p.pinhole:
        return Math(_rows(r"\text{each frame's } \texttt{columns} \text{ columns about } c_0 \text{ summed into one "
                          r'profile at } \delta_k,\ \text{normalised, then the scans and the levels joined by '
                          r'interpolated ratios}'), '', (),
                    why="the legacy (slit) patch (pinhole False, gid.legacy_patch, the window's before 2026-11-18); "
                        "no closed form is written here")
    dist, derr, dsyms, dwords = _gd_distance(p, known, ctx.results)
    resp, rsyms, rwords = _gd_response(p)
    ml = p.join_estimator != 'ivw'
    scan_fit = (r'\hat f_s:\ ' + _GD_JOIN_SCORE + r',\qquad W_{k\in s} \leftarrow W_{k}/\hat f_s' if ml else
                r'\hat f_s = \frac{\sum_b w_b\,r_b}{\sum_b w_b},\ \ r_b = \frac{N_{a,b}/W_{a,b}}{N_{s,b}/W_{s,b}},\ \ w_b '
                r'= \Big(r_b^2\big(\tfrac{1}{N_{a,b}} + \tfrac{1}{N_{s,b}}\big)\Big)^{-1},\qquad W_{k\in s} '
                r'\leftarrow W_{k}/\hat f_s')
    level_fit = (r'\hat\lambda_\ell:\ \sum_{\beta}\Big(\frac{N^{e}_{a,\beta}}{\lambda} - \frac{(N^{e}_{a,\beta} + '
                 r'N^{e}_{\ell,\beta})\,W^{e}_{a,\beta}}{\lambda W^{e}_{a,\beta} + W^{e}_{\ell,\beta}}\Big) = 0,\quad '
                 r'W^{e}_{\beta} = \frac{m_\beta^2}{\sum_{c} 1/\Sigma W_{c\beta}},\quad N^{e}_{\beta} = '
                 r'\frac{W^{e}_{\beta}}{m_\beta}\sum_{c}\frac{\Sigma N_{c\beta}}{\Sigma W_{c\beta}}' if ml else
                 r'\hat\lambda_\ell = \frac{\sum_\beta w_\beta\,r_\beta}{\sum_\beta w_\beta},\quad r_\beta = '
                 r'\frac{\bar I_{a,\beta}}{\bar I_{\ell,\beta}},\ \ \bar I_\beta = \frac{1}{m_\beta}\sum_c \frac{\Sigma '
                 r'N_{c\beta}}{\Sigma W_{c\beta}},\ \ w_\beta = 1/\sigma^2_{r_\beta}')
    value = _rows(
        resp,
        scan_fit,
        r'\Sigma N_{b\beta} = \sum_{(k,i,j)\in(b,\beta)} \tilde N_{k,ij},\quad \Sigma W_{b\beta} = \sum_{(k,i,j)\in'
        r'(b,\beta)} W_{k,ij},\quad \Sigma V_{b\beta} = \sum_{(k,i,j)\in(b,\beta)} V_{k,ij},\qquad \Delta_{2\theta} = '
        r'\frac{p}{D_p},\ \ \Delta_\beta = \frac{p}{D_v}',
        level_fit if p.apply_joins else '',
        r'I_{b\beta} = \bar M\,\frac{\sum_\ell \Sigma N^{\ell}_{b\beta}}{\sum_\ell \Sigma W^{\ell}_{b\beta}/\hat'
        r'\lambda_\ell},\qquad \bar M = \frac{1}{|\mathcal{L}|}\sum_\ell \bar M_\ell',
        r'I_{b\beta} \leftarrow I_{b\beta} - o_{b\beta}\,\frac{I_{b+1,\beta} - I_{b-1,\beta}}{x_{b+1,\beta} - '
        r'x_{b-1,\beta}},\qquad o_{b\beta} = \frac{\sum_{(b,\beta)} W_{k,ij}\,(2\theta_{k,ij} - c_b)}{\sum_{(b,\beta)} '
        r'W_{k,ij}},\quad x_{b\beta} = c_b + o_{b\beta}',
        dist)
    error = _rows(
        r'\sigma^2_{b\beta} = \sigma^2_{\mathrm{c},b\beta} + \sigma^2_{1,b\beta} + \sigma^2_{\mathrm{j},b\beta},'
        r'\qquad \sigma_{\mathrm{c},b\beta} = \bar M\,\frac{\sqrt{\sum_\ell \Sigma V^{\ell}_{b\beta}}}{\sum_\ell '
        r'\Sigma W^{\ell}_{b\beta}/\hat\lambda_\ell},\qquad \sigma_{1,b\beta} = \frac{\bar M}{\sum_\ell \Sigma '
        r'W^{\ell}_{b\beta}/\hat\lambda_\ell}\ \ \Big(\sum_\ell \Sigma V^{\ell}_{b\beta} < 3.5;\ \text{else } 0\Big)',
        r'\sigma_{\mathrm{j},b\beta} = I_{b\beta}\sqrt{h_{b\beta}^{\top} C\,h_{b\beta}},\qquad C = \Psi\,'
        r'\mathrm{diag}\big((\sigma_{\hat f}/\hat f)^2,\ (\sigma_{\hat\lambda}/\hat\lambda)^2\big)\,\Psi^{\top}'
        if p.apply_joins else '',
        r'\sigma_{\hat f} = \Big(\sum_b \frac{N_{a,b}}{\hat f^2} - \frac{(N_{a,b} + N_{s,b})\,W_{a,b}^2}{(\hat f W_{a,b} '
        r'+ W_{s,b})^2}\Big)^{-1/2}\ \ \text{(and } \sigma_{\hat\lambda} \text{ likewise, on } N^{e}, W^{e})' if ml
        and p.apply_joins else '',
        r'\text{on the centres: } \sigma_{\mathrm{j}} \leftarrow \sigma_{\mathrm{j}}\,\frac{I^{\mathrm{new}}}'
        r'{I^{\mathrm{old}}},\quad \sigma^2 \leftarrow \sigma^2 + \sigma^2_{\mathrm{j}}\Big(\Big(\frac{I^{\mathrm{new}}}'
        r'{I^{\mathrm{old}}}\Big)^2 - 1\Big)',
        derr)
    syms = rsyms + dsyms + (
        (r'\ell', "a Qz level: the frames whose Qz rounded to qz_decimals (%s) agree" % (p.qz_decimals if known else
                                                                                       'qz_decimals')),
        (r'b, \beta', "a 2θ bin (one column wide at the first frame's D_p, the grid shared by every level, "
                      "pinhole.shared_edges) and a β bin (one row at the direct beam); a pixel in the bin its angles "
                      "fall in (no split pixels)"),
        (r'a, s', "the scans of the level joined so far (their factors applied) and the scan being joined, taken in "
                  "order of the bins they share; N, W their counts and weights in 2θ bin b, the rows summed"),
        (r'c, m_\beta', 'the 2θ bins both the levels below and level ℓ have at β, and their number: each β bin of the '
                        'overlap enters with the equal-weight mean of its cells (pinhole.level_factor_ml)'),
        (r'\bar M_\ell', "the mean divisor of level ℓ's frames"),
        (r'c_b', "bin b's centre: a cell's ΣN/ΣW is the intensity at its pixels' W-weighted mean 2θ; the first and last "
                 "bins, and a cell beside NaN, keep theirs (#501)"),
        (r'h_{b\beta}, \Psi', "the (level, scan) units' shares of the cell's weight, and each unit's log scale over the "
                              "joins' own errors (pinhole.chain_sensitivity): the join part is common to a level's "
                              "cells (#245)"),
        (r'\sigma_1', "one count more where a cell's counting variance is under 3.5 counts² (#448)"))
    words = [dwords, rwords]
    words.append("the scans' and levels' factors by likelihood, each bin's counts split between the two binomially "
                 "(join_estimator 'ml', P46), their errors from the curvature" if ml else
                 "the factors as inverse-variance means of the bins' ratios (join_estimator 'ivw')")
    if p.join_method == 'joint':
        words.append("then every (level, scan) unit refitted at once on the (2θ, β) cells by one multinomial "
                     "likelihood (join_method 'joint', pinhole.joint_scales), its covariance the fit's")
    if not p.apply_joins:
        words.append('the factors fitted and reported, not applied (apply_joins False: the data as collected)')
    words.append("kept: the 2θ bins seen by %s frames or more and the β range every kept bin covers; the levels' rows "
                 "rebinned to one β grid (the largest row step), the 2θ bins %s" % (
                     p.min_frames, 'every level has' if p.transverse == 'intersection' else 'any level has'))
    words.append("no monitor term: σ is the counting part (the counts' own, or N + κ²σ_B²), one count where faint, "
                 "and the joins' part; the distance's error is not in σ (a centre's, GIDResult.distance_error)")
    return Math(value, error, syms, why='; '.join(words), refs=(COWAN,))


def _gd_cut_calls(ctx):
    """(direction, (lo, hi), fitted, the fit's FitOptions text) of each GID cut the recipe records (a call's
    ``gid_cut``: the layout's Qxy cut with its fit, and its rod), in order."""
    out = []
    for c in ctx.calls:
        gc = c.get('gid_cut')
        if not gc:
            continue
        args, kws = list(gc[0] or ()), dict(gc[1] or {}) if len(gc) > 1 else {}
        direction = str(args[0] if args else kws.get('direction'))
        rng = args[1] if len(args) > 1 else kws.get('range')
        out.append((direction, (float(rng[0]), float(rng[1])), bool(c.get('fitted')), c.get('fit')))
    return out


_GD_Q = _rows(
    r'Q_{xy,b\beta} = k_0\sqrt{\cos^2\alpha_t + \cos^2\beta - 2\cos\alpha_t\cos\beta\cos 2\theta_b},\qquad Q_{z,\beta} = '
    r'k_0\big(\sin\alpha_t + \sin\beta\big),\qquad k_0 = \frac{2\pi}{\lambda}',
    r'M_{\xi\zeta} = \sum_{c\,\in\,\triangle_{\xi\zeta}} \omega_{\xi\zeta,c}\,I_c,\qquad \sigma_{\xi\zeta} = '
    r'\sum_{c\,\in\,\triangle_{\xi\zeta}} \omega_{\xi\zeta,c}\,\sigma_c\ \ \text{(each of its parts likewise)}')
_GD_CUT_SYMBOLS = (
    (r'I_c, \sigma_c', "the map's cells (Pinhole map) at their (Q_xy, Q_z)"),
    (r'\xi, \zeta', "a node of the Q grid: Q_xy the first row's cells inside the last row's Q_xy range, Q_z the rows' "
                     "(with relax, the largest rectangle: ncols × the map's Q_xy span over the first row's bins, "
                     "evenly, 1e-10 outside)"),
    (r'\triangle_{\xi\zeta}, \omega', "the Delaunay triangle of the cells' (Q_xy, Q_z) the node falls in and its barycentric "
                                "coordinates (scipy's linear griddata); NaN outside the data"),
    (r'c, j, \upsilon', "a node's counting part, join part and the σ of one count, regridded as σ is"),
    (r'\phi', "one count, once for the band: the largest υ among its nodes where their counting variance Σ(c/υ)² is "
              "below 3.5 (gid.block_floor); a band of one row keeps that row's own (√(σ² − c² − j²) on the Q grid)"))


def _gd_cut_tex(direction, rng):
    """(value, error) in LaTeX of one GID cut (gid.cut_map): 'H' sums the Qz rows along Qxy, 'V' the Qxy columns along
    Qz, from the first at or above the range's start up to, not including, the last at or below its end."""
    h = str(direction).split()[-1].upper().startswith('H')
    i, a, q = ('\\xi', '\\zeta', 'Q_{z,\\zeta}') if h else ('\\zeta', '\\xi', 'Q_{xy,\\xi}')
    ends = r'%s_1 = \min\{%s:\ %s \ge Q_1\},\ \ %s_2 = \max\{%s:\ %s \le Q_2\}' % (a, a, q, a, a, q)
    if rng is not None:
        ends += r',\qquad Q_1 = %s,\ Q_2 = %s' % (_num(rng[0]), _num(rng[1]))
    value = r'I_{%s} = \sum_{%s=%s_1}^{%s_2 - 1} M_{\xi\zeta},\qquad %s' % (i, a, a, a, ends)
    error = (r'\sigma^2_{I_{%s}} = \sum_{%s=%s_1}^{%s_2 - 1} c_{\xi\zeta}^2 + \Big(\sum_{%s=%s_1}^{%s_2 - 1} '
             r'j_{\xi\zeta}\Big)^2 + \phi^2' % (i, a, a, a, a, a, a))
    return value, error


_GD_DISTANCE_IN_CENTRE = _rows(
    r'\sigma_{c,D} = \Big|\frac{\partial Q_{xy}}{\partial 2\theta}\Big|\,\Big|\frac{\partial 2\theta}{\partial D_p}\Big|'
    r'\,\sigma_{D_p},\qquad \frac{\partial Q_{xy}}{\partial 2\theta} = \frac{k_0^2\cos\alpha_t\cos\beta\,\sin 2\theta}'
    r'{Q_{xy}},\qquad \cos 2\theta = \frac{\cos^2\alpha_t + \cos^2\beta - (Q_{xy}/k_0)^2}{2\cos\alpha_t\cos\beta}',
    r'\frac{\partial 2\theta}{\partial D_p}\Big|_b = \frac{\sum_{b} W_{k,ij}\,\delta_{k,j}}{\sum_{b} W_{k,ij}},\qquad '
    r'\delta_{k,j} = \frac{2\theta_{k,i_m j}(D_p + h) - 2\theta_{k,i_m j}(D_p - h)}{2h},\ \ h = 0.5\ \mathrm{mm},\ \ '
    r'i_m = \tfrac{1}{2}(i_{\min} + i_{\max})')


@_math(GD, 'Cuts and rods')
def _gd_cuts(ctx):
    known, p = _gd_params(ctx)
    cuts = _gd_cut_calls(ctx)
    relax = bool(_arg(ctx, 'relax')[1]) if known else False
    q = _GD_Q + (r' \\ \text{relax: the largest rectangle, } 10^{-10} \text{ outside the data}' if relax else '')
    if known and not cuts:
        return Math(_rows(q, _gd_cut_tex('Q H', None)[0]), '', (), applied=False,
                    why='the recipe makes no cut: the map alone (a cut is GIDResult.cut, a rod its Q V cut)')
    if not known:
        v, e = _gd_cut_tex('Q H', None)
        return Math(_rows(q, v, r'\text{or, a rod (Q V): } ' + _gd_cut_tex('Q V', None)[0]), e, _GD_CUT_SYMBOLS,
                    why="a band of the map's Q grid summed (GIDResult.cut, the window's arithmetic); the cuts are %s"
                        % NOT_RECORDED)
    values, errors, syms, words, refs = [q], [], _GD_CUT_SYMBOLS, [], ()
    calibrated = not p.pinhole_distance_mm and p.distance == 'calibrate'
    for direction, rng, fitted, fit in cuts:
        v, e = _gd_cut_tex(direction, rng)
        values.append(v)
        errors.append(e)
        words.append('%s over %s%s' % (direction, _said(rng), ', its peaks fitted (%s)' % (fit or 'FitOptions()')
                                       if fitted else ''))
        if fitted and not refs:
            shape, background = _fit_options(fit)
            f = peak_fit_math(shape, background, '')
            values.append(f.value)
            errors.append(f.error)
            syms += f.symbols + ((r'I_i, x_i', "the cut's points and their Q"),)
            if calibrated and str(direction).split()[-1].upper().startswith('H'):
                errors.append(_GD_DISTANCE_IN_CENTRE)
                syms += ((r'\sigma_{c,D}', "the σ a fitted centre takes from the S4–detector distance's error "
                                            "(GIDResult.cut_distance_errors, #498, #503): added to the fit's in "
                                            "quadrature; along Q_xy only, at the β of the band's middle Q_z; ∂2θ/∂D_p "
                                            "each bin's over its kept cells' pixels (W with the levels' factors), "
                                            "interpolated linearly between the bins"),)
            refs = f.refs
    why = ("the recipe's cuts: %s; the window's arithmetic (a band's last row is not summed); the join part adds "
           "linearly, one count once (#245, #448)" % '; '.join(words))
    if any(fitted for _d, _r, fitted, _f in cuts):
        why += ("; the peaks by weighted least squares, the errors the covariance's own, not scaled by √(χ²/ν) "
                "(#739)%s" % ("; a centre along Q_xy also takes the calibrated distance's σ" if calibrated else
                              "; no distance σ in a centre (the header's or a typed D_p has no error known)"))
    return Math(_rows(*values), _rows(*errors), syms, why=why, refs=refs)


@_math(GD, 'Raw data view')
def _gd_raw(ctx):
    value = _rows(r"R_{ij} = \frac{N_{ij}}{M}\,g\,A(n),\qquad (2\theta, \beta)\ \text{at the pixels' corners } (i \pm "
                  r'\tfrac{1}{2},\ j \pm \tfrac{1}{2})', _GD_ANGLES)
    return Math(value, '', ((r'g', "the divisor's gain or Monc's counts per incident photon (Experiment._scan_gain), "
                                   "1 without a PreReduction"),
                            (r'A(n)', "the absorbers' factor with the absorbers out, 1 kept in or not known at the "
                                      "scan's energy")) + _GD_FRAME_SYMBOLS[:2] + _GD_GEOMETRY,
                applied=False,
                why="%s: the Raw data page shows each frame alone (Experiment.gid_view_image): its counts over its "
                    "divisor, times the gain and A(n), on its pixels' exact 2θ and β at the header's D_p unless the "
                    "settings give one; no step of the map" % (ctx.reduction or 'this result'))

# ---- the monitor rule (lss_core.monitordoubt, #601), as Fluorescence and EXAFS take it
ROUSSEEUW = ('P. J. Rousseeuw and A. M. Leroy, Robust Regression and Outlier Detection, Wiley, 1987 (the Theil-Sen '
             'line, the median of the pairwise slopes; the scale 1.4826 x the median absolute deviation)')
_DEV = (r'd_k(v) = \ln v_k - \big(\hat a_k + \hat b_k\,x_k\big),\quad \hat b_k = \operatorname*{med}_{i<j\,\in\,N_k}'
        r'\frac{\ln v_j - \ln v_i}{x_j - x_i},\quad \hat a_k = \operatorname*{med}_{j\,\in\,N_k}\big(\ln v_j - '
        r'\hat b_k\,x_j\big)')
_VERDICT = (r'V_k = +1\ \text{if}\ |d_k(w) + d_k(q)| < \tfrac{1}{2}|d_k(q)| \wedge |d_k(w)| \ge 2\sigma_w;\quad '
            r'V_k = -1\ \text{if}\ |d_k(w)| < \tfrac{1}{2}|d_k(q)| \wedge |d_k(w) + d_k(q)| \ge 2\sigma_w;\quad '
            r'V_k = 0\ \text{else}')


def _rule_of(ctx, exafs):
    """(how it is known: 'record', 'recipe' or '', applied (None: not known), the ``monitordoubt.Settings``, the level,
    the drift cut, the step's cut, why) of the monitor rule a Fluorescence (``exafs`` False) or EXAFS result was made
    with: the rule's record (``Provenance.monitor_rule``, File > Export...'s), else the recipe's call (Fluorescence:
    its ``monitor_doubt``, None: not applied; EXAFS: its ``monitor_doubt``, ``monc_level``, ``drift_cut`` and
    ``witness_sigma``), else the defaults (EXAFS always takes the rule; Fluorescence only where given)."""
    from . import monitordoubt as md
    rec = ctx.monitor_rule
    if isinstance(rec, dict) and rec.get('taken') is not None:
        st = rec.get('settings') if isinstance(rec.get('settings'), dict) else {}
        s = md.Settings.from_prefs(st)
        if not rec.get('taken') or not rec.get('applied', True):
            return 'record', False, s, s.level, None, None, str(rec.get('why') or 'made without the rule')
        cut = st.get('drift_cut')
        return 'record', True, s, s.level, cut if isinstance(cut, (int, float)) else None, None, ''
    if isinstance(ctx.call, dict):
        _, given = _arg(ctx, 'monitor_doubt')
        if not exafs and given is None:
            return 'recipe', False, md.SETTINGS, 0, None, None, "the recipe's monitor_doubt is None: no rule"
        s = md.as_settings(given if isinstance(given, (dict, md.Settings)) else None)
        level, cut, sigma = s.level, None, None
        if exafs:
            lv, cut, sigma = (_arg(ctx, k)[1] for k in ('monc_level', 'drift_cut', 'witness_sigma'))
            level = s.level if lv is None else int(lv)
        return 'recipe', True, s, level, cut, sigma, ''
    return '', (True if exafs else None), md.SETTINGS, md.SETTINGS.level, None, None, ''


def _rule_tests(s, level, cut, sigma, exafs):
    """The LaTeX of the tests that leave a point out at ``level`` (``monitordoubt.Doubt.out``), those of ``s.tests``
    only, with ``s``'s thresholds: [clause, ...]."""
    from . import monitordoubt as md
    t, out = set(s.tests), []
    sig = s.witness_sigma if sigma is None else float(sigma)
    drop = _num(s.monc_drop)
    ratio = r'|d_k(q)| \ge \max\big(%s,\ %s\,\sigma_q\big)' % (_num(s.ratio_step), _num(s.ratio_sigma))
    if level >= 1:
        if 'off' in t and not exafs:
            out.append(r'r_k < %s\ \mathrm{s}^{-1}' % _num(md.MIN_MONITOR_CPS))
        if 'empty' in t and exafs:
            out.append(r'\text{empty}_k')
        if 'step' in t and sig:
            out.append(r'd_k(r) \le -%s \wedge |d_k(w)| > %s\,\sigma_w' % (drop, _num(sig)))
        if 'ratio' in t:
            out.append(ratio + {1: r' \wedge V_k = +1', 2: r' \wedge V_k \ge 0'}.get(level, ''))
    if level >= 2:
        if 'beam' in t:
            out.append(r'|d^{*}_k(m)| \ge %s\ \text{alone}' % _num(s.beam if level == 2 else s.beam_strict))
        if 'glitch' in t:
            out.append(r'x_k \in G')
        if 'spike' in t:
            out.append(r'|d_k(w)| \ge \max\big(%s,\ %s\,\sigma_w\big)\ \text{alone},\ d_k(r) > -%s,\ |d_k(q)| < %s,\ '
                       r'k \notin R' % (_num(s.spike), _num(s.witness_sigma), drop, _num(s.ratio_step)))
    if level >= 3 and 'drop' in t:
        out.append(r'd_k(r) \le -%s' % drop)
    dcut = cut if cut is not None else (s.drift if level == 2 else s.drift_strict if level >= 3 else None)
    if dcut and 'drift' in t:               # Fluorescence judges the witness's drift in its series of single spectra
        out.append(r'|D_k(w)| > %s' % _num(dcut) + ('' if exafs else r'\ \text{(single spectra)}'))
    if level >= 2 and 'ratio drift' in t:
        rd = _num(s.ratio_drift if level == 2 else s.ratio_drift_strict)
        out.append(r'|D_k(q)| > %s' % rd + (r' \wedge V^{D}_k \ge 0 \wedge k \notin R' if level == 2 else ''))
    return out


def _rule_math(ctx, exafs):
    """The monitor rule's mathematics (``monitordoubt``: ``judge`` and ``Doubt.out``) as Fluorescence
    (``Experiment._fluorescence_doubt``: ``monitordoubt.scan_doubt``, ``series_doubt``) or EXAFS (``exafs.exafs``'
    judge, ``ExafsResult.recut``) applies it."""
    from . import monitordoubt as md
    how, applied, s, level, cut, sigma, why = _rule_of(ctx, exafs)
    if applied is False:
        return Math(r'\text{every point kept}', '', (), applied=False, why=why)
    tests = _rule_tests(s, level, cut, sigma, exafs)
    if not tests:
        return Math(r'\text{every point kept}', '', (), applied=False,
                    why='level %d (%s): the rule leaves nothing out' % (level, md.LEVELS.get(level, '?')))
    if exafs:
        quant = (r'r_k = \frac{M_k}{t^{\mathrm{real}}_k},\quad m_k = \frac{\mathrm{Monp}_k}{t_k},\quad q_k = \frac{'
                 r'\mathrm{Monc}_k}{\mathrm{Monp}_k},\quad w_k = \frac{\rho_k\,A_k\,g_s}{M_k}\sum_{|E_c - E_k| \le '
                 r'0.15\,\mathrm{keV}} S_{k,c}')
        wsym = (r'w_k', "the elastic witness: point k's raw counts within its beam energy E_k +- 0.15 keV (nan where "
                        "the spectrum does not hold that window), times its real/live and absorber factor, over its "
                        "monitor on the reference gain's scale (M_k / g_s, whatever is divided by)")
        scat = r'\sigma_w = \max\big(1.4826\,\mathrm{MAD}_k\,d_k(w),\ %s\big),\quad ' % _num(s.witness_floor)
    else:
        quant = (r'r_k = \frac{\mathrm{Monc}_k}{t_k},\quad m_k = \frac{\mathrm{Monp}_k}{t_k},\quad q_k = \frac{'
                 r'\mathrm{Monc}_k}{\mathrm{Monp}_k},\quad w_k = \sum_{|E_c - E_k| \le 0.15\,\mathrm{keV}} I_{k,c}')
        wsym = (r'w_k', "the elastic witness: point k's normalised spectrum (Monc-normalised where another divisor is "
                        "used) summed over its beam energy E_k +- 0.15 keV (the block's #Energy, else the scan's "
                        "#W); nan where the spectrum does not hold that window")
        scat = r'\sigma_w = \max\big(1.4826\,\mathrm{MAD}_{k \notin R}\,d_k(w),\ %s\big),\quad ' % _num(s.witness_floor)
    scat += r'\sigma_q = \max\big(1.4826\,\mathrm{MAD}_k\,d_k(q),\ %s\big),\qquad \mathrm{MAD}\,d = ' \
            r'\operatorname*{med}_k\big|d_k - \operatorname*{med} d\big|' % _num(s.ratio_floor)
    drift = (r'D_k(v) = \ln v_k - \big(\hat a + \hat b\,x_k\big)\ \ \text{the Theil-Sen line through every usable '
             r'point of the drift segment of } k\ \text{(at least %d)}' % s.drift_min_points)
    lines = [r'k\ \text{left out if any of:}\ \ ' + r'\ \vee\ '.join(r'\big[%s\big]' % c for c in tests[:3])]
    for i in range(3, len(tests), 2):
        lines.append(r'\qquad \vee\ ' + r'\ \vee\ '.join(r'\big[%s\big]' % c for c in tests[i:i + 2]))
    uses_v = any('V_k' in c for c in tests)
    uses_d = any('D_k' in c for c in tests)
    value = _rows(_DEV, quant, scat, drift if uses_d else '', *lines, _VERDICT if uses_v else '')
    syms = [(r'x_k', "the axis the lines are drawn along: %s" % (
                "the point's beam energy (keV)" if exafs else
                "the scan's own (an hklscan's moving index, an escan's energy, an ascan's first motor, a loopscan's "
                "Epoch, else the point number); single-spectrum scans as one series along their Epoch")),
            (r'N_k', 'the %d points each side of k (k left out), in its segment, with ln v finite; at least 3, the '
                     'nearest within 3 spacings, else k is not judged' % s.neighbours),
            (r'r_k, m_k, q_k', "the monitor's rate (counts per second), Monp's rate and Monc/Monp, from the scan's "
                               "SPEC columns (Monp's tests only where the scan has a Monp column)"
             if not exafs else "the block's monitor over its real time; Monp's rate and Monc/Monp from the scan's "
                               "SPEC columns, where it has Monp (else no Monc/Monp test)"),
            wsym, (r'd^{*}_k(m)', "Monp's deviation, a line of 4 neighbours or fewer kept clear of the larger "
                                  "excursions (2 % or more) in it (#831); alone: the judged points beside it stand "
                                  "less than half as far"),
            (r'R', "where the witness changes for real: %s" % (
                "the edge region, -20 to +50 eV about the K or L3 edge nearest the scan's first energy"
                if exafs else "runs of two or more points 30 % or more off their neighbours' line, and one point "
                              "each side")),
            (r'G', 'the glitches of the set: a beam event (Monp off by %g %% or more) at one %s in %d scans or more '
                   'and half of those covering it' % (100 * s.beam_strict,
                                                      'energy (within 2 eV)' if exafs else 'position',
                                                      s.glitch_scans))]
    if exafs:
        syms.append((r'\text{empty}_k', 'the detector recorded nothing (no count in the spectrum, or none in the '
                                        "elastic's window) while the monitor counted %g counts/s or more"
                     % md.MIN_MONITOR_CPS))
        where = ("each scan alone, along its beam energy; the witness's drift on each side of the edge, the edge "
                 "region judged by the step only; the Monc/Monp lines over the whole scan")
    else:
        where = ("each scan of 3 points or more alone (an alignment scan of a beam-path motor not judged); the scans "
                 "of 1 or 2 points as one series, cut where the slits, the Monc gain or the absorbers change, the "
                 "witness's drift judged within each stretch; a scan's witness drift is not judged")
    src = {'record': "the rule's record", 'recipe': "the recipe's monitor_doubt" + (
        ', monc_level, drift_cut and witness_sigma' if exafs else ''),
           '': 'the defaults (%s)' % NOT_RECORDED}[how]
    words = 'level %d (%s), the settings from %s: %s; the reason is the first test of %s that holds' % (
        level, md.LEVELS.get(level, '?'), src, where, ', '.join(md.TESTS))
    if cut is not None:
        words += '; the drift cut %g %% (the bar) in place of the level\'s' % (100 * float(cut))
    if applied is None:
        words = 'whether the rule was applied is %s (only with monitor_doubt given); where it was: %s' % (
            NOT_RECORDED, words)
    return Math(value, '', tuple(syms), why=words, refs=(ROUSSEEUW,))


# ---- EXAFS (Experiment.exafs: lss_core.exafs.exafs, and exafs.fitted)
EX = 'EXAFS'


def _ex_fitted(ctx):
    """(recorded, fitted) of an EXAFS result: whether each point's line was fitted (exafs.fitted) or summed."""
    if ctx.reduction == 'Experiment.exafs, fitted':
        return True, True
    known, fitted = _arg(ctx, 'fitted')
    return known, bool(fitted)


def _ex_monitor(ctx):
    """The monitor the file's blocks are read by (the recipe's ``monitor``; Monc where not recorded)."""
    known, mon = _arg(ctx, 'monitor')
    return str(mon) if known and mon else 'Monc'


def _vortex_model(ctx):
    """The error model of a Vortex result: the record's name, else the recipe's ``errors`` ('legacy', or the budget
    model), '' where neither says."""
    if ctx.model:
        return ctx.model
    known, e = _arg(ctx, 'errors')
    if not known:
        return ''
    return 'legacy' if e == 'legacy' or (isinstance(e, dict) and e.get('mode') == 'legacy') else 'budget'


@_math(EX, 'Beam off or slow')
def _ex_slow(ctx):
    known, cps = _arg(ctx, 'min_monitor_cps')
    cps = float(cps) if known and cps is not None else 2000.0
    if not ctx.pre.slow_points_out:
        cps = 0.0
    mon = _ex_monitor(ctx)
    syms = ((r'M_p', "point p's %s count, the MCA block's (the beam checks read it whatever is divided by)" % mon),
            (r't^{\mathrm{real}}_p', "the block's real time (#@CTIME); where it is not known the point is never slow"))
    if not cps:
        return Math(r'p\ \text{left out if}\ M_p \le 0', '', syms,
                    why='a monitor at 0 (or not a number) leaves the point out; slow points kept (%s)' % (
                        'the SDD/Vortex tab' if not ctx.pre.slow_points_out else 'min_monitor_cps = 0'))
    return Math(r'p\ \text{left out if}\ M_p \le 0\ \ \text{or}\ \ \frac{M_p}{t^{\mathrm{real}}_p} < c_{\min},\qquad '
                r'c_{\min} = %s\ \mathrm{s}^{-1}' % _num(cps), '', syms,
                why='before anything is summed; the notes count them per scan (%s)' % (
                    'min_monitor_cps as recorded' if known else 'the default, the owner\'s 2000 counts/s'))


@_math(EX, 'Absorbers at the point')
def _ex_absorbers(ctx):
    pre = ctx.pre
    _, mode = _arg(ctx, 'absorbers')
    if not pre.absorbers:
        return Math(r'A_p = 1', '', (), applied=False, why='the absorbers kept in (the absorbers badge)')
    n = (r'n_s', "the scan's absorber setting (#A); 0 or none: A = 1")
    if pre.absfac is not None:
        return Math(r'A_p = a^{\,n_s}', '', ((r'a', 'the factor per absorber unit given (absfac = %r; the foils given: '
                                                    'their transmission at n)' % (pre.absfac,)), n),
                    why='a factor given: the same at every point of the scan')
    foils = ('the calibrated foils where they are known at the energy, else 50 µm Al per unit'
             if pre.calibrated_foils else '50 µm Al per unit')
    if mode == 'scan':
        return Math(r'A_p = \frac{1}{T(n_s, E_s)}', '', (n, (r'T(n, E)', "the absorbers' transmission: %s" % foils),
                                                        (r'E_s', "the scan's #W energy")),
                    why="absorbers='scan': one factor for the scan, as Fluorescence takes it (it tilts mu by the "
                        "foils' change across the scan)")
    return Math(r'A_p = \frac{1}{T(n_s, E_p)}', '', (n, (r'T(n, E)', "the absorbers' transmission: %s" % foils),
                                                    (r'E_p', "the point's own beam energy (its block's #Energy)")),
                why="absorbers='point' (the default): at each point's energy, where the foils' transmission changes "
                    "along the scan; a factor not known at that energy stops the reduction (give absfac)")


@_math(EX, 'μ at the point')
def _ex_mu(ctx):
    by, pre = ctx.pre.by, ctx.pre
    mon = _ex_monitor(ctx)
    gain = bool(pre.gain) and mon == 'Monc'
    i0 = {'Monc': r'I_{0,p} = \frac{M_p}{g_s}' if gain else r'I_{0,p} = M_p',
          'photons': r'I_{0,p} = \frac{M_p}{\phi_p}',
          'Monp': r'I_{0,p} = \frac{\mathrm{Monp}_p}{g^{\mathrm{Monp}}_s}' if pre.gain_monp else r'I_{0,p} = '
                                                                                               r'\mathrm{Monp}_p',
          'time': r'I_{0,p} = t^{\mathrm{real}}_p', 'none': r'I_{0,p} = 1'}[by]
    model = _vortex_model(ctx)
    u = {'Monc': r'u_M', 'photons': r'u_M', 'Monp': r'u_M'}.get(by, '0')
    if model == 'legacy' and by in ('Monc', 'photons', 'Monp'):
        u = r'\frac{1}{\sqrt{D_p}}'
    one = pre.empty_window_one_count
    count = r'\max(N_p, 1)' if one else r'N_p'
    syms = [(r'N_p', "the raw counts of point p's spectrum (the elements summed) in the window [E_1, E_2] (keV, "
                     "clipped to the spectrum)"),
            (r'\rho_p', "point p's real over live time (#@CTIME); applied always here, the dead-time setting not "
                        "consulted"),
            (r'A_p', 'the absorber factor of the step before'),
            (r'M_p', "the block's %s count" % mon)]
    if by == 'Monc' and gain:
        syms.append((r'g_s', "Monc's gain factor S_ref/S of the scan (#M; 1 where not known, and the notes say so)"))
    if by == 'photons':
        syms.append((r'\phi_p', "Monc's counts per incident photon at the point's own energy (lss_core.flux."
                                "photon_factor, its gain in)%s; 1 where not known" % (
                                    ', the dark rate subtracted at the point\'s M_p / t_real'
                                    if pre.photons_dark else '')))
    if by == 'Monp':
        syms.append((r'\mathrm{Monp}_p', "the scan's Monp column at point p (one spectrum to a point)"))
    syms.append((r'D_p', 'what is divided by: M_p, Monp_p, the real time or 1 (the budget model\'s u_M = %s of it; '
                         'none for the real time and nothing)' % ('0.04 %' if model != 'legacy' else 'n/a')))
    known, fitted = _ex_fitted(ctx)
    if fitted:
        ratio = r'\frac{\hat a_p\,A_p\,\phi_p}{A_s\,g_s}' if by == 'photons' else r'\frac{\hat a_p\,A_p}{A_s}'
        value = _rows(r'\mu_p = ' + ratio + r',\qquad I_{F,p} = \mu_p\,I_{0,p},\qquad ' + i0,
                      r'\hat a_p\ \text{the area Fit lines gives point p: the scan fitted as one series, its spectra '
                      r'normalised as Fluorescence normalises them}')
        error = _rows(r'\sigma_{\mu,p} = ' + ratio.replace(r'\hat a_p', r'\hat\sigma_{a,p}') +
                      r'\ \ \text{(the error of the fit, times the same factors)}',
                      r'\text{no count in the window: }\ \mu_p = 0,\quad \sigma_{\mu,p} = \frac{\rho_p\,A_p}{I_{0,p}}')
        syms.append((r'A_s', "the scan's absorber factor at its #W energy (Fluorescence's), which the fit's spectra "
                             "carry"))
        return Math(value, error, tuple(syms),
                    why='each point\'s line fitted (exafs.fitted, Fit lines\' defaults and its keywords): see '
                        'Fluorescence\'s Fit lines; the doubtful points are fitted with the rest and left out after')
    value = _rows(r'I_{F,p} = N_p\,\rho_p\,A_p,\qquad ' + i0 + r',\qquad \mu_p = \frac{I_{F,p}}{I_{0,p}}')
    error = r'\sigma_{\mu,p} = \frac{\sqrt{%s\,(\rho_p A_p)^2 + \big(I_{F,p}\,%s\big)^2}}{I_{0,p}}' % (count, u)
    words = ('the window sum of the raw counts (fitcore.fluorescence.window_sum on the spectrum\'s energy axis); '
             'the counting error from %s; %s' % (
                 'at least one count (an empty window\'s error one count, the SDD/Vortex tab)' if one else
                 'the counts themselves (an empty window\'s error zero, the SDD/Vortex tab)',
                 {'legacy': "the legacy error model: the divisor Poisson, u = 1/sqrt(D)",
                  'budget': "the budget error model: the monitor's own term u_M"}.get(
                     model, 'the error model is %s (the budget model\'s u_M shown; the legacy model\'s u is '
                            '1/sqrt(D))' % NOT_RECORDED)))
    if not known:
        words += '; whether each point was fitted instead is %s' % NOT_RECORDED
    return Math(value, error, tuple(syms), why=words)


@_math(EX, 'Monitor rule')
def _ex_rule(ctx):
    return _rule_math(ctx, exafs=True)


@_math(EX, 'Scans merged')
def _ex_merge(ctx):
    scans = sorted({r.scan for r in ctx.rows})
    value = _rows(r'G = \{p : E_p - E_{g} \le \delta\},\ \ E_g\ \text{the lowest energy in no group yet (the rows in '
                  r'energy order)},\quad \delta = 0.1\ \mathrm{eV}',
                  r'I_{0,G} = \sum_{p\in G} I_{0,p},\quad I_{F,G} = \sum_{p\in G} I_{F,p},\quad \mu_G = '
                  r'\frac{I_{F,G}}{I_{0,G}},\quad E_G = \frac{\sum_{p\in G} I_{0,p}\,E_p}{I_{0,G}}')
    error = r'\sigma_{\mu,G} = \frac{\sqrt{\sum_{p\in G}\big(I_{0,p}\,\sigma_{\mu,p}\big)^2}}{I_{0,G}}'
    syms = ((r'G', "a group: every row within delta of the group's first (lowest) energy, of any scan; a scan's own "
                   "points within delta (a fixed-energy scan) merge too, and the notes say so"),)
    if len(scans) == 1:
        return Math(value, error, syms, applied=False,
                    why='one scan: written as it is (File > Export... merges only several scans)')
    why = ("ExafsResult.merge: the counts and monitors added (F81's rule), each row's mu error carried with the "
           "monitors taken as exact in the sum (their own term is in each row's error)")
    if scans:
        why = '%d scans merged (File > Export... merges several; ExafsResult.save refuses them unmerged): ' % len(
            scans) + why
    return Math(value, error, syms, why=why)


@_math(EX, 'Athena/Larch file')
def _ex_file(ctx):
    return Math(_rows(r'\big(E,\ I_0,\ I_F,\ \mu,\ \sigma_\mu\big)_p\ \text{written as}\ \big(\lfloor E_p\rceil_{'
                      r'10^{-3}\,\mathrm{eV}},\ \lfloor I_{0,p}\rceil_6,\ \lfloor I_{F,p}\rceil_6,\ \lfloor \mu_p'
                      r'\rceil_6,\ \lfloor\sigma_{\mu,p}\rceil_4\big)'),
                r'\text{(rounded as printed: } \sigma_\mu \text{ to 4 significant digits)}',
                ((r'\lfloor x\rceil_n', 'x rounded to n significant digits (%.6g, %.4g); the energy to 1 meV (%.3f, '
                                        'in eV)'),),
                why="'#' header lines (the command, the window, what I0 and IF are, the notes), then the last '#' line "
                    "naming the columns energy_eV I0 IF mu mu_err, as larch.io.read_ascii reads them (ExafsResult."
                    "save)")


# ---- Fluorescence (XFNTR) (Experiment.fluorescence, FluorescenceResult.fit_lines, .fit_elements, .merge)
FL = 'Fluorescence (XFNTR)'
CASH = 'W. Cash, ApJ 228, 939, 1979 (parameter estimation by the Poisson likelihood of counts)'
REED = 'S. J. B. Reed and N. G. Ware, J. Phys. E 5, 582, 1972 (the Si K escape fraction of a thick Si detector)'
# the keywords of FluorescenceResult.fit_lines and .merge the formulas read, at their defaults (a recipe writes only
# those away from them; tests/test_derivation.py checks them against the signatures)
FIT_LINES_DEFAULTS = dict(options=None, poisson=True, detector_width=None, noise_kev=0.12, strip_escapes=True,
                          credible=True, error_scale=1.0, beam_kev=None, pileup=None, escape_scale=1.0, fallback=True,
                          width_from_run=True, preset=None, width_law=False)
MERGE_DEFAULTS = dict(window=None, x='qz', jitter=3e-5)
_UNIT = {'gaussian': r'U(w) = w\sqrt{\pi/(4\ln 2)}', 'lorentzian': r'U(w) = \pi w/2',
         'pseudo-voigt': r'U(w) = \eta\,\pi w/2 + (1-\eta)\,w\sqrt{\pi/(4\ln 2)}'}


def _fl_lines(ctx):
    """(recorded, fitted, keywords) of the Fit lines a Fluorescence result was made with: the recipe's
    ``flu.fit_lines(...)`` (its call's 'lines', #145) over ``FIT_LINES_DEFAULTS``; (False, None, defaults) where the
    record holds no recipe."""
    c = ctx.call
    if not isinstance(c, dict):
        return False, None, dict(FIT_LINES_DEFAULTS)
    lines = c.get('lines')
    return True, bool(lines), dict(FIT_LINES_DEFAULTS, **(lines if isinstance(lines, dict) else {}))


def _escape_rows(mode, scale):
    """The Si escape's LaTeX row and its words, as Fit lines takes it (``strip_escapes``: True or 'strip', False or
    'none', 'fit', 'auto')."""
    if mode is False or mode == 'none':
        return r"y'_{p} = y_{p},\ \ \sigma'_{p} = \sigma_{p}\ \ \text{(the Si escape left in)}", 'the escape left in'
    strip = (r"y'_{p,c} = y_{p,c} - s_e\,f(E_c + E_{\mathrm{Si}})\,y_p(E_c + E_{\mathrm{Si}}),\quad \sigma'^2_{p,c} = "
             r"\sigma^2_{p,c} + \big(s_e\,f(E_c + E_{\mathrm{Si}})\,\sigma_p(E_c + E_{\mathrm{Si}})\big)^2,\quad "
             r"s_e = %s" % _num(scale))
    if mode in ('fit', 'auto'):
        tmpl = (r"y'_p = y_p,\quad A \leftarrow \big[A,\ T_p\big],\quad T_{p,c} = f(E_c + E_{\mathrm{Si}} + \hat d)\,"
                r"y_p(E_c + E_{\mathrm{Si}} + \hat d)\quad \text{or, refused: }\ " + strip)
        return tmpl, ("the escape's template T fitted on the sum (its size and offset d, fluorescence.fit_escape) and "
                      "left free at each point as one more column; %s, the spectra stripped instead" % (
                          "where the gate refuses it" if mode == 'auto' else
                          "a size negative or more than 5 x the strip's refused"))
    return strip, "the escape stripped at Reed's fraction%s" % ('' if scale == 1.0 else ' x %g' % scale)


@_math(FL, 'Monitor rule')
def _fl_rule(ctx):
    m = _rule_math(ctx, exafs=False)
    if m.applied:
        m = dataclasses.replace(m, why=m.why + "; at level 1 or more the off test leaves out the slow points itself "
                                               "(the Vortex chain's Slow points out is then not applied); a result "
                                               "whose spectra are not its scans' points is not judged")
    return m


@_math(FL, 'Fit lines')
def _fl_fit_lines(ctx):
    known, fitted, kw = _fl_lines(ctx)
    if known and not fitted:
        return Math(r'I_p = W_p\ \ \text{(the window sums)}', '', (), applied=False,
                    why="the recipe fits no lines: the rows are the Vortex chain's window sums")
    shape, background = _fit_options(kw.get('options'))
    if kw.get('options') is None:
        background = 'quadratic'                 # fit_lines' own default: FitOptions(background='quadratic', ...)
    shape = shape if shape in _UNIT else 'gaussian'
    esc, esc_words = _escape_rows(kw.get('strip_escapes'), float(kw.get('escape_scale') or 1.0))
    poisson = kw.get('poisson', True) is not False
    point = (r"\sum_{c\,\in\,w} A_{cj}\,\frac{y'_{p,c} - \mu_{p,c}}{k_p\,\max(\mu_{p,c},\ k_p/10)} = 0\ \ \forall j,"
             r"\quad \mu_p = A\,a_p,\quad A = \big[P(x_c;\hat c,\hat w),\ u_c^{\,j}\big],\quad a_p = (h_p,\ b_{p,j})"
             if poisson else
             r"\hat a_p = \arg\min_{a}\sum_{c\,\in\,w}\frac{\big(y'_{p,c} - (A\,a)_c\big)^2}{\sigma'^2_{p,c}},\quad "
             r"A = \big[P(x_c;\hat c,\hat w),\ u_c^{\,j}\big]")
    value = _rows(esc,
                  r"(\hat c, \hat w) = \arg\min_{\theta}\sum_{c\,\in\,w}\frac{\big(Y_c - F(x_c;\theta)\big)^2}"
                  r"{\Sigma_c^2},\quad Y = \sum_p y'_p,\quad \Sigma^2 = \sum_p \sigma'^2_p,\quad F(x;\theta) = "
                  r"h\,P(x;c,w) + \sum_j b_j u^j,\quad u = \frac{x - x_0}{x_s}",
                  _SHAPES[shape], point,
                  (r"k_p = \operatorname*{med}_{c:\,y'_{p,c} > 0}\frac{\sigma'^2_{p,c}}{y'_{p,c}},\qquad " if poisson
                   else '') + r'I_p = \frac{\hat h_p\,U(\hat w)}{\Delta},\quad ' + _UNIT[shape])
    scale = float(kw.get('error_scale') or 1.0)
    cov = (r'\mathrm{Cov}(\hat a_p) = \big(A^{\top} S_p^{-2} A\big)^{-1},\quad S_p = \mathrm{diag}\sqrt{k_p\,'
           r'\max(\hat\mu_{p,c},\ k_p/10)}' if poisson else
           r"\mathrm{Cov}(\hat a_p) = \big(A^{\top} S_p^{-2} A\big)^{-1},\quad S_p = \mathrm{diag}(\sigma'_{p,c})")
    error = _rows(cov + r',\qquad \sigma_{I,p} = %s\frac{|U(\hat w)|\sqrt{\mathrm{Cov}_{hh}}}{\Delta}' % (
        '' if scale == 1.0 else _num(scale) + r'\,'))
    syms = ((r"y_{p,c}, \sigma_{p,c}", "spectrum p's normalised counts and error in channel c (the Vortex chain's "
                                       "Normalise)"),
            (r'f(E)', "Reed and Ware's Si K escape fraction of a photon of energy E (0 below the Si K edge), "
                      "E_Si = 1.740 keV; y(E) read by linear interpolation, 0 above the spectrum"),
            (r'w', "the window: the Fit options' box (x_range), the sum's fit on its channels"),
            (r'\hat c, \hat w', "the line's centre and FWHM from the sum of the series, weighted least squares "
                                "(curve_fit, from the seeds and a fixed grid of starts, the lowest chi2 that is ok), "
                                "held at every point"),
            (r'h, b_j', 'the height and the background (powers of u: %s) fitted at each point, linear' % background),
            (r'k_p', "the spectrum's count scale (tau / M for a normalised spectrum): the model's variance is "
                     "k mu, floored at a tenth of a count"),
            (r'\Delta', "the channel width (keV): the rows' I is an area over it, in counts"),
            (r'U(w)', "the core's area per unit height (peaks._area)"))
    held = ("the width the sum's for a series, the detector's (Fano and the noise) for a single spectrum "
            "(detector_width None)" if kw.get('detector_width') is None else
            "the width the detector's at the line" if kw.get('detector_width') else "the width the sum's")
    how = ("the Poisson likelihood at each point, its score solved by least squares iterated on the model's variance "
           "(peaks._poisson_step) from the sigma-weighted fit" if poisson else
           "least squares on sigma' at each point (poisson=False)")
    why = ("%s; %s; %s; the held shape's own uncertainty is not in sigma (its part is kept apart, width_err). Where "
           "the check refuses the sum's line (credible_line; another element's line or the scatter; the sum's width "
           "not beating the detector's by a chi2 of 25), or the sum shows none, the fallback holds the line at the "
           "detector's width at the asked energy, and where that misfits the sum (chi2/dof above 10) each point's "
           "error is multiplied by sqrt(chi2/dof) where above 1 (the 'scaled' fallback, #799 item 1: a misfit "
           "scaling, which the peak fits no longer make, #739)" % (esc_words, how, held))
    if scale != 1.0:
        why += '; the errors times the error scale %g (the fit chosen from the conditions)' % scale
    if kw.get('pileup'):
        why += "; every I times its spectrum's pile-up factor after the fit (pileup=%r)" % (kw['pileup'],)
    if kw.get('preset'):
        why += "; the preset's rows through the one engine (fitlines.engine_route): the per-element fits' engine"
    if not known:
        why += '; whether lines were fitted, and with what, is %s' % NOT_RECORDED
    return Math(value, error, syms, why=why, refs=(CASH, REED) if kw.get('strip_escapes') not in (False, 'none')
                else (CASH,))


@_math(FL, 'Per-element fits')
def _fl_elements(ctx):
    c = ctx.call
    known = isinstance(c, dict)
    _, made = _arg(ctx, 'elements')
    value = _rows(r"\hat\theta_{e,p} = \arg\min_{\theta}\ \Phi,\quad \Phi = \sum_{c\,\in\,w} 2\Big(\mu_c - n_c + "
                  r"n^{+}_c\ln\frac{n^{+}_c}{\mu_c}\Big) + \Big(\frac{c - c_0}{\pi_c}\Big)^2 + \Big(\frac{w - w_0}"
                  r"{\pi_w}\Big)^2,\quad n = \frac{y'_{e,p}}{k_{e,p}},\quad n^{+} = \max(n, 0)",
                  r"\mu_c = h\,P(x_c;c,w) + \beta L\,\tfrac{1}{2}\operatorname{erfc}\frac{x_c - c}{\sqrt{2}\,s} + "
                  r"\frac{\tau L}{2\lambda}\,e^{\frac{x_c - c}{\lambda} + \frac{s^2}{2\lambda^2}}\operatorname{erfc}"
                  r"\Big(\frac{x_c - c}{\sqrt{2}\,s} + \frac{s}{\sqrt{2}\,\lambda}\Big) + b_0 + b_1 u_c + H_c,\quad "
                  r"L = \frac{h\,U(w)}{1 - \tau},\quad s = \frac{w}{2\sqrt{2\ln 2}}",
                  _SHAPES['gaussian'] + r',\qquad c \in w,\quad w_{\min} \le w \le w_{\max}',
                  r'A_{e,p} = k_{e,p}\,L,\qquad I_p = \frac{1}{\Delta}\sum_e A_{e,p}')
    error = _rows(r'\mathrm{Cov}(\hat\theta) = \big(J^{\top} M^{-1} J + \Pi\big)^{-1},\quad M = \mathrm{diag}'
                  r'(\hat\mu_c),\quad \Pi = \mathrm{diag}\big(0,\ \pi_c^{-2},\ \pi_w^{-2},\ 0,\ 0\big),\quad '
                  r'\sigma_{A} = k\,\sqrt{g^{\top}\mathrm{Cov}\,g},\ \ g = \frac{\partial L}{\partial\theta}',
                  r'\sigma_{I,p} = \frac{1}{\Delta}\sqrt{\sum_e \sigma^2_{A_{e,p}} + \sigma^2_{B,p}}')
    syms = ((r"y'_{e,p}", "element e's spectrum at point p, normalised as the sum's, the Si escape stripped as Fit "
                          "lines strips it"),
            (r'k_{e,p}', "its count scale, the median of sigma^2 / y over the window's channels with counts, times "
                         "the Xspress3's dead-time factor f (#@DCT): the fit counts events"),
            (r'n^{+}', 'the counts where positive: a channel the strip took below 0 costs 2(mu - n) there'),
            (r'c_0, w_0', "the pull's centres: the sum's fit at the point for an element, the series fit's for the "
                          "sum (which is fitted first, the same way)"),
            (r'\pi_c, \pi_w', 'the pull: 15 eV on each (prior_kev), none with prior_kev None'),
            (r'\tau, \lambda, \beta', "the tail's share and length and the step per keV, held at their fits on the "
                                      "element's own series sum (shape 'tail', the default: rung 3; 'gauss' has "
                                      "none, 'gstep' no tail); the tail's counts are in L, the step's are not"),
            (r'H_c', 'the scatter held under the line (rung 4, where the scan crosses an edge; else 0), not fitted'),
            (r'w_{\min}, w_{\max}', 'fwhm_bounds, 0.03 to 0.5 keV; the centre within the window'),
            (r'\sigma_{B,p}', "the held background's correlated part (background 'held' only; 0 with each element's "
                              "own straight background, the default)"))
    why = ("each element's line alone at each point after the sum's (lss_core.fitcore.elements.fit_elements, "
           "least_squares on the deviance residuals and the pull's); the covariance is the Fisher information at the "
           "fit plus the pull's; where the model reaches its floor (1e-9 counts) in channels with counts the height's "
           "error is the larger of that and the profile likelihood's half-width; a fit whose chi2/dof is above 1e4 "
           "keeps its area and widens its error to cover the line absent (the guard, #810; #799 item 10: a "
           "misfit-driven term); no error is scaled by sqrt(chi2/dof)")
    if known and not made:
        return Math(value, error, syms, applied=False, refs=(CASH,),
                    why="the recipe's rows are the sum's (no elements=True): where the elements were fitted after "
                        "the sum (the layout's _flu_combined.txt and _flu_elements.txt), they are this: " + why)
    if not known:
        why = 'whether the elements were fitted is %s; where they were: %s' % (NOT_RECORDED, why)
    else:
        why = ("the rows are the elements' areas added (elements=True: through the one engine, the recipe's "
               "preset): " + why)
    return Math(value, error, syms, why=why, refs=(CASH,))


@_math(FL, 'Repeats merged')
def _fl_merge(ctx):
    c = ctx.call
    known = isinstance(c, dict)
    merges = c.get('merges') if known else None
    m = dict(MERGE_DEFAULTS, **(merges[0] if merges and isinstance(merges[0], dict) else {}))
    x = m.get('x') or 'qz'
    win = m.get('window')
    delta = (r'\delta = %s' % _num(win)) if win is not None else (
        r'\delta = 0.1 \times \text{the Q}_z\ \text{grid step}' if x == 'qz' else r'\delta = 0')
    value = _rows(r'G = \{i : |x_i - x_{g}| \le \delta\},\ \ x_g\ \text{the first row of the group, the rows sorted '
                  r'on } x = %s,\quad ' % {'qz': r'Q_z', 'frame': r'\text{frame}', 'energy': r'E'}.get(x, 'x') + delta,
                  r'I_G = \frac{\sum_{i\in G} w_i\,I_i}{\sum_{i\in G} w_i},\quad w_i = \frac{I_i}{\sigma_i^2}\ \ '
                  r'\text{(each value and error pair alone; a row with no usable value adds nothing to it)}')
    jit = float(m.get('jitter') or 0.0)
    error = r'\sigma^2_{I,G} = \frac{\sum_{i\in G} w_i\,I_i}{\big(\sum_{i\in G} w_i\big)^2}'
    if x == 'qz' and jit:
        error = _rows(error + r' + \Big(I_G\,\Big|\frac{d\ln I}{dQ_z}\Big|_G\,j\,\frac{\sqrt{\sum_{i\in G} w_i^2}}'
                      r'{\sum_{i\in G} w_i}\Big)^2,\quad j = %s\ \text{\AA}^{-1}' % _num(jit))
    syms = ((r'w_i', "a row's weight: its value over its error squared (for counting errors the sums are pooled "
                     "counts over pooled monitor, I22)"),
            (r'\frac{d\ln I}{dQ_z}', "the merged curve's slope by central differences (numpy.gradient; one-sided at "
                                     "its ends), 0 where I is not positive"))
    if known and not merges:
        return Math(value, error, syms, applied=False, why='the recipe merges no repeats')
    why = ("merge_rows: the merged row keeps its group's first frame, Qz and energy; the merge is the pairwise "
           "(a + b)/(c + d) of the window's arithmetic, which is this closed form")
    if known and len(merges) > 1:
        why += '; %d merges in turn, each on the rows the one before gave' % len(merges)
    if not known:
        why += '; whether the repeats were merged, and over what window, is %s' % NOT_RECORDED
    return Math(value, error, syms, why=why)


# ---- Alignment (Experiment.curve, beam_height, beam_width; lss_core.alignment, lss_core.dose, fitcore.peaks)
AL = 'Alignment'
BURNHAM = ('K. P. Burnham and D. R. Anderson, Model Selection and Multimodel Inference, 2nd ed., Springer, 2002 '
           '(the Akaike criterion, AICc and QAICc, Akaike weights)')
_PHI = r'\Phi(x;c,w) = \tfrac{1}{2}\Big(1 + \operatorname{erf}\frac{2\sqrt{\ln 2}\,(x - c)}{w}\Big)'
_BOX = r'F_{\mathrm{box}} = h\,\big(\Phi(x;c_1,w_1) - \Phi(x;c_2,w_2)\big) + B(u)'
_AL_SCATTER = (r'\hat s', "without σ (a point's σ 0, or none given): one σ for every point, the neighbours' scatter, "
                          "med|Δ²y − med Δ²y| / (0.6745 √6) (peaks.noise_sigma)")
_AL_CURVE = ((r'y_i, s_i', "the curve's value and σ at point i (Experiment.curve: N/M × g × A(n), σ = √(N/M² + N²/M³) × g "
                           "× A(n) over a monitor, √N/t × g over the counting time, √|N| over nothing)"),
             (r'u', "(x − x_0)/x_s, x_0 and x_s the scan's middle and half span"))


def _curve_calls(ctx):
    """(recorded, [each curve call's keywords over Experiment.curve's defaults, its scan, x and y]) of an Alignment
    record's recipe (``Experiment.curve`` calls, one a scan); (False, []) where it holds none."""
    calls = [c for c in ctx.calls if isinstance(c, dict) and c.get('method') == 'curve']
    out = []
    for c in calls:
        kw = dict(DEFAULTS['curve'])
        for name, v in zip(POSITIONAL['curve'], c.get('args') or ()):
            kw[name] = v
        kw.update(c.get('kwargs') or {})
        out.append(kw)
    return bool(calls), out


@_math(AL, 'Scan-shape fits')
def _al_shape(ctx):
    known, calls = _curve_calls(ctx)
    fitted = [c for c in calls if c.get('fit')]
    value = _rows(
        r'\text{not fitted where the } x_i \text{ are one (no range), or where } P\big(\chi^2_{n-2} \ge \chi^2_B\big) '
        r'> 0.05\ \text{(flat)},\quad \chi^2_B = \min_{b_0, b_1}\sum_i \frac{(y_i - b_0 - b_1 u_i)^2}{s_i^2}',
        r'F_{\mathrm{peak}} = h\,P(x;c,w) + B(u),\quad F_{\mathrm{edge}} = h\,\Phi(x;c,w) + B(u),\quad ' + _BOX +
        r',\quad B(u) = b_0 + b_1 u',
        _SHAPES['gaussian'] + r',\qquad ' + _PHI,
        r'\hat\theta_m = \arg\min_{\theta}\ \chi^2_m(\theta),\quad \chi^2_m(\theta) = \sum_i \frac{\big(y_i - F_m(x_i;'
        r'\theta)\big)^2}{s_i^2}',
        r'm^{\ast} = \arg\min_m \mathrm{AIC}_m,\quad \mathrm{AIC}_m = \chi^2_m(\hat\theta_m) + 2k_m\ \ (\sigma\ '
        r'\text{given}),\quad \mathrm{AIC}_m = n\ln\frac{\chi^2_m(\hat\theta_m)}{n} + 2k_m\ \ (\text{none}),\quad '
        r'k_{\mathrm{peak}} = k_{\mathrm{edge}} = 5,\ k_{\mathrm{box}} = 7',
        r'\text{box: } c = \tfrac{1}{2}(c_1 + c_2),\quad W = c_2 - c_1,\quad A = h\,W;\qquad \text{a sample-height scan: '
        r'not fitted where } \frac{\max_i \bar y_i - \min_i \bar y_i}{\min_i \bar y_i} < 2,\ \ \bar y_i = \tfrac{1}{3}'
        r'\sum_{|j - i| \le 1} y_j,\ \ \text{and a shape with } w < 0.020\ \mathrm{mm}\ \text{dropped}')
    error = _rows(
        r'\mathrm{Cov}(\hat\theta_m) = \big(J^{\top} S^{-2} J\big)^{-1}\ \ (\sigma\ \text{given}),\qquad '
        r'\mathrm{Cov}(\hat\theta_m) = \frac{\chi^2_m(\hat\theta_m)}{n - k_m}\big(J^{\top} S^{-2} J\big)^{-1}\ \ '
        r'(\text{none: } s_i = \hat s),\qquad J_{il} = \frac{\partial F_m(x_i;\hat\theta)}{\partial\theta_l}',
        r'\text{box: } \sigma_c = \tfrac{1}{2}\sqrt{\sigma_{c_1}^2 + \sigma_{c_2}^2},\quad \sigma_W = \sqrt{\sigma_{c_1}^2'
        r' + \sigma_{c_2}^2};\qquad \text{peak: } A = h\,w\sqrt{\pi/(4\ln 2)},\ \ \sigma_A = |A|\sqrt{(\sigma_h/h)^2 + '
        r'(\sigma_w/w)^2}')
    syms = _AL_CURVE + (
        (r's_i', "the curve's σ where every point has one above 0; else the neighbours' scatter (below)"),
        _AL_SCATTER,
        (r'P, \Phi', "the peak, one Gaussian (the Line cuts' fit, fitcore.peaks.fit, its window the scan's span, "
                     "a peak 3σ above the background), and the edge, an error function whose derivative is a "
                     "Gaussian of FWHM w"),
        (r'c_1, c_2', "the box's two edges, the rising one first"),
        (r'n, k_m', 'the points and the parameters of shape m'))
    how = ("peaks.fit_scan on the curve: the peak, the edge and the box each fitted (scipy's curve_fit, bounded; "
           "the edge and the box started from a fit without σ), and the one of least AIC kept; with σ the errors "
           "are the covariance's own, not scaled; without σ the residual scales them (curve_fit's absolute_sigma "
           "off, #799 item 5, a misfit scaling kept until its review); the box's centre and width errors leave out "
           "the covariance of its edges. The page also fits a sample-height scan's super-Gaussian (the timeline's "
           "Height-scan fits, as the main window draws it)")
    if known and not fitted:
        return Math(value, error, syms, applied=False, refs=(BEVINGTON, BURNHAM),
                    why="the recipe fits no scan (Experiment.curve's fit=False): " + how)
    why = how if known else 'whether the curves were fitted is %s; where they were: %s' % (NOT_RECORDED, how)
    return Math(value, error, syms, why=why, refs=(BEVINGTON, BURNHAM))


@_math(AL, 'Beam height')
def _al_height(ctx):
    value = _rows(
        r'h_{\mathrm{beam}} = \frac{\sqrt{2\pi}}{2\sqrt{2\ln 2}}\,\operatorname*{med}_{k\,\in\,\mathcal{A}} w_{1,k} = '
        r'1.0645\,\operatorname*{med}_{k\,\in\,\mathcal{A}} w_{1,k},\qquad y_i = \frac{N_i}{M_i},\quad s_i = '
        r'\frac{\sqrt{\max(N_i, 1) + (0.01\,N_i)^2}}{M_i}',
        r'(\hat c_1, \hat w_1, \hat c_2, \hat w_2, \hat h, \hat b) = \arg\min \sum_i \frac{\big(y_i - F_{\mathrm{box}}'
        r'(x_i)\big)^2}{s_i^2},\qquad ' + _BOX,
        r'k \in \mathcal{A}:\ y_1 < 0.25\max_i y_i,\ \ \#\{i: 0.1 < \Phi(x_i;c_1,w_1) < 0.9,\ x_i < \tfrac{1}{2}(c_1 + '
        r'c_2)\} \ge 2,\ \ x_1 \le c_1 \le x_n,\ \ c_2 - c_1 > \frac{3\,w_1}{2\sqrt{2\ln 2}},\ \ \chi^2/\nu \le 20')
    error = (r'\delta_{\mathrm{rel}} = \frac{\mathrm{sd}_k(w_{1,k})}{\operatorname*{med}_k w_{1,k}}\ \ (\text{two '
             r'scans or more; no } \sigma \text{ is propagated}),\qquad \mathcal{A} = \emptyset:\ h_{\mathrm{beam}} = '
             r'0.040\ \mathrm{mm} \pm 15\,\%\ \ (9.9 \le E \le 10.6\ \mathrm{keV},\ S1 \le 0.04\ \mathrm{mm})')
    syms = ((r'N_i, M_i', "the height scan's Pilatus counts and Monc at point i (dose.height_scan_data; the page's "
                          "own monitor where it is not Monc, or the counts where it divides by nothing): no gain, "
                          "no absorbers"),
            (r'w_1, c_1', "the rising edge's FWHM and centre of the box fitted to the scan (peaks.fit_box, weighted, "
                          "its σ absolute; dose.rising_edge)"),
            (r'\mathcal{A}', "the sample-height scans among those on show whose rising edge the guards accept "
                             "(dose.RISE_GUARDS); with a scan named (Experiment.beam_height(near=...), the dose's), "
                             "the 3 nearest accepted ones at its S1 gap"),
            (r'1.0645', "√(2π)σ over the FWHM 2√(2 ln 2)σ: the dose's beam size, the inverse of the profile's peak "
                        "(I42)"))
    why = ("Experiment.beam_height of the sample-height scans on show (their Pilatus counter over Monc, or over the "
           "page's monitor): the median of the accepted rising edges; the Alignment page makes it with the curves, "
           "and the dose takes it. The record keeps the curves, not the height")
    return Math(value, error, syms, why=why, refs=(BEVINGTON,))


@_math(AL, 'Beam width')
def _al_width(ctx):
    value = _rows(
        r'W_{\mathrm{beam}} = \sqrt{2\pi}\,\frac{\operatorname*{med}_{k\,\in\,\mathcal{A}} \mathrm{FWHM}_k}{2\sqrt{2\ln '
        r'2}},\qquad y_i = C_i,\quad s_i = \sqrt{\max(C_i, 1) + (0.01\,C_i)^2}',
        r'\mathrm{FWHM}_k = \begin{cases} 2\sqrt{2\ln 2}\,\sqrt{\big(w/(2\sqrt{2\ln 2})\big)^2 - g^2/12} & '
        r'\text{peak (a gap } g \text{ moved across the beam)} \\ w & \text{edge (one blade)} \\ \tfrac{1}{2}(w_1 + '
        r'w_2) & \text{box (a gap wider than the beam)} \end{cases}',
        r'\text{the shape the scan-shape fit keeps (least AIC, above); a box whose plateau } c_2 - c_1 < '
        r'\tfrac{1}{2}(w_1 + w_2)\ \text{read as its peak}',
        r'k \in \mathcal{A}:\ \#\{i: |x_i - c| \le w\} \ge 3\ \text{(at each edge of a box)},\ \ x_1 \le c \le x_n,\ '
        r'\ \big(w/(2\sqrt{2\ln 2})\big)^2 > g^2/12,\ \ \chi^2/\nu \le 20')
    error = (r'\text{no } \sigma \text{ is propagated};\qquad \mathcal{A} = \emptyset:\ W_{\mathrm{beam}} = 1\ '
             r"\mathrm{mm}\ \ \text{(the owner's prefill, FWHM 0.94 mm)}")
    syms = ((r'C_i', "the S1 slit scan's Pilatus counts as recorded (no monitor: one downstream of S1 would divide "
                     "the profile out; with a monitor given, C/M and its σ over M)"),
            (r'g', "the scan's S1 horizontal gap, S1L + S1R (dose.s1_hgap_mm); a uniform gap's variance g²/12 taken "
                   "out of the peak's"),
            (r'w, c', "the kept shape's FWHM (a box's each edge's) and centre (dose.slit_profile)"),
            (r'\mathcal{A}', "the S1 horizontal slit scans on show (dose.is_slit_scan: S1L, S1R, S1HC or S1HG moved) "
                             "whose profile the guards accept (dose.WIDTH_GUARDS)"))
    why = ("Experiment.beam_width of the S1 slit scans on show: the median FWHM of the accepted profiles, read as "
           "the dose's √(2π)σx; the Alignment page makes it with the curves, and the dose takes it. The record keeps "
           "the curves, not the width")
    return Math(value, error, syms, why=why, refs=(BEVINGTON,))


@_math(AL, 'g_l2 and g_l3')
def _al_geometry(ctx):
    value = _rows(
        r'(\hat o, \hat L) = \arg\min_{o, L}\sum_i \big(c_i - o + L\sin\alpha_i\big)^2,\qquad \hat L = -\frac{\sum_i '
        r'(c_i - \bar c)(\sin\alpha_i - \overline{\sin\alpha})}{\sum_i (\sin\alpha_i - \overline{\sin\alpha})^2},'
        r'\quad \hat o = \bar c + \hat L\,\overline{\sin\alpha}',
        r'\alpha_i = \mathrm{round}\Big(\frac{180}{\pi}\arctan\frac{\mathrm{round}(Q_{z,i}, 3)\,\lambda}{4\pi},\ 5\Big),'
        r'\qquad c_i = \mathrm{round}(\hat c_{\mathrm{fit},i},\ 3)',
        r'\texttt{g\_l2}:\ \hat L = g_{l2}\ \ (\text{Sh centres}),\qquad \texttt{g\_l3}:\ \hat L = g_{l2} - g_{l3}\ \ '
        r'(\text{Oh centres}),\qquad \text{nominal}_i = \hat o - \hat L\sin\alpha_i')
    error = r"\text{no } \sigma \text{ (unweighted; the centres' errors are not used)}"
    syms = ((r'c_i', "scan i's centre from its scan-shape fit (a box's middle, an edge's, a peak's), to 3 decimals "
                     "(the SpecPlot's scanCenter)"),
            (r'\alpha_i', "scan i's incidence from its header's Q and wavelength (alignment.incidence_deg)"),
            (r'g_{l2}, g_{l3}', "the old lengths from the header: the fit starts from them, and the old nominal "
                                "centres −g_l2 sin α (g_l3: (g_l3 − g_l2) sin α) are printed beside the new"))
    why = ("alignment.fit_g_l2 / fit_g_l3 (scipy's leastsq, Levenberg–Marquardt, on a model linear in o and L: the "
           "ordinary least-squares line of the centres on sin α), over the scans on show with a fitted centre, at two "
           "incidences or more; made on request (the Calculations tools), so whether it was is not recorded")
    return Math(value, error, syms, why=why, refs=(BEVINGTON,))


@_math(AL, 'Absorber ratio')
def _al_absorber(ctx):
    value = _rows(
        r'y_i = \ln\frac{N_i\,\bar M}{M_i\,t_i},\quad \bar M = \frac{1}{n}\sum_i M_i,\qquad R(x) = \frac{S}{r^{x}}\,'
        r'\exp\Big(-\tau\,\frac{S}{r^{x}}\Big)',
        r'(\hat S, \hat r, \hat\tau) = \arg\min \sum_i \Big(y_i - \ln S + x_i\ln r + \tau\,\frac{S}{r^{x_i}}\Big)^2',
        r'\text{from } (10^{10},\ 1.5,\ 10^{-8})\ \text{and from the data } \big(e^{y(x_{\min})},\ \max(e^{-b}, 1.01),'
        r'\ 10^{-12}\big),\ b \text{ the slope of } y \text{ on } x;\ \text{the second kept where its sum is below the '
        r"first's less } 10^{-9}\sum_i (y_i - \bar y)^2")
    error = r'\text{no } \sigma \text{ (unweighted, on } \ln \text{ of the rate; a fit that did not converge is kept and said)}'
    syms = ((r'x_i', "the absorber setting at point i (the scan's Absorber column, its first)"),
            (r'N_i, M_i, t_i', "the counter on show, Monc and Seconds at point i"),
            (r'S, r, \tau', "the source rate (counts/s), the ratio of one absorber step and the dead time (s) of a "
                            "paralysable counter"))
    why = ("alignment.fit_absorber_ratio (scipy's leastsq, the main window's calabsrat) of an absorber scan on show; "
           "made on request (the Calculations tools), so whether it was is not recorded")
    return Math(value, error, syms, why=why)


# ---- Dynamics and burns (Experiment.burn, burn_fluorescence, dynamics; lss_core.burn, trends, dynamics, dose)
DB = 'Dynamics and burns'
HURVICH = 'C. M. Hurvich and C.-L. Tsai, Biometrika 76, 297, 1989 (AICc, the small-sample correction of the criterion)'
_BURN = 'Experiment.burn'
_FLUO_BURN = 'Experiment.burn_fluorescence'
_RUN = 'Experiment.dynamics'
_SIGNAL_ROWS = (r"(r_1, r_2):\ \text{the run of rows about the maximum of the peak's row profile of } \bar F = "
                r'\frac{1}{K}\sum_k \frac{N_k}{M_k}\ \text{above } 0.1 \text{ of it, } \pm 2 \text{ rows}')
_SIGNAL_SYMBOLS = (r'(r_1, r_2)', "the signal rows (burn.signal_rows): the mean frame per monitor count, 3 × 3 "
                                  "median-filtered; the peak's columns, the run above half the column profile's "
                                  "maximum (less its median) widened by its width on each side; their row profile "
                                  "less each row's median, over 5 rows; all rows where the column or row peak is "
                                  "not 5 times its noise")


def _dyn_call(ctx):
    """(method, keywords over its defaults) of a Dynamics record's recipe (``Experiment.burn``,
    ``burn_fluorescence`` or ``dynamics``); (None, {}) where the record holds none."""
    c = ctx.call
    if not isinstance(c, dict) or c.get('method') not in ('burn', 'burn_fluorescence', 'dynamics'):
        return None, {}
    m = c['method']
    kw = dict(DEFAULTS[m])
    for name, v in zip(POSITIONAL[m], c.get('args') or ()):
        kw[name] = v
    kw.update(c.get('kwargs') or {})
    return m, kw


def _dyn_reflectivity(ctx):
    """A burn in reflectivity geometry: its frames' record is Reflectivity's (no gain, ``gain_applied`` False)."""
    return ctx.reduction == _BURN and not ctx.gain_applied


def _dyn_not(value, why, syms=(), refs=()):
    return Math(value, '', syms, applied=False, why=why, refs=refs)


@_math(DB, 'Burn frames')
def _db_frames(ctx):
    method, kw = _dyn_call(ctx)
    value = _rows(
        r"\delta \le 2^{\circ}:\ \ y_k = r_k\ \ \text{(each frame's ROI boxes over its monitor, Reflectivity's, the "
        r'scan alone; } R/R_F \text{ off)}',
        r'\delta > 2^{\circ}:\ \ y_k(Q_{xy,j}) = \frac{1}{n_k}\sum_{i=r_1}^{r_2} N_{k,ij},\quad \sigma^2_{y,k} = '
        r"\frac{1}{n_k^2}\sum_{i=r_1}^{r_2}\sigma^2_{k,ij} + (u_M\,y_k)^2\ \ \text{(the Line cuts' Pix H cut, axes Q)}",
        _SIGNAL_ROWS,
        r't_k = T_k - T_{k_0} + \frac{s_k}{2}\ \ (\text{clock}),\qquad t_k = \sum_{j<k} s_j + \frac{s_k}{2}\ \ '
        r'(\text{exposure, or the clock without per-point times})')
    syms = ((r'\delta', "the scan's Det_Th at its first frame (burn.scan_dth_deg; a GID burn above 2°)"),
            (r'r_k', "frame k's reflected intensity (I68), the absorbers out"),
            (r'N_{k,ij}, n_k', "frame k's counts and normalisation number (the Pilatus chain's)"),
            _SIGNAL_SYMBOLS,
            (r'T_k, s_k', "frame k's measured start (Experiment.point_times) and counting time (Seconds)"))
    if ctx.reduction in (_FLUO_BURN, _RUN):
        return _dyn_not(value, "%s: its exposures are put on one clock by dynamics.run (One clock), not read as a "
                               "burn's frames" % ctx.reduction, syms)
    why = ("Experiment.burn: the frames of one scan (its points), each a number (reflectivity) or a profile (GID), "
           "at the middle of its exposure since the first began (burn.frame_times)")
    if _dyn_reflectivity(ctx):
        why += "; this burn's frames are Reflectivity's (reflectivity geometry)"
    elif ctx.reduction == _BURN:
        why += "; this burn's frames are a cut's (GID geometry)"
    if method == 'burn':
        why += "; time '%s', rows %s" % (kw.get('time'), _said(kw.get('rows')))
    elif ctx.reduction == _BURN:
        why += '; the time axis and the rows are %s' % NOT_RECORDED
    return Math(value, '', syms, why=why)


_DB_SEPARATED = (
    r'S(x) = h_S\,e^{-(x - m_S)^2/2\sigma_S^2},\quad (h_S, m_S, \sigma_S, a, b) = \arg\min \sum_{|x - c^{\ast}| > '
    r'1.5\,w^{\ast}} \big(T - S - a - b\,(x - c^{\ast})\big)^2,\ \ \sigma_S \ge 1.5\,w^{\ast},\qquad P = T - S - a - '
    r'b\,(x - c^{\ast})')
_DB_FRAME = (r'y_k(x) \approx A_k\,P\Big(c + \frac{x - c - \delta_k}{w_k}\Big) + %s b_{0k} + b_{1k}\,(x - c),\quad '
             r'(A, \delta, w, %sb) = \arg\min \sum_{x\,\in\,W} \frac{(y_k - F_k)^2}{s_k^2},\ \ A \ge 0,\ |\delta| \le '
             r'20\,\Delta x,\ 0.3 \le w \le 3')


@_math(DB, 'Frame readings')
def _db_readings(ctx):
    method, kw = _dyn_call(ctx)
    from .burn import ALIASES
    est = kw.get('estimator', 'separated') if method == 'burn' else 'separated'
    est = ALIASES.get(est, est)
    head = _rows(
        r'\bar y(x) = \frac{1}{K}\sum_k y_k(x),\quad T(x) = \bar y(x) - \ell(x),\quad c = \frac{\sum_x P\,x}'
        r'{\sum_x P},\quad x \in W = [c^{\ast} - 3w^{\ast},\ c^{\ast} + 3w^{\ast}]\ \text{(inside the lit columns)}')
    if est == 'moments':
        value = _rows(head, r'I_k = \Delta x\sum_{x\in W} (y_k - \ell_k),\quad \bar x_k = \frac{\sum (y_k - \ell_k)\,x}'
                            r'{\sum (y_k - \ell_k)},\quad \mathrm{FWHM}_k = 2\sqrt{2\ln 2}\,\sqrt{m_{2,k}},\ \ m_{2,k} = '
                            r'\frac{\sum (y_k - \ell_k)(x - \bar x_k)^2}{\sum (y_k - \ell_k)}')
        error = (r'\sigma_{I,k} = \Delta x\sqrt{\sum_x c_x^2 s_{k,x}^2},\quad \sigma_{\bar x,k} = \frac{\sqrt{\sum (x - '
                 r'\bar x_k)^2 s_{k,x}^2}}{|\sum (y_k - \ell_k)|},\quad \sigma_{\mathrm{FWHM},k} = \frac{2\sqrt{2\ln 2}'
                 r'\,\sigma_{m_2}}{2\sqrt{m_{2,k}}},\ \ \sigma_{m_2} = \frac{\sqrt{\sum ((x - \bar x_k)^2 - m_{2,k})^2 '
                 r's_{k,x}^2}}{|\sum (y_k - \ell_k)|}')
        words = "the moments (the legacy burn test's arithmetic): each frame less its own chord ℓ_k"
    elif est == 'fit':
        value = _rows(head, r'(I_k, \bar x_k, \mathrm{FWHM}_k) = \text{the area, centre and FWHM of one peak fitted to '
                            r"} y_k \text{ in } W \text{ from } c \text{ (the Line cuts' peak fit)}")
        error = r"\text{the fit's covariance, not scaled (the Line cuts' Peak fits)}"
        words = "'fit': one peak of the recipe's FitOptions in each frame (fitcore.peaks.fit)"
    else:
        sep = est in ('separated', 'separated_held')
        free = est == 'separated'
        value = _rows(head, _DB_SEPARATED if sep else r'P = T\ \ (\text{the shoulder stretched with the peak})',
                      _DB_FRAME % ((r'B_k\,S(x) + ', r'B, ') if free else (r'S(x) + ', '') if sep else ('', '')),
                      r'I_k = A_k w_k\,\Delta x\sum_x P,\quad \bar x_k = c + \delta_k,\quad \mathrm{FWHM}_k = w_k\,'
                      r'\mathrm{FWHM}(P)' + (r',\quad \mathrm{shoulder}_k = B_k\,\Delta x\sum_x S' if free else ''))
        error = _rows(r'\mathrm{Cov} = \big(J^{\top} S_k^{-2} J\big)^{-1}\ \ (\text{the analytic Jacobian, } \sigma '
                      r'\text{ absolute}),\quad \sigma_{I,k} = \Delta x\sum_x P\,\sqrt{(w\sigma_A)^2 + (A\sigma_w)^2 + '
                      r'2Aw\,\mathrm{Cov}_{Aw}},\quad \sigma_{\bar x} = \sigma_\delta,\quad \sigma_{\mathrm{FWHM}} = '
                      r'\sigma_w\,\mathrm{FWHM}(P)',
                      r'\text{faint: } s^2_{k,x} = \kappa\,y_{k,x},\ \min_x y_k/\kappa < 100:\ s^2_{k,x} \leftarrow '
                      r'\max(\kappa F_{k,x},\ \kappa^2/2)\ \text{(3 times)};\quad A_k/\sigma_{A_k} < 3:\ \delta = 0,\ w = 1,'
                      r'\ A \text{ free in sign, linear least squares; } \bar x_k,\ \mathrm{FWHM}_k \text{ not read}')
        words = {'separated': "'separated' (the default): the broad shoulder S separated from the peak P of the "
                              "mean shape; each frame the peak shifted and stretched, plus B × the shoulder, free",
                 'separated_held': "'separated_held': the shoulder separated and held (B = 1)",
                 'stretched': "'stretched': the mean shape, shoulder and peak together, shifted and stretched"}[est]
        words += ("; where no shoulder is kept (fewer than 8 points outside the core, the fit failing, or its height "
                  "known to worse than ±50 %%, #187) separated is stretched") if sep else ''
    syms = ((r'y_k(x), s_{k,x}', "frame k's profile and σ on the Qxy grid (Burn frames)"),
            (r'\ell(x)', "the chord through the means of the window's first and last 3 points"),
            (r'c^{\ast}, w^{\ast}', "the strongest peak of the mean profile (peaks.find_peaks, 3 or more σ), or the "
                                    "middle of the Qxy range given"),
            (r'\Delta x', "the median step of the window's x"),
            (r'c_x', "the chord's net weights: Σ(y − ℓ) = Σ c_x y_x (#448)"),
            (r'\kappa', "the frame's count scale, med s²/y, where the errors follow the counts"))
    from .burn import COMPANION
    why = 'burn.measure_gid, %s' % words
    if est in COMPANION and (method != 'burn' or kw.get('companion', True)):
        why += '; the companion reading (%s) is measured and reported beside it' % COMPANION[est]
    if ctx.reduction in (_FLUO_BURN, _RUN) or _dyn_reflectivity(ctx):
        return _dyn_not(value, '%s: no GID profile is read by a template (%s)' % (
            ctx.reduction, 'each frame is one number, its boxes\'' if _dyn_reflectivity(ctx) else
            "the line's area is Fit lines'" if ctx.reduction == _FLUO_BURN else
            "a run's peaks are followed by their fits, One clock"), syms)
    if method != 'burn':
        why += '; the estimator is %s (the default written)' % NOT_RECORDED
    return Math(value, error, syms, why=why, refs=(BEVINGTON,))


@_math(DB, 'One clock')
def _db_clock(ctx):
    method, kw = _dyn_call(ctx)
    value = _rows(
        r't_k = \frac{T_k + s_k/2 - t_0}{60}\ \ (\text{a GID frame, min}),\qquad t_p = \frac{D_p - \Delta_{\mathrm{UTC}}'
        r' - \rho_p/2 - t_0}{60}\ \ (\text{an MCA spectrum}),\qquad t_0 = \min_{\text{scans}} (\text{first start})',
        r"y_k = \text{the Pix H cut over the run's signal rows (the mean frame of every GID frame)},\quad \bar y = "
        r'\frac{1}{K}\sum_k y_k,\ \ \bar\sigma = \frac{1}{K}\sqrt{\sum_k \sigma_k^2}',
        r'\text{the reference: the peaks of } \bar y \text{ (peaks.fit)};\ \text{each frame fitted from their centres; '
        r"track } m \text{ takes the frame's peak nearest } c_m \text{ within } \max(w, w_m)",
        r'd = \frac{2\pi}{Q_{xy}},\ \ \sigma_d = \frac{2\pi\,\sigma_Q}{Q_{xy}^2},\qquad L = \frac{0.9 \cdot 2\pi}{w},'
        r"\ \ \sigma_L = \frac{0.9 \cdot 2\pi\,\sigma_w}{w^2},\qquad a_p = \text{each spectrum's line area (Fit lines)}",
        r'D_e = \sum_{e^{\prime} \prec e} d_{e^{\prime}} + \tfrac{1}{2}\,d_e\ \ (\text{every exposure in time order, '
        r'where the dose is asked})')
    error = (r"\text{each peak's errors its fit's covariance, not scaled; a spectrum's its Fit lines'; the times "
             r'carry none}')
    syms = ((r'T_k, s_k', "a GID frame's start (the scan's point times, else its #D and the counts accumulated) and "
                          "count"),
            (r'D_p, \rho_p', "an MCA spectrum's #D, read as the moment it was saved after counting (the owner, "
                             "2026-11-28), and its real time; without #D the scan's #D and the real times "
                             "accumulated"),
            (r'\Delta_{\mathrm{UTC}}', "the SPEC file's time zone (timing.utc_offset)"),
            (r'w, Q_{xy}', "a peak's FWHM and centre (1/Å); L the apparent coherence length (Scherrer, the "
                           "resolution not taken out)"),
            (r'd_e', "exposure e's dose (Dose), at its middle d_e/2 (or the counting's part with the shutter open)"))
    why = ("dynamics.run: the GID frames' cuts and the MCA spectra of the run's scans (dynamics.classify) on one "
           "time axis, the peaks followed (dynamics.follow_peaks), the line fitted by Fit lines")
    if ctx.reduction == _BURN:
        return _dyn_not(value, "a burn test: one scan's frames on its own clock (Burn frames' t)", syms)
    if method == 'dynamics':
        why += '; rows %s%s' % (_said(kw.get('rows')), '' if kw.get('dose') is None else '; dose %s' % kw['dose'])
    elif method == 'burn_fluorescence':
        why += '; its MCA spectra only, no dose'
    return Math(value, error, syms, why=why, refs=(BEVINGTON,))


@_math(DB, 'Fluorescence burn')
def _db_fluo(ctx):
    method, kw = _dyn_call(ctx)
    value = _rows(r"t_p = 60\,t^{\mathrm{MCA}}_p\ (\mathrm{s}),\quad (y_p, \sigma_p) = \text{the line's area and "
                  r'error at spectrum } p \text{ (Fit lines, One clock)},\quad p \in \mathcal{K} \iff y_p, \sigma_p '
                  r'\text{ finite},\ \sigma_p > 0',
                  r'|\mathcal{K}| \ge 3;\ \ \text{then the Trends of } (t_p, y_p, \sigma_p)\ \text{with the errors as '
                  r'given}')
    syms = ((r't^{\mathrm{MCA}}_p', "spectrum p's middle on the run's clock (min)"),)
    why = ("burn.from_line: the fitted line of a run's spectra made a burn, its count times each spectrum's own "
           "(#@CTIME)")
    if ctx.reduction != _FLUO_BURN and ctx.reduction:
        return _dyn_not(value, '%s: not a fluorescence burn' % ctx.reduction, syms)
    if method == 'burn_fluorescence' and kw.get('window') is not None:
        why += '; the window %s' % _said(kw['window'])
    return Math(value, '', syms, why=why)


@_math(DB, 'Trends')
def _db_trends(ctx):
    method, kw = _dyn_call(ctx)
    scatter = (kw.get('trend_errors') or ('given' if _dyn_reflectivity(ctx) else 'scatter')) == 'scatter' \
        if method == 'burn' else not (_dyn_reflectivity(ctx) or ctx.reduction == _FLUO_BURN)
    value = _rows(
        r'f \in \big\{c,\ c + s\,t,\ a\,e^{kt},\ a_1 e^{k_1 t} + a_2 e^{k_2 t}\big\},\quad |k| \le 1/\tau_{\min},\ '
        r'\tau_{\min} = 3\operatorname*{med}\Delta t,\qquad \hat\theta_f = \arg\min \chi^2_f,\ \ \chi^2_f = \sum_k '
        r'\frac{(y_k - f(t_k))^2}{\sigma_k^2}',
        r'\mathrm{AICc}_f = \frac{\chi^2_f}{\hat c} + 2k^{\prime} + \frac{2k^{\prime}(k^{\prime} + 1)}{n - k^{\prime} - '
        r'1},\quad \omega_f = \frac{e^{-\Delta_f/2}}{\sum e^{-\Delta/2}},\quad \text{stable} \iff \mathrm{AICc}_c - '
        r'\mathrm{AICc}_{c + st} \le 2',
        (r'\text{scatter: } \sigma_k \leftarrow \sigma_k\sqrt{\chi^2_G/\nu_G},\ \ \chi^2_f \leftarrow \chi^2_f\,\nu_G/'
         r'\chi^2_G,\ \ \hat c = 1,\ k^{\prime} = k' if scatter else
         r'\hat c = \max(1, \chi^2_G/\nu_G),\ \ k^{\prime} = k + [\hat c > 1]\ \ (\text{QAICc above 1})'),
        r't_c = \min\big\{t:\ |f(t) - f(0)| \ge q\,\mathrm{scale}\big\},\quad \text{confident: the } (1 - '
        r'\mathrm{conf})\ \text{quantile of } t_c \text{ over 2000 draws } \theta \sim \mathcal{N}(\hat\theta, '
        r'\mathrm{Cov})')
    error = (r'\mathrm{Cov}_f = \big(J^{\top}\Sigma^{-1}J\big)^{-1}\ \times\ ' +
             (r'\frac{\chi^2_G}{\nu_G}\ \ (\text{scatter: the errors only as weights})' if scatter else
              r'\hat c\ \ (\text{QAICc: up where } \chi^2_G/\nu_G > 1)'))
    syms = ((r'G', "the most general model fitted within the τ bound (most parameters, least χ²)"),
            (r'k, n', "a model's parameters and the points"),
            (r'q, \mathrm{scale}', "the threshold (5 %) and what the change is measured against: |f(0)| (intensity, "
                                   "width), the mean FWHM (position)"),
            (r'f', "for t_c: the least AICc of the models that can change within the bound (the line where the "
                   "constant beats them)"))
    how = ("burn.analyse: trends.compare for each quantity against the time (or the dose) since the first exposure "
           "began; the constant and the line by weighted linear least squares, the exponentials from a grid of "
           "rates refined by curve_fit (σ absolute); a fit at the τ bound kept, never the default")
    how += ("; the errors 'scatter' (a GID burn's default, the owner 2026-11-21): the frames' σ only as relative "
            "weights, their scale and the covariances from the scatter about G, up or down" if scatter else
            "; the errors as given (reflectivity and fluorescence burns), with QAICc and the covariances times "
            "c = χ²/ν of G where that is above 1 (Burnham and Anderson §6.2): a misfit scaling, up only, not in "
            "#799's list")
    if ctx.reduction == _RUN:
        return _dyn_not(value, "a Dynamics run: its tracks are drawn against time, no trend is fitted "
                               "(dynamics.run)", syms, (BURNHAM, HURVICH))
    if method == 'burn':
        how += '; threshold %g, confidence %g' % (float(kw.get('threshold')), float(kw.get('confidence')))
    elif method is None and ctx.reduction == _BURN:
        how += '; the error mode is %s (the default written)' % NOT_RECORDED
    return Math(value, error, syms, why=how, refs=(BURNHAM, HURVICH, BEVINGTON))


@_math(DB, 'Dose')
def _db_dose(ctx):
    method, kw = _dyn_call(ctx)
    value = _rows(
        r'd_i = \frac{M_i}{\phi_i\,A}\ \ (\text{photons}),\quad \phi_i = \frac{1}{q(E)\,(S/500\ \mathrm{nA/V})\,'
        r'\gamma\,(1 - D/r_i)},\ \ r_i = \frac{M_i}{t_i};\qquad d_i = \frac{M_i}{A\,g}\ \ (\text{Monc counts at 5 '
        r'}\mu\mathrm{A/V})',
        r'd_i \leftarrow d_i\,\frac{\sin\alpha_i}{W H}\ \ (\text{per mm}^2),\qquad D_i = \sum_{j<i} d_j + '
        r'\tfrac{1}{2}\,d_i\ \ (\text{at the middle of each exposure, the shutter closed between them})',
        r'\text{shutter open: } d_i \leftarrow d_i\,\frac{T_{i+1} - T_i}{t_i},\ \ \text{to its middle } \tfrac{1}{2}'
        r'\,d_i^{\mathrm{counting}}')
    error = r"\text{no } \sigma;\ \text{the flux route's bounds (} \pm 3.6\,\% \text{ below 13 keV) a common scale}"
    syms = ((r'M_i, t_i', "point i's Monc and Seconds"),
            (r'A', "the scan's absorbers' factor at its #A setting and energy: the calibrated foils whatever the "
                   "preference says (dose.absorber_factor as Experiment.burn calls it; decision 4 of the "
                   "walkthrough's section 6)"),
            (r'q(E), \gamma, D', "the chamber's photons-to-counts table at the energy, its gas at the table's "
                                 "conditions and Monc's dark rate (flux.photon_factor, route D); a point at or below "
                                 "the dark rate gives 0"),
            (r'S, g', "Monc's gain (A/V) and its factor S_ref/S; monitor counts where the gain or the energy is "
                      "not known"),
            (r'\alpha_i, W, H', "point i's incidence and the beam's width and height (Beam width, Beam height)"))
    why = "dose.scan_dose (Experiment.dose) of the scan's points: photons through the absorbers, or Monc counts"
    if ctx.reduction == _FLUO_BURN:
        return _dyn_not(value, 'a fluorescence burn: dynamics.run is called without a dose', syms)
    if ctx.reduction == _RUN:
        if method == 'dynamics' and kw.get('dose') is None:
            return _dyn_not(value, 'the recipe asks for no dose (dose None)', syms)
        why += ("; the run's exposures in time order, an MCA scan's wavelength, gain and motors borrowed from the "
                "GID scan before it" + ('' if method == 'dynamics' else '; whether a dose was asked is %s'
                                        % NOT_RECORDED))
    elif ctx.reduction == _BURN:
        why += ('; a burn works it out whenever it can (its axis where axis=%r)' % kw.get('axis') if method == 'burn'
                else '; a burn works it out whenever it can')
    return Math(value, error, syms, why=why)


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
        m['refs'] = tuple(m.get('refs', ()))                 # a derivation of version 1 has none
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
            for ref in o.math.refs:
                lines.append('   source: %s' % ref)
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
    if o.math.refs:
        out.append(r'\\ Source: ' + '; '.join(tex(r) for r in o.math.refs) + '.')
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
        '\u2082': r'$_2$', '\u27e8': r'$\langle$', '\u27e9': r'$\rangle$', '\u221e': r'$\infty$',
        '\u2013': '--', '\u2113': r'$\ell$', '\u2202': r'$\partial$',      # GID's words (#960 item 5)
        # dashes, menu paths and quotes (#960: 'scans 1\u20132' and 'File \u203a Export' printed as '?')
        '\u2014': '---', '\u203a': r'\guilsinglright{}', '\u2039': r'\guilsinglleft{}',
        '\u2018': '`', '\u2019': "'", '\u201c': '``', '\u201d': "''"}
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


def derive(prov, experiment=None, own=True):
    """The ``Derivation`` of a result from its ``Provenance``: each step of its chain with its mathematics under the
    resolved settings and the values its rows used, then the experiment's own steps (``EXPERIMENT_OF``; ``_own``:
    their formulas where written, #960 item 5, else "formula to come"). A record of parts gives one Derivation per
    part, each its chain only, and the experiment's own steps once, after them, where they act on what the parts'
    chains gave (the frames' and the background's, #961 row 4). ``own``: False leaves the own steps out."""
    experiment = experiment or EXPERIMENT_OF.get(prov.reduction, '')
    if prov.parts:
        parts = tuple(derive(p, experiment, own=False) for p in prov.parts)
        return Derivation(prov.reduction, '', prov.describe(), _own(experiment, prov) if own else (), parts,
                          tuple(prov.notes), sum(p.rows for p in parts))
    ctx = Context(prov.pre, prov.kind, tuple(prov.rows), getattr(prov, 'flat_field_reading', '') or '',
                  getattr(prov, 'errors', '') or '', prov.divided_by, prov.gain_applied)
    ops = []
    # a background part (#961 row 4): B is made by the whole chain (Experiment._background_image), and no more
    background = prov.reduction == prereduce.BACKGROUND
    for step in chains.CHAINS[prov.kind] if background else _chain_steps(prov.kind, experiment):
        m = MATH[(prov.kind, step.name)](ctx)
        ops.append(Operation(prov.kind, step.name, step.function, step.gives, m, _settings(step, prov.pre),
                             _values(prov.kind, step.name, prov.rows)))
    if not background and own:
        ops += _own(experiment, prov)
    return Derivation(prov.reduction, prov.kind, prov.describe(), tuple(ops), (), tuple(prov.notes), len(prov.rows))


def own_context(prov):
    """The ``Context`` of an experiment's own steps for the record ``prov``: the settings, rows, reading and error
    model of its frames (its first part that is not a background, or itself), the factor and rows of its background
    part, and the recipe's call that made it (``call_of``) with all of its calls (``calls_of``), the error model's
    terms, the rows left out, the monitor rule as the reduction took it and what it found (``results``: each the
    record's, else its frames')."""
    parts = prov.parts or (prov,)
    back = next((p for p in parts if p.reduction == prereduce.BACKGROUND), None)
    main = next((p for p in parts if p.reduction != prereduce.BACKGROUND), prov)
    em = prov.error_model if isinstance(prov.error_model, dict) else main.error_model
    rule = prov.monitor_rule if isinstance(prov.monitor_rule, dict) else main.monitor_rule
    return Context(main.pre, main.kind, tuple(main.rows), getattr(main, 'flat_field_reading', '') or '',
                   getattr(main, 'errors', '') or '', main.divided_by, main.gain_applied, prov.reduction,
                   call_of(prov), None if back is None else back.background_factor,
                   () if back is None else tuple(back.rows),
                   (em or {}).get('terms') if isinstance(em, dict) else None,
                   tuple(x for p in parts for x in p.left_out), calls_of(prov),
                   rule if isinstance(rule, dict) else None,
                   results=dict(getattr(prov, 'results', None) or getattr(main, 'results', None) or {}))


def _written(fn, ctx):
    """``fn(ctx)``; where the recipe's values cannot be read into the formula (a recipe is a file a user can edit),
    the general formula, as without a recipe, its ``why`` saying so: a derivation never stops a save or an export."""
    try:
        return fn(ctx)
    except (TypeError, ValueError, KeyError, IndexError, AttributeError) as e:
        m = fn(dataclasses.replace(ctx, call=None, calls=()))
        return dataclasses.replace(m, why="%s (the recipe's values could not be read: %s)" % (m.why, e))


def _own(experiment, prov):
    """The experiment's own steps (``chains.EXPERIMENTS``) for the record ``prov``: each with its mathematics where
    ``MATH`` holds it, keyed (experiment, step), and the values it used (``_own_values``); "formula to come" for the
    experiments not written yet (#960 item 5)."""
    red = chains.EXPERIMENTS.get(experiment)
    if red is None:
        return ()
    ctx = own_context(prov)
    out = []
    for s in red.steps:
        fn = MATH.get((experiment, s.name))
        m = Math(why=TO_COME) if fn is None else _written(fn, ctx)
        vals = _own_values(experiment, s.name, ctx) if fn is not None and m.applied else ()
        out.append(Operation(experiment, s.name, s.function, s.gives, m, _settings(s, prov.pre), vals))
    return tuple(out)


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
