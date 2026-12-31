"""lss_core.chains (#938, stage 6 of the pre-reduction refactor #929): the pre-reduction chains as data agree with the
code.

- Every function a step names exists (its module imported, its qualname walked).
- A reduction calls every function of its chain: a cut on the public NX file (Pilatus frames), Fluorescence on a
  synthetic MCA set (Vortex spectra) and a curve on NX (SPEC columns), traced with ``sys.setprofile``. A step that the
  code no longer goes through fails here until the lists say so.
- Every setting a step reads is a field of ``PreReduction``, and every field is read by some step, so that a new
  setting cannot be added without saying where it acts.
- The flow charts are well formed (each node and arrow on its own line, every arrow between nodes that exist) and,
  with the page, name every step.

``docs/chains.md``, the page ``python -m lss_core.chains`` prints, is compared with the lists only before a release
(``pytest -m release``; AGENTS.md rule 11), never per commit.
"""
import dataclasses
import importlib
import os
import re
import subprocess
import sys

import pytest

from lss_core import chains
from lss_core.prereduce import PreReduction

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
FIELDS = {f.name for f in dataclasses.fields(PreReduction)}


def _resolve(path):
    """The object 'module:qualname' names (AssertionError for a malformed name, ImportError or AttributeError for one
    that does not exist)."""
    module, sep, qualname = path.partition(':')
    assert sep and module and qualname and ':' not in qualname, path
    obj = importlib.import_module(module)
    for part in qualname.split('.'):
        obj = getattr(obj, part)
    return obj


def _code(path):
    """The code object a call of the function ``path`` names runs (a class's ``__init__``)."""
    obj = _resolve(path)
    if isinstance(obj, type):
        obj = obj.__init__
    return obj.__code__


def _called(run):
    """The code objects of the Python functions ``run()`` calls in this thread."""
    seen = set()

    def hook(frame, event, arg):
        if event == 'call':
            seen.add(frame.f_code)

    old = sys.getprofile()
    sys.setprofile(hook)
    try:
        run()
    finally:
        sys.setprofile(old)
    return seen


def _missing(kind, seen):
    return [s.name for s in chains.CHAINS[kind] if _code(s.function) not in seen]


# ---------------------------------------------------------------- the lists and the code

def test_every_function_named_exists():
    for where, step in chains.steps():
        assert callable(_resolve(step.function)), (where, step.name, step.function)


def test_every_setting_read_is_a_field_and_every_field_is_read():
    for where, step in chains.steps():
        assert isinstance(step.reads, tuple), (where, step.name)
        assert set(step.reads) <= FIELDS, (where, step.name, sorted(set(step.reads) - FIELDS))
    assert set(chains.fields()) == FIELDS, 'say where each new setting acts: %s' % sorted(FIELDS - set(chains.fields()))
    assert list(chains.fields()) == [f.name for f in dataclasses.fields(PreReduction)]   # in the object's order
    assert {f for f in FIELDS if chains.readers(f)} == FIELDS


def test_the_lists_are_well_formed():
    assert list(chains.CHAINS) == ['pilatus', 'vortex', 'columns'] == list(chains.TITLES) == list(chains.ABOUT)
    for kind, chain in chains.CHAINS.items():
        assert chain and len({s.name for s in chain}) == len(chain), kind
    for name, red in chains.EXPERIMENTS.items():
        assert red.chains and set(red.chains) <= set(chains.CHAINS), name
        assert red.steps and len({s.name for s in red.steps}) == len(red.steps), name
        if red.after:                     # a step of its one chain
            assert len(red.chains) == 1 and red.after in [s.name for s in chains.CHAINS[red.chains[0]]], name
    for where, step in chains.steps():
        assert step.name.strip() and step.gives.strip(), (where, step)


def test_every_experiment_the_walkthrough_names_is_listed():
    """Section 4 of docs/notes/2026-12-27-pre-reduction-walkthrough.md, the experiments after the pre-reduction."""
    for name in ('Reflectivity', 'GID', 'GIXOS and the diffuse track', 'GISAXS', 'Line cuts', 'Fluorescence (XFNTR)',
                 'EXAFS', 'Alignment', 'Dynamics and burns', 'The timeline'):
        assert name in chains.EXPERIMENTS, name


@pytest.fixture(scope='module')
def nx():
    from lss_core.experiment import Experiment
    return Experiment(NX)


def test_a_cut_goes_through_every_step_of_the_pilatus_chain(nx):
    """The exact flat field asked for, so that the trace does not hang on the global an earlier test may have set."""
    seen = _called(lambda: nx.cut([6], 'Pix V', (90, 100), pre=PreReduction(flat_field='exact')))
    assert _missing('pilatus', seen) == []


def test_fluorescence_goes_through_every_step_of_the_vortex_chain(tmp_path):
    from lss_core.experiment import Experiment
    from synthetic import beamtime as bt
    m = bt.make_beamtime(str(tmp_path / 'bt'), 'small', seed=0, kinds=['mca'])
    d = m.get('mca')
    exp = Experiment(m.spec_path(d))
    seen = _called(lambda: exp.fluorescence(list(d.scans)[:2]))
    assert _missing('vortex', seen) == []


def test_a_curve_goes_through_every_step_of_the_columns_chain():
    """Scan 6 holds absorbers (its #A), so the absorbers' steps run; the file is read inside the trace."""
    from lss_core.experiment import Experiment

    def run():
        Experiment(NX).curve(6, 'L', 'Pilatus', pre=PreReduction())
    assert _missing('columns', _called(run)) == []


# ---------------------------------------------------------------- the charts and the page

NODE = re.compile(r'^    (\w+)\["([^"]*)"\]$')
EXPERIMENT_NODE = re.compile(r'^    (\w+)\(\["([^"]*)"\]\)$')
ARROW = re.compile(r'^    (\w+) --> (\w+)$')


def test_each_chart_is_well_formed():
    for kind, chain in chains.CHAINS.items():
        lines = chains.mermaid(kind).splitlines()
        assert lines[0] == 'flowchart TD', kind
        nodes, arrows = {}, []
        for line in lines[1:]:
            m = NODE.match(line) or EXPERIMENT_NODE.match(line)
            if m:
                assert m.group(1) not in nodes and not m.group(1).startswith(('o', 'x')), line
                nodes[m.group(1)] = m.group(2)
                continue
            m = ARROW.match(line)
            assert m, (kind, line)
            arrows.append(m.groups())
        assert all(a in nodes and b in nodes for a, b in arrows), kind
        ids = [chains.node_id(kind, k) for k in range(len(chain))]
        assert [(a, b) for a, b in arrows if b in ids] == list(zip(ids, ids[1:])), kind    # the chain, in order
        names = [s.name for s in chain]
        hanging = {b: a for a, b in arrows if b not in ids}
        want = {chains.node_id(n): ids[names.index(r.after) if r.after else -1]
                for n, r in chains.EXPERIMENTS.items() if kind in r.chains}
        assert hanging == want, kind                     # each experiment off the step it takes


def test_the_charts_and_the_page_name_every_step():
    page = chains.markdown()
    assert page.endswith('\n') and not page.endswith('\n\n')
    for kind, chain in chains.CHAINS.items():
        chart = chains.mermaid(kind)
        assert '```mermaid\n' + chart + '```' in page, kind
        for s in chain:
            assert chains.mermaid_text(s.name) in chart and s.function in chart, (kind, s.name)
            assert '| %s |' % s.name in page and '`%s`' % s.function in page, (kind, s.name)
        for name, red in chains.EXPERIMENTS.items():
            if kind in red.chains:
                assert chains.mermaid_text(name) in chart, (kind, name)
    for name, red in chains.EXPERIMENTS.items():
        assert '\n### %s\n' % name in page, name
        for s in red.steps:
            assert '| %s |' % s.name in page and '`%s`' % s.function in page, (name, s.name)
    for f in FIELDS:
        assert '| `%s` |' % f in page, f


def test_mermaid_text_escapes_what_would_end_a_label():
    assert chains.mermaid_text('#A "x" <y>') == '#35;A #34;x#34; #60;y#62;'


def test_the_module_prints_the_page_without_qt():
    r = subprocess.run([sys.executable, '-m', 'lss_core.chains'], cwd=ROOT, capture_output=True)
    assert r.returncode == 0, r.stderr.decode('utf-8', 'replace')
    assert r.stdout.decode('utf-8') == chains.markdown()          # UTF-8 and '\n' whatever the console
    r = subprocess.run([sys.executable, '-c', 'import sys\nfrom lss_core import chains\nchains.markdown()\n'
                        'print("PyQt5" in sys.modules)'], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == 'False', r.stderr


@pytest.mark.release      # rule 11: docs/chains.md is brought up to date before a release, not per commit
def test_the_committed_page_is_the_rendering_of_the_lists():
    with open(os.path.join(ROOT, 'docs', 'chains.md'), encoding='utf-8') as f:
        assert f.read() == chains.markdown(), 'run: python -m lss_core.chains > docs/chains.md'
