"""The window's one Experiment of its SPEC file (#414, part 2): the timeline, the burn path and live remakes share
it; it is read in full once, then brought up to date by reading only what the file gained
(``Experiment.refreshed``), as a new object each time; a remake brings the window's up to date in its worker."""
import os

import numpy as np
import pytest

import mainwindow
import synth
from lss_core import experiment as expmod

pytestmark = pytest.mark.gui


def _split(spec, keep):
    """Cut the file after ``keep`` data lines of its last scan; return the rest."""
    lines = open(spec).read().splitlines(True)
    data = [k for k, l in enumerate(lines) if l.strip() and not l.startswith('#')]
    cut = data[keep]
    with open(spec, 'w') as f:
        f.writelines(lines[:cut])
    return ''.join(lines[cut:])


@pytest.fixture
def made(monkeypatch):
    """Every Experiment read in full (refreshed() makes its own without __init__)."""
    seen = []
    real = expmod.Experiment.__init__

    def counting(self, *a, **k):
        seen.append(os.path.abspath(a[0] if a else k['specfile']))
        return real(self, *a, **k)
    monkeypatch.setattr(expmod.Experiment, '__init__', counting)
    return seen


def _same_scans(got, new):
    assert list(got.scans) == list(new.scans)
    for n, s in new.scans.items():
        assert list(got.scans[n].columns) == list(s.columns) and got.scans[n].parameters == s.parameters
        for c, v in s.columns.items():
            assert np.array_equal(got.scans[n].columns[c], v, equal_nan=True), (n, c)


def test_one_experiment_for_the_timeline_and_the_burn_path(window, qapp, recorder, tmp_path, made):
    spec = synth.make_burn_dataset(tmp_path / 'burn')
    rest = _split(spec, 8)
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    exp = window.specExperiment()
    assert window.specExperiment() is exp and window.burnExperiment() is exp and len(made) == 1
    window.timelineKey = None
    window.updateTimeline(force=True)
    assert window.timelineKey is not None and window.timelineTab.view.timeline is not None
    assert len(made) == 1                                     # the timeline did not read the file again
    with open(spec, 'a') as f:                                # the burn goes on
        f.write(rest)
    grown = window.specExperiment()
    assert grown is not exp and len(made) == 1                # brought up to date, not read again in full
    assert len(exp.scans[1].columns['Monc']) == 8             # the one held before: as it was
    _same_scans(grown, expmod.Experiment(spec))
    window.updateTimeline(force=True)
    assert window.specExperiment() is grown and len(made) == 2   # (the second: the comparison's own)
    assert recorder.exceptions == []


def test_a_remake_brings_the_windows_experiment_up_to_date_in_its_worker(tmp_path, monkeypatch, made):
    spec = synth.make_burn_dataset(tmp_path / 'burn')
    rest = _split(spec, 8)
    exp = expmod.Experiment(spec)
    with open(spec, 'a') as f:
        f.write(rest)
    seen = []
    monkeypatch.setattr(mainwindow.livemod, 'remake', lambda recipe, scans, e, then, now: seen.append(e) or
                        ('call', 'res', [1], {}))
    monkeypatch.setattr(mainwindow.livemod, 'item_for', lambda call, res, used: ('kind', []))
    monkeypatch.setattr(mainwindow.livemod, 'with_scans', lambda recipe, used, pts: recipe)
    job = dict(recipe='r', scans=[1], then={}, now={}, spec=spec)
    mainwindow.runRemake(dict(job, exp=exp))
    assert seen[0] is not exp and len(made) == 1              # from the window's, not read in full
    assert len(exp.scans[1].columns['Monc']) == 8 and len(seen[0].scans[1].columns['Monc']) == synth.BURN_FRAMES
    mainwindow.runRemake(dict(job, exp=None))                  # none at hand: the worker reads the file itself
    assert len(made) == 2 and made[-1] == os.path.abspath(spec)
    _same_scans(seen[0], seen[1])
