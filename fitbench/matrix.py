"""The test matrix: which (data source, experiment type, method) cells the studies cover, and the gaps.

A cell gap is a data source and experiment type that no method of an engine has been scored on. An option gap
is an option an engine in the repository supports that none of its scored methods uses."""

GAP_KEYS = ('kind', 'source', 'experiment', 'engine', 'choice', 'option', 'reason')
REASONS = ('no data yet', 'engine planned', 'not run', 'never tested')


def covered(reg):
    """The (source, experiment, method) cells some study covers.

    A study with runs covers, for each run, the run's (source, experiment) pairs with the run's methods. A study
    without runs (no committed score files) covers its own pairs with all its methods."""
    out = set()
    runs_of = {}
    for r in getattr(reg, 'runs', ()):
        runs_of.setdefault(r.study, []).append(r)
    for st in reg.studies:
        if st.id in runs_of:
            for r in runs_of[st.id]:
                for s, x in r.pairs():
                    for m in r.methods:
                        out.add((s, x, m))
            continue
        pairs = st.cells or tuple((s, x) for s in st.sources for x in st.experiments)
        for s, x in pairs:
            for m in st.methods:
                out.add((s, x, m))
    return out


def scored_methods(reg):
    """The ids of the methods some study scores (a study with no scores shows figures only)."""
    return {m for st in reg.studies if st.scores for m in st.methods}


def _row(kind, source='', experiment='', engine='', choice='', option='', reason=''):
    return dict(zip(GAP_KEYS, (kind, source, experiment, engine, choice, option, reason)))


def gaps(reg):
    """One row per gap (keys GAP_KEYS), sorted by reason (not run, never tested, no data yet, engine planned), then kind, source,
    experiment, engine, choice, option.

    A data source still waiting for contributions has no data for any engine, so it gives one row per experiment
    type with the engine left empty (any engine) and the reason 'no data yet'."""
    engine_of = {m.id: m.engine for m in reg.methods}
    done = {(s, x, engine_of[m]) for s, x, m in covered(reg) if m in engine_of}
    rows = []
    for src in reg.sources:
        for x in reg.experiments:
            if src.status == 'contributions':
                rows.append(_row('cell', src.id, x.id, reason='no data yet'))
                continue
            for g in reg.engines:
                if (src.id, x.id, g.id) in done:
                    continue
                rows.append(_row('cell', src.id, x.id, g.id,
                                 reason='engine planned' if g.status == 'planned' else 'not run'))
    scored = scored_methods(reg)
    for g in reg.engines:
        if g.status != 'in_repo' or g.id in ('recommender', 'ml_recommender'):
            continue        # a recommender delegates: its options are the engines' (their own gaps)
        used = {(c, o) for m in reg.methods if m.engine == g.id and m.id in scored
                for c, o in m.choices.items() if o is not None}
        for c, opts in g.supports.items():
            for o in opts:
                if (c, o) not in used:
                    rows.append(_row('option', engine=g.id, choice=c, option=o, reason='never tested'))
    # the gaps a reader can act on first: not run, never tested, then no data yet, engine planned
    order = {'not run': 0, 'never tested': 1, 'no data yet': 2, 'engine planned': 3}
    rows.sort(key=lambda r: (order.get(r['reason'], 9),) + tuple(r[k] for k in GAP_KEYS[:6]))
    return rows
