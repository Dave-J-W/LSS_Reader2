"""The registry's entry types and its cross-reference check. Entries are plain data: the modules sources,
conditions, experiments, choices, engines, methods and studies each hold one tuple of them."""
import types
from dataclasses import dataclass, field

SCORES = ('bias', 'self_bias', 'precision', 'pull_sd', 'coverage', 'worst_point', 'shape_chi2', 'false_signal',
          'detection_power', 'failure_rate', 'time')
SOURCE_STATUS = ('in_repo', 'contributions')
ENGINE_STATUS = ('in_repo', 'planned')
KINDS = ('sources', 'axes', 'experiments', 'choices', 'engines', 'methods', 'studies')


def _read_only(entry, *names):
    """Replace each named dict field of a frozen entry by a read-only copy."""
    for n in names:
        object.__setattr__(entry, n, types.MappingProxyType(dict(getattr(entry, n))))


@dataclass(frozen=True)
class Option:
    id: str
    label: str
    note: str = ''


@dataclass(frozen=True)
class Choice:
    id: str
    label: str
    options: tuple
    note: str = ''


@dataclass(frozen=True)
class DataSource:
    id: str
    label: str
    truth: str
    today: str
    status: str


@dataclass(frozen=True)
class Level:
    id: str
    label: str


@dataclass(frozen=True)
class ConditionAxis:
    id: str
    label: str
    levels: tuple
    note: str = ''


@dataclass(frozen=True)
class ExperimentType:
    id: str
    label: str
    matters: str
    win_condition: str
    structure: str
    appropriate: dict
    scores: tuple
    note: str = ''

    def __post_init__(self):
        _read_only(self, 'appropriate')

    def __hash__(self):
        return hash(self.id)


@dataclass(frozen=True)
class Engine:
    id: str
    label: str
    status: str
    package: str
    supports: dict
    note: str = ''

    def __post_init__(self):
        _read_only(self, 'supports')

    def __hash__(self):
        return hash(self.id)


@dataclass(frozen=True)
class Method:
    id: str
    engine: str
    label: str
    choices: dict
    params: dict = field(default_factory=dict)
    note: str = ''

    def __post_init__(self):
        _read_only(self, 'choices', 'params')

    def __hash__(self):
        return hash(self.id)

    def key(self) -> tuple:
        """The method's cache key for results."""
        return (self.id,)


@dataclass(frozen=True)
class Study:
    id: str
    label: str
    tools: tuple
    results: tuple
    docs: tuple
    sources: tuple
    experiments: tuple
    conditions: tuple
    methods: tuple
    scores: tuple
    note: str = ''
    cells: tuple = ()      # (source, experiment) pairs actually run; empty: every pair of sources x experiments


class Registry:
    def __init__(self, sources, axes, experiments, choices, engines, methods, studies):
        self.sources, self.axes, self.experiments = tuple(sources), tuple(axes), tuple(experiments)
        self.choices, self.engines, self.methods, self.studies = (tuple(choices), tuple(engines), tuple(methods),
                                                                  tuple(studies))

    def by_id(self, kind, id_):
        if kind not in KINDS:
            raise KeyError('no kind %r (one of %s)' % (kind, ', '.join(KINDS)))
        for e in getattr(self, kind):
            if e.id == id_:
                return e
        raise KeyError('%s: no %r' % (kind, id_))

    def validate(self):
        p = []
        ids = {}
        for kind in KINDS:
            seen = set()
            for e in getattr(self, kind):
                if e.id in seen:
                    p.append('%s: duplicate id %r' % (kind, e.id))
                seen.add(e.id)
            ids[kind] = seen
        options = {c.id: {o.id for o in c.options} for c in self.choices}

        def check_options(where, mapping, allow_none=False):
            for cid, opts in mapping.items():
                if cid not in options:
                    p.append('%s: unknown choice %r' % (where, cid))
                    continue
                for o in (opts if isinstance(opts, tuple) else (opts,)):
                    if o is None and allow_none:
                        continue
                    if o not in options[cid]:
                        p.append('%s: choice %r has no option %r' % (where, cid, o))

        for s in self.sources:
            if s.status not in SOURCE_STATUS:
                p.append('source %r: status %r is not one of %s' % (s.id, s.status, SOURCE_STATUS))
        for x in self.experiments:
            check_options('experiment %r' % x.id, x.appropriate)
            for sc in x.scores:
                if sc not in SCORES:
                    p.append('experiment %r: unknown score %r' % (x.id, sc))
        for g in self.engines:
            if g.status not in ENGINE_STATUS:
                p.append('engine %r: status %r is not one of %s' % (g.id, g.status, ENGINE_STATUS))
            check_options('engine %r' % g.id, g.supports)
        for m in self.methods:
            if m.engine not in ids['engines']:
                p.append('method %r: unknown engine %r' % (m.id, m.engine))
                continue
            missing = set(options) - set(m.choices)
            for cid in sorted(missing):
                p.append('method %r: choice %r is not set (use None if it does not apply)' % (m.id, cid))
            check_options('method %r' % m.id, m.choices, allow_none=True)
            eng = self.by_id('engines', m.engine)
            for cid, o in m.choices.items():
                if o is not None and cid in options and o in options[cid] and o not in eng.supports.get(cid, ()):
                    p.append('method %r: engine %r does not support %s=%s' % (m.id, m.engine, cid, o))
        for st in self.studies:
            for kind, refs in (('sources', st.sources), ('experiments', st.experiments), ('axes', st.conditions),
                               ('methods', st.methods)):
                for r in refs:
                    if r not in ids[kind]:
                        p.append('study %r: unknown %s entry %r' % (st.id, kind, r))
            for sc in st.scores:
                if sc not in SCORES:
                    p.append('study %r: unknown score %r' % (st.id, sc))
            for cell in st.cells:
                if len(cell) != 2 or cell[0] not in st.sources or cell[1] not in st.experiments:
                    p.append('study %r: cell %r is not a (source, experiment) pair of its own lists' % (st.id, cell))
        return p


def default_registry():
    from fitbench import sources, conditions, experiments, choices, engines, methods, studies
    return Registry(sources.SOURCES, conditions.AXES, experiments.EXPERIMENTS, choices.CHOICES, engines.ENGINES,
                    methods.METHODS, studies.STUDIES)
