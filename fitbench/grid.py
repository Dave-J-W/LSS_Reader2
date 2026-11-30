"""The equal-terms grid: from each in-repo engine's base, one choice changed at a time (spec section 6b).

    methods(bench) -> [method id]            the base ids and every runnable one-factor id, without duplicates
    variants(bench) -> [Variant]             the runnable one-factor changes, each with its base
    not_runnable(bench) -> [(engine, choice, option, reason)]
    args(bench), command(bench, out)         the xrf_tune.py stage 'grid' that runs them

**The base is each engine's tuned id with the reference's choices** (fitbench.adapters.REFERENCE gives the plain
reference ids). The tuned function has a knob for every setting, so starting from it every change keeps all the
other knob settings the same (``adapters.one_factor(..., near=base)``). The plain ids relate to the bases thus:
plain ``pymca`` is the same computation as ``pymca:tails=0/bg=s30``; plain ``xeray`` and ``larch`` differ from
their bases only in the error they report, and appear in the grid as that change; plain ``pyxrf`` is a different
computation from the tuned PyXRF, so its one choice (no error reported) cannot be made as one factor.

A change the tools cannot make, or cannot make as one factor, stays in ``not_runnable`` with its reason: it is
never dropped silently. On the blanks bench Larch fitting each spectrum alone (``each=1``) is left out: it takes
hours there.

Both benches run through tests/tools/xrf_tune.py (the shootout alone cannot run tuned ids), stage 'grid': the
synthetic spectra with the committed seed (20 series of 10 per condition, 10 per XFNTR curve), and the held-out
real blanks with a synthetic line (20 series of 10 per condition), with ``--robust``. Each bench is given only
the arguments that act on it (``BENCH_ARGS``)."""
from collections import namedtuple

from fitbench import adapters

BENCHES = ('synthetic', 'blanks')
TOOL = 'tests/tools/xrf_tune.py'

# each engine's base: the tuned id with the plain reference id's choices but the error from the fit (and, for
# PyXRF, the tuned computation)
GRID_BASE = {
    'reader': 'p1p3',
    'xeray': 'xeray:win=2/wt=0',
    'pymca': 'pymca:tails=0/bg=s30',
    'pyxrf': 'pyxrf:bgw=0.5/wt=data',
    'larch': 'larch:scatter=full/each=0',
}

# changes the adapters realise, but not as one factor from the base: the only id with the choice is a plain id of
# another function
CONFOUNDED = {
    ('pyxrf', 'error', 'none'):
        'only the untuned PyXRF reports no error, and it is a different computation from the base, so the change '
        'would not be one factor',
}
# changes left out of a bench, with why
LEFT_OUT = {
    'blanks': {('larch', 'series', 'each'): 'left out on the blanks bench: Larch fitting each spectrum alone takes '
                                            'hours there'},
}

# each bench's own arguments: only those that act on it
BENCH_ARGS = {
    'synthetic': ('--replicates', '20', '--series-replicates', '10', '--robust'),
    'blanks': ('--blank-replicates', '20', '--robust'),
}

Variant = namedtuple('Variant', 'engine choice option base method')


def _check(bench):
    if bench not in BENCHES:
        raise ValueError('no bench %r (one of %s)' % (bench, ', '.join(BENCHES)))


def _rows(bench):
    """Every one-factor change of every engine: (engine, choice, option, method id | None, reason)."""
    _check(bench)
    out = []
    for e, base in GRID_BASE.items():
        for ch, o, mid, why in adapters.one_factor(e, base):
            key = (e, ch, o)
            if mid is not None and key in CONFOUNDED:
                mid, why = None, CONFOUNDED[key]
            elif mid is not None and key in LEFT_OUT.get(bench, {}):
                mid, why = None, LEFT_OUT[bench][key]
            out.append((e, ch, o, mid, why))
    return out


def variants(bench):
    """The runnable one-factor changes on a bench, as ``Variant(engine, choice, option, base, method)``."""
    return [Variant(e, ch, o, GRID_BASE[e], mid) for e, ch, o, mid, _ in _rows(bench) if mid is not None]


def not_runnable(bench):
    """The one-factor changes the grid cannot run on a bench: ``[(engine, choice, option, reason)]``."""
    return [(e, ch, o, why) for e, ch, o, mid, why in _rows(bench) if mid is None]


def methods(bench):
    """Every base id and every runnable one-factor id on the bench, each once, in engine order."""
    out = []
    for e, base in GRID_BASE.items():
        for m in [base] + [v.method for v in variants(bench) if v.engine == e]:
            if m not in out:
                out.append(m)
    return out


def args(bench):
    """xrf_tune.py's arguments for the bench's grid, without --out and --jobs."""
    _check(bench)
    return ('--bench', bench, '--stage', 'grid') + BENCH_ARGS[bench] + ('--methods', ','.join(methods(bench)))


def command(bench, out):
    """The tool command that runs the bench's grid (from the repository root, with the fitting environment's
    interpreter); it writes into ``out``/grid_synthetic or ``out``/grid_blanks."""
    return [TOOL, '--out', str(out)] + list(args(bench))
