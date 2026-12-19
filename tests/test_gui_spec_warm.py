"""#743 step 4: the window's Experiment of its SPEC file read ahead, off the window's thread, when the file is opened.

Step 0 of #743's fourth step found that the monitor rule's time in the first Fit lines or Sum All was the session's
first full reading of the SPEC file (``specExperiment`` -> ``experimentNow(spec, None)`` -> ``Experiment(spec)``), not
the rule. ``openSpecFile`` now starts that reading (``MainWindow.specWarmStart``: ``procjob.read_experiment`` by
``procjob.start``, in a process of its own when worker processes are on, else on a thread) and the window takes the
finished (key, Experiment) pair over when it is done (``specWarmPoll``); ``specExperiment`` waits for one still under
way (what is left of it is never more than a new reading) and then calls ``experimentNow`` as before, so that a file
that changed since is brought up to date as always.

The suite runs with worker processes off (a thread); the tests that take ``mode`` run in both, worker processes made
"on" for the second (procpool's state; the spare processes ended afterwards). The tests that hold a reading at a gate
replace ``procjob.read_experiment`` in this process, so they use the thread.

What is checked, on synthetic data only:
- the pair taken over is ``experimentNow``'s own (its key the path and stat) and holds what a new
  ``Experiment(spec)`` holds, bit for bit (``test_experiment_refresh._holds_the_same``: values, dtypes and strides),
  across the pickle too; the file is read in full once;
- a file that gains a scan after the reading ahead gives the same Experiment as a new reading of the grown file;
- the monitor rule's left-out spectra and its note in Messages are the same with and without the reading ahead, on a
  synthetic MCA scan with a Monc dip that the rule leaves out at level 2;
- a reading ahead of file A is never used once file B is open, nor once A is opened again (dropped as soon as the
  reopening is accepted, before its reading runs the event loop); one that finds the window's pair changed since it
  started is dropped, the newer pair kept, and ``specExperiment`` does not wait for it;
- none is started when the window already holds a pair of the file (opened again: that Experiment and its caches are
  kept and brought up to date, as on main) or when the timeline is on show at the opening (its reading gives the pair);
- ``specExperiment`` before the reading ahead is done waits for it and takes it (one full reading, not two); one that
  failed is dropped and the window reads the file itself;
- the window closed while it runs, or another file opened: no exception, no timer left running, and in a process the
  process ended.
"""
import os
import pickle
import threading
import time

import numpy as np
import pytest

import mainwindow
import synth
from lss_core import experiment as expmod
from lss_core import procjob
from synthetic import mca_elements as me
from test_experiment_refresh import _holds_the_same

pytestmark = pytest.mark.gui


@pytest.fixture
def made(monkeypatch):
    """The path of every Experiment read in full, on any thread (refreshed() makes its own without __init__)."""
    seen = []
    real = expmod.Experiment.__init__

    def counting(self, *a, **k):
        seen.append(os.path.abspath(a[0] if a else k['specfile']))
        return real(self, *a, **k)
    monkeypatch.setattr(expmod.Experiment, '__init__', counting)
    return seen


class _Gates:
    """``hold(path)``: a threading.Event that holds the next reading ahead of ``path`` (that one only) until it is
    set."""

    def __init__(self):
        self.lock = threading.Lock()
        self.next = {}
        self.all = []

    def hold(self, path):
        g = threading.Event()
        with self.lock:
            self.next[os.path.abspath(path)] = g
            self.all.append(g)
        return g

    def take(self, spec):
        with self.lock:
            return self.next.pop(spec, None)


@pytest.fixture
def gates(monkeypatch):
    """The readings ahead held at will (_Gates); every gate is set at the end, so that no thread is left waiting."""
    out = _Gates()
    real = procjob.read_experiment

    def warm(progress, spec):
        g = out.take(spec)
        if g is not None and not g.wait(30):
            raise TimeoutError('the test never opened the gate of %s' % spec)
        return real(progress, spec)
    monkeypatch.setattr(procjob, 'read_experiment', warm)
    yield out
    for g in out.all:
        g.set()


def _end_spares():
    """The spare processes the tasks started: their starts waited for, then ended."""
    for t in threading.enumerate():
        if t.name == 'lss-job-warm':
            t.join(60)
    procjob.stop()


@pytest.fixture(params=['thread', 'process'])
def mode(request, monkeypatch):
    """How the reading ahead runs: on a thread (worker processes off, the suite's way) or in a process of its own
    (procpool's state made other than 'off', as with worker processes on)."""
    if request.param == 'thread':
        yield 'thread'
        return
    from lss_core import procpool
    procjob.stop()
    monkeypatch.setattr(procpool, 'state', lambda: 'ready')
    try:
        yield 'process'
    finally:
        _end_spares()


def _ran_as(task, mode):
    return isinstance(task, procjob.ProcessTask) == (mode == 'process')


def _until(qapp, cond, timeout=20.0):
    end = time.monotonic() + timeout
    while not cond() and time.monotonic() < end:
        qapp.processEvents()
        threading.Event().wait(0.005)          # the recorder fixture makes time.sleep a no-op
    return cond()


def _arrived(w, qapp, job=None):
    """Wait for reading ahead ``job`` (default: the one under way) to be taken over by the window's timer
    (specWarmPoll)."""
    job = job or w.specWarm
    assert job is not None and job['task'].wait(120)       # a process: its start and imports on a slow runner
    assert _until(qapp, lambda: w.specWarm is None, timeout=60)
    return job


def _timer_idle(w):
    t = getattr(w, 'specWarmTimer', None)
    return t is None or not t.isActive()


def test_the_pair_read_ahead_is_experiment_nows_and_a_new_reading_bit_for_bit(window, qapp, recorder, tmp_path,
                                                                                made, mode):
    spec = synth.make_dataset(tmp_path / 'data')
    w = window
    w.openSpecFile(fname=spec)
    assert _ran_as(w.specWarm['task'], mode)
    job = _arrived(w, qapp)
    pair = w._specExperiment
    assert pair is job['task'].result and _timer_idle(w)
    st = os.stat(spec)
    assert pair[0] == (os.path.abspath(spec), st.st_mtime_ns, st.st_size)
    here = [os.path.abspath(spec)] if mode == 'thread' else []    # (a process's reading is not counted here)
    assert made == here                                         # read in full once, by the worker
    assert w.specExperiment() is pair[1] and made == here       # taken as it is: the file has not changed
    _holds_the_same(pair[1], expmod.Experiment(spec))           # across the pickle too: values, dtypes, strides
    assert recorder.exceptions == []


def test_a_scan_gained_after_the_reading_ahead_gives_what_a_new_reading_gives(window, qapp, recorder, tmp_path,
                                                                             made, mode):
    spec = synth.make_dataset(tmp_path / 'data')
    text = open(spec, encoding='utf-8').read()
    cut = text.rindex('#S ')
    with open(spec, 'w', encoding='utf-8', newline='') as f:     # the last scan not yet written
        f.write(text[:cut])
    w = window
    w.openSpecFile(fname=spec)
    assert _ran_as(w.specWarm['task'], mode)
    _arrived(w, qapp)
    warm = w._specExperiment[1]
    n = len(warm.scans)
    reads = len(made)
    with open(spec, 'a', encoding='utf-8', newline='') as f:      # the run goes on: the scan is written
        f.write(text[cut:])
    grown = w.specExperiment()                                  # as the first Fit lines or Sum All asks for it
    assert grown is not warm and len(grown.scans) == n + 1 and len(warm.scans) == n
    assert len(made) == reads                                   # brought up to date (refreshed), not read in full
    _holds_the_same(grown, expmod.Experiment(spec))
    assert recorder.exceptions == []


def test_the_pair_sent_back_from_a_process_keeps_its_arrays_layout(tmp_path):
    """procjob._ViewsKept (what read_experiment sends back from a process): a scan's columns, views of one array in a
    new reading, are views again when loaded, with their strides; a plain pickle would make each a copy."""
    spec = synth.make_dataset(tmp_path / 'data')
    pair = expmod.experiment_now(spec, None)
    back = pickle.loads(pickle.dumps(procjob._ViewsKept(pair)))
    assert back[0] == pair[0]
    _holds_the_same(back[1], expmod.Experiment(spec))
    _holds_the_same(back[1].refreshed(), expmod.Experiment(spec))
    n = next(iter(pair[1].scans))
    c = next(iter(pair[1].scans[n].columns))
    v = pair[1].scans[n].columns[c]
    assert v.base is not None                                   # (a view in a new reading, so the test means it)
    plain = pickle.loads(pickle.dumps(pair))[1].scans[n].columns[c]
    assert plain.strides != v.strides and back[1].scans[n].columns[c].strides == v.strides


def _dip_spec(root, npts=7, name='m'):
    """A synthetic seven-element MCA scan of ``npts`` points, one spectrum per point, with Monc 10 % low at its
    middle point and Monp steady: the monitor rule leaves that point out at level 2 (Monc moved against Monp)."""
    root = os.fspath(root)
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    monc = np.full(npts, 1e5)
    monc[npts // 2] = 0.9e5
    rows = np.column_stack([np.zeros(npts), np.zeros(npts), 0.01 + 0.005 * np.arange(npts), np.ones(npts), monc,
                            np.full(npts, 5e4), np.zeros(npts)])
    text = synth.spec_scan(1, name, ['H', 'K', 'L', 'Seconds', 'Monc', 'Monp', 'Vortex'], rows,
                           command='hklscan 0 0 0 0 0.01 0.04 %d 1' % (npts - 1), image=False)
    head, body = text.split('\n', 1)
    spec = synth.write_spec(os.path.join(root, name), [head + '\n#V vortex data:./vortex/%s_1_mca\n' % name + body])
    me.write_mca_elements(os.path.join(root, 'vortex', '%s_1_mca' % name), npts=npts,
                          share=[1.0, 0.9, 1.1, 1.3, 0.8, 1.0, 0.7], name=name)
    return spec


def _rule(w, qapp, recorder, spec, tmp_path, mode=None):
    """Open ``spec`` on the MCA tab with every spectrum on show, and run Sum All's monitor rule: (the spectra it
    leaves out, its settings, the rule's messages), and the pair the rule's Experiment came from. ``mode``: how a
    reading ahead, if one starts, must run."""
    import sweep
    from test_fitlines_window import EL_RANGE
    w.prefs['auto_save'] = False
    w.setPreference('mca_elements', False)
    w.openSpecFile(fname=spec)
    job = getattr(w, 'specWarm', None)
    w.directory = str(tmp_path)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText(EL_RANGE)
    if job is not None:
        assert mode is None or _ran_as(job['task'], mode)
        _arrived(w, qapp, job)
        assert w._specExperiment is job['task'].result       # the reading ahead, taken over before the rule
    before = len(recorder.messages)
    out = w.mcaDoubtApply('Sum All')
    return (out, w.mcaDoubtJudged, [m for m in recorder.messages[before:] if 'monitor rule' in m]), w._specExperiment


def test_the_monitor_rule_leaves_out_and_says_the_same_with_the_reading_ahead(window, qapp, recorder, tmp_path,
                                                                            monkeypatch, made, mode):
    spec = _dip_spec(tmp_path / 'm')
    w = window
    w.prefs['monitor_doubt_mca'] = 2
    with monkeypatch.context() as m:                            # without: the rule reads the file itself
        m.setattr(mainwindow.MainWindow, 'specWarmStart', lambda self: None)
        plain, used = _rule(w, qapp, recorder, spec, tmp_path)
    assert getattr(w, 'specWarm', None) is None and len(made) == 1   # read by the rule, on the window's thread
    w._specExperiment = None                                    # as in a new session: no pair of the file held, so
    ahead, warm = _rule(w, qapp, recorder, spec, tmp_path, mode)   # the opening reads ahead, and it is taken over
    # the second reading: the worker's, not the rule's (a process's is not counted here)
    assert warm is not used and len(made) == (2 if mode == 'thread' else 1)
    assert plain[0] and len(plain[0]) == 1                      # the dip's spectrum left out
    assert ahead == plain                                       # the same spectra, settings and words
    assert len(plain[2]) == 1 and 'level 2' in plain[2][0]
    assert recorder.exceptions == []


def test_a_reading_ahead_of_a_is_never_used_once_b_is_open(window, qapp, recorder, tmp_path, gates):
    a = synth.make_dataset(tmp_path / 'a')
    b = synth.make_burn_dataset(tmp_path / 'b')
    gate = gates.hold(a)
    w = window
    w.openSpecFile(fname=a)
    job_a = w.specWarm
    w.openSpecFile(fname=b)                                     # A's reading ahead still under way
    assert w.specWarm is not job_a and w.specWarm['gen'] > job_a['gen']
    _arrived(w, qapp)
    pair_b = w._specExperiment
    assert pair_b[0][0] == os.path.abspath(b)
    gate.set()                                                  # A's arrives now: dropped
    assert job_a['task'].wait(30) and job_a['task'].result[0][0] == os.path.abspath(a)
    qapp.processEvents()
    w.specWarmPoll()
    assert w._specExperiment is pair_b and w.specExperiment() is pair_b[1] and _timer_idle(w)
    assert recorder.exceptions == []


def test_opening_a_again_starts_a_new_reading_ahead_and_drops_the_first(window, qapp, recorder, tmp_path, gates):
    a = synth.make_dataset(tmp_path / 'a')
    gate = gates.hold(a)
    w = window
    w.openSpecFile(fname=a)
    first = w.specWarm
    w.openSpecFile(fname=a)                                   # again, the first still under way
    second = w.specWarm
    assert second is not first and second['task'] is not first['task'] and second['gen'] > first['gen']
    assert not w.specWarmCurrent(first) and w.specWarmCurrent(second)
    assert second['task'].wait(30)                              # not held: its own reading
    _arrived(w, qapp)
    pair = w._specExperiment
    assert pair is second['task'].result
    gate.set()
    assert first['task'].wait(30)
    qapp.processEvents()
    w.specWarmPoll()
    assert w._specExperiment is pair and first['task'].result is not pair
    w.openSpecFile(fname=a)                                     # and once more, after it arrived: the window holds
    assert w.specWarm is None and w._specExperiment is pair     # A's pair, so none is started; the pair is kept,
    assert w.specExperiment() is pair[1]                        # as on main (the file has not changed)
    assert recorder.exceptions == []


def test_opening_the_same_file_again_keeps_the_windows_experiment_and_its_caches(window, qapp, recorder, tmp_path,
                                                                                made, mode):
    spec = synth.make_dataset(tmp_path / 'data')
    text = open(spec, encoding='utf-8').read()
    cut = text.rindex('#S ')
    with open(spec, 'w', encoding='utf-8', newline='') as f:     # the last scan not yet written
        f.write(text[:cut])
    w = window
    w.openSpecFile(fname=spec)
    assert _ran_as(w.specWarm['task'], mode)
    _arrived(w, qapp)
    exp = w.specExperiment()
    reads = len(made)
    exp._beam_fits['the test'] = 'a beam fit worked out'        # a cache filled by a burn dose or the timeline
    w.openSpecFile(fname=spec)                                  # unchanged: the same object
    assert w.specWarm is None and w.specExperiment() is exp and len(made) == reads
    with open(spec, 'a', encoding='utf-8', newline='') as f:      # the scan written
        f.write(text[cut:])
    w.openSpecFile(fname=spec)                                  # grown: brought up to date, its caches kept
    assert w.specWarm is None
    grown = w.specExperiment()
    assert grown is not exp and grown._beam_fits is exp._beam_fits and len(made) == reads
    assert len(grown.scans) == len(exp.scans) + 1
    assert recorder.exceptions == []


def test_a_reopening_never_takes_the_last_openings_reading_ahead(window, qapp, recorder, tmp_path, gates,
                                                                 monkeypatch):
    a = synth.make_dataset(tmp_path / 'a')
    b = synth.make_burn_dataset(tmp_path / 'b')
    w = window
    w.openSpecFile(fname=b)
    _arrived(w, qapp)                                           # the window holds B's pair
    gate = gates.hold(a)
    w.openSpecFile(fname=a)
    first = w.specWarm
    gate.set()
    assert first['task'].wait(30)                               # done, not yet taken
    seen = []
    real = w.readSpecFile

    def reading():                                              # the reopening's reading runs the event loop
        seen.append((w.specWarm, w.specWarmCurrent(first)))
        w.specWarmPoll()
        seen.append(w._specExperiment)
        return real()
    monkeypatch.setattr(w, 'readSpecFile', reading)
    w.openSpecFile(fname=a)
    assert seen[0] == (None, False)                             # dropped as soon as the file was accepted
    assert seen[1] is not first['task'].result                  # and never taken
    second = w.specWarm
    assert second is not None and second['gen'] > first['gen']
    _arrived(w, qapp, second)
    assert w._specExperiment is second['task'].result
    assert recorder.exceptions == []


def test_spec_experiment_does_not_wait_for_a_reading_ahead_a_newer_pair_replaced(window, qapp, recorder, tmp_path,
                                                                                 gates):
    spec = synth.make_dataset(tmp_path / 'data')
    gate = gates.hold(spec)
    w = window
    w.openSpecFile(fname=spec)
    job = w.specWarm
    newer = mainwindow.experimentNow(spec, None)                # stored meanwhile, as the timeline's reading stores one
    w._specExperiment = newer
    opener = threading.Timer(5.0, gate.set)                     # (only if it waited, which it must not)
    opener.start()
    try:
        t = time.monotonic()
        exp = w.specExperiment()
        took = time.monotonic() - t
    finally:
        opener.cancel()
        gate.set()
    assert exp is newer[1] and took < 2.0 and w.specWarm is None and _timer_idle(w)
    assert job['task'].wait(30)
    qapp.processEvents()
    assert w._specExperiment is newer
    assert recorder.exceptions == []


def test_with_the_timeline_on_show_its_own_reading_gives_the_pair(window, qapp, recorder, tmp_path, made):
    spec = synth.make_dataset(tmp_path / 'data')
    w = window
    w.ui.PlotWidget.setCurrentWidget(w.timelineTab)
    qapp.processEvents()
    w.openSpecFile(fname=spec)
    assert getattr(w, 'specWarm', None) is None                 # none started: the timeline reads the file itself
    assert _until(qapp, lambda: getattr(w, 'timelineDrawn', None) == spec)
    pair = w._specExperiment
    assert pair is not None and pair[0][0] == os.path.abspath(spec)
    assert w.specExperiment() is pair[1] and made == [os.path.abspath(spec)]   # one reading in full, the timeline's
    assert recorder.exceptions == []


def test_spec_experiment_before_the_reading_ahead_is_done_waits_for_it(window, qapp, recorder, tmp_path, gates,
                                                                       made):
    spec = synth.make_dataset(tmp_path / 'data')
    gate = gates.hold(spec)
    w = window
    w.openSpecFile(fname=spec)
    job = w.specWarm
    opener = threading.Timer(0.2, gate.set)                     # the reading goes on while the window waits
    opener.start()
    try:
        exp = w.specExperiment()                                # the first Fit lines' monitor rule, say
    finally:
        opener.cancel()
    assert job['task'].done and w._specExperiment is job['task'].result and exp is job['task'].result[1]
    assert made == [os.path.abspath(spec)]                      # one reading in full, the thread's: not two
    assert w.specWarm is None and _timer_idle(w)
    qapp.processEvents()
    w.specWarmPoll()                                            # nothing left to take: the pair stays
    assert w.specExperiment() is exp and len(made) == 1
    assert recorder.exceptions == []


def test_a_reading_ahead_that_finds_the_windows_pair_changed_is_dropped(window, qapp, recorder, tmp_path, gates):
    spec = synth.make_dataset(tmp_path / 'data')
    gate = gates.hold(spec)
    w = window
    w.openSpecFile(fname=spec)
    job = w.specWarm
    newer = mainwindow.experimentNow(spec, None)                # taken meanwhile, as the timeline's reading takes one
    w._specExperiment = newer
    gate.set()
    assert job['task'].wait(30)
    assert _until(qapp, lambda: w.specWarm is None)
    assert w._specExperiment is newer and w.specExperiment() is newer[1] and _timer_idle(w)
    assert recorder.exceptions == []


def test_a_reading_ahead_that_fails_is_dropped_and_the_window_reads_the_file(window, qapp, recorder, tmp_path,
                                                                             monkeypatch, made):
    spec = synth.make_dataset(tmp_path / 'data')

    def failing(progress, path):
        raise OSError('the test\'s failed reading')
    monkeypatch.setattr(procjob, 'read_experiment', failing)
    w = window
    w.openSpecFile(fname=spec)
    assert w.specWarm['task'].wait(30)
    exp = w.specExperiment()
    assert made == [os.path.abspath(spec)] and w._specExperiment[1] is exp and w.specWarm is None
    _holds_the_same(exp, expmod.Experiment(spec))
    assert recorder.exceptions == []


def test_the_window_closed_while_it_reads_ahead(window, qapp, recorder, tmp_path, gates):
    spec = synth.make_dataset(tmp_path / 'data')
    gate = gates.hold(spec)
    w = window
    w.openSpecFile(fname=spec)
    job = w.specWarm
    assert not _timer_idle(w)
    w.close()
    assert w.specWarm is None and _timer_idle(w)
    held = getattr(w, '_specExperiment', None)
    gate.set()
    assert job['task'].wait(30) and job['task'].error is None
    _until(qapp, lambda: False, timeout=0.2)                    # the window's events for a while: nothing happens
    assert getattr(w, '_specExperiment', None) is held and _timer_idle(w)
    assert recorder.exceptions == []


@pytest.fixture
def processes(monkeypatch):
    """Worker processes on (procpool's state), no spare waiting at the start (a job then starts its own process, which
    takes a while: the window acts before it has read anything); the spares ended afterwards."""
    from lss_core import procpool
    procjob.stop()
    monkeypatch.setattr(procpool, 'state', lambda: 'ready')
    try:
        yield
    finally:
        _end_spares()


def _process_ended(task):
    """The task is done (ended, or done first) and its process is gone."""
    return task.wait(120) and not task.process.is_alive()


def test_in_a_process_the_window_closed_mid_reading_leaves_no_process_or_timer(window, qapp, recorder, tmp_path,
                                                                              processes):
    spec = synth.make_dataset(tmp_path / 'data')
    w = window
    w.openSpecFile(fname=spec)
    task = w.specWarm['task']
    assert isinstance(task, procjob.ProcessTask) and not _timer_idle(w)
    held = getattr(w, '_specExperiment', None)
    t = time.monotonic()
    w.close()
    assert time.monotonic() - t < 5.0                           # the window does not wait for the process to end
    assert w.specWarm is None and _timer_idle(w)
    assert _process_ended(task)
    assert task.cancelled and task.result is None               # ended (a new process takes far longer to start)
    _until(qapp, lambda: False, timeout=0.2)
    assert getattr(w, '_specExperiment', None) is held and _timer_idle(w)
    assert recorder.exceptions == []


def test_in_a_process_another_file_opened_mid_reading_ends_the_first(window, qapp, recorder, tmp_path, processes):
    a = synth.make_dataset(tmp_path / 'a')
    b = synth.make_burn_dataset(tmp_path / 'b')
    w = window
    w.openSpecFile(fname=a)
    first = w.specWarm['task']
    w.openSpecFile(fname=b)                                     # A's process still starting or reading
    second = w.specWarm
    assert isinstance(first, procjob.ProcessTask) and isinstance(second['task'], procjob.ProcessTask)
    assert _process_ended(first)
    assert first.cancelled and first.result is None             # ended, its result never sent
    _arrived(w, qapp, second)
    pair = w._specExperiment
    assert pair is second['task'].result and pair[0][0] == os.path.abspath(b) and _timer_idle(w)
    _holds_the_same(pair[1], expmod.Experiment(b))
    assert _process_ended(second['task'])
    assert recorder.exceptions == []
