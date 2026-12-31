"""The sample timeline's model (F83, phase 1b): what happened when, read
from one SPEC file. No Qt: the timeline tab (phase 1c) only draws it.

Owner, 2026-11-23 (F83): "a sample timeline tab, with sample height scan
thumbnails, the 'sx' motions, new sample changes ('set sh 0' is almost
always a new sample, occasionally used on the same sample but after some
conditions have changed), tensiometer, barrier, reduced data thumbnails".
The research behind each item is docs/gui/timeline/research.md (sections
1-3; measured on the NX school file).

What the file gives, and what this reads:

- **Scan spans**: start and end of every scan (lss_core.timing from #D and
  Epoch, or Tstart/Tend), its command, points, whether it was aborted, and
  its kind (the series lss_core.series infers; sample-height scans apart).
- **Events from dated #C lines**: SPEC's ``set`` writes
  "<motor name> reset from <old> to <new>". A reset to exactly 0 of the
  sample height is the owner's "set sh 0", drawn as "new sample?" for the
  user to confirm (research §1: in the NX file it is not a new sample);
  other resets are re-referencing (1-5.5 µm after an sh scan in NX).
  Also aborts ("Scan aborted after k points") and macro files loaded
  ("do <file>"). Comments in the file header, before the first #S, belong
  to scan 0. The SPEC reader keeps no per-scan comment list, so this reads
  the file's #C lines itself (about 15 ms for 3,000 scans, research §5).
- **Session restarts**: a further #E line (SPEC reopened the file).
- **Gaps**: no scan for longer than ``gap_minutes`` between two scans.
- **Motor steps**: chosen motors (default sx, ``Sample_X``) from each
  scan's #P; a move between scans is dated only to "between the end of
  the one and the start of the next" (research §3).
- **Sample-height scans**: each with its super-Gaussian fit
  (lss_core.fitcore.peaks.fit_super_gaussian, F78) on the Pilatus ROI column over
  Monc.
- **Mnemonics**: the command's motor mnemonic (sh) to the #L column name
  (Sample_H), learnt from the file's own scans.

Times are Unix seconds (UTC): #D and #C dates are local, and the file
header's #E/#D pair gives the zone (lss_core.timing.utc_offset); without
it they are read as UTC, and ``notes`` says so.
"""
import calendar
import re
import time
from dataclasses import dataclass, field

import numpy as np

from .fitcore import peaks
from . import series as sermod
from . import timing

COMMENT = re.compile(r'^#C\s+(\w{3}\s+\w{3}\s+\d+\s+\d\d:\d\d:\d\d\s+\d{4})\.\s+(.*?)\s*$')
RESET = re.compile(r'^(\S+) reset from (\S+) to (\S+?)\.?$')
MACRO = re.compile(r'^do\s+(\S+?)\.?$')
HEIGHT_MOTOR = 'Sample_H'           # the #L name of sh (NX: measured, research §1)
DEFAULT_MOTORS = ('Sample_X',)      # sx
GAP_MINUTES = 20.0                  # an assumption: research §1 leaves N open (Q-TL questions)
STEP_TOLERANCE = 1e-3               # motor units (mm): 19.9999 and 20 are one position


@dataclass
class Event:
    """One dated happening. ``kind``: 'set-zero' (a reset of the sample
    height to exactly 0: "set sh 0", new sample?), 'reset' (another
    ``set``), 'abort', 'macro', 'session' (SPEC reopened the file) or
    'gap'. ``after_scan``: the scan whose block holds it (0: the file
    header); a gap's is the scan before it."""
    t: float
    kind: str
    after_scan: int
    text: str
    motor: str = None
    old: float = None
    new: float = None
    duration: float = None          # a gap's length, s

    @property
    def shift(self):
        """new − old of a reset (motor units), else None."""
        if self.old is None or self.new is None:
            return None
        return self.new - self.old


@dataclass
class ScanSpan:
    scan: int
    command: str
    t0: float
    t1: float
    points: int
    aborted: bool
    kind: str                       # 'height', a series kind (reflectivity, gid, ...), or 'other'


@dataclass
class Step:
    """A motor that moved between two scans (from their #P)."""
    motor: str
    scan: int                       # the first scan at the new position
    t_before: float                 # end of the scan before
    t_after: float                  # start of this one
    old: float
    new: float


@dataclass
class HeightScan:
    scan: int
    t: float
    fit: peaks.SuperGaussianFit
    sx: float = None
    x: np.ndarray = None            # sh, as scanned
    y: np.ndarray = None            # Pilatus / Monc, on the mean monitor's scale (what is fitted)


@dataclass
class Timeline:
    spans: list = field(default_factory=list)
    events: list = field(default_factory=list)
    steps: list = field(default_factory=list)
    heights: list = field(default_factory=list)
    mnemonics: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)
    utc_offset: float = 0.0         # s by which the file's local clock is ahead of UTC (0 when not known)
    positions: dict = field(default_factory=dict)   # motor -> [(scan, scan start, value at its #P)]
    series: list = field(default_factory=list)      # (series id, kind, [data scans]) of lss_core.series

    def of_kind(self, kind):
        return [e for e in self.events if e.kind == kind]

    def range(self):
        """(first, last) time of the file's scans, or (None, None)."""
        if not self.spans:
            return None, None
        return min(s.t0 for s in self.spans), max(s.t1 for s in self.spans)


def _local_seconds(text):
    """A '#C'/'#D' date ('Wed Sep 23 10:37:39 2026') as seconds, read as UTC."""
    return calendar.timegm(time.strptime(' '.join(text.split()), timing.DATE_FORMAT))


def _number(text):
    try:
        return float(text.rstrip('.'))
    except ValueError:
        return None


def comments(path):
    """(after_scan, local seconds, message) of every dated #C line, and
    the line numbers of the #E lines, in file order."""
    out, sessions = [], []
    with open(path, errors='replace') as f:
        _comment_lines(f, 0, 0, out, sessions)
    return out, sessions


def _comment_lines(lines, k, scan, out, sessions):
    """comments' reading of ``lines``, the first of them line ``k`` of the file, after scan ``scan``: what it finds
    is added to ``out`` and ``sessions``. Returns (the number of the next line, the scan after it)."""
    for line in lines:
        if line.startswith('#S '):
            try:
                scan = int(line.split()[1])
            except (IndexError, ValueError):
                pass
        elif line.startswith('#E'):
            sessions.append((k, scan))
        elif line.startswith('#C'):
            m = COMMENT.match(line.rstrip('\n'))
            if m:
                try:
                    out.append((scan, _local_seconds(m.group(1)), m.group(2)))
                except ValueError:
                    pass
        k += 1
    return k, scan


def _comments_read_on(path, cache):
    """comments(path), and how many of its dated comments are the first ones of the last call with this ``cache``
    (a dict): when the file has only grown since (the bytes read then are the same now), it is read on from the
    last whole line read then, so that a live tick doesn't read the whole file again (#502). The same as
    comments(path) in every case: a line still being written is read, but read again next time."""
    import hashlib
    import io
    with open(path, 'rb') as f:
        data = f.read()
    held = cache.get('comments')
    view = memoryview(data)
    h = None
    if held is not None and held[0] == path and len(data) >= held[1]:
        h = hashlib.blake2b(view[:held[1]], digest_size=16)
        if h.digest() != held[2]:
            h = None                                    # changed, not grown: read again from the start
    if h is not None:
        _path, start, digest, k, scan, found, sessions = held
    else:
        h, start, k, scan, found, sessions = hashlib.blake2b(digest_size=16), 0, 0, 0, [], []
        digest = h.digest()
    kept = len(found)
    whole = data.rfind(b'\n') + 1                     # up to the end of the last whole line
    if whole > start:
        found, sessions = list(found), list(sessions)
        with io.TextIOWrapper(io.BytesIO(data[start:whole]), errors='replace') as f:     # as open() reads it
            k, scan = _comment_lines(f, k, scan, found, sessions)
        h.update(view[start:whole])
        start, digest = whole, h.digest()
    cache['comments'] = (path, start, digest, k, scan, found, sessions)
    out, sess = found, sessions
    if len(data) > start:                               # a line still being written: read, not kept
        out, sess = list(found), list(sessions)
        with io.TextIOWrapper(io.BytesIO(data[start:]), errors='replace') as f:
            _comment_lines(f, k, scan, out, sess)
    return out, sess, kept


def comment_event(after_scan, t, message, height_motor=HEIGHT_MOTOR):
    """The Event a dated comment stands for, or None."""
    m = RESET.match(message)
    if m:
        motor, old, new = m.group(1), _number(m.group(2)), _number(m.group(3))
        zero = motor == height_motor and new == 0.0
        return Event(t, 'set-zero' if zero else 'reset', after_scan,
                     ('set %s 0: new sample?' % motor) if zero else message, motor, old, new)
    if sermod.aborted_after(message) is not None or sermod.aborted_after('#C ' + message) is not None:
        return Event(t, 'abort', after_scan, message)
    m = MACRO.match(message)
    if m:
        return Event(t, 'macro', after_scan, 'do %s' % m.group(1))
    return None


def learn_mnemonics(scans):
    """{mnemonic: #L name} from scans whose command names its motors:
    ascan/dscan/lup <m> ... and a2scan/d2scan <m1> a b <m2> ...: the first
    motor is the first #L column, the second the second."""
    out = {}
    for sc in scans:
        w = sc.command.split()
        cols = list(sc.columns)
        if len(w) < 2 or not cols:
            continue
        if w[0] in ('ascan', 'dscan', 'lup') and w[1] not in out:
            out[w[1]] = cols[0]
        elif w[0] in ('a2scan', 'd2scan') and len(w) > 4 and len(cols) > 1:
            out.setdefault(w[1], cols[0])
            out.setdefault(w[4], cols[1])
    return out


def _span_times(exp, n):
    """(start, end) of scan n in Unix s, or (None, None)."""
    try:
        pt = exp.point_times(n)
    except (KeyError, ValueError, TypeError):
        return None, None
    if pt.start is None or not len(pt.start):
        return None, None
    t0 = float(pt.start[0])
    if pt.end is not None and len(pt.end):
        t1 = float(pt.end[-1])
    else:
        sec = exp.scans[n].columns.get('Seconds')
        t1 = float(pt.start[-1]) + (float(sec[-1]) if sec is not None and len(sec) else 0.0)
    return t0, t1


def build(exp, motors=DEFAULT_MOTORS, gap_minutes=GAP_MINUTES, fit_heights=True, fit_cache=None, cache=None,
          divide_by=None, pre=None):
    """The timeline of ``exp`` (lss_core.experiment.Experiment). ``divide_by`` (#921, lss_core.divisor): what the
    sample-height scans' Pilatus counts are divided by before their fit (None: Monc, as always); ``pre`` (#933, a
    lss_core.prereduce.PreReduction): its divisor, in place of ``divide_by``.

    ``fit_cache``: a dict the caller keeps between builds (#476), so that a live tick refits only the height scans
    that are new or changed: each fit is kept under its scan number and a digest of the columns it was made from,
    and the same columns give the same fit. Most of a long run's build is these fits (5.8 of 6.5 s at 3,000 scans,
    800 of them height scans). None: every height scan is fitted, as before.

    ``cache``: a dict the caller keeps between builds of one file (#502), so that a live tick makes again only what
    changed. At 3,000 scans a build made some 25,000 objects again on every tick, and so many short-lived objects
    set off most of the tick's full garbage collections (0.035 s each, with the window waiting). A scan's span,
    sx position and step and its height scan are taken over while its header and columns are the objects they
    were made from: a live read re-reads only from the file's last scan, and gives every scan it reads new ones
    (as lss_core.series.scan_info's cache relies on). The highest-numbered scan, still being written in a live run,
    is never taken over, nor a scan whose series' clock starts from it. The dated comments are read on from where
    the last build's reading ended when the file has only grown. The result is the same as without it. None:
    everything made again, as before."""
    if pre is not None:                   # #933
        from . import prereduce
        divide_by = prereduce.of(pre, divide_by=divide_by).divide_by
    tl = Timeline()
    nums = sorted(exp.scans)
    c = cache if cache is not None else {}
    scan_infos, groups, first = exp.series_info(cache=c.setdefault('scan_info', {}))   # once per reading (#476)
    info = {i.num: i for i in scan_infos}
    kind_of = {}
    for g in groups:
        for n in set(g.scans.values()):
            kind_of[n] = g.kind
        tl.series.append((str(g.id), g.kind, sorted(set(int(n) for n in g.scans.values()))))
    offset = None
    for n in nums:
        p = exp.scans[n].parameters
        offset = timing.utc_offset(p.get('FileEpoch'), p.get('FileDate'))
        if offset is not None:
            break
    if offset is None:
        tl.notes.append('dates read as UTC: the file header gives no time zone')
    tl.utc_offset = float(offset or 0.0)
    tl.mnemonics = learn_mnemonics(exp.scans[n] for n in nums)
    height_motor = tl.mnemonics.get('sh', HEIGHT_MOTOR)
    # scan spans: one taken over while its scan's header and columns, its kind, whether it was aborted and the
    # header of the scan its series' clock starts from are the objects and values it was made from (#502)
    last_scan = nums[-1] if nums else None
    was, now = c.get('spans', {}), {}
    for n in nums:
        sc = exp.scans[n]
        i = info.get(n)
        kind = 'height' if peaks.is_height_scan(sc.command) else kind_of.get(n, 'other')
        aborted = bool(i.aborted) if i else False
        f = first.get(n)
        fpar = exp.scans[f].parameters if f in exp.scans else None
        hit = was.get(n) if n != last_scan and f != last_scan else None
        if (hit is not None and hit[0] is sc.parameters and hit[1] is fpar and hit[2] == kind
                and hit[3] == aborted and len(hit[4]) == len(sc.columns)
                and all(a is b for a, b in zip(hit[4], sc.columns.values()))):
            span = hit[5]
        else:
            hit = None
            t0, t1 = _span_times(exp, n)
            if t0 is None:
                span = None
            else:
                npts = len(next(iter(sc.columns.values()))) if sc.columns else 0
                span = ScanSpan(n, sc.command, t0, t1, npts, aborted, kind)
        if n != last_scan and f != last_scan:
            now[n] = hit or (sc.parameters, fpar, kind, aborted, tuple(sc.columns.values()), span)
        if span is None:
            tl.notes.append('scan %d: no time' % n)
            continue
        tl.spans.append(span)
    c['spans'] = now
    # dated comments: resets, aborts, macro files; further #E lines: session restarts
    held = c.pop('comment_events', None)               # put back below: a build stopped between leaves none
    found, sessions, kept = _comments_read_on(exp.specfile, c)
    shift = offset or 0.0
    if held is None or held[0] != (shift, height_motor) or len(held[1]) != kept:
        held = ((shift, height_motor), [])
    made = list(held[1])                               # of the comments the last build read too: as it made them
    for after, local, message in found[len(made):]:
        made.append(comment_event(after, local - shift, message, height_motor))
    whole = len(c['comments'][5])                      # those of whole lines: the next build reads on after them
    c['comment_events'] = ((shift, height_motor), made[:whole])
    tl.events.extend(ev for ev in made if ev is not None)
    span_of = {s.scan: s for s in tl.spans}
    for _line, after in sessions[1:]:
        nxt = [s for s in tl.spans if s.scan > after]
        t = nxt[0].t0 if nxt else (span_of[after].t1 if after in span_of else float('nan'))
        tl.events.append(Event(t, 'session', after, 'SPEC session restarted (#E)'))
    # gaps: one taken over while the scans on either side are the spans it was made from
    was, now = c.get('gaps', {}), {}
    for a, b in zip(tl.spans, tl.spans[1:]):
        if b.t0 - a.t1 > gap_minutes * 60.0:
            hit = was.get(a.scan)
            if hit is None or hit[0] is not a or hit[1] is not b or hit[2] != gap_minutes:
                hit = (a, b, gap_minutes, Event(a.t1, 'gap', a.scan, 'no scan for %.0f min' % ((b.t0 - a.t1) / 60.0),
                                                duration=b.t0 - a.t1))
            now[a.scan] = hit
            tl.events.append(hit[3])
    c['gaps'] = now
    _sort_events(tl.events)
    # motor steps from #P: a position and a step taken over while their spans are the ones they were made from
    for motor in motors:
        last = None
        was, now = c.get(('positions', motor), {}), {}
        for s in tl.spans:
            v = exp.scans[s.scan].parameters.get(motor)
            if not isinstance(v, (int, float)):
                continue
            hit = was.get(s.scan)
            prev = last[0] if last is not None else None
            if hit is None or hit[0] is not s or hit[1] is not prev:
                step = None
                if last is not None and abs(v - last[1]) > STEP_TOLERANCE:
                    step = Step(motor, s.scan, last[0].t1, s.t0, float(last[1]), float(v))
                hit = (s, prev, (s.scan, s.t0, float(v)), step)
            now[s.scan] = hit
            tl.positions.setdefault(motor, []).append(hit[2])
            if hit[3] is not None:
                tl.steps.append(hit[3])
            last = (s, v)
        c[('positions', motor)] = now
    # sample-height scans and their fits: one taken over while its span is the one it was made from
    was, now = c.get('heights', {}), {}
    for s in tl.spans:
        if s.kind != 'height':
            continue
        hit = was.get(s.scan)
        if hit is not None and hit[0] is s and hit[1] == (fit_heights, divide_by):
            now[s.scan] = hit
            tl.heights.append(hit[2])
            continue
        cols = exp.scans[s.scan].columns
        sx = exp.scans[s.scan].parameters.get('Sample_X')
        x = y = None
        if fit_heights and 'Pilatus' in cols and 'Monc' in cols and cols:
            from . import divisor
            x = np.asarray(cols[next(iter(cols))], float)
            try:                                        # #921: the global divisor (Monc by default)
                m = divisor.scan_values(cols, divide_by, len(x))
            except ValueError:
                m = np.asarray(cols['Monc'], float)
            with np.errstate(divide='ignore', invalid='ignore'):
                y = np.asarray(cols['Pilatus'], float) / m * float(np.mean(m))
            key = (s.scan, _digest_columns(x, cols['Pilatus'], m)) if fit_cache is not None else None
            fit = fit_cache.get(key) if key is not None else None
            if fit is None:
                fit = peaks.fit_super_gaussian(x, cols['Pilatus'], m)
                if key is not None:
                    fit_cache[key] = fit
        else:
            fit = peaks.SuperGaussianFit(False, 'no Pilatus and Monc columns' if fit_heights else 'not fitted')
        hs = HeightScan(s.scan, s.t0, fit, sx if isinstance(sx, (int, float)) else None, x, y)
        now[s.scan] = (s, (fit_heights, divide_by), hs)
        tl.heights.append(hs)
    c['heights'] = now
    return tl


def _sort_events(events):
    """Sort ``events`` by (time, scan after), ties in the order given: by two stable sorts on scalar keys, with no
    key tuple per event (#502), or by the tuple when a time is NaN (the two orders differ only then)."""
    if any(e.t != e.t for e in events):
        events.sort(key=lambda e: (e.t, e.after_scan))
    else:
        events.sort(key=_after_scan)
        events.sort(key=_time)


def _time(e):
    return e.t


def _after_scan(e):
    return e.after_scan


def _digest_columns(*cols):
    """A digest of the columns a height fit is made from (build's ``fit_cache``): equal only for equal values."""
    import hashlib
    h = hashlib.blake2b(digest_size=16)
    for c in cols:
        a = np.ascontiguousarray(np.asarray(c, float))
        h.update(str(a.shape).encode())
        h.update(a.tobytes())
    return h.digest()


# ---------------------------------------------------------------- notes (research §5: Saved rows of kind 'note')

NOTE_KIND = 'note'
ANSWERS = ('new sample', 'same sample')


@dataclass
class Note:
    """A note on the timeline, or the user's answer to a "set sh 0: new
    sample?" (``event`` 'set-zero', ``answer`` one of ANSWERS). Stored as a
    workbook Saved row of kind 'note'; ``rid`` and ``version`` are its."""
    t0: float
    label: str
    text: str = ''
    t1: float = None
    event: str = ''
    answer: str = ''
    rid: str = ''
    version: int = 0
    scans: list = field(default_factory=list)


def note_item(t0, label, text='', scans=(), event='', answer='', t1=None):
    """The workbook item (Workbook.add_result keywords) for a note."""
    settings = {'t0': float(t0), 'lane': 'events' if event else 'notes'}
    if t1 is not None:
        settings['t1'] = float(t1)
    if event:
        settings['event'] = event
    if answer:
        settings['answer'] = answer
    return dict(scans=[int(s) for s in scans], label=str(label), note=str(text), settings=settings)


def notes_from_rows(rows):
    """Notes from the workbook's Saved rows of kind 'note' (others and rows
    without a time are skipped), in time order."""
    import json
    out = []
    for r in rows:
        if r.get('kind') != NOTE_KIND:
            continue
        try:
            st = json.loads(r.get('settings') or '{}')
            t0 = float(st['t0'])
        except (ValueError, KeyError, TypeError):
            continue
        scans = [int(s) for s in str(r.get('scans') or '').split(',') if s.strip()]
        out.append(Note(t0, str(r.get('label') or ''), str(r.get('note') or ''), st.get('t1'), st.get('event', ''),
                        st.get('answer', ''), str(r.get('id') or ''), int(r.get('version') or 0), scans))
    return sorted(out, key=lambda n: (n.t0, n.rid))


def answers(notes, tolerance=1.0):
    """{index of a 'set-zero' event: the latest answer}, matched by time
    within ``tolerance`` s, for a list of events and notes: returns a function
    of the event (so the view can ask per event)."""
    given = [n for n in notes if n.event == 'set-zero' and n.answer in ANSWERS]

    def of(event):
        hits = [n for n in given if abs(n.t0 - event.t) <= tolerance]
        if not hits:
            return ''
        return max(hits, key=lambda n: (n.rid, n.version)).answer
    return of



# ---- F107 (owner, 2026-11-24, Q-TL-7): the dose each spot has received ----
#
# "The sx trace ... coloured by the radiation dose per area received at each
# position, scaled by the dose per area of the relevant burn test (so colour
# says how close a spot is to the damage threshold)." Each scan's dose per mm²
# of footprint (lss_core.dose, through Experiment.dose) is added to the spot
# its sx is at; the scale is the dose per mm² at which a burn test changes by
# CHANGE (5 %), from Experiment.burn(axis='dose'). The burn is the sample's
# own (one between the same two "new sample?" guesses, a set sh 0 not
# answered "same sample"), else the nearest in time (the owner's rule; the
# "own" reading is an assumption, asked through questor 2026-11-25).
#
# Assumptions, said in the window: one beam for the whole file, so that the
# fraction does not depend on the beam's size, only on each scan's footprint
# (its incidence angle); positions within ``same_spot_mm`` (half the beam's
# width) are one spot; every scan counts in full, sample-height scans too,
# although the beam is only partly on the sample during them.

import bisect as _bisect

CHANGE = 0.05


@dataclass
class SpotDose:
    """One scan's dose at its spot: ``dose`` received during the scan, and
    ``cumulative`` at the spot after it (per mm², in the track's unit);
    ``fraction`` of the scale's dose (None: no scale)."""
    scan: int
    t0: float
    t1: float
    sx: float
    spot: int
    dose: float
    cumulative: float
    fraction: float = None
    burn: int = None
    own: bool = None               # the scale is this sample's own burn (False: the nearest in time)


@dataclass
class DoseScale:
    """The dose per mm² (the track's unit) at which burn ``burn`` changes by
    CHANGE in ``quantity``; ``lower_bound``: it did not change within its own
    dose, so the scale is at least that."""
    burn: int
    dose: float
    quantity: str
    lower_bound: bool = False
    note: str = ''

    def describe(self, unit=''):
        return 'S# %d: %s%.3g %s to a %.0f %% change%s' % (
            self.burn, '≥ ' if self.lower_bound else '', self.dose, unit or 'per mm²', 100 * CHANGE,
            ' in %s' % self.quantity if self.quantity else ' (%s)' % self.note if self.note else '')


@dataclass
class DoseTrack:
    rows: list
    unit: str = ''
    scales: dict = field(default_factory=dict)      # burn scan -> DoseScale (None: not worked out)
    notes: list = field(default_factory=list)


def sample_segments(tl, notes=()):
    """(segment of a time, the times splitting the file into samples): a new
    sample at each 'set-zero' event not answered 'same sample'."""
    of = answers(notes)
    cuts = sorted(e.t for e in tl.of_kind('set-zero') if of(e) != 'same sample')
    return (lambda t: _bisect.bisect_right(cuts, t)), cuts


def _base_unit(unit, scale):
    """'1e+12 photons/mm2' with scale 1e12 -> 'photons/mm2'."""
    head, _, rest = str(unit).partition(' ')
    try:
        float(head)
        return rest
    except ValueError:
        return str(unit)


def burn_scale(exp, burn, beam_mm, unit='photons', **kw):
    """The DoseScale of burn scan ``burn`` (Experiment.burn on the dose axis)."""
    res = exp.burn(burn, axis='dose', beam_mm=beam_mm, dose_unit=unit, threshold=CHANGE, **kw)
    scale = float(res.dose_scale or 1.0)
    d, q = res.safe_time()
    if d is not None and np.isfinite(d):
        return DoseScale(burn, float(d) * scale, q), _base_unit(res.dose_unit, scale)
    if not res.limit_judged():      # nothing fitted (e.g. every frame empty): no bound either (#450, D)
        raise ValueError('no trend fitted')
    total = float(res.dose_total or 0.0) * scale
    return DoseScale(burn, total, '', lower_bound=True,
                     note='no %.0f %% change within its own dose' % (100 * CHANGE)), _base_unit(res.dose_unit, scale)


def dose_track(exp, tl, beam_mm, notes=(), motor='Sample_X', same_spot_mm=None, unit='photons', scale_of=None,
               progress=None):
    """The dose of every scan with a position, by spot, and its fraction of
    the relevant burn test's dose to a CHANGE change (module notes above).
    ``scale_of``: burn scan -> (DoseScale, unit), for tests (default
    ``burn_scale``). ``progress``: stepped per scan, then per scan scaled (a burn analysed at its first use), so
    that Cancel stops it at once (#495)."""
    from lss_core import progress as progressmod
    p = progressmod.ensure(progress)
    p.start(2)
    scale_of = scale_of or (lambda n: burn_scale(exp, n, beam_mm, unit))
    tol = float(same_spot_mm) if same_spot_mm is not None else float(beam_mm[0]) / 2.0
    where = {n: v for n, _t, v in tl.positions.get(motor, [])}
    out = DoseTrack([])
    spots, totals = [], {}
    placed = [s for s in sorted(tl.spans, key=lambda s: s.t0) if s.scan in where]
    st = p.stage(1, total=len(placed), text='the dose of every scan')
    for s in placed:
        st.step()
        try:
            d = exp.dose(s.scan, unit=unit, beam_mm=beam_mm)
        except Exception as e:          # a scan without a monitor, an energy, an angle: said, left out
            out.notes.append('S# %d: no dose (%s)' % (s.scan, e))
            continue
        if not out.unit:
            out.unit = d.unit
        elif d.unit != out.unit:
            out.notes.append('S# %d: dose in %s, not %s: left out' % (s.scan, d.unit, out.unit))
            continue
        sx = float(where[s.scan])
        k = next((i for i, v in enumerate(spots) if abs(v - sx) <= tol), None)
        if k is None:
            spots.append(sx)
            k = len(spots) - 1
        totals[k] = totals.get(k, 0.0) + d.total()
        out.rows.append(SpotDose(s.scan, s.t0, s.t1, sx, k, d.total(), totals[k]))
    st.finish()
    burns = [s for s in tl.spans if s.kind == 'burn']
    if not burns:
        out.notes.append('no burn test in this file: no scale')
        p.finish()
        return out
    seg, _cuts = sample_segments(tl, notes)
    mid = {b.scan: (b.t0 + b.t1) / 2.0 for b in burns}
    st = p.stage(1, total=len(out.rows), text='the burn tests')
    for r in out.rows:
        st.step()
        t = (r.t0 + r.t1) / 2.0
        own = [b for b in burns if seg(mid[b.scan]) == seg(t)]
        pick = min(own or burns, key=lambda b: abs(mid[b.scan] - t))
        if pick.scan not in out.scales:
            try:
                sc, u = scale_of(pick.scan)
                if u != out.unit:
                    out.notes.append('S# %d: its dose is in %s, not %s: no scale' % (pick.scan, u, out.unit))
                    sc = None
            except Exception as e:
                out.notes.append('S# %d: no scale (%s)' % (pick.scan, e))
                sc = None
            out.scales[pick.scan] = sc
        sc = out.scales[pick.scan]
        if sc is not None and sc.dose > 0:
            r.fraction, r.burn, r.own = r.cumulative / sc.dose, pick.scan, bool(own)
    p.finish()
    return out


# colours of a fraction of the scale: 0 teal, 0.5 yellow, 1 red-orange, 2 and above dark red
DOSE_COLOURS = ((0.0, (42, 157, 143)), (0.5, (233, 196, 106)), (1.0, (231, 111, 81)), (2.0, (155, 34, 38)))


def dose_colour(fraction):
    """(r, g, b) of a fraction (None: grey)."""
    if fraction is None or not np.isfinite(fraction):
        return (140, 140, 140)
    f = max(0.0, float(fraction))
    for (f0, c0), (f1, c1) in zip(DOSE_COLOURS, DOSE_COLOURS[1:]):
        if f <= f1:
            w = (f - f0) / (f1 - f0)
            return tuple(int(round(a + w * (b - a))) for a, b in zip(c0, c1))
    return DOSE_COLOURS[-1][1]


# ---- phase 1d (research §4): the reduced data on the timeline, from the workbook ----

# the workbook kinds a series kind's results are saved as, and the label drawn (one per result)
RESULT_KINDS = {'reflectivity': ('reflectivity',), 'gid': ('gid map', 'gid cut'), 'burn': ('burn test',),
                'xfntr': ('fluorescence',), 'gisaxs': ('gisaxs map', 'gisaxs cut')}
REDUCIBLE = ('reflectivity', 'gid', 'burn', 'xfntr')      # a series of these kinds without a result: "not reduced"


@dataclass
class Reduced:
    """One result on the reduced lane (``rid``), or a placeholder (``rid``
    empty; ``placeholder`` says why): its scans' time span."""
    rid: str
    kind: str
    label: str
    version: int
    scans: list
    t0: float
    t1: float
    stale: bool = False
    origin: str = ''
    note: str = ''
    saved: str = ''
    series: str = ''
    placeholder: str = ''
    data: np.ndarray = field(default=None, repr=False)


def reduced_items(tl, rows, data=None):
    """The results of the workbook's Saved ``rows`` placed at their scans'
    times (the latest version of each kind, scans and label; a reflectivity
    as R, not R/RF), and a placeholder "not reduced" for each series of a
    REDUCIBLE kind with no result on any of its scans. ``data``: {id: array}
    (Workbook.all_data) for the thumbnails. Results whose scans have no time
    are left out."""
    span = {s.scan: (s.t0, s.t1) for s in tl.spans}
    latest = {}
    for r in rows:
        kind = str(r.get('kind') or '')
        if kind in ('note', 'scan', 'export', ''):
            continue
        label = str(r.get('label') or '')
        if kind == 'reflectivity' and label not in ('R', ''):
            continue
        scans = [int(s) for s in str(r.get('scans') or '').split(',') if s.strip()]
        key = (kind, tuple(scans), label)
        if key not in latest or int(r.get('version') or 0) > int(latest[key].get('version') or 0):
            latest[key] = r
    out, covered = [], set()
    for (kind, scans, label), r in latest.items():
        ts = [span[n] for n in scans if n in span]
        if not ts:
            continue
        covered |= set(scans)
        rid = str(r.get('id') or '')
        out.append(Reduced(rid, kind, label, int(r.get('version') or 0), list(scans), min(t[0] for t in ts),
                           max(t[1] for t in ts), bool(r.get('stale')), str(r.get('origin') or ''),
                           str(r.get('note') or ''), str(r.get('saved') or ''), str(r.get('series') or ''),
                           data=(data or {}).get(rid)))
    for sid, kind, scans in tl.series:
        if kind not in REDUCIBLE or covered & set(scans):
            continue
        ts = [span[n] for n in scans if n in span]
        if ts:
            out.append(Reduced('', kind, '', 0, list(scans), min(t[0] for t in ts), max(t[1] for t in ts),
                               series=sid, placeholder='not reduced'))
    return sorted(out, key=lambda x: (x.t0, x.rid))


# ---- phase 2 (research §1, F75): an environment lane, any column as a strip chart ----
#
# The macros will write the tensiometer, the barrier and the oxygen reading as
# columns of every point (owner, F75); their names are not known yet (Q-TL-8
# gave the units only: surface pressure mN/m, barrier area cm², oxygen %). So
# the lane draws any column the user chooses, the names that look like such
# readings offered first (the timeline mock's ENV_WORDS).

ENV_WORDS = re.compile(r'tens|barr|oxy|(^|_)o2|temp|press|humid|wilh|trough|^pi$|surf_?press', re.I)
ENV_UNITS = ((re.compile(r'press|tens|wilh|^pi$', re.I), 'mN/m'), (re.compile(r'barr|trough', re.I), 'cm²'),
             (re.compile(r'oxy|(^|_)o2', re.I), '%'))      # the owner's units, Q-TL-8 (2026-11-25); others unknown


def env_unit(name):
    """The unit of an environment column by its name (Q-TL-8), or ''."""
    for rx, unit in ENV_UNITS:
        if rx.search(str(name)):
            return unit
    return ''


@dataclass
class ColumnTrack:
    """A column over the file: its values ``y`` at the middle of each point's
    count (``t``, Unix s), the scan of each point (``scans``)."""
    name: str
    unit: str = ''
    t: np.ndarray = None
    y: np.ndarray = None
    scans: np.ndarray = None
    notes: list = field(default_factory=list)


def environment_columns(exp):
    """[(name, number of scans with it, looks like an environment reading)]
    of every data column of the file: the environment-like first, then by
    how many scans have it, then by name."""
    count = {}
    for n in exp.scans:
        for c in (exp.scans[n].columns or {}):
            count[c] = count.get(c, 0) + 1
    return sorted(((c, k, bool(ENV_WORDS.search(c))) for c, k in count.items()),
                  key=lambda x: (not x[2], -x[1], x[0].lower()))


def column_track(exp, name):
    """The values of column ``name`` over every scan that has it, at the
    middle of each point's count (its start plus half its Seconds)."""
    ts, ys, ss, notes = [], [], [], []
    for n in sorted(exp.scans):
        cols = exp.scans[n].columns or {}
        if name not in cols or cols[name] is None:
            continue
        try:
            pt = exp.point_times(n)
        except (KeyError, ValueError, TypeError) as e:
            notes.append('S# %d: no times (%s)' % (n, e))
            continue
        if pt.start is None or not len(pt.start):
            notes.append('S# %d: no times' % n)
            continue
        y = np.asarray(cols[name], float)
        t = np.asarray(pt.start, float)
        sec = cols.get('Seconds')
        if sec is not None and len(sec) == len(t):
            t = t + np.asarray(sec, float) / 2.0
        m = min(len(t), len(y))
        ts.append(t[:m])
        ys.append(y[:m])
        ss.append(np.full(m, n))
    if not ts:
        return ColumnTrack(name, env_unit(name), np.zeros(0), np.zeros(0), np.zeros(0, int), notes or ['no scan has it'])
    return ColumnTrack(name, env_unit(name), np.concatenate(ts), np.concatenate(ys), np.concatenate(ss), notes)


def column_rate(exp, name, per='Seconds'):
    """Column ``name`` per unit of column ``per`` over every scan that has ``name`` (default: per second, as Monc
    per second on the Alignment & beam page, #399): ``column_track`` of ``name``, each point divided by its scan's
    ``per`` at the same point. NaN where ``per`` is missing (said in ``notes``) or not positive."""
    tr = column_track(exp, name)
    y = np.full(len(tr.y), np.nan)
    notes = list(tr.notes) if len(tr.t) else []
    for n in (np.unique(tr.scans) if len(tr.t) else []):
        sel = np.flatnonzero(tr.scans == n)
        d = (exp.scans[int(n)].columns or {}).get(per)
        if d is None:
            notes.append('S# %d: no %s' % (int(n), per))
            continue
        d = np.asarray(d, float)
        k = min(len(sel), len(d))
        with np.errstate(divide='ignore', invalid='ignore'):
            y[sel[:k]] = np.where(d[:k] > 0, tr.y[sel[:k]] / d[:k], np.nan)
    unit = '%s/s' % (tr.unit or 'counts') if per == 'Seconds' else ''
    return ColumnTrack('%s/%s' % (name, per), unit, tr.t, y, tr.scans, notes or list(tr.notes))
