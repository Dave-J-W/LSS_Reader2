"""Scripted reduction (F31): the same files as the window, byte for byte.

lss_core.experiment.Experiment runs the window's Ref Patch workflow without
Qt. Its output is compared with the legacy export fixtures, which were
written by the window (tests/test_ref_export_golden.py), with the legacy
patch fit (``method='legacy'``; the default became the joint fit on
2026-11-22), and with the window's own files under the default.
"""
import os
import sys

import pytest

import private_data
from lss_core import images
from lss_core.experiment import Experiment

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOLDEN = os.path.join(ROOT, 'tests', 'reference', 'legacy_export')
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')

CASES = {                     # fixture name -> keyword arguments
    'plain': {},
    'drops': {'drops': {0: [-1]}},
    'norm_factor': {'norm_factor': 2.5},
    'qoff': {'qoff': 0.0005},
    'qz2': {},                # the Qz^2 option only changes the plot now
    'no_rrf': {'rrf': False},
}


def _compare(case, tmp_path, result, monkeypatch):
    """The window's fixtures, to 1 ppm (rule 3, owner 2026-12-03; tests/legacy_golden.py)."""
    import legacy_golden
    seen = legacy_golden.capture(monkeypatch)
    out = str(tmp_path / 'out')
    result.save(out)
    for kind in ('ref', 'rrf'):
        name = '%s_%s' % (case, kind)
        produced = out + '_%s.txt' % kind
        if not os.path.exists(os.path.join(GOLDEN, name + '.txt')):
            assert not os.path.exists(produced), (case, kind)
            continue
        if legacy_golden.UPDATE:
            continue                       # the window's test writes the fixtures
        legacy_golden.compare(name, produced, seen)


@pytest.mark.parametrize('case', list(CASES))
def test_script_reproduces_window_files_synthetic(case, dataset, tmp_path, monkeypatch):
    exp = Experiment(dataset)
    _compare(case, tmp_path, exp.reflectivity([1, 2], method='legacy', errors='legacy', **CASES[case]), monkeypatch)


@pytest.mark.slow
@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
@pytest.mark.parametrize('case,kw', [
    ('nx_scans_6-9', {}),
    ('nx_scans_6-9_drops', {'drops': {0: [0], 1: [-1], 2: [0, -1]}}),
])
def test_script_reproduces_window_files_real(case, kw, tmp_path, monkeypatch):
    exp = Experiment(NX)
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)   # the fixtures: frames as stored (default exact since #390)
    _compare(case, tmp_path, exp.reflectivity([6, 7, 8, 9], method='legacy', errors='legacy', **kw), monkeypatch)


@pytest.mark.gui
@pytest.mark.parametrize('drops', [(), ('-1',)])
def test_script_reproduces_window_files_under_the_default_method(drops, window, qapp, recorder, dataset, tmp_path):
    """The joint patch fit (default since 2026-11-22): the window's files and
    the script's, byte for byte, and the script line says no method."""
    from test_ref_export_golden import reduce_and_save
    window.openSpecFile(fname=dataset)
    qapp.processEvents()
    window.directory = str(tmp_path)
    ref, rrf = reduce_and_save(window, qapp, recorder, str(tmp_path / 'win'), [0, 1], drops=drops, method=None,
                               errors=None, ff=None)             # the defaults: method, errors, flat field
    assert recorder.exceptions == []
    line = window.reflectivityScript('x')
    assert 'method=' not in line
    kw = {'drops': {0: [-1]}} if drops else {}
    r = Experiment(dataset).reflectivity([1, 2], **kw)
    assert r.method == 'joint'
    out = str(tmp_path / 'script')
    r.save(out)
    for kind, path in (('ref', ref), ('rrf', rrf)):
        with open(path, 'rb') as a, open(out + '_%s.txt' % kind, 'rb') as b:
            assert a.read() == b.read(), kind
    legacy = Experiment(dataset).reflectivity([1, 2], method='legacy', **kw)     # the same (default) errors as r
    if drops:     # one point of scan 2 left in the overlap: too few for the joint fit, the legacy one is used
        assert [j for j, _ in r.notes] == [0, None] and 'legacy fit used' in r.notes[0][1]
        # and the stitched output (#379) cannot be made: the averaged chain is given, with a note
        assert r.settings['output'] == 'averaged' and 'averaged chain is the output' in r.notes[1][1]
        assert (legacy.ref == r.ref).all()
        assert any('legacy fit used' in str(m) for m in recorder.messages)    # the window said so
    else:
        assert r.notes == [] or 'legacy' not in r.notes[0][1]
        assert not (legacy.ref == r.ref).all()      # the default really is another fit


def test_experiment_lists_scans_and_frames(dataset):
    exp = Experiment(dataset)
    assert sorted(exp.scans) == [1, 2, 3, 4]
    assert [exp.scans[n].detector for n in (1, 2, 3, 4)] == \
        ['Pilatus', 'Pilatus', 'Vortex', 'Monitor']
    frames = exp.frames([1, 2])
    assert len(frames) == 9 + 7
    assert frames[0].scan == 1 and frames[0].index == 0
    assert frames[-1].qz == pytest.approx(0.10)
    with pytest.raises(ValueError):
        exp.frames([4])


def test_core_does_not_need_qt(dataset):
    """Reading and reducing must work in a process that never imports Qt."""
    import subprocess
    code = ("import sys\n"
            "from lss_core.experiment import Experiment\n"
            "r = Experiment(%r).reflectivity([1, 2])\n"
            "print(len(r.ref), 'PyQt5' in sys.modules)\n" % dataset)
    env = dict(os.environ, MPLBACKEND='Agg')
    out = subprocess.run([sys.executable, '-W', 'ignore', '-c', code], cwd=ROOT,
                         env=env, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    assert out.stdout.split() == ['14', 'False']


# ---- fluorescence ------------------------------------------------------------

def test_script_reproduces_window_flu_file_synthetic(tmp_path):
    import synth
    spec, truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    r = Experiment(spec).fluorescence(range(1, 10), window=(5.6, 7.2), errors='legacy')   # the legacy file
    r.save(str(tmp_path / 'out'), x='qz')
    with open(os.path.join(GOLDEN, 'xfntr_flu.txt'), 'rb') as a, \
            open(str(tmp_path / 'out_flu.txt'), 'rb') as b:
        assert a.read() == b.read()


BU = private_data.bu('2026sep', '20260902')


@pytest.mark.slow
@pytest.mark.private
@pytest.mark.skipif(not os.path.exists(BU), reason='private bu data not present')
def test_script_reproduces_window_flu_file_real(tmp_path):
    import hashlib
    import json
    # these getandsave_mca scans have no #W: the window keeps its Absorber factor field (1.4247) for them, while
    # the script asks for absfac= (#403); where their energy should come from is #423
    r = Experiment(BU).fluorescence([74, 75, 76, 77, 78, 79], window=(1, 1000), absfac=1.4247)
    r.save(str(tmp_path / 'out'), x='qz')
    # hashed with LF newlines, so that the same file has one hash on Windows and elsewhere (#541)
    digest = hashlib.sha256(open(str(tmp_path / 'out_flu.txt'), 'rb').read().replace(b'\r\n', b'\n')).hexdigest()
    stored = json.load(open(os.path.join(ROOT, 'tests', 'reference', 'private_hashes.json')))
    assert digest == stored['bu run, six getandsave_mca scans, _flu.txt (sum 1:1000, x = Qz)']
