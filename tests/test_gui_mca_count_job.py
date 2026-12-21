"""#828 (b): the spectra in the open file's MCA files counted off the window's thread, in a job started at opening.

Opening a SPEC file counted the spectra of every fluorescence scan's MCA file on the window's thread
(``updateSeries`` -> ``dataCounts`` -> ``countSpectra``); on the beamline's network share that froze the window for
about 9.5 s. With deferring on (worker processes on, or the window's ``mcaCountDefer``), the opening leaves the files
with no count in the cache to a job (``MainWindow.mcaCountStart``: ``procjob.count_spectra_paths`` by
``procjob.start``) and lands its result when it is done (``mcaCountPoll``). Until then those scans' counts are
unknown: None in ``scanPoints``.

The suite runs with worker processes off, so the opening counts on the window's thread as before, and the other
GUI tests read ``scanPoints`` right after opening unchanged. These tests turn deferring on (``mcaCountDefer``): the
job then runs on a thread, and a gate (``procjob.count_spectra_paths`` replaced in this process) holds it for as long
as a test needs. One test runs in a worker process too (procpool's state made other than 'off').

What is checked, on synthetic files only:
- while the job runs, every scan whose file it counts is unknown (None, never 0); the stale check marks nothing and
  clears no mark from it; a live tick sees no scan grown from it, and does not count the job's files itself, while a
  new MCA file that is not in the job is counted on the tick, as before;
- once landed, ``scanPoints`` equals the synchronous count (deferring off, a new cache) on the same files, ``==`` on
  the dicts, for a file with several fluorescence scans, two of them multi-element files counted by their
  ``Point:`` words, one with fewer spectra written than SPEC points;
- a job of file A never lands once file B is opened, nor once A is opened again;
- a file that grows after the job counted it and before it lands: Live off, the landing counts it again (the new
  count at once); Live on, the landing takes the job's count and the next tick counts it again and sees it grown;
- Live on, growth before the job reads a file is seen too (review M2): spectra written between the opening and the
  job's read (told by the file's size), and SPEC points gained on a tick while the job runs (the landing counts
  against the SPEC points when the job started); the selection following the scan is redrawn;
- the landing never runs inside waitForTask's event loop (review M1);
- the save and remakeStale called while the job is under way wait for it and use the complete counts; the save's
  wait is the window's usual one, events handled and a busy bar shown, and Cancel counts here (review L3); closing
  the window with an automatic save to write takes the job's counts (review L2); another file opened during the
  save's wait is opened after the save, which is written as a save without the wait writes it;
- Cancel on the wait of a save (m04a d2, the owner's choice of 2026-12-20), the automatic save at the close too, or
  of remakeStale called directly, counts on the window's thread only the files of the series it saves, and the save
  is written with them; the job is kept and lands later, every count then the synchronous one; a tick while it runs
  (Live off and Live on) keeps the counts made here, Live on telling a file grown since the opening once and
  counting against the SPEC points when the job started (a point gained meanwhile is seen to grow); the landing
  keeps the window's newer entry of a file that grew after the job read it, reading nothing again; a second save of
  a series already known does not wait; the fallback for a caller that names no scans counts every file here and
  drops the job, as before;
- counts left unknown with no job (a job that raises, a landing that fails) are counted by the next caller that
  needs them: the stale check, the save, a live tick (review L4);
- with the heartbeat on, the landing is a section of the opening's run;
- the opening's turn does not call ``mcafiles.count_spectra`` on the window's thread when deferring, nor does the
  landing for files that did not change.
"""
import os
import threading
import time

import numpy as np
import pytest

import synth
from lss_core import mcafiles
from lss_core import procjob
from lss_core import workbook as workbookmod
from lss_core.series import Series
from synthetic import mca_elements as me

pytestmark = pytest.mark.gui

COLUMNS = ['H', 'K', 'L', 'Seconds', 'Monc', 'Monp', 'Vortex']
TRUE = {1: 5, 2: 2, 3: 4, 4: 3, 5: 9}      # what each scan of _make holds (see there)


def _hkl(num, name, npts, mca_points):
    """A fluorescence hklscan of ``npts`` SPEC points whose multi-element MCA file (7 elements) holds
    ``mca_points`` points: one '#S' block per point and element, counted by its distinct 'Point:' words."""
    rows = np.column_stack([np.zeros(npts), np.zeros(npts), 0.01 + 0.005 * np.arange(npts), np.ones(npts),
                            np.full(npts, 1e5), np.full(npts, 5e4), np.zeros(npts)])
    text = synth.spec_scan(num, name, COLUMNS, rows, command='hklscan 0 0 0 0 0.01 0.04 %d 1' % (npts - 1),
                           image=False)
    head, body = text.split('\n', 1)
    return head + '\n#V vortex data:./vortex/%s_%d_mca\n' % (name, num) + body


def _spectra(k):
    ch = np.arange(1, 257)
    y = 500 * np.exp(-(ch - 120.0) ** 2 / 2 / 5 ** 2) + 5
    return [y * (j + 1) for j in range(k)]


def _gsm(num):
    return '#S %d  getandsave_mca 1\n#Q 0 0 0.02\n#W x %g\n#A x 0\n\n' % (num, synth.WAVELENGTH)


def _make(root, name='cj'):
    """A SPEC file with four fluorescence scans and a motor scan, and vortex/ beside it:
    1 hklscan, 5 SPEC points, its multi-element MCA file 5 points;
    2 getandsave_mca, 2 spectra;
    3 hklscan, 6 SPEC points, its multi-element MCA file 4 points (still being written: the count is 4);
    4 getandsave_mca, 3 spectra (the file's last fluorescence scan: live mode watches its MCA file);
    5 a motor scan of 9 points, no detector."""
    root = os.fspath(root)
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    x = np.linspace(-1, 1, 9)
    scans = [_hkl(1, name, 5, 5), _gsm(2), _hkl(3, name, 6, 4), _gsm(4),
             synth.spec_scan(5, name, ['sh', 'Seconds', 'Monc', 'Apex2'],
                             np.column_stack([x, x * 0 + 1, x * 0 + 1e5, x * 0 + 10]),
                             command='ascan sh -1 1 8 1', image=False)]
    spec = synth.write_spec(os.path.join(root, name), scans)
    v = os.path.join(root, 'vortex')
    me.write_mca_elements(os.path.join(v, '%s_1_mca' % name), npts=5, nbins=64, scans=(1,), name=name)
    synth.write_mca(os.path.join(v, '%s_2_mca' % name), _spectra(2))
    me.write_mca_elements(os.path.join(v, '%s_3_mca' % name), npts=4, nbins=64, scans=(3,), name=name, seed=3)
    synth.write_mca(os.path.join(v, '%s_4_mca' % name), _spectra(3))
    return spec


class _Gates:
    """``hold(...)``: the next count job is held at a threading.Event until it is set. ``after``: the job counts
    first, then waits (``counted`` is set once it has); ``held`` is set when a job takes the gate (``paths``: that
    job's paths), so a test knows which job holds it; ``fake``: it returns 999 spectra for every file instead of
    counting (a result that would show if it ever landed). Jobs with no gate left run freely."""

    def __init__(self):
        self.lock = threading.Lock()
        self.queue = []
        self.all = []
        self.calls = []

    def hold(self, after=False, fake=False):
        g = dict(event=threading.Event(), counted=threading.Event(), held=threading.Event(), after=after, fake=fake)
        with self.lock:
            self.queue.append(g)
            self.all.append(g)
        return g

    def take(self):
        with self.lock:
            return self.queue.pop(0) if self.queue else None


@pytest.fixture
def gates(monkeypatch):
    out = _Gates()
    real = procjob.count_spectra_paths

    def job(progress, paths):
        out.calls.append(list(paths))
        g = out.take()
        if g is None:
            return real(progress, paths)
        g['paths'] = list(paths)
        g['held'].set()                                          # this job took this gate
        if g['fake']:
            if not g['event'].wait(30):
                raise TimeoutError('the test never opened the gate')
            return {p: (os.stat(p).st_size, 999) for p in paths}
        got = real(progress, paths) if g['after'] else None
        g['counted'].set()
        if not g['event'].wait(30):
            raise TimeoutError('the test never opened the gate')
        return got if g['after'] else real(progress, paths)
    monkeypatch.setattr(procjob, 'count_spectra_paths', job)
    yield out
    for g in out.all:
        g['event'].set()


def _until(qapp, cond, timeout=20.0):
    end = time.monotonic() + timeout
    while not cond() and time.monotonic() < end:
        qapp.processEvents()
        threading.Event().wait(0.005)          # the recorder fixture makes time.sleep a no-op
    return cond()


def _landed(w, qapp, job=None):
    """Wait for count job ``job`` (default: the one under way) to be landed by the window's timer."""
    job = job or w.mcaCount
    assert job is not None and job['task'].wait(120)
    assert _until(qapp, lambda: w.mcaCount is None, timeout=60)
    return job


def _timer_idle(w):
    t = getattr(w, 'mcaCountTimer', None)
    return t is None or not t.isActive()


def _open(w, spec, defer=True):
    w.mcaCountDefer = defer
    w.openSpecFile(fname=spec)


def _sync(w, spec):
    """The synchronous counts of ``spec``: opened with deferring off and a new count cache."""
    w.mcaCountCache = {}
    _open(w, spec, defer=False)
    assert w.mcaCount is None
    return dict(w.scanPoints)


def _workbook_rows(w, series):
    """A workbook beside the file with two results of ``series`` (scans 2 and 4) saved with 3 points (the file holds
    5): r1 not marked, r2 marked 'points 3 → 5' already. A stale check with the counts marks r1 and keeps r2's
    mark; one that took the unknown counts as 0 would clear r2's, and one that took them as complete would not be
    told from it."""
    wb = workbookmod.Workbook(w.workbookPath())
    se = dict(id=series.id, kind=series.kind, scans=list(series.data_scans), status=series.status, points=3,
              scan_points={'2': 1, '4': 2})
    r2 = wb.add_result('scan', [2, 4], np.ones((2, 2)), ['x', 'y'], label='two', series=se, recipe='x = 2')
    assert wb.mark_stale([series], {2: 2, 4: 3}) == {r2: 'points 3 → 5'}
    r1 = wb.add_result('scan', [2, 4], np.ones((2, 2)), ['x', 'y'], label='one', series=se, recipe='x = 1')
    wb.save()
    w.workbookCache = None
    return r1, r2


def _marks(w):
    return {r['id']: r.get('stale') for r in workbookmod.Workbook(w.workbookPath()).results()}


SERIES = Series('t1', 'xfntr', 2, {1: 2, 2: 4}, status='complete')


def test_unknown_until_landed_then_the_synchronous_counts_to_the_bit(window, qapp, recorder, tmp_path, gates,
                                                                      monkeypatch):
    spec = _make(tmp_path / 'data')
    w = window
    ref = _sync(w, spec)
    assert ref == TRUE                                           # the files hold what _make says
    r1, r2 = _workbook_rows(w, SERIES)                           # (the workbook in the window's folder: the file's)
    seen = []
    real = workbookmod.Workbook.mark_stale

    def spy(self, current, points=None):
        seen.append(None if points is None else dict(points))
        return real(self, current, points)
    monkeypatch.setattr(workbookmod.Workbook, 'mark_stale', spy)
    w.mcaCountCache = {}
    g = gates.hold()
    _open(w, spec)
    job = w.mcaCount
    assert job is not None and not _timer_idle(w)
    assert job['paths'] == frozenset(w.mcaFilePath(n) for n in (1, 2, 3, 4))
    assert w.scanPoints == {1: None, 2: None, 3: None, 4: None, 5: 9}     # unknown, never 0; the motor scan known
    assert w.scanPointsPending() == {1, 2, 3, 4}
    w.seriesAll = [SERIES]
    w.checkStaleResults()                                        # as the opening and every live tick make it
    assert seen == [] and _marks(w) == {r1: None, r2: 'points 3 → 5'}     # nothing marked, no mark cleared
    assert w.liveRead() == ([], [])                              # no scan grown from an unknown count
    assert w.scanPointsPending() == {1, 2, 3, 4} and w.mcaCount is job   # the tick did not count the job's files
    assert seen == [] and _marks(w) == {r1: None, r2: 'points 3 → 5'}     # (its stale check left too)
    w.seriesAll = [SERIES]                                       # (the tick found the file's own series again)
    g['event'].set()
    _landed(w, qapp, job)
    assert w.scanPoints == ref and w.scanPointsPending() == set() and _timer_idle(w)
    assert seen and all(p is not None and None not in p.values() for p in seen)     # checked once landed
    marks = _marks(w)
    assert marks[r1] == 'points 3 → 5' and marks[r2] == 'points 3 → 5'
    assert recorder.exceptions == []


@pytest.fixture(params=['thread', 'process'])
def mode(request, monkeypatch):
    """How the count job runs: on a thread (deferring forced on, worker processes off) or in a worker process of its
    own (procpool's state made other than 'off': deferring is then on by itself)."""
    if request.param == 'thread':
        yield 'thread'
        return
    from lss_core import procpool
    procjob.stop()
    monkeypatch.setattr(procpool, 'state', lambda: 'ready')
    try:
        yield 'process'
    finally:
        for t in threading.enumerate():
            if t.name == 'lss-job-warm':
                t.join(60)
        procjob.stop()


def test_the_landed_counts_are_the_synchronous_ones_in_a_thread_and_in_a_process(window, qapp, recorder, tmp_path,
                                                                                 mode):
    spec = _make(tmp_path / 'data')
    w = window
    ref = _sync(w, spec)
    w.mcaCountCache = {}
    w.mcaCountDefer = True if mode == 'thread' else None        # a process: deferring on by itself
    w.openSpecFile(fname=spec)
    job = w.mcaCount
    assert job is not None and isinstance(job['task'], procjob.ProcessTask) == (mode == 'process')
    _landed(w, qapp, job)
    assert w.scanPoints == ref == TRUE
    assert {p: c for p, (s, c) in job['task'].result.items()} == {w.mcaFilePath(n): TRUE[n] for n in (1, 2, 3, 4)}
    assert recorder.exceptions == []


def test_a_job_of_a_file_no_longer_open_never_lands(window, qapp, recorder, tmp_path, gates):
    a = _make(tmp_path / 'a', name='fa')
    b = _make(tmp_path / 'b', name='fb')
    w = window
    ref_b = _sync(w, b)
    ref_a = _sync(w, a)
    for second, ref in ((b, ref_b), (a, ref_a)):                 # another file opened; the same file opened again
        w.mcaCountCache = {}
        g = gates.hold(fake=True)                                # would land 999 everywhere
        _open(w, a)
        first = w.mcaCount
        assert first is not None and w.scanPointsPending() == {1, 2, 3, 4}
        assert g['held'].wait(30) and g['paths'] == sorted(first['paths'])   # A's job holds the gate (review L5)
        _open(w, second)                                         # A's job still held: dropped here
        assert w.mcaCount is not first
        _landed(w, qapp)
        assert w.scanPoints == ref
        g['event'].set()
        assert first['task'].wait(30)
        assert {c for _, c in first['task'].result.values()} == {999}       # a stale result, made
        _until(qapp, lambda: False, timeout=0.3)                 # time for a stale result to land, if it could
        assert w.scanPoints == ref and _timer_idle(w)
        assert all(c != 999 for _, c in w.mcaCountCache.values())
    assert recorder.exceptions == []


def test_a_file_grown_while_the_job_runs_ends_with_the_new_count_live_off(window, qapp, recorder, tmp_path, gates):
    spec = _make(tmp_path / 'data')
    w = window
    w.mcaCountCache = {}
    g = gates.hold(after=True)                                   # counts at once, lands when the gate opens
    _open(w, spec)
    assert g['counted'].wait(30)
    synth.write_mca(w.mcaFilePath(4), _spectra(5))              # the scan gains two spectra after its count
    g['event'].set()
    _landed(w, qapp)
    assert w.scanPoints[4] == 5                                  # counted again at the landing: its size changed
    assert w.scanPoints == _sync(w, spec) == {**TRUE, 4: 5}
    assert recorder.exceptions == []


def test_a_file_grown_while_the_job_runs_is_seen_to_grow_live_on(window, qapp, recorder, tmp_path, gates):
    spec = _make(tmp_path / 'data')
    w = window
    w.prefs['live_interval_s'] = 3600                            # the test makes the ticks
    w.mcaCountCache = {}
    g = gates.hold(after=True)
    _open(w, spec)
    job = w.mcaCount
    w.liveCheckBox.setChecked(True)
    assert g['counted'].wait(30)
    synth.write_mca(w.mcaFilePath(4), _spectra(5))              # scan 4 grows after the job counted it
    with open(spec, 'a') as f:                                   # and a new fluorescence scan arrives, not in the job
        f.write(_gsm(6))
    synth.write_mca(os.path.join(tmp_path, 'data', 'vortex', 'cj_6_mca'), _spectra(2))
    reads = []
    real = w.liveRead

    def read():
        out = real()
        reads.append(out)
        return out
    w.liveRead = read
    w.liveTick()                                                 # a tick while the job runs
    assert reads == [([6], [])]                                  # nothing grown from an unknown count
    assert w.scanPoints[6] == 2 and w.scanPointsPending() == {1, 2, 3, 4} and w.mcaCount is job
    g['event'].set()
    _landed(w, qapp, job)
    assert w.scanPoints[4] == 3 and w.scanPointsPending() == set()    # the job's count, as it read the file
    w.liveTick()                                                 # the next tick looks again (liveStamp reset)
    assert reads[-1] == ([], [4])                                # and sees scan 4 grown
    assert w.scanPoints[4] == 5 and w.scanPoints[6] == 2
    w.liveCheckBox.setChecked(False)
    assert w.scanPoints == _sync(w, spec) == {**TRUE, 4: 5, 6: 2}
    assert recorder.exceptions == []


def test_the_save_and_remake_stale_wait_for_the_counts(window, qapp, recorder, tmp_path, gates):
    """The save and remakeStale, called while the job runs, wait for it and use the complete counts. The remake step
    tests the function remakeStale, called directly: no user path reaches it while counts are unknown
    (checkStaleResults, its only caller, waits for the landing)."""
    spec = _make(tmp_path / 'data')
    w = window
    w.prefs['auto_save'] = False
    ref = _sync(w, spec)
    for step in ('save', 'remake'):
        w.mcaCountCache = {}
        g = gates.hold()
        _open(w, spec)
        w.seriesAll = [SERIES]
        assert w.scanPointsPending() == {1, 2, 3, 4}
        threading.Timer(0.3, g['event'].set).start()            # the job ends while the window waits for it
        if step == 'save':
            ids = w.saveToWorkbook('scan', [dict(scans=[2, 4], data=np.ones((2, 2)), columns=['x', 'y'],
                                                 label='saved while counting', recipe='x = 1')])
            assert len(ids) == 1
            row = next(r for r in workbookmod.Workbook(w.workbookPath()).results() if r['id'] == ids[0])
            assert row['series_points'] == 5 and workbookmod.scan_points_of(row) == {2: 2, 4: 3}
        else:
            wb = w.openWorkbook()
            rid = next(r['id'] for r in wb.results() if r.get('label') == 'saved while counting')
            jobs = []
            w.runRemakeTracked = lambda job: jobs.append(job)
            w.remakeStale(wb, {rid: 'test'})
            w.remakeTimer.stop()
            for f, _ in w.remakeJobs:
                f.result(30)
            w.remakeJobs = []
            assert len(jobs) == 1 and jobs[0]['now'] == ref     # never None, never a partial dict
            jobs[0]['progress'].finish()                         # (its busy bar: the remake itself is not run)
        assert w.mcaCount is None and w.scanPoints == ref
    assert recorder.exceptions == []


def test_the_opening_does_not_count_on_the_windows_thread_when_deferring(window, qapp, recorder, tmp_path, gates,
                                                                         monkeypatch):
    spec = _make(tmp_path / 'data')
    w = window
    main = threading.current_thread()
    calls = []
    real = mcafiles.count_spectra

    def counting(path, *a, **k):
        calls.append((threading.current_thread() is main, os.path.basename(path)))
        return real(path, *a, **k)
    monkeypatch.setattr(mcafiles, 'count_spectra', counting)
    w.mcaCountCache = {}
    g = gates.hold()
    _open(w, spec)
    assert calls == []                                           # the opening's turn counted nothing
    g['event'].set()
    _landed(w, qapp)
    assert sorted(calls) == [(False, 'cj_%d_mca' % n) for n in (1, 2, 3, 4)]    # the job counted each file once
    assert w.scanPoints == TRUE                                  # landed: the files stat'ed, none read again here
    calls.clear()
    w.mcaCountCache = {}
    _open(w, spec, defer=False)                                  # deferring off: on the window's thread, as before
    assert sorted(calls) == [(True, 'cj_%d_mca' % n) for n in (1, 2, 3, 4)]
    assert recorder.exceptions == []


def test_a_landing_due_during_a_wait_for_a_task_comes_after_the_wait(window, qapp, recorder, tmp_path, gates):
    """Review M1: the landing (its stale check writes the workbook; with Live on it starts remakes) is never made in
    waitForTask's event loop, the middle of a read or a fit (#398, as liveTick); the timer lands it once the wait is
    over."""
    from lss_core import progress as progressmod
    spec = _make(tmp_path / 'data')
    w = window
    w.mcaCountCache = {}
    g = gates.hold()
    _open(w, spec)
    job = w.mcaCount
    depth = []
    real = w.checkStaleResults

    def spy():
        depth.append(getattr(w, 'waitingForTask', 0))
        return real()
    w.checkStaleResults = spy
    ended = threading.Event()

    def work(progress):
        g['event'].set()                                         # the job ends now, while the window waits
        assert job['task'].wait(30)
        ended.wait(30)
        return 1
    t = progressmod.BackgroundTask(work, label='a read', track=False)
    threading.Timer(0.5, ended.set).start()                      # 0.5 s of the window's wait: the poll fires in it
    w.waitForTask(t)
    assert depth == [] and w.mcaCount is job and w.scanPointsPending() == {1, 2, 3, 4}   # held during the wait
    _landed(w, qapp, job)
    assert depth == [0] and w.scanPoints == TRUE                 # landed after it, its stale check outside any wait
    assert recorder.exceptions == []


def _watching(w):
    """liveRead's results and the redraws of the selection (scanListChanged, as liveUpdate makes them), recorded."""
    reads, redraws = [], []
    real_read, real_changed = w.liveRead, w.scanListChanged

    def read():
        out = real_read()
        reads.append(out)
        return out

    def changed(*a, **k):
        redraws.append(sorted(int(n) for n in getattr(w, 'selectedScanNums', [])))
        return real_changed(*a, **k)
    w.liveRead = read
    w.scanListChanged = changed
    return reads, redraws


def test_spectra_written_before_the_job_reads_the_file_are_seen_to_grow_live_on(window, qapp, recorder, tmp_path,
                                                                                 gates):
    """Review M2: Live on, scan 4's MCA file grows from 3 to 5 spectra after the opening and before the job reads it
    (the job counts 5). The synchronous opening counted 3 and the next tick saw 5: scan 4 grown, the selection
    following it redrawn. The landing tells it by the file's size (stat'ed at the opening and by the job)."""
    import sweep
    spec = _make(tmp_path / 'data')
    w = window
    w.prefs['live_interval_s'] = 3600                            # the test makes the ticks
    w.mcaCountCache = {}
    g = gates.hold()                                             # held before it counts anything
    _open(w, spec)
    job = w.mcaCount
    w.liveCheckBox.setChecked(True)
    sweep._select_scans(w, qapp, [3])                            # scan 4 on show
    assert w.selectedScanNums == [4]
    synth.write_mca(w.mcaFilePath(4), _spectra(5))
    reads, redraws = _watching(w)
    w.liveTick()                                                 # a tick while the job runs: unknown, no growth
    assert reads == [([], [])] and redraws == []
    g['event'].set()
    _landed(w, qapp, job)
    assert w.scanPoints[4] == 5
    w.liveTick()
    assert reads[-1] == ([], [4]) and redraws == [[4]]           # seen grown once, and redrawn
    w.liveStamp = None
    w.liveTick()
    assert reads[-1] == ([], []) and redraws == [[4]]            # once only
    w.liveCheckBox.setChecked(False)
    assert w.scanPoints == {**TRUE, 4: 5}
    assert recorder.exceptions == []


def test_spec_points_gained_while_the_job_runs_are_seen_to_grow_live_on(window, qapp, recorder, tmp_path, gates):
    """Review M2: Live on, the last scan (a fluorescence hklscan, its MCA file 6 points) has 4 of its 6 SPEC lines
    written at the opening; the other 2 arrive on a tick while the job runs. The landing takes the count against the
    SPEC points when the job started (4), so the next tick sees the scan grown to 6 and redraws it."""
    import sweep
    root = os.fspath(tmp_path / 'g')
    os.makedirs(os.path.join(root, 'vortex'))
    lines = _hkl(1, 'gs', 6, 6).splitlines(True)
    data = [k for k, l in enumerate(lines) if l.strip() and not l.startswith('#')]
    spec = synth.write_spec(os.path.join(root, 'gs'), [''.join(lines[:data[4]])])
    rest = ''.join(lines[data[4]:])
    me.write_mca_elements(os.path.join(root, 'vortex', 'gs_1_mca'), npts=6, nbins=64, scans=(1,), name='gs')
    w = window
    w.prefs['live_interval_s'] = 3600
    w.mcaCountCache = {}
    g = gates.hold()
    _open(w, spec)
    job = w.mcaCount
    assert w.scanPoints == {1: None}
    w.liveCheckBox.setChecked(True)
    sweep._select_scans(w, qapp, [0])
    reads, redraws = _watching(w)
    with open(spec, 'a') as f:
        f.write(rest)
    w.liveTick()                                                 # the SPEC points arrive while the job runs
    assert reads == [([], [])] and redraws == [] and w.scanPoints == {1: None}
    g['event'].set()
    _landed(w, qapp, job)
    assert w.scanPoints == {1: 4}                                # the count against the SPEC points then
    w.liveTick()
    assert reads[-1] == ([], [1]) and redraws == [[1]] and w.scanPoints == {1: 6}
    w.liveCheckBox.setChecked(False)
    assert recorder.exceptions == []


def test_closing_with_an_automatic_save_takes_the_jobs_counts(window, qapp, recorder, tmp_path, gates, monkeypatch):
    """Review L2: the window closed while the job runs, with an automatic save still to write (the Ref Patch's
    bootstrap, closeEvent's flushAutoSave): the save gets the job's counts, and no file is counted on the window's
    thread at the close; the job is dropped after it."""
    spec = _make(tmp_path / 'data')
    w = window
    main = threading.current_thread()
    on_main = []
    real = mcafiles.count_spectra

    def counting(path, *a, **k):
        if threading.current_thread() is main:
            on_main.append(os.path.basename(path))
        return real(path, *a, **k)
    monkeypatch.setattr(mcafiles, 'count_spectra', counting)
    w.mcaCountCache = {}
    g = gates.hold()
    _open(w, spec)
    job = w.mcaCount
    w.refBoot = dict(task=None)                                  # a bootstrap, its automatic save to come
    w.refWaitForErrors = lambda: None                            # (its wait is not what is tested here)
    saved = []
    w.autoSavePending = ['reflectivity']
    w.autoSave = lambda which: saved.append(dict(w.scanPointsKnown()))
    threading.Timer(0.3, g['event'].set).start()                 # the job ends while the close waits for it
    w.close()
    assert saved == [TRUE] and on_main == []
    assert w.mcaCount is None and job['task'].done and _timer_idle(w)
    assert recorder.exceptions == []


def test_the_saves_wait_handles_events_and_shows_a_busy_bar(window, qapp, recorder, tmp_path, gates):
    """Review L3: the save's wait for the counts is the window's usual wait (waitForTask): events are handled and the
    status bar shows a busy bar while it lasts; the job lands in the waiter, not in the poll's timer (review M1);
    Cancel ends the wait and the window counts the files itself, as before #828 (b), never saving without them (a
    caller that names no scans, as here: every file; m04a d2 for one that names them is tested below)."""
    from PyQt5.QtCore import QTimer
    from lss_core import progress as progressmod
    spec = _make(tmp_path / 'data')
    w = window
    w.prefs['auto_save'] = False
    seen = []

    def during():                                               # an event handled during the wait
        seen.append((getattr(w, 'waitingForTask', 0),
                     [p.label for p in progressmod.tracked() if p.label == w.MCA_COUNT_WAIT_LABEL],
                     w.mcaCount is not None))
        g['event'].set()
    for step in ('ends', 'cancelled'):
        w.mcaCountCache = {}
        g = gates.hold()
        _open(w, spec)
        w.seriesAll = [SERIES]
        seen.clear()
        if step == 'ends':
            QTimer.singleShot(100, during)
        else:
            def cancel():
                seen.append('cancel')
                for p in progressmod.tracked():
                    if p.label == w.MCA_COUNT_WAIT_LABEL:
                        p.cancel()
            QTimer.singleShot(100, cancel)
        got = w.scanPointsKnown()
        assert got == TRUE and w.scanPointsPending() == set() and w.mcaCount is None
        if step == 'ends':
            assert seen == [(1, [w.MCA_COUNT_WAIT_LABEL], True)]   # in the wait, its busy bar shown, not landed
        else:
            assert seen == ['cancel']                             # the job still held: counted here, the job dropped
        g['event'].set()
        assert not [p for p in progressmod.tracked() if p.label == w.MCA_COUNT_WAIT_LABEL]
    assert recorder.exceptions == []


def _cancel_the_wait_soon(w):
    """Cancel pressed on the save's wait for the counts, 0.1 s into it (the status bar's Cancel of its busy bar)."""
    from PyQt5.QtCore import QTimer
    from lss_core import progress as progressmod

    def cancel():
        for p in progressmod.tracked():
            if p.label == w.MCA_COUNT_WAIT_LABEL:
                p.cancel()
    QTimer.singleShot(100, cancel)


def _counted_here(w):
    """The MCA files the window counts itself (MainWindow.countSpectra, on the window's thread), by base name."""
    main = threading.current_thread()
    seen = []
    real = type(w).countSpectra

    def counting(path):
        seen.append((threading.current_thread() is main, os.path.basename(path)))
        return real(path)
    w.countSpectra = counting
    return seen


@pytest.mark.parametrize('step', ['save', 'remake'])
def test_cancel_counts_only_the_saved_series_files_and_the_job_lands_later(window, qapp, recorder, tmp_path, gates,
                                                                         step):
    """m04a d2 (the owner, 2026-12-20, through main man): Cancel on the wait of a save (or a remake) counts on the
    window's thread only the files of the series it saves (SERIES: scans 2 and 4), not every file the job counts; the
    save is written with those counts; the job is not dropped, a tick while it runs keeps the counts made here, and
    its landing makes every count the synchronous one. A second save of the same series does not wait again.
    The remake step tests the function remakeStale, called directly: no user path reaches it while counts are
    unknown (checkStaleResults, its only caller, waits for the landing)."""
    spec = _make(tmp_path / 'data')
    w = window
    w.prefs['auto_save'] = False
    ref = _sync(w, spec)
    w.mcaCountCache = {}
    g = gates.hold()                                             # held before it counts any file
    _open(w, spec)
    job = w.mcaCount
    w.seriesAll = [SERIES]
    assert w.scanPointsPending() == {1, 2, 3, 4}
    if step == 'remake':
        r1, _ = _workbook_rows(w, SERIES)
    seen = _counted_here(w)
    _cancel_the_wait_soon(w)
    if step == 'save':
        ids = w.saveToWorkbook('scan', [dict(scans=[2, 4], data=np.ones((2, 2)), columns=['x', 'y'],
                                             label='saved while counting', recipe='x = 1')])
        assert len(ids) == 1
        row = next(r for r in workbookmod.Workbook(w.workbookPath()).results() if r['id'] == ids[0])
        assert row['series_points'] == 5 and workbookmod.scan_points_of(row) == {2: 2, 4: 3}
    else:
        jobs = []
        w.runRemakeTracked = lambda j: jobs.append(j)
        w.remakeStale(w.openWorkbook(), {r1: 'test'})
        w.remakeTimer.stop()
        for f, _ in w.remakeJobs:
            f.result(30)
        w.remakeJobs = []
        assert len(jobs) == 1 and jobs[0]['scans'] == [2, 4]
        assert {n: jobs[0]['now'][n] for n in (2, 4)} == {2: 2, 4: 3}     # its series' counts known
        jobs[0]['progress'].finish()
    assert sorted(seen) == [(True, 'cj_2_mca'), (True, 'cj_4_mca')]     # only the series' files, here
    assert w.mcaCount is job                                     # the job kept, still counting the rest
    assert w.scanPoints == {1: None, 2: 2, 3: None, 4: 3, 5: 9}
    assert w.liveRead() == ([], [])                              # a tick meanwhile: nothing grown
    assert w.scanPoints == {1: None, 2: 2, 3: None, 4: 3, 5: 9} and w.mcaCount is job   # nor made unknown again
    waits = []
    real_wait = w.mcaCountWait
    w.mcaCountWait = lambda: (waits.append(1), real_wait())[1]
    w.seriesAll = [SERIES]                                       # (the tick found the file's own series again)
    assert w.scanPointsKnown(w.seriesScansOf([2, 4]))[2] == 2 and waits == []     # known: no second wait
    g['event'].set()
    _landed(w, qapp, job)
    assert w.scanPoints == ref == TRUE                           # every count the synchronous one
    assert sorted(seen) == [(True, 'cj_2_mca'), (True, 'cj_4_mca')]     # the landing read no file again here
    assert recorder.exceptions == []


def test_after_cancel_a_tick_and_the_landing_keep_the_counts_made_here_live_on(window, qapp, recorder, tmp_path,
                                                                             gates):
    """m04a d2, Live on: scan 4's MCA file grows from 3 to 5 spectra after the opening; Cancel on the save's wait
    counts scans 2 and 4 here (5 spectra). A tick while the job still runs keeps those counts and reports scan 4
    grown once (its size differs from the opening's, as for a file the job counts); the landing fills only the scans
    still unknown, and the next tick sees nothing grown."""
    spec = _make(tmp_path / 'data')
    w = window
    w.prefs['auto_save'] = False
    w.prefs['live_interval_s'] = 3600                            # the test makes the ticks
    w.mcaCountCache = {}
    g = gates.hold()
    _open(w, spec)
    job = w.mcaCount
    w.liveCheckBox.setChecked(True)
    w.seriesAll = [SERIES]
    synth.write_mca(w.mcaFilePath(4), _spectra(5))
    seen = _counted_here(w)
    _cancel_the_wait_soon(w)
    ids = w.saveToWorkbook('scan', [dict(scans=[2, 4], data=np.ones((2, 2)), columns=['x', 'y'],
                                         label='saved while counting', recipe='x = 1')])
    row = next(r for r in workbookmod.Workbook(w.workbookPath()).results() if r['id'] == ids[0])
    assert workbookmod.scan_points_of(row) == {2: 2, 4: 5}
    assert sorted(seen) == [(True, 'cj_2_mca'), (True, 'cj_4_mca')] and w.mcaCount is job
    reads = []
    real_read = w.liveRead

    def read():
        out = real_read()
        reads.append(out)
        return out
    w.liveRead = read
    w.liveStamp = None
    w.liveTick()                                                 # a tick while the job runs
    assert reads == [([], [4])]                                  # scan 4 grown since the opening, told once
    assert w.scanPoints == {1: None, 2: 2, 3: None, 4: 5, 5: 9} and w.mcaCount is job
    g['event'].set()
    _landed(w, qapp, job)
    assert w.scanPoints == {**TRUE, 4: 5}                        # the landing filled 1 and 3, kept 2 and 4
    w.liveStamp = None
    w.liveTick()
    assert reads[-1] == ([], [])
    w.liveCheckBox.setChecked(False)
    assert w.scanPoints == _sync(w, spec) == {**TRUE, 4: 5}
    assert recorder.exceptions == []


def test_cancel_with_no_scans_named_counts_every_file_here_as_before(window, qapp, recorder, tmp_path, gates):
    """m04a d2 keeps a fallback for a caller that names no scans (none in the window: the save, the automatic save at
    the close and remakeStale all name theirs; a script or a later caller could): Cancel drops the job and every
    unknown count is made on the window's thread, as before d2."""
    spec = _make(tmp_path / 'data')
    w = window
    w.mcaCountCache = {}
    gates.hold()
    _open(w, spec)
    seen = _counted_here(w)
    _cancel_the_wait_soon(w)
    assert w.scanPointsKnown() == TRUE and w.mcaCount is None
    assert sorted(seen) == [(True, 'cj_%d_mca' % n) for n in (1, 2, 3, 4)]
    assert recorder.exceptions == []


def test_cancel_on_the_closes_automatic_save_counts_only_its_series_files(window, qapp, recorder, tmp_path, gates):
    """m04a d2 at the close: the window closed while the job runs, with the fluorescence's automatic save to write
    (the Ref Patch's bootstrap makes closeEvent write it: flushAutoSave -> autoSave -> saveMcaToWorkbook ->
    saveToWorkbook, all the window's own). Cancel on its wait counts on the window's thread only the files of the
    saved series (scans 2 and 4); the save is written with them, and the close drops the job after it."""
    spec = _make(tmp_path / 'data')
    w = window
    w.prefs['mca_elements'] = False                              # (the per-element save is not what is tested)
    w.mcaCountCache = {}
    gates.hold()
    _open(w, spec)
    w.seriesAll = [SERIES]
    w.mcaIntData = np.ones((2, 5))                               # a fluorescence result of scans 2 and 4 to save
    w.selectedScanNums = [2, 4]
    w.mcaLineFits = None
    w.refBoot = dict(task=None)                                  # a bootstrap, its automatic save to come
    w.refWaitForErrors = lambda: None                            # (its wait is not what is tested here)
    w.autoSavePending = ['mca']
    seen = _counted_here(w)
    _cancel_the_wait_soon(w)
    w.close()
    assert sorted(seen) == [(True, 'cj_2_mca'), (True, 'cj_4_mca')]     # only the series' files, here
    rows = workbookmod.Workbook(w.workbookPath()).results()
    assert len(rows) == 1 and rows[0]['kind'] == 'fluorescence' and rows[0]['series_points'] == 5
    assert workbookmod.scan_points_of(rows[0]) == {2: 2, 4: 3}
    assert w.mcaCount is None and _timer_idle(w)
    assert recorder.exceptions == []


def test_cancel_counts_against_the_spec_points_when_the_job_started_live_on(window, qapp, recorder, tmp_path, gates):
    """m04a d2, Live on, as review M2 has it for the landing: scan 1's MCA file is ahead of its SPEC line (3 SPEC
    points written, 5 spectra). A tick adds a 4th SPEC point while the count is unknown; Cancel on a save's wait then
    counts the scan against the SPEC points when the job started (3), not 4, so the next tick sees it grown to 4 and
    redraws the selection following it."""
    import sweep
    root = os.fspath(tmp_path / 'g')
    os.makedirs(os.path.join(root, 'vortex'))
    lines = _hkl(1, 'gs', 6, 5).splitlines(True)
    data = [k for k, l in enumerate(lines) if l.strip() and not l.startswith('#')]
    spec = synth.write_spec(os.path.join(root, 'gs'), [''.join(lines[:data[3]])])
    me.write_mca_elements(os.path.join(root, 'vortex', 'gs_1_mca'), npts=5, nbins=64, scans=(1,), name='gs')
    w = window
    w.prefs['auto_save'] = False
    w.prefs['live_interval_s'] = 3600                            # the test makes the ticks
    w.mcaCountCache = {}
    g = gates.hold()
    _open(w, spec)
    job = w.mcaCount
    assert w.scanPoints == {1: None}
    w.liveCheckBox.setChecked(True)
    sweep._select_scans(w, qapp, [0])
    reads, redraws = _watching(w)
    with open(spec, 'a') as f:
        f.write(''.join(lines[data[3]:data[4]]))                 # the 4th SPEC point, while the job runs
    w.liveTick()
    assert reads == [([], [])] and redraws == [] and w.scanPoints == {1: None}
    seen = _counted_here(w)
    _cancel_the_wait_soon(w)
    assert w.scanPointsKnown(w.seriesScansOf([1])) == {1: 3}    # against the SPEC points when the job started
    assert seen == [(True, 'gs_1_mca')] and w.mcaCount is job
    w.liveStamp = None
    w.liveTick()
    assert reads[-1] == ([], [1]) and redraws == [[1]] and w.scanPoints == {1: 4}     # seen grown, and redrawn
    g['event'].set()
    _landed(w, qapp, job)
    assert w.scanPoints == {1: 4}
    w.liveStamp = None
    w.liveTick()
    assert reads[-1] == ([], []) and redraws == [[1]]            # once only
    w.liveCheckBox.setChecked(False)
    assert recorder.exceptions == []


def test_the_landing_keeps_the_windows_newer_count_of_a_file_it_counted(window, qapp, recorder, tmp_path, gates):
    """m04a d2, Live off: the job reads scan 4's MCA file (3 spectra); the file then grows to 5 and Cancel on a save's
    wait counts it here (5). At the landing the job's older entry does not replace the window's newer one, so the
    landing reads no file again on the window's thread, and every count ends the synchronous one."""
    spec = _make(tmp_path / 'data')
    w = window
    w.prefs['auto_save'] = False
    w.mcaCountCache = {}
    g = gates.hold(after=True)                                   # counts every file first, lands when the gate opens
    _open(w, spec)
    job = w.mcaCount
    w.seriesAll = [SERIES]
    assert g['counted'].wait(30)
    synth.write_mca(w.mcaFilePath(4), _spectra(5))              # grown after the job read it, before Cancel
    seen = _counted_here(w)
    _cancel_the_wait_soon(w)
    ids = w.saveToWorkbook('scan', [dict(scans=[2, 4], data=np.ones((2, 2)), columns=['x', 'y'],
                                         label='saved while counting', recipe='x = 1')])
    row = next(r for r in workbookmod.Workbook(w.workbookPath()).results() if r['id'] == ids[0])
    assert workbookmod.scan_points_of(row) == {2: 2, 4: 5}
    assert sorted(seen) == [(True, 'cj_2_mca'), (True, 'cj_4_mca')] and w.mcaCount is job
    g['event'].set()
    _landed(w, qapp, job)
    assert sorted(seen) == [(True, 'cj_2_mca'), (True, 'cj_4_mca')]     # the landing read no file again here
    assert w.scanPoints == {**TRUE, 4: 5}
    assert w.scanPoints == _sync(w, spec)
    assert recorder.exceptions == []


def test_counts_left_unknown_with_no_job_are_counted_by_the_next_caller(window, qapp, recorder, tmp_path,
                                                                       monkeypatch):
    """Review L4: never unknown for good. A job that raises: its landing counts here, as before. A landing that
    raises, or a job dropped as not current, leaves the counts unknown with no job: the next caller that needs them
    (the stale check, the save, a live tick) counts them here."""
    spec = _make(tmp_path / 'data')
    w = window

    def boom(progress, paths):
        raise RuntimeError('the share went away')
    real_job = procjob.count_spectra_paths
    monkeypatch.setattr(procjob, 'count_spectra_paths', boom)
    w.mcaCountCache = {}
    _open(w, spec)
    assert w.scanPointsPending() == {1, 2, 3, 4}
    _landed(w, qapp)
    assert w.scanPoints == TRUE                                  # the job failed: counted at its landing
    monkeypatch.setattr(procjob, 'count_spectra_paths', real_job)
    real_land = w.mcaCountLand

    def land_fails(*a, **k):
        raise RuntimeError('a landing that fails')
    for caller in ('stale check', 'save', 'live tick'):
        w.mcaCountCache = {}
        w.mcaCountLand = land_fails
        _open(w, spec)
        _landed(w, qapp)                                         # the landing failed: no job, counts unknown
        assert w.mcaCount is None and w.scanPointsPending() == {1, 2, 3, 4}
        w.mcaCountLand = real_land
        if caller == 'stale check':
            w.checkStaleResults()
        elif caller == 'save':
            assert w.scanPointsKnown() == TRUE
        else:
            assert w.liveRead() == ([], [])                     # no growth from an unknown count either
        assert w.scanPoints == TRUE and w.scanPointsPending() == set()
    assert recorder.exceptions == []


def test_the_landing_is_a_heartbeat_section_of_the_opening(qapp, recorder, monkeypatch, tmp_path):
    """With LSS_GUI_HEARTBEAT set and deferring on, the opening's run waits for the count job (heartbeatPending) and
    records its landing as a section of its own, so a recording shows when the counts arrive and what the landing
    costs on the window's thread; the opening counted no MCA file itself."""
    import json
    from test_gui_heartbeat import _on, _settle, _aggregates_only
    from views import heartbeat
    heartbeat.uninstall()
    try:
        out = tmp_path / 'heartbeat' / 'summary.json'
        _on(monkeypatch, out)
        from mainwindow import MainWindow
        w = MainWindow()
        w.directory = str(tmp_path)
        rec = heartbeat.recorder()
        assert rec is not None and rec.window is w
        spec = _make(tmp_path / 'data')
        w.mcaCountDefer = True
        w.openSpecFile(fname=spec)
        assert w.mcaCount is not None and w.heartbeatPending()
        _settle(qapp, rec)
        assert w.mcaCount is None and w.scanPoints == TRUE
        s = json.loads(out.read_text(encoding='utf-8'))
        _aggregates_only(s)
        names = set(s['sections'])
        assert s['runs'] == 1
        assert "Series: MCA spectra counts landed (the job's result taken)" in names, sorted(names)
        assert "Series: MCA spectra count started (off the window's thread)" in names
        assert 'Series: countSpectra (an MCA file read)' not in names
    finally:
        heartbeat.uninstall()
    assert recorder.exceptions == []


def _saved_rows(w):
    """The workbook's saved rows (every column but the time of the save) and each row's data, of the open file."""
    wb = workbookmod.Workbook(w.workbookPath())
    rows = [{k: v for k, v in r.items() if k != 'saved'} for r in wb.results()]
    return rows, [wb.data(r['id']) for r in rows]


def test_another_file_opened_during_the_saves_wait_is_opened_after_the_save(window, qapp, recorder, tmp_path, gates):
    """File B named (File > Open) while a save of file A waits for A's counts: the opening is not made inside the
    wait's event loop, which would clear A's results under the save. The wait ends as Cancel ends it, the files of
    the saved series of A are counted on the window's thread (m04a d2), A's save is written exactly as a save without
    the wait writes it, and B is opened after it."""
    from PyQt5.QtCore import QTimer
    ref_spec = _make(tmp_path / 'ref')                           # the same files as A, for a save without the wait
    a = _make(tmp_path / 'a')
    b = _make(tmp_path / 'b', name='fb')
    w = window
    w.prefs['auto_save'] = False

    def item():
        return dict(scans=[2, 4], data=np.arange(6.0).reshape(3, 2), columns=['x', 'y'], label='A result',
                    recipe='x = 1')
    _open(w, ref_spec, defer=False)
    w.seriesAll = [SERIES]
    assert len(w.saveToWorkbook('scan', [item()])) == 1
    ref_rows, ref_data = _saved_rows(w)
    assert len(ref_rows) == 1 and ref_rows[0]['series_points'] == 5
    w.mcaCountCache = {}
    gates.hold()                                                 # A's job held: the save waits
    _open(w, a)
    w.seriesAll = [SERIES]
    assert w.scanPointsPending() == {1, 2, 3, 4}
    opened = []

    def open_b():                                                # File > Open, in the save's wait
        opened.append(getattr(w, 'waitingForTask', 0))
        w.openSpecFile(fname=b)
    QTimer.singleShot(100, open_b)
    ids = w.saveToWorkbook('scan', [item()])
    assert opened == [1]                                         # B was named during the wait
    assert len(ids) == 1 and os.path.abspath(w.specFileName) == os.path.abspath(a)   # A saved, still open
    rows, data = _saved_rows(w)
    assert rows == ref_rows                                      # identical to the save without the wait
    assert len(data) == 1 and np.array_equal(data[0], ref_data[0])
    assert _until(qapp, lambda: os.path.abspath(w.specFileName) == os.path.abspath(b))   # then B opened
    _landed(w, qapp)
    assert w.scanPoints == TRUE and w.ui.scanListWidget.count() == 5    # B open as any opening opens it
    assert recorder.exceptions == []
