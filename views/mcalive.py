"""The live display of a Fit lines run (#743, drawing Fit lines' results as they come; the owner's answers of
2026-12-20, comment 7879611371): what the window draws while the fits come in, point by point, kept apart from the
results.

``LiveState`` holds one run's points as its jobs send them: ``fitlines.LivePoint``, and the Fit check's own fits
(XeRay's, then the reader's). It holds:
- the sum's rows so far (NaN where a point is not fitted yet) and its fits;
- the elements' and Combined's rows and fits;
- whether Stop came (``stopped``: the count drawn then).

It never holds or writes a result. The window's results (``mcaIntData``, ``mcaElementsData``, the fits kept, the
previews', the caches) are untouched until the run lands, and what a stopped run drew is never saved. GUI-free
(numpy, matplotlib artists and lss_core), so its tests need no window. ``PaneLive`` keeps the result pane's live
artists and moves them in place."""
import numpy as np

from lss_core import plotstyle as S

STOPPED_MARK = 'stopped at %d of %d — not saved'          # the owner's (e): k fitted of n when Stop came
# where Stop came in the elements' stage (#743 ruling 1, main man's reading of the owner's words, 2026-12-20): k of n,
# then 'saved' (the save that follows Fit lines writes the sum) or 'kept' (no save follows: LiveState.sum_word)
ELEMENTS_STOPPED_MARK = 'elements stopped at %d of %d, not saved; the sum is %s'
RUNNING_SUM = 'Fit lines: %d of %d fitted'
RUNNING_ELEMENTS = 'per-element fits: %d of %d'
FULL_EVERY_S = 1.0      # s: a display drawn whole (the Elements page, Element checks) at most this often while live
# #743 (d), the owner's m743d (2026-12-20): with the recommended fit on, the fit tried is drawn live, marked that the
# method is chosen at the end, and the landed result redraws once. The recommender tries its methods in turn
# (fluorescence.fit_line_series_recommended's on_method); each try starts the sum's drawing again
CHOSEN_AT_END = ' (the method is chosen at the end)'
TRYING_SHORT = ' (trying %s; the method is chosen at the end)'
TRYING = 'Trying %s; the method is chosen at the end.'      # the Fit check's header while it runs
TRYING_NONE = 'The method is chosen at the end.'


def axes_of(nums, pars):
    """(frames, Qz, energies) of spectra ``nums`` with header parameters ``pars``, as ``fitlines.outcome`` makes a
    row's first three columns."""
    nan = float('nan')
    frames = [n + 1 for n in nums]
    qz = [p['Q'][2] if isinstance(p, dict) and 'Q' in p else nan for p in pars]
    energy = [p.get('Energy', 10.0) if isinstance(p, dict) else 10.0 for p in pars]
    return frames, qz, energy


class LiveState:
    """One Fit lines run's live display (module docs). ``nums``: the spectra fitted; ``elements``: the detector
    elements whose fits may come (the per-element fits'); ``axes``: ``axes_of(nums, pars)``; ``rows_then``: the
    result rows on show at the start (``mcaIntData``), so the window can tell when the rows were made anew.
    ``recommended``: the method is chosen from the conditions (#743 (d)): the tries are announced ('method', i,
    words) and each starts the sum's drawing again."""

    def __init__(self, nums, elements=(), axes=None, rows_then=None, recommended=False):
        nan = np.nan
        self.nums = list(nums)
        self.n = n = len(self.nums)
        self.stage = 'sum'
        self.elements = sorted(int(e) for e in elements)
        self.axes = axes if axes is not None else (list(range(1, n + 1)), [nan] * n, [10.0] * n)
        self.rows_then = rows_then
        self.rows_anew = False              # rows made anew in the sum's stage (Sum All, a merge): Stop drops it
        self.fits = [None] * n              # the Fit check's: XeRay's until the reader's comes
        self.reader = [False] * n
        self.last = None
        self.last_el = None                 # the newest k whose elements came (``last`` follows the Fit check's too)
        self.sum = np.full((n, 4), nan)     # I, dI, I_xeray, dI_xeray
        self.got_sum = np.zeros(n, bool)
        self.each = {e: np.full((n, 2), nan) for e in self.elements}
        self.combined = np.full((n, 2), nan)
        self.total = np.full((n, 2), nan)
        self.cost = np.full(n, nan)
        self.results = {e: [None] * n for e in self.elements}
        self.words = {e: [[] for _ in range(n)] for e in self.elements}
        self.free_sum = [None] * n
        self.got_el = np.zeros(n, bool)
        self.el_taken = 0                   # element points taken, a point sent again too (the window's caches)
        self.stopped = None
        self.sum_word = 'saved'             # the elements' stopped mark's last word: the window's, at Stop
        self.dirty = {'pane': True}         # the sub-tab pages keep their own (the window's page entries)
        self.pane_drawn = False
        self.full_at = {}                   # display -> when it was last drawn whole (the throttle)
        self.net = None                     # the Fit check's window sums, made once a reader's fit gives the window
        self.recommended = bool(recommended)
        self.tries = 0                      # the recommender's tries announced so far
        self.trying = None                  # the try under way, in words
        self.cleared = False                # a new try cleared the sum's drawing: the window redraws it whole (and
        #                                     sets this back)
        self.next_try = None                # a try announced while the last one's drawing is held (``take``)

    def take(self, items):
        """Take a batch of the jobs' items: ('xeray' | 'fit', k, fit), ('point', k, LivePoint), and with the
        recommended fit ('method', i, words), a new try (``new_try``). Returns (the ks whose Fit check fit changed,
        the ks with a new point), a new try's alone where one came in the batch. Anything else is skipped; nothing
        after Stop. A point sent again for the same k replaces the earlier one."""
        fits, points = set(), set()
        if self.stopped is not None:
            return [], []
        for item in items:
            try:
                kind, k, obj = item
            except (TypeError, ValueError):
                continue
            if kind == 'method':
                if self.recommended and self.stage == 'sum':
                    if self.got_sum.any() or any(f is not None for f in self.fits):
                        self.next_try = obj         # held: the last try's drawing stays until this one sends a fit
                    else:
                        self.new_try(obj)
                        fits, points = set(), set()
                continue
            if self.next_try is not None and kind in ('xeray', 'fit', 'point') and \
                    isinstance(k, int) and 0 <= k < self.n:
                self.new_try(self.next_try)         # the new try's first fit: the last try's drawing goes now
                fits, points = set(), set()
            if not (isinstance(k, int) and 0 <= k < self.n):
                continue
            if kind == 'fit':
                self.fits[k] = obj
                self.reader[k] = True
                fits.add(k)
            elif kind == 'xeray' and not self.reader[k]:
                self.fits[k] = obj
                fits.add(k)
            elif kind == 'point' and obj is not None:
                self._point(obj)
                points.add(k)
            else:
                continue
            self.last = k
        return sorted(fits), sorted(points)

    def _point(self, lp):
        k = lp.k
        if lp.sum is not None:
            self.sum[k] = lp.sum
            self.got_sum[k] = True
        if lp.fit is not None and not self.reader[k]:
            self.fits[k] = lp.fit
            self.reader[k] = True
        if lp.each is not None:
            for e, v in lp.each.items():
                if e in self.each:
                    self.each[e][k] = v
            for e, r in (lp.results or {}).items():
                if e in self.results:
                    self.results[e][k] = r
            for e, w in (lp.words or {}).items():
                if e in self.words:
                    self.words[e][k] = list(w)
            self.combined[k] = lp.combined
            if lp.total is not None:
                self.total[k] = lp.total
            self.cost[k] = lp.cost
            self.free_sum[k] = lp.free_sum
            self.got_el[k] = True
            self.last_el = k
            self.el_taken += 1

    def new_try(self, words):
        """The recommender's next try (``words``: its method in plain words) is drawn from now: the sum's fits and
        rows drawn so far were the last try's, so they are dropped; ``cleared`` tells the window to draw the display
        whole. ``take`` calls it when the try is announced if nothing is drawn yet, else at the try's first fit, so
        that tries that follow one another fast (a method that gives no number at once) never blank the display:
        the last drawing and its words stay until the new try has something to draw (main man, 2026-12-22)."""
        n = self.n
        self.tries += 1
        self.trying = str(words)
        self.next_try = None
        self.fits = [None] * n
        self.reader = [False] * n
        self.sum = np.full((n, 4), np.nan)
        self.got_sum = np.zeros(n, bool)
        self.last = None
        self.net = None
        self.dirty['pane'] = True
        self.cleared = True

    def trying_note(self):
        """The Fit check's header while the recommended fit runs: the try under way; '' for the reader's fit."""
        if not self.recommended:
            return ''
        return TRYING % self.trying if self.trying is not None else TRYING_NONE

    def count(self):
        """The points of the stage under way taken so far."""
        return int(self.got_el.sum()) if self.stage == 'elements' else int(self.got_sum.sum())

    def stop(self):
        """Stop came: the count drawn is kept (a second Stop keeps the first)."""
        if self.stopped is None:
            self.stopped = self.count()

    def land_sum(self, rows):
        """The sum landed as ``rows`` (the new ``mcaIntData``): the elements' stage follows; the sum is drawn as
        results from now on."""
        self.stage = 'elements'
        self.rows_then = rows
        self.dirty['pane'] = True
        self.full_at = {}

    def owns_pane(self):
        """True in the sum's stage: the result pane shows these rows in place of the results."""
        return self.stage == 'sum'

    def has_elements(self):
        return bool(self.got_el.any())

    def note(self):
        """What the displays say: how far it has got, or the stopped mark."""
        if self.stopped is not None:
            if self.stage == 'elements':
                return ELEMENTS_STOPPED_MARK % (self.stopped, self.n, self.sum_word)
            return STOPPED_MARK % (self.stopped, self.n)
        if self.stage == 'elements':
            return RUNNING_ELEMENTS % (self.count(), self.n)
        said = RUNNING_SUM % (self.count(), self.n)
        if self.recommended:                # #743 (d): the method is chosen at the end
            said += TRYING_SHORT % self.trying if self.trying is not None else CHOSEN_AT_END
        return said

    def rows(self):
        """(n, 7): [frame, qz, energy, I, dI, I_xeray, dI_xeray] as ``fitlines.outcome`` makes the rows, NaN where a
        point is not fitted yet."""
        f, q, en = (np.asarray(a, float) for a in self.axes)
        return np.column_stack([f, q, en, self.sum])

    def shown_fits(self):
        """The Fit check's fits after Stop: the reader's alone (XeRay's stood in only while it ran)."""
        return [f if r else None for f, r in zip(self.fits, self.reader)]

    def elements_data(self):
        """The elements' points so far as an ``mcaelements_store.ElementsData`` (NaN where a point is not fitted yet),
        so that the Elements page (``fitlines.elements_point``) and Element checks (``mcameta.element_checks``) draw
        them as they draw a result. Its ``method`` is ``note()``; it is never kept, saved or exported."""
        from lss_core.mcaelements_store import ElementsData
        nan = np.nan

        def peak(r, what):
            return float(getattr(r.peaks[0], what)) if r is not None and getattr(r, 'peaks', None) else nan

        def chi2(r):
            return float(r.chi2_dof) if r is not None and getattr(r, 'peaks', None) else nan
        sc = np.array([peak(f, 'centre') for f in self.free_sum], float)
        each = {}
        for e in self.elements:
            res = self.results[e]
            centre = np.array([peak(r, 'centre') for r in res], float)
            I = self.each[e][:, 0].copy()
            each[e] = dict(I=I, dI=self.each[e][:, 1].copy(), flag=(~np.isfinite(I)).astype(int), results=list(res),
                           centre_offset=centre - sc, summing_cost=self.cost.copy(),
                           words=[list(w) for w in self.words[e]], centre=centre,
                           fwhm=np.array([peak(r, 'fwhm') for r in res], float),
                           chi2_dof=np.array([chi2(r) for r in res], float))
        f, q, en = (np.asarray(a, float) for a in self.axes)
        return ElementsData(method=self.note(), elements=tuple(self.elements), frame=f, q=q, energy=en,
                            combined_I=self.combined[:, 0].copy(), combined_dI=self.combined[:, 1].copy(), each=each,
                            notes={e: [] for e in self.elements}, total_results=list(self.free_sum),
                            total_I=self.total[:, 0].copy(), total_dI=self.total[:, 1].copy(),
                            total_centre=sc, total_fwhm=np.array([peak(t, 'fwhm') for t in self.free_sum], float),
                            total_chi2=np.array([chi2(t) for t in self.free_sum], float))

    def wait_for_full(self, display, now, drawn_at=None, took=None):
        """Seconds until ``display`` may be drawn whole again (0: now): ``full_wait`` from when its last full draw
        was asked (``drew_full``), ``drawn_at``, when its canvas last ended a full render (or None), and ``took``,
        how long that render took (or None)."""
        return full_wait(now, self.full_at.get(display), drawn_at, took)

    def drew_full(self, display, now):
        """``display`` is drawn whole from now (its render follows in a later pass of the event loop)."""
        self.full_at[display] = now


def full_wait(now, started, ended, took=None, every=None):
    """Seconds from ``now`` until a display may be drawn whole again (0: now) (#743; the final review's I2, the
    backlog's B3). ``started``: when its last full draw was asked (None: never); ``ended``: when its canvas last
    ended a full render (the canvas's ``_lss_drawn_at``; None: never); ``took``: how long that render took (the
    canvas's ``_lss_draw_took``; None: not known). The next is allowed at max(started + ``every``, ended + took),
    ``every`` being ``FULL_EVERY_S`` (read at the call): a draw of 0.1 s still allows one a second, and one of 2.4 s
    leaves the window 2.4 s free after it, so that it is free at least half the time. The render is made in a later
    pass of the event loop than the ask (a canvas's draw_idle), so counting from the ask let a draw longer than
    ``every`` follow the last one at once. The render's own length is used, not the time from the ask to its end:
    any full render sets the end (a pick on a clean page, a resize), and one long after the ask must not hold the
    next draw back by the whole time between. With no start (never drawn live, or forgotten at the sum's landing,
    ``LiveState.land_sum``), a recent render still keeps ended + took (the backlog's B2: the landing's whole redraw
    was followed at once by the first element batch's)."""
    every = FULL_EVERY_S if every is None else every
    allowed = None if started is None else started + every
    if ended is not None and took is not None:
        allowed = ended + took if allowed is None else max(allowed, ended + took)
    return 0.0 if allowed is None else max(0.0, allowed - now)


def route(stage, where, fits=False, sums=False, elements=False, wait=0.0):
    """What one batch of a running Fit lines' items draws (#743; the final review's I1). ``stage``: 'sum' or
    'elements'; ``where``: the display on show (the window's mcaLiveOnShow: 'pane', 'check', 'elements', 'meta' or
    None); ``fits``, ``sums``, ``elements``: whether the batch has Fit check fits (XeRay's or the reader's), sum
    points, element points; ``wait``: seconds until the display on show may be drawn whole (``full_wait``).

    Returns (the displays to mark to be drawn when shown, the draw to run now):
    - 'check': the Fit check's (b), and (c) with a point, blitted (the window's mcaLiveCheckDraw); in the elements'
      stage (b) alone, the newest element's fit (#743 ruling 2), where (c) keeps the landed sum;
    - 'pane': the result pane's live artists moved in place;
    - 'full': the Elements page or Element checks drawn whole now, 'later': at the throttle's end (a timer);
    - None: nothing.
    The Elements page and Element checks are drawn only for a batch with an element point, and only through the
    throttle: their draws are whole ones (the Elements page has no part to blit). A batch without one only marks them.
    The display drawn is not in the marks (the draw keeps its own)."""
    points = bool(sums or elements)
    dirty = set()
    if stage == 'sum' and (fits or points):
        dirty |= {'check', 'elements'}      # the Elements page's sum panel shows the Fit check's fit where it has one
    if elements:
        dirty |= {'elements', 'meta'}
        if stage == 'elements':
            dirty.add('check')              # (b) shows the newest element's fit (#743 ruling 2)
    if points:
        dirty.add('pane')
    draw = None
    if where == 'pane':
        if (stage == 'sum' and points) or elements:
            draw = 'pane'
    elif where == 'check':
        if (stage == 'sum' and (fits or points)) or (stage == 'elements' and elements):
            draw = 'check'
    elif where in ('elements', 'meta') and elements:
        draw = 'full' if wait <= 0 else 'later'
    if draw is not None:
        dirty.discard(where)
    return dirty, draw


def update_points(cont, x, y, yerr=None):
    """An ErrorbarContainer drawn by ``views.plot.points``, moved to new values in place (#743: a live draw sets the
    data of the artists it has, and makes none). Its line's data, and where it has bars their segments (NaN where a
    point has no value yet: matplotlib draws nothing there)."""
    line, _caps, bars = cont.lines
    x, y = np.asarray(x, float), np.asarray(y, float)
    if line is not None:
        line.set_data(x, y)
    if bars and yerr is not None:
        s = np.asarray(yerr, float)
        s = np.where(np.isfinite(s), s, 0.0)
        bars[0].set_segments([[(a, b - c), (a, b + c)] for a, b, c in zip(x, y, s)])


def pane_series(show, rows, on, view):
    """The result pane's live curves: [(key, y, dy or None, views.plot.points' keywords)]. In the sum's stage:
    the reader's fit and XeRay, as updateMcaIntPlot draws rows (its Sum switch: ``view['show_sum']`` with the
    per-element views ``on``), and Combined and the elements as drawMcaElementsInt draws them, where their points
    have come."""
    out = []
    if show.owns_pane() and (not on or view.get('show_sum', True)):
        out.append(('sum', rows[:, 3], rows[:, 4], dict(k=0, label="#0 reader's fit", fmt='o')))
        out.append(('xeray', rows[:, 5], rows[:, 6], dict(k=1, label='#0 XeRay', fmt='s', mfc='none')))
    if on and show.has_elements():          # (f): Combined, and with Elements on each element, point by point
        if view.get('show_combined', True):
            out.append(('combined', show.combined[:, 0], show.combined[:, 1],
                        dict(k=0, label='combined', fmt='D', mfc='none')))
        if view.get('show_elements', False):
            for e in show.elements:
                if not np.isfinite(show.each[e][:, 0]).any():     # as drawMcaElementsInt: none with nothing drawn
                    continue
                out.append(('element %d' % e, show.each[e][:, 0], None,
                            dict(colour_=S.ELEMENT_COLOURS[e - 1], joined=True, markers=False, lw=S.CURVE_LW,
                                 label='element %d' % e)))
    return out


class PaneLive:
    """The result pane's live artists (#743): made once (``build``), then moved in place (``update``); made again
    when the pane was cleared meanwhile or the curves asked differ (``attached``)."""

    def __init__(self):
        self.ax = None
        self.parts = {}
        self.limits = None                  # the limits ``autoscale`` last set (None: since the last build, none)

    def attached(self, ax, keys):
        return (self.ax is ax and bool(self.parts) and list(self.parts) == list(keys)
                and all(any(c is d for d in ax.containers) for c in self.parts.values()))

    def build(self, ax, x, series):
        from views import plot as V
        for c in self.parts.values():         # the last ones, where still in these axes (the elements over the sum)
            if self.ax is ax and any(c is d for d in ax.containers):
                c.remove()
        self.ax, self.parts, self.limits = ax, {}, None
        for key, y, dy, style in series:
            self.parts[key] = V.points(ax, x, y, dy, **style)

    def update(self, x, series):
        for key, y, dy, _style in series:
            update_points(self.parts[key], x, y, dy)

    def zoomed(self, ax):
        """True where the user zoomed or panned ``ax`` since ``autoscale`` set its limits (the final review's M7):
        the live draws then keep the user's limits until the next build."""
        return (self.limits is not None and self.ax is ax
                and (tuple(ax.get_xlim()), tuple(ax.get_ylim())) != self.limits)

    def autoscale(self, ax):
        """``ax`` scaled to all that is drawn, the error bars too (``relim`` leaves collections out), and the limits
        so set kept (``zoomed``)."""
        from matplotlib.container import ErrorbarContainer
        ax.relim()
        segs = [np.asarray(s, float).reshape(-1, 2) for c in ax.containers
                if isinstance(c, ErrorbarContainer) and c.has_yerr for col in c.lines[2] for s in col.get_segments()]
        if segs:
            xy = np.concatenate(segs)
            ok = np.isfinite(xy).all(axis=1)
            if ax.get_yscale() == 'log':
                ok &= xy[:, 1] > 0
            if ax.get_xscale() == 'log':
                ok &= xy[:, 0] > 0
            if ok.any():
                ax.update_datalim(xy[ok])
        ax.autoscale_view()
        self.limits = (tuple(ax.get_xlim()), tuple(ax.get_ylim()))
