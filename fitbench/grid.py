"""The equal-terms grid: from each in-repo engine's base, one choice changed at a time (spec section 6b).

    methods(bench, part=1) -> [method id]    the base ids and every runnable one-factor id, without duplicates
    variants(bench, part=1) -> [Variant]     the runnable one-factor changes, each with its base
    not_runnable(bench, part=1) -> [(engine, choice, option, reason)]
    args(bench, part=1), command(bench, out, part=1)   the xrf_tune.py stage 'grid' that runs them
    folder(bench, part=1) -> 'grid_<bench>' or 'grid_<bench>_<part>'

**Two grid runs per bench.** Part 1 (the first grid, committed as it ran) changes one choice from each engine's
base (``GRID_BASE``). Part 2 holds what changed or was added since: the changes from a base that fits each
spectrum alone (``EACH_BASE``: the reader and Larch; Larch on the synthetic bench only), and the first grid's
changes whose tool code changed (``RERUN``: PyXRF's Si escape, which now keeps the first fit when the escape
ratio clamps to 0), each with its base. fitbench.paired pairs rows within one run only, and where a change is in
both parts, part 2's pairs replace part 1's.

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

# part 2: each engine's base that fits each spectrum alone, for the engines whose GRID_BASE takes the series step
# (PyMca, XeRay and PyXRF have no such base: XeRay and PyMca already fit each spectrum alone, PyXRF has no knob)
EACH_BASE = {
    'reader': 'readereach:m=p1p3',
    'larch': 'larch:scatter=full/each=1',
}
# part 2 also re-runs these first-grid changes (engine, choice, option), from their GRID_BASE, because the tool's
# code for them changed after the first grid (backlog, phase 3 first review, item 14)
RERUN = {
    ('pyxrf', 'escape', 'model'): "PyXRF's Si escape now keeps the first fit when the escape ratio clamps to 0",
}
PARTS = (1, 2)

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
# part 2's each-spectrum bases left out of a bench, with why (every change from them is then left out too)
EACH_LEFT_OUT = {
    'blanks': {'larch': 'left out on the blanks bench: Larch fitting each spectrum alone takes hours there'},
}

# each bench's own arguments: only those that act on it
BENCH_ARGS = {
    'synthetic': ('--replicates', '20', '--series-replicates', '10', '--robust'),
    'blanks': ('--blank-replicates', '20', '--robust'),
}

Variant = namedtuple('Variant', 'engine choice option base method')


def _check(bench, part=1):
    if bench not in BENCHES:
        raise ValueError('no bench %r (one of %s)' % (bench, ', '.join(BENCHES)))
    if part not in PARTS:
        raise ValueError('no grid part %r (one of %s)' % (part, ', '.join(map(str, PARTS))))


def bases(part=1):
    """{engine: base id} of a part's new bases: GRID_BASE for part 1, EACH_BASE for part 2 (whose re-run changes
    keep their GRID_BASE)."""
    return dict(GRID_BASE) if part == 1 else dict(EACH_BASE)


def _rows(bench, part=1):
    """Every one-factor change of the part: (engine, choice, option, base, method id | None, reason)."""
    _check(bench, part)
    out = []
    if part == 1:
        todo = [(e, b, None) for e, b in GRID_BASE.items()]
    else:
        todo = [(e, GRID_BASE[e], set(k for k in RERUN if k[0] == e)) for e in GRID_BASE
                if any(k[0] == e for k in RERUN)]
        todo += [(e, b, None) for e, b in EACH_BASE.items()]
    for e, base, only in todo:
        for ch, o, mid, why in adapters.one_factor(e, base):
            key = (e, ch, o)
            if only is not None and key not in only:
                continue
            if mid is not None and key in CONFOUNDED:
                mid, why = None, CONFOUNDED[key]
            elif mid is not None and part == 1 and key in LEFT_OUT.get(bench, {}):
                mid, why = None, LEFT_OUT[bench][key]
            elif part == 2 and only is None and e in EACH_LEFT_OUT.get(bench, {}):
                mid, why = None, EACH_LEFT_OUT[bench][e]
            out.append((e, ch, o, base, mid, why))
    return out


def variants(bench, part=1):
    """The runnable one-factor changes of a part on a bench, as ``Variant(engine, choice, option, base,
    method)``."""
    return [Variant(e, ch, o, b, mid) for e, ch, o, b, mid, _ in _rows(bench, part) if mid is not None]


def not_runnable(bench, part=1):
    """The one-factor changes of a part the grid cannot run on a bench: ``[(engine, choice, option, reason)]``
    (part 2's are the changes from EACH_BASE)."""
    return [(e, ch, o, why) for e, ch, o, b, mid, why in _rows(bench, part) if mid is None]


def methods(bench, part=1):
    """Every base id and every runnable one-factor id of the part on the bench, each once, in engine order (a
    part-2 base whose every change is left out is not run)."""
    vs = variants(bench, part)
    out = []
    for e in GRID_BASE:
        if part == 1:
            heads = [GRID_BASE[e]]
        else:
            heads = sorted({v.base for v in vs if v.engine == e}, key=lambda b: b != GRID_BASE[e])
        for m in heads + [v.method for v in vs if v.engine == e]:
            if m not in out:
                out.append(m)
    return out


def folder(bench, part=1):
    """The run's sub-folder of --out: grid_<bench> for part 1, grid_<bench>_<part> after."""
    _check(bench, part)
    return 'grid_' + bench + ('' if part == 1 else '_%d' % part)


def args(bench, part=1):
    """xrf_tune.py's arguments for the bench's grid part, without --out and --jobs (part 2 names its
    sub-folder with --grid-name; part 1 keeps the first grid's arguments exactly)."""
    _check(bench, part)
    name = () if part == 1 else ('--grid-name', folder(bench, part))
    return (('--bench', bench, '--stage', 'grid') + BENCH_ARGS[bench] + name
            + ('--methods', ','.join(methods(bench, part))))


def command(bench, out, part=1):
    """The tool command that runs the bench's grid part (from the repository root, with the fitting
    environment's interpreter); it writes into ``out``/``folder(bench, part)``."""
    return [TOOL, '--out', str(out)] + list(args(bench, part))
