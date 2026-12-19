"""lss_core.procjob: one long job (Fit lines) in a process of its own, so that the window stays smooth while it runs and
Stop ends it at once (owner, 2026-12-08: "the GUI is too slow when 'fit lines' is running. it's unusable. There
doesn't seem to be a 'stop fitting' button anywhere"). The suite runs with worker processes off
(LSS_READER_PROCESSES=0), so these tests make the processes themselves; each start is 1-2 s on Windows."""
import time

import numpy as np
import pytest

import synth
from lss_core import procjob
from lss_core import progress as pg
from lss_core.fitcore import peaks


def _job_steps(progress, n, pause):
    """A job of ``n`` steps of ``pause`` s, emitting each step's number; returns their sum."""
    progress.start(total=n, text='steps')
    for k in range(n):
        time.sleep(pause)
        progress.emit(k)
        progress.step()
    return sum(range(n))


def _job_raises(progress):
    raise ValueError('no line in the range')


def _job_soft(progress, n, pause):
    """A job that keeps what it finished: at a cancel, ('stopped', steps done); else ('done', n)."""
    progress.start(total=n, text='steps')
    for k in range(n):
        time.sleep(pause)
        try:
            progress.step()
        except pg.Cancelled:
            return ('stopped', k + 1)
    return ('done', n)


def _job_deaf(progress, seconds):
    """A job that never looks at its progress (a hung fit)."""
    time.sleep(seconds)
    return 'late'


@pytest.fixture
def no_spare():
    procjob.stop()
    yield
    procjob.stop()


def test_a_job_runs_in_its_own_process_with_its_progress_and_partials(no_spare):
    t = procjob.ProcessTask(_job_steps, (5, 0.05), label='steps', track=False)
    assert t.process.pid and t.wait(60)
    assert t.get() == 10 and t.error is None and not t.cancelled
    assert list(t.partials) == [0, 1, 2, 3, 4]
    assert t.progress.finished and t.seconds > 0


def test_an_error_in_the_job_is_raised_by_get(no_spare):
    t = procjob.ProcessTask(_job_raises, label='raises', track=False)
    assert t.wait(60)
    with pytest.raises(ValueError, match='no line in the range'):
        t.get()


def test_cancel_ends_the_process_at_once(no_spare):
    t = procjob.ProcessTask(_job_steps, (400, 0.05), label='long', track=False)     # 20 s of work
    time.sleep(0.5)
    t0 = time.perf_counter()
    t.progress.cancel()                                   # as the status bar's Cancel or Stop fitting does
    assert t.wait(10) and time.perf_counter() - t0 < 5
    assert t.cancelled and not t.process.is_alive()
    with pytest.raises(pg.Cancelled):
        t.get()


def test_the_immediate_stop_is_the_default(no_spare):
    t = procjob.ProcessTask(_job_steps, (2, 0.0), label='quick', track=False)
    assert t.soft_stop_s is None and t.get(60) == 1 and t.stopped is False
    assert procjob.SOFT_STOP_S == 10.0


def _cancel_after(t, seconds):
    time.sleep(seconds)
    t0 = time.perf_counter()
    t.progress.cancel()
    return t0


def _cancel_once_started(t, within=60):
    """Stop once the job has made its first step (its fraction above 0), not after a fixed pause: a cold start
    under load (CI) can take longer than any pause, and a Stop before the job runs tests something else."""
    end = time.monotonic() + within
    while not (t.progress.fraction or 0) > 0:
        assert time.monotonic() < end and not t.done, 'the job never made its first step'
        time.sleep(0.02)
    t0 = time.perf_counter()
    t.progress.cancel()
    return t0


def test_a_soft_stop_returns_the_jobs_partial_result(no_spare):
    t = procjob.ProcessTask(_job_soft, (400, 0.05), label='soft', track=False, soft_stop_s=5)
    assert t.progress.keeps_partial is True                           # the status bar's Cancel says so
    t0 = _cancel_once_started(t)
    out = t.get(20)
    assert time.perf_counter() - t0 < 10
    assert out[0] == 'stopped' and 0 < out[1] < 400
    assert t.error is None and t.stopped and not t.cancelled and t.progress.cancelled
    t.process.join(3)
    assert not t.process.is_alive()


def test_a_soft_stop_ends_the_process_after_its_bound(no_spare):
    t = procjob.ProcessTask(_job_deaf, (30,), label='deaf', track=False, soft_stop_s=0.5)
    t0 = _cancel_after(t, 0.3)
    assert t.wait(10) and time.perf_counter() - t0 < 0.5 + 3
    assert t.cancelled and not t.stopped and not t.process.is_alive()
    with pytest.raises(procjob.StopTimedOut, match='no result within'):     # a Cancelled the window tells apart
        t.get()
    assert isinstance(t.error, pg.Cancelled)


def test_a_soft_stop_of_a_job_that_does_not_keep_a_result(no_spare):
    t = procjob.ProcessTask(_job_steps, (400, 0.05), label='steps', track=False, soft_stop_s=5)
    t0 = _cancel_once_started(t)
    assert t.wait(20) and time.perf_counter() - t0 < 10
    assert t.cancelled and not t.stopped
    with pytest.raises(pg.Cancelled, match='^cancelled$'):           # the child's own, sent back
        t.get()


def test_a_soft_stop_on_a_warm_spare(no_spare):
    procjob.warm()
    for _ in range(100):
        if procjob._spare is not None:
            break
        time.sleep(0.05)
    spare = procjob._spare
    assert spare is not None and spare[2] is not None                 # the event, made with the spare
    t = procjob.ProcessTask(_job_soft, (400, 0.05), label='soft', track=False, soft_stop_s=5)
    assert t.process is spare[0]
    _cancel_once_started(t)
    out = t.get(20)
    assert out[0] == 'stopped' and 0 < out[1] < 400 and t.stopped


def test_kill_ends_a_soft_stop_job_at_once(no_spare):
    t = procjob.ProcessTask(_job_deaf, (30,), label='deaf', track=False, soft_stop_s=20)
    time.sleep(0.3)
    t0 = time.perf_counter()
    t.kill()
    assert t.wait(10) and time.perf_counter() - t0 < 5
    assert t.cancelled and not t.process.is_alive()


def test_a_warm_spare_is_taken_by_the_next_job(no_spare):
    procjob.warm()
    for _ in range(100):
        if procjob._spare is not None:
            break
        time.sleep(0.05)
    spare = procjob._spare
    assert spare is not None
    t = procjob.ProcessTask(_job_steps, (2, 0.0), label='quick', track=False)
    assert t.process is spare[0] and t.get(60) == 1


def _last_look_of(messages):
    """``ProcessTask._last_look`` on a pipe holding ``messages``, as at a soft stop's bound (no process needed)."""
    import multiprocessing
    import types
    parent, child = multiprocessing.Pipe(duplex=True)
    for m in messages:
        child.send(m)
    t = types.SimpleNamespace(_conn=parent, progress=pg.Progress('look', total=procjob._SCALE), partials=[],
                              result=None, error=None, stopped=False)
    t._take = lambda msg, soft: procjob.ProcessTask._take(t, msg, soft)
    ended = procjob.ProcessTask._last_look(t)
    parent.close()
    child.close()
    return ended, t


def test_at_the_soft_stops_bound_a_result_already_waiting_is_kept():
    """B2 (#570 review): the result sent just before the bound was in the pipe but the process was ended; now what
    is waiting is read first (poll(0)), behind progress messages too."""
    ended, t = _last_look_of([('p', 0.5, 'half'), ('f', 'one'), ('r', ('stopped', 3))])
    assert ended and t.result == ('stopped', 3) and t.stopped and t.error is None and t.partials == ['one']
    ended, t = _last_look_of([('p', 0.5, 'half')])                     # nothing but progress: ended as before
    assert not ended and t.result is None and t.progress.fraction == 0.5
    ended, t = _last_look_of([])
    assert not ended and t.result is None


def test_with_worker_processes_off_start_gives_a_thread():
    from lss_core import procpool
    assert procpool.state() == 'off'                      # the suite: LSS_READER_PROCESSES=0
    t = procjob.start(_job_steps, (2, 0.0), label='thread')
    assert isinstance(t, pg.BackgroundTask) and t.get(30) == 1
    assert t.progress.keeps_partial is False                          # Cancel's words unchanged
    soft = procjob.start(_job_steps, (2, 0.0), label='thread soft', soft_stop_s=5)
    assert isinstance(soft, pg.BackgroundTask) and soft.progress.keeps_partial is True and soft.get(30) == 1


def test_fit_lines_in_a_process_gives_the_threads_numbers(tmp_path, no_spare):
    """The same function on the same data: the reader's fit and XeRay's, identical (as I47 for the pool)."""
    data = []
    for q in synth.XF_QZ:
        raw, _line = synth.xfntr_spectrum(q)
        ch = np.arange(1, synth.XF_CHANNELS + 1)
        e = synth.XF_CALIB[0] + synth.XF_CALIB[1] * ch
        data.append(np.column_stack([e, raw, np.sqrt(np.maximum(raw, 1.0))]))
    o = peaks.FitOptions(x_range=(5.6, 7.2))
    here = procjob.fit_line_series(pg.Progress(), data, o)
    t = procjob.ProcessTask(procjob.fit_line_series, (data, o), label='Fit lines', track=False)
    there = t.get(120)
    a = [f.peaks[here['j']].area for f in here['each']]
    b = [f.peaks[there['j']].area for f in there['each']]
    assert np.array_equal(a, b) and len(a) == len(synth.XF_QZ)
    assert [f.area for f in here['xeray']] == [f.area for f in there['xeray']]


def test_the_fit_checks_partner_areas_in_a_process_are_those_of_the_call(no_spare):
    """#743: the Fit check's partner areas as a job (procjob.partner_areas) in a process of their own: the numbers
    of fitlines.partner_areas called directly, to the bit (the window's worker when worker processes are on)."""
    from lss_core import fitlines
    from lss_core.fitcore import fluorescence
    data = []
    for q in synth.XF_QZ:
        raw, line = synth.xfntr_spectrum(q)
        ch = np.arange(1, synth.XF_CHANNELS + 1)
        kb = np.exp(-(ch - 7.058 / synth.XF_CALIB[1]) ** 2 / 2.0 / synth.XF_PEAK_SIGMA ** 2)
        raw = raw + np.round(0.12 * line.sum() * kb / kb.sum())     # a Kβ beside the line (test_gui_mca_fit_check)
        e = synth.XF_CALIB[0] + synth.XF_CALIB[1] * ch
        data.append(np.column_stack([e, raw, np.sqrt(np.maximum(raw, 1.0))]))
    o = peaks.FitOptions(x_range=(5.6, 7.2))
    pl = fluorescence.partner_line(6.40)
    args = (data, pl, 0.3, 0.28, 6.40, {}, o)
    here = fitlines.partner_areas(*args)
    t = procjob.ProcessTask(procjob.partner_areas, args, label='Fit check: partner areas', track=False)
    there = t.get(120)
    assert here is not None and len(here[0]) == len(synth.XF_QZ)
    for a, b in zip(here, there):
        assert a.dtype == b.dtype and np.array_equal(a, b)
