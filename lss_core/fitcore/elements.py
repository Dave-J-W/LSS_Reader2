"""The 7 MCA elements and their sum, fitted point by point (xrf-fitbench#50, LSS_Reader2#570).

The owner, 2026-12-10: "Let's fit the sum as best as we can (don't hold parameters fixed, such as location), then use
that as a seed to fit the elements, but also don't hold the elements fixed. Perhaps share the sum's background fit
with the per element and consider holding that."

``fit_elements`` does that, at every point of a series:

1. **The sum, nothing held.** One Gaussian on a straight background (with a line shape other than the Gaussian,
   below: the shape held, the rest free): its height, centre, FWHM and the background's two terms are all fitted,
   by Poisson maximum likelihood (the Cash statistic, in the spectrum's own count units k = sigma^2 / y, as
   ``peaks._poisson_step``). It starts from the series fit (``peaks.fit_series``: the shape from
   the series' sum, each spectrum's height and background), the reader's fit today.
2. **Each element, started from the sum's fit, nothing held** (with a shape: the element's own shape held). The
   same model on the element's own energies and
   counts, started at the sum's centre and FWHM with the sum's height and background times the element's share.
3. **The background**, ``ElementsOptions.background``:
   - ``'own'`` (the default): each element its own straight background, both terms free;
   - ``'scale'``: the sum's fitted background times one free scale;
   - ``'held'``: the sum's fitted background times a held scale, the element's share of the sum's counts in the
     side bands (further than 1.5 FWHM from the sum's line). The sum's background has an error; it is carried into
     each element's area error and, correlated, into the combined error (``bg_err``).
   On the owner's real scans (gidder's s41, private) the three gave the same areas within 0.1 % where the line
   stands; the shared shape raised one element's chi2, and holding it without its error read the combined error 2
   to 6 % small.
4. **Never a refusal: a soft pull** (``prior_kev``, default 15 eV on the centre and 15 eV on the FWHM). Where the
   line is weak or absent (below an absorption edge) a free centre and width run to the window's ends (s41: 400 eV
   off, the FWHM at its 0.5 keV bound, areas swinging by several % of the edge step from one point to the next). A
   Gaussian prior on the centre and FWHM, centred on the series' shape for the sum and on the sum's fit for each
   element, keeps them near; where the line is strong its effect is far below the errors (a centre known to 0.1 eV
   moves by about (0.1/15)^2 of its distance). On two real energy scans (s41): above the edge no area moved by more
   than 0.01 of its error between no pull and 30 eV; just below the edge (an area known to 3 %) 15 eV moved it by
   0.07 of its error; below the edge 30 eV still let the FWHM run to 2.4 x the series', 15 eV kept it within 1.1
   to 1.6 x and the areas within -1.9 to -0.9 % of the edge step (the reader's held fit: -1.2 to -0.3 %). A point
   where the pull carries more than ``pull_share`` of the centre's or the width's information is flagged. ``None``:
   no pull, nothing held at all.
5. **Bounds:** the centre within the window, the FWHM within ``fwhm_bounds``; a parameter that ends at its bound is
   flagged, unless a shape pull put it there: a shape parameter pulled toward a target on that same bound (#773, the
   tail's length pulled toward its law, where an element's held tail share is 0 and nothing measures the length) ends
   there by the pull, and with the pull its only force the optimiser stops about 1e-5 of the span short of the target,
   the flag's own width, so the flag would say nothing about the data and would differ between machines.
6. **Dead time:** ``dt_factors`` (elements x points), the Xspress3's factor f already multiplied into the counts:
   the counted events are counts / f, with variance f^2 times them, so each element's scale k is multiplied by f
   (the sum's by the elements' count-weighted mean f).
7. **The guard on a degenerate fit** (LSS_Reader2 #810; card s104 in the private trail). A point's fit, the sum's or
   an element's, whose chi2/dof is above ``GUARD_CHI2_DOF`` (1e4) is degenerate: its error, from the curvature
   alone, says nothing of a model that misses the data by that much. Under #789's "wide" settings (the box widened
   to take in the scatter peak, the family's lines free) the line's centre ran onto the scatter peak, the scatter
   was sized far above the data from above the beam, and the line and the background cancelled it: chi2/dof up to
   5e12, with an error 1e-5 of the area. The guard picks a model; it never scales an error by sqrt(chi2/dof) (the
   owner's ruling of 2026-12-18, #799).
   - **What it judges** (#810, card s113's option (d); the owner, 2026-12-23: "yes, build the live-channel guard now,
     study the floor right after"; cards s113 and s124 in the private trail): Pearson's chi2/dof over the channels where
     the model is above the engine's floor (``_FLOOR``, 1e-9 counts), on the fit's own dof (the result's ``chi2_live``;
     the reported chi2/dof is unchanged). One count where the model is held at the floor adds 1e9 to the reported sum,
     so a model a little below zero at a window's edge read as degenerate: on card s113's census 495 of the guard's 625
     widenings were made so, and on card s124's the fits it stops widening keep errors about 18 times smaller, on lines
     at a median 18 of them. The information already leaves those channels out (#705). Where the held scatter is the
     cause (below) the reported chi2/dof judges, as before: a fit that cancels a held scatter above the data puts
     channels on the floor of its own (``_judged``). Where the floor's channels alone lift the reported chi2/dof above
     the level, the point's words say so and its error is its own (``_floor_word``). The linear path's chi2/dof has no
     such floor (its model is floored at a tenth of a count, ``peaks.solve_linear``), so it is judged as reported.
   - **The held scatter is the cause** where its sum over the window is above the data's counts there by more than
     ``GUARD_HELD_SIGMA`` (5) of the window's noise (sqrt of the counts, each channel at least one count): a model
     whose parts are each at least zero cannot have one above all of the data. The point is then refitted without
     it, the line with its straight background alone (the model the gate gives a scan with no edge), and that fit
     is kept if it is not degenerate, with its own error.
   - **Otherwise** (no held scatter to blame, or the refit degenerate too) the area is kept and its error widened to
     cover the line absent and, where made, the refit: (the fit's own error) (+) max |area - alternative|, in
     quadrature, never below the fit's own. This is #799 item 10 (new, 2026-12-19): a misfit-driven error term,
     for the error audit #799 parks.
   - Each is said in the point's words. On the 65-scan census of real scans (455 fits, 2026-12-19) no built-in
     preset's fit reached the guard (at most 3.3e3 at an element's point and 3.5e3 at the sum's), so no default
     number moves.
   - **Below the edge it never refits** (way out (a), below); in the tail law's first pass it is off (way out (d)).
8. **Below the edge, the cheap model** (LSS_Reader2 #810; the owner, 2026-12-22: "Those fits are only slow below the
   edge, where signal is weak? Maybe don't use that fit model there, it can't be worth it. Pre-edge is not an
   interesting place to spend resources on"; card s123 in the private trail). ``below_edge`` marks a point whose beam
   + ``BELOW_EDGE_KEV`` (0.03 keV, the scatter's own margin) excites no line of the line's family within
   ``fluorescence.FAMILY_GUESS_KEV`` of the line asked for (the family ``ElementsOptions.family``, else the one the
   line's energy names). There the line cannot stand, and its reading is a check that it reads zero.
   - **The model:** the line held at the energy asked for, its core the preset's, at the width the series holds there
     (else the detector's at the line), with no tail, no step and none of the family's lines, on the series'
     background terms, with the escape and any held scatter as the series has them. Every parameter left is linear,
     so each spectrum is solved by Fit lines' step (``_linear_fit``): no start, no iteration.
   - **Its parts by BIC** (chi2 + k ln n; the owner, 2026-12-22: changes "justified by chi squared and information
     criterion"): a few such models are made, each fit keeping its own lowest (the sum's, and each element's whose
     background is its own; an element whose background is the sum's takes the sum's choice). They cross the
     background's order, from the series' terms up to the cubic, with two peaks of known place, each tried where it
     lies in the box a width or more from the line: the resonant Raman peak (the line less the beam's distance under
     the edge that excites it, ``_exciting_edge``) and the scatter's escape (the beam - Si Kalpha). Card s123's census
     found each: the scatter's low side, which a straight background cannot follow where no scatter is held (on the
     synthetic edge scan it read -48 sigma at chi2/dof 2249, the cubic -0.8 and -2.8 sigma at 1.4 and 1.1); the
     escape's strip residue at the bottom of a 'wide' box; and a Raman peak just under the edge, 33 to 52 eV below
     the line (p10 to p90). That near the line a peak and the line trade, so it is not tried: the old model's free
     line read it as the line there, and the held line reads part of it (most of the fits BIC finds worse).
   - **The box** stays clear of the scatter's own features, which the cheap model does not follow: its top at most
     ``scatter.LINE_GAP`` (0.45 keV) above the line, and its bottom 1.5 of the escape's widths above the scatter's
     escape (never nearer the line than 1.5 of its widths); a built-in's box (the line -0.53 to +0.425 keV) is left
     as it is. Under #789's 'wide' (the line -0.9 to +1.0 keV) card s123's census found 32 % of the moved fits worse
     by BIC, their misfit at the box's bottom; the bounded box took that to 8.5 %, at the line. With no scatter
     held, the top stops below the scatter peak too (the beam - ``scatter.SIZE_LO``, never nearer the line than 1.5
     of its widths).
   - **An empty spectrum** (no count and no sigma in the box, only the escape strip's residue) takes #626's no-count
     rule: heights 0, each line's error one count in the series' count scale.
   - **The guard** widens a degenerate fit's error and never refits (way out (a)).
   - **A scan with no point above the edge** makes no shape fit on the series' sums and no first pass of the tail
     law; where some points are above it, the law's targets leave the points below out, and the first pass's
     degenerate points too (way out (d)). Without the tail law every point above the edge is fitted as before, to the
     bit; with it, the law's targets move only where a point below the edge or a degenerate one was among its strong
     points.
   - Each fit's words say so, with the beam, and the series' notes count the points below.
   - **A window that takes in the scatter peak** (its top more than ``scatter.LINE_GAP`` above the line) still costs
     time in the fits made on the whole window: the series' fits on the sums (the line test, the start and, where
     some points are above the edge, the shape on the sums) and each point's fit above the edge. On card s123's
     same-load census #789's 'wide' took a median 2.1 times the default window's time per scan, and 9 to 82 times on
     five short scans mostly or wholly below their edge (before this model, 80 to 370 times, in the guard's refits;
     the owner's ruling of 2026-12-22 on it: "Not a default and should carry a warning"); ``presets.slow_warning``
     says when a preset's window can bring it.

The result (``ElementsFit``): ``total`` (the sum's fit per point, a ``peaks.FitResult``), ``each``
([element][point] ``FitResult``), ``combined`` (per point: the elements' areas added, the error in quadrature plus
the held background's correlated part, the method in words, and readings for checks), ``flags`` ([element][point]
words) and ``point_flags`` (per point, the sum's words). ``shifts_kev`` and ``rates`` are accepted and recorded for
the methods that will use them (aligning by a rate curve or by measured centres); this method does not align by
them. Rung 5 alone reads ``rates``, for the scatter's rate blur ("The scatter peak held under the line").

**The line's shape** (``ElementsOptions.shape``; LSS_Reader2 #632, the task that puts the ladder of per-element line
models into the reader for its next release, from the owner's request of 2026-12-13: "put your best model and it's
lower complexity versions (all the way down to a Gaussian with a linear background level of
complexity) in reader"). Three rungs, simplest first; each is the one before it with a
term added, and every rung keeps the straight background (or the shared one) and the pull above:

- ``'gauss'`` (the default, today's fit, bit for bit): one Gaussian.
- ``'gstep'``: the Gaussian and a step, a level shelf below the line rounded off by the resolution,
  ``step x A x erfc((x - c) / (sqrt(2) sigma)) / 2``, with ``A`` the line's area and ``step`` per keV. A photon
  absorbed in the detector's front layer loses a random part of its charge and is counted anywhere below the line.
  **The step's counts are not in the line's area.**
- ``'tail'``: the Gaussian, a low-side exponential tail (a share ``tail`` of the line's area, decaying over
  ``tail_kev``, convolved with the Gaussian: the Hypermet form) and the step. **The tail's counts are in the area**,
  the step's are not. The study's recommended shape, and the best of these three rungs (the table below): LSS_Reader2
  #565, the task on structured residuals in strong-line fits, gidder's private cards s45 to s49 on seven-element EXAFS
  scans (s45 the shapes compared, s46 the areas, s47 the shape held, s48 the parameters at their bounds, s49 the
  two-width core); derived numbers only. A two-width core with the tail fitted better still at high rates (s49:
  chi2/dof 1.32), and is not a rung here.

The shape's parameters (``step``; ``tail``, ``tail_kev``, ``step``) are fitted once on the series' sum, the sum's
spectra added over the points, and once on each element's own sum (the elements' resolutions differ). At each point
they are then held at those values (the owner, 2026-12-11: "the step held in a fixed proportion to its line"), unless
``shape_free`` frees them at every point within their bounds (tail 0 to 0.8, tail length 5 to 500 eV, step 0 to 1
per keV: the study's bounds, s48; a step of 1 per keV is 17 to 34 % of the core's height at a 0.16 keV FWHM, tail
share 0 to 0.5). The held shape's own uncertainty is not in the per-point area errors.

What the study found, and the caveats (each measured on real scans of one seven-element SDD with an Xspress3X; the
cards' numbers, not this code's):
- **How well each describes a strong line**, the median chi2/dof at 860 strong points by total rate (below 0.5, 0.5
  to 1.5, above 1.5 Mcps): Gaussian 21.5, 11.4, 249; Gaussian + step 5.9, 4.1, 47.9; the tail shape 1.15, 2.03,
  4.03. Each added term was real at every point (its gain far above the gain on counts drawn without it).
- **The area against the tail shape's**, median by the same bands: the Gaussian -0.67, -0.24 and -0.01 % (but -4.4
  to +4.1 % for 16-84 % of the points above 1.5 Mcps); the Gaussian + step -1.55, -0.69 and -4.98 %, a bias 2.9 to 58
  times its stated error. So the middle rung is not a better estimate of the area than the bottom one; it is there
  to show what the step does.
- **The tail shape's stated area errors are too large**: against held-out binomial halves, the spread of the halves'
  z is 0.53 to 0.66 (1 is honest). The Gaussian's are too small wherever its chi2/dof is far above 1.
- **The tail and the straight background trade** at the window's low end: the background ran below 0 there in 76 %
  of the study's fits. The tail's share ran to its limit in 30 to 62 % of free fits (s48, by shape); the owner chose
  to hold the shape (2026-12-11).
- **The tail rung's centre and height are the core's, not the line's.** The study's sums had short, heavy tails
  (length 30 to 68 eV, about 0.45 to 1 sigma; share 0.32 to 0.8). A tail much shorter than the core's sigma is the core
  moved down by its length, so the core then sits above the line's mean by about tail x tail_kev, and its height is
  the core's alone. Compare the rungs' areas, not their centres or heights. On a synthetic line with no tail the
  held tail ran to its 0.8 bound at a 13 eV length, the core 10 eV above the line, the area still right (+0.05 %);
  keeping the smallest tail among near-equal fits instead took a 500 eV tail that trades with the background, and
  read the area 1.3 % high.
- **The shape changes with the rate**: the step was 2.3 % of the peak height below 0.5 Mcps and 8.8 % above 1.5.
  One held shape per scan is a compromise on a scan whose rate climbs at the edge; ``shape_free`` is the other.
- **The elements disagree at high rate**: above 0.1 Mcps the seven elements' shares of the line disagree far beyond
  their errors, whatever the scatter (LSS_Reader2 #631, the issue on the line's rate blur or the live-time
  correction); no rung here fixes that.
- **Not in any rung here**: the family's other lines (unresolved companions sit in the core and tail), other peaks
  in the window (contaminants: LSS_Reader2 #615, the issue on peaks beside the line), the window's width (LSS_Reader2
  #567, the issue on the fit window), the escape fitted rather than stripped at Reed's fraction (LSS_Reader2 #548, the
  issue on missing L lines and Reed's escape fraction, found that fraction about 1.3 to 1.6 times low, with its later
  comment; since its part 2 an energy scan across an edge is stripped at its own factor, fitted below the edge:
  ``escape_scale``), and the scatter peak's low side under the line (rungs 4 and 5, below).

**The scatter peak held under the line** (``ElementsOptions.scatter``; rungs 4 and 5 of LSS_Reader2 #632's
ladder, ``scatter.py``'s module docs for the physics, the study and the caveats). With ``'model'`` the scatter's
elastic and Compton parts, predicted by F90's scatter model (``scatter.py``) from a shape fitted where there is no line and
sized at each point away from the line, are added to every rung's model in the line's window and not fitted there
(rung 4: with the tail shape, the study's best). ``'model_rate'`` blurs them first by the count rate's law
(``rate_law``, a ``scatter.RateLaw``; ``rates`` the elements' input count rates, counts per second): rung 5. It
needs:
- ``beam_kev``: each point's beam energy (or one for all);
- ``edge_kev``: the line's absorption edge. The points whose beam is more than 30 eV below it make each element's
  (and the sum's) shape source: their spectra moved to their mean beam energy and added. With no point below (a
  fixed beam above the edge, or no edge given) the source is the series' own points above the line, its window
  starting 0.45 keV above the line: all of them at a fixed beam, but on a moving beam only the points of one beam
  (within a channel; the band with the most counts), since the line, fixed in energy, would smear into the window
  if the others were moved and added (``_one_beam``). Where the shape's window stops short of the scatter's Si escape
  (E0 - 1.74 keV), nothing there sets the escape, so it is held: at 0 after the escape strip or with the escape
  fitted (``strip_escapes`` other than 'none'), else at Reed's fraction (``ESCAPE_IN_WINDOW``);
- ``scatter_lines`` (optional, and on the real scans it mattered): the line's own family and any other line in the
  sizing window that ``scatter.KLINES`` and ``scatter.LLINES`` lack, or they are read as scatter;
- ``scatter_shapes`` (optional): shapes already fitted, to skip the shape fits.
The sum's shape is fitted from three scattering angles; each element's starts from the sum's (one fit). The line's
shape on the series' sums is fitted with the summed scatter held too. The sum's scatter is never blurred (its seven
elements run at seven rates); only the elements' are, and a point counting no faster than the source (or with no
finite rate) is held unblurred.

Never a refusal: a source whose shape cannot be fitted, or a point that cannot be sized (a spectrum ending short of
the scatter peak, counts not finite), holds nothing there, and the point's flags say why. One model per point
whichever failed (``_reconcile_held``): where the sum holds nothing but every element present holds its scatter, the
sum holds theirs, added; under the shared backgrounds ('scale', 'held') an element follows the sum, holding nothing
where the sum holds nothing, and fitting its own straight background where only the sum holds its scatter. The
line's stated error leaves out the held scatter's own error: it is a fixed term.

Time, in the study (three elements, 10 points), as committed before xrf-fitbench #56 made the scatter's fits about
1.5 times faster with the same numbers: 40 s a scan with the shape fits (the sum's from three angles, then each
element's), 1 to 2 s with the shapes given (0.03 to 0.05 s per element and point); one detector's shape fit alone took
26 s. The default (``'none'``) is today's fit, bit for bit.

The known-truth study is ``docs/studies/scatter_ladder/`` (``engines/scatter_ladder.py``: synthetic edge scans of
``synthetic/mca.py``, the line about 1 keV below the beam, 6 seeds; the generator and the scatter model share their
physics, so it is the best case). The held scatter in the line's window came within 1.6 % of the drawn scatter at
95 % of 54 points (median -0.4 %; the worst three, -2.6 to -2.0 %, all at the beam 0.15 keV above the edge), 0.03 %
of the line. With three elements of different noise and the shapes fitted, the line's area above the edge (36 points a
rung): with no scatter held, the Gaussian -1.45 % against its photopeak (median, mean pull -7.2) and the tail shape
-2.4 %; with the scatter held, the Gaussian +0.55 % (it seems to take part of the line's own detector tail, 1.0 % of the
photopeak; mean pull +2.9), the tail shape -0.10 % against the photopeak with that tail (mean pull -0.4, pull SD
1.2). With the scatter blurred by a made-up rate law (0.1 to 0.4 Mcps added, each rate once at each beam), against
rung 4 on the same scan unblurred: rung 5 -0.02 % (median), rung 4 -0.10 % (down to -0.56 %; -0.31 % at the beam
nearest the edge). The study's ``numbers.csv`` holds each number.

**Each component on or off** (LSS_Reader2 #636, the task that puts the MCA fit's options into presets, the owner,
2026-12-13: "every component of the model, including every background component able to be deactivated in any
combination"; ``presets.py`` maps a preset onto these options). Each default below is today's fit, bit for bit:
- the shape ``'gtail'``: the tail with no step (the tail's counts in the area, as ``'tail'``'s). With the step at 0
  ``'tail'`` draws the same counts; on a series drawn with a tail and no step (tests/test_fit_elements_presets.py, one
  seed, 16 points) both read the area -0.27 % (median), the Gaussian -1.32 %;
- ``shape_free`` a tuple of names (e.g. ``('step',)``): those freed at each point, the rest held;
- ``terms``: the background's terms, any of constant, slope, curvature and cubic (powers 0 to 3 of u), none
  included, for the sum at each point, each element's own background and the sum's that 'scale' and 'held' follow.
  The shape's fits on the series' sums take the same terms. With no term there is nothing for 'scale' or 'held' to
  scale: each fit then has no background, and the notes say so. On a series drawn on a curved background (the
  curvature 0.75 of the constant; one seed, 10 points) the straight background read the area -1.58 % (median), the
  curved one -0.16 %;
- ``scatter_parts``: the scatter's parts held under the line; both are sized at each point either way, and the
  record keeps both sizes;
- ``prior_kev`` with ``math.inf`` for one width: no pull on that one (its residual is 0 and it adds no information).

**The line's core** (``ElementsOptions.core``; LSS_Reader2 #739 step 2, the one engine: the owner, 2026-12-17, "every
option should combine with every other, one engine"). The line's core is one of Fit lines' three shapes
(``peaks.SHAPES``): ``'gaussian'`` (the default, today's fit, bit for bit), ``'lorentzian'``, 1 / (1 + (2 d / w)^2),
or ``'pseudo-voigt'``, eta times that Lorentzian plus 1 - eta times the Gaussian, both of the one FWHM w (Fit lines'
profiles and areas, ``peaks._profile`` and ``peaks._area``: the core's area is h w pi / 2 for the Lorentzian, the
whole curve's, also where its wings run beyond the window). Each core takes every rung's tail and step, the held
scatter, every background and the pulls; the sum at each point and each element alike. A pseudo-Voigt's
Lorentzian share ``eta`` (0 to 1, started at 0.5 as Fit lines' is) is one of the shape's parameters: fitted on the
series' sum and on each element's own sum, held at each point (as Fit lines holds the sum's), or freed there with
``shape_free`` (True, or a tuple naming ``'eta'``) and pulled with ``shape_pull`` as the others. Caveats:
- the tail and the step are the detector's (charge lost on the way): they keep the Gaussian of the line's FWHM
  whatever the core, and their shares are of the line's area as before. A Lorentzian part is the line's own width
  (or a stand-in for the detector's long wings), not the detector's resolution, so the tail is not convolved with
  it. Between a heavy Lorentzian share and a long tail the fit may trade the low side;
- the series fit that starts each point and centres the pull on the centre and the FWHM takes the line options'
  shape (``line_options.shape``); presets give both the one shape (``presets.to_options``). Where they differ the
  notes say so: a Gaussian's FWHM is not a Lorentzian's;
- the scatter's sizing window and the 'held' background's side bands (further than 1.5 FWHM from the line) are as
  before: a Lorentzian line's wings reach into both.
The known-truth checks are in tests/test_core_shape.py (a pseudo-Voigt line with a tail on a straight background,
and the pseudo-Voigt core with the tail and the held scatter on test_scatter.py's edge scan).

**Where the width comes from** (``ElementsOptions.width``; LSS_Reader2 #739 step 3, the one engine). One of
``WIDTHS``, for the sum at each point and each element alike:
- ``'pulled'`` (the default, today's fit, bit for bit): the FWHM free at each point, pulled by ``prior_kev``'s
  second width toward the series fit's (the sum's at each point toward the series' sum's, each element toward its
  point's sum's), within ``fwhm_bounds``;
- ``'sum'``: held at every point at the width fitted on the series' sum, with the line's own model (its core, its
  tail and step, the held scatter, the background's terms): the sum's at each point at the series' sum's, each element
  at its own sum's (an element absent at every point at the sum's). Fit lines' ``detector_width`` False does the
  same for its one series;
- ``'detector'``: held at the detector model's FWHM (``fluorescence.detector_fwhm``: Fano and ``noise_kev``) at the
  line asked for (``line_options.centres[0]``; with none, the series fit's centre), the sum and every element alike.
  With ``noise_from_run`` the noise is measured from the elastic peak on the series' sum where the beam energy is
  given (``beam_kev``; ``fluorescence.measure_run_noise``, as Fit lines' ``width_from_run``) and stays within half
  a detector width over the series (in an energy scan the elastic peaks on the sum are smeared over the scan's
  range), else ``noise_kev``, and the notes say which;
- ``'fixed'``: held at ``fixed_fwhm_kev``.
A held width is not a parameter: the points' fits and the shape's fits on the series' sums (which hold it too, so
that their tail and step are fitted at that width; with ``'sum'`` they are where it is fitted) leave it out of their
degrees of freedom and their covariance, so the areas' errors do not hold the width's own uncertainty (Fit lines'
``width_err``, its own column, is not made here), and the pull on the FWHM does nothing. ``fwhm_bounds`` bound only a
fitted width. Fit lines' ``'auto'`` (the detector's width for a single spectrum, the sum's for a series) is not one
of these: presets map it to ``'pulled'`` (``presets.to_options``), the fit of every built-in, also on a series of one
point. The known-truth checks are in tests/test_width_source.py.

**Several peaks and the family's lines** (``ElementsOptions.peaks``, ``family_lines``; LSS_Reader2 #739 step 4, the
one engine). With the defaults (``'line'``, ``'none'``: today's fit, bit for bit) only the element's line is fitted,
and the series' sum's other peaks are left to the background (a note says how many). Otherwise, at each point, on the
sum and each element alike:
- ``peaks`` ``'series'``: every other peak the series fit found in the window (``line_options``: its centres, its
  search), each at the series fit's centre and FWHM, held, with its own height (Fit lines' sum fit does the same for
  its one series);
- ``family_lines`` ``'edge'``: the line's family's groups just beyond the window, by Fit lines' rule
  (``fluorescence.edge_lines``, #365), the window widened one detector width past them and their energies added to the
  series fit's centres, as Fit lines does; ``'window'``: the family's groups inside the window (their energies added
  to the series fit's centres too, so that the series fit that starts the line and centres its pull sees them), the
  window first widened past the groups just beyond it by card s99's rule (``_widened``; #739 (c), the owner's choice
  of 2026-12-19, which turns it on in the built-in presets: a group of 5 % or more of the strongest within 2 detector
  widths past an edge takes the edge one width beyond it, and again for any within one width of the new edge; the top
  kept clear of the beam as Fit lines keeps it). Before, 'window' took 'edge''s groups beyond the window: Fit lines'
  rule takes a group of 0.3 or more within one width and widens one width past it, which can take in, half, a weaker
  group past that (card s98's curve: chi2/dof 5.0 against 1.15). 'window' places the family only where the series'
  sum shows one of its groups (card s99's flag, ``_family_seen``; card s106: placed on every line, the free heights
  of groups the data do not show took other lines or nothing, and slid the line), and there the series fit that starts
  the line and centres its pull is the one before the widening: on the box asked for, with the groups inside it (card
  s106: with the widened box's groups too it took most of the fit's time and could start the line on a group);
  elsewhere the fit is as with none. Under the scatter peak a group needs no upper bound on its ratio to the line's
  (``FAMILY_SEEN_SCATTER``): the scatter adds counts there (tests/test_family_lines.py's Kbeta under the elastic).
  The family is ``family`` (a key of the line table, Target's), else the one ``fluorescence.guess_family`` guesses
  from the line asked for and the beam; its lines are ``fluorescence.family_rows`` under each point's beam
  (``beam_kev``), so an L family's ratios follow the beam across its edges. Lines the detector cannot part (each within
  half a detector width of the one before) are one group, at their intensity-weighted energy; the line's own group
  (the one holding the line nearest the line asked for) is the element's line, as today, and a group weaker than
  ``FAMILY_MIN`` of the family's strongest at that point is left out there. Each group is a peak of the line's shape
  (its core, tail and step) at its table distance from the line's fitted centre (it moves with the line, as a gain
  error would move it), of the line's FWHM times the detector model's ratio between the two energies, its height by
  ``family_ratios``: ``'table'`` the line's height times the table's ratio (over the width ratio, so that the areas
  keep the table's ratio; no new parameter), ``'free'`` its own, ``'group'`` one scale on the table's ratios.
The element's area stays its line's (its group's); each result's further peaks (``peaks[1:]``: the family's groups,
then the other peaks) carry their own areas and errors (by the covariance), and the result's ``model`` draws them.
The series' sums' shape fits hold them too, at the point of the median beam's ratios. With the line test (Fit lines'
sum fit through the engine, below) the line test places them, by the same rule and flag (#739 (c), its second part).
The known-truth checks are in tests/test_family_lines.py.

**The Si escape** (``ElementsOptions.strip_escapes``, #739 step 5; Fit lines' ``strip_escapes``, with its names).
True or ``'strip'`` (the default: today's fit, bit for bit) takes the escape off every spectrum at Reed's fraction
times ``escape_scale`` before anything is fitted; False or ``'none'`` leaves it; ``'fit'`` fits its size and its offset
on the series' sum as given, as Fit lines does (``fluorescence.fit_escape``: the line, the escape's template and a
cubic, by Poisson likelihood, for each offset in ``ESCAPE_SHIFTS``, in the line options' box, else the series'
window); ``'auto'`` does so where the escape matters and stands apart from the line (``fit_escape``'s gate), else
strips. With the escape fitted, every fit takes the spectra as given, with the escape's template
(``fluorescence.escape_template`` at the sum's offset, in its counts) as one free term, its size started at the sum's:
the series fit that starts each point is Fit lines' own (``peaks.fit_series`` with the templates: the series' sum less
the sum's escape, each spectrum its template free), the line's shapes on the series' sums take the summed template
free, and each point's fit, the sum's and each element's, its own. The scatter's shapes and sizing alone see the
spectra stripped at Reed's fraction times ``escape_scale``, the scatter's own escape held at 0 there, so the template
carries the whole spectrum's escape, the scatter's included, and nothing is counted twice (subtracting the sum's
escape fit instead, Fit lines' simple model, took 3.6 x Reed's fraction off where the points found 1.4 on a synthetic
Fe K scan with its Kbeta in the window: the sums' counts went below zero there and every shape fit took the slow path
of the model at its floor). Each result's ``escape`` holds that term on the window (its size, error and offset), and its
``model`` draws it. A point whose template is empty in the window (an energy scan's beam too low for anything to
escape into it) gets no term: there its size would be no number, and on a real scan an element's empty template came
out at its start with an error of 0. The model holds the template scaled to a peak of 1, so that a tiny one is never
cut by the pseudo-inverse either. The size is bounded below at 0: an escape is never negative, and unbounded, a real
scan's size went to -634 x Reed's fraction where the line's shape left a hole, digging the model below zero, where the
floor rule (#705) drops those channels from the information and the size's error came out 0. A forced fit that finds no escape under the box strips at Reed's fraction times
``escape_scale``, as Fit lines does; so does one whose escape on the sum is negative or more than a factor
``ESCAPE_SIZE_FACTOR`` (5) from that strip's size (the guard, #739, the owner's answer of 2026-12-19, "Fall back to
stripping"; ``fit_escape``), and the notes say so. The known-truth checks are in tests/test_escape_fit.py.

**The weights** (``ElementsOptions.weights``; #739 step 6; Fit lines' ``poisson``). ``weights`` ``'poisson'`` (the
default: today's fit, bit for bit) fits each point, the sum's and each element's, by Poisson likelihood as above;
``'data'`` by least squares weighted by the spectrum's own sigma column, as Fit lines' data weights fit each spectrum
(``peaks.fit_series``; that reads a weak line low, -19/N on Fit lines' study, COMPARISONS C47, which is why Poisson
is the default). A channel whose sigma is not a positive number takes the median of those that are
(``peaks.noise_sigma``, Fit lines' rule); a spectrum with none takes the scatter of neighbouring channels, and where
even that is 0 (no counts at all), one count per channel, so that the fit always has a number and a finite error.
Least squares has no model floor, so #705's floor rule and its profile error (#789) are Poisson's alone; with data
weights every error is the covariance's. The series fit that starts each point takes the same weights
(``peaks.fit_series``' ``weights``); the line's shapes on the series' sums and the scatter's shapes and sizing stay
Poisson (sums of many counts, where the two agree). No error is scaled by the fit's chi2/dof (the owner,
2026-12-18: "I don't believe the sqrt(chi-squared/dof) is legit statistics"). The known-truth checks are in
tests/test_fit_elements_weights.py.

**The centre and the linear solver** (``ElementsOptions.centre``; #739 step 7). ``centre`` ``'pulled'`` (the
default: today's fit, bit for bit) leaves the line's centre free at each point, pulled toward the series fit's;
``'held'`` holds it at the series' shape's centre at every point, the sum's and each element's alike (one shape, as
Fit lines holds it for every spectrum). Where the width is held too (``width`` 'sum', 'detector' or 'fixed') and no
shape parameter is freed, every parameter left at a point is linear: the line's height, the background, the family's
groups' heights (or their one scale times the height), the series' other peaks' heights, the escape's size, a scaled
background's scale. Such a point is solved by Fit lines' own per-spectrum step: ``peaks.series_columns`` for a line
and the series' peaks without a tail or step (``peaks._profile``, in the series' order, then u^p), the line's own
shape where it has a tail or step, and ``peaks.solve_linear`` (least squares on sigma, then Poisson likelihood under
Poisson weights), in the spectrum's own units, the held scatter and a held background added and not fitted. Its
areas are ``peaks._area``'s and its errors the covariance's, from the heights alone (the centre and the width are not
fitted; the model is linear, so there is no floor and no profile). So rung 0's model (the line held at the series'
shape, its heights and the background free, nothing pulled) through this engine is Fit lines' fit at every point, bit
for bit, given the same shape: the gate of tests/test_linear_solver.py. Elsewhere (the width free, or a shape
parameter freed) a held centre is left out of the Poisson fit as a held width is (step 3).

``centre`` is no fit option of the window yet: no recipe, preset or control holds it (the owner decides whether
users get a "centre held" row). Where a linear point's error comes out zero or not a number (a line with almost none
of itself in the window), it is floored at the line's own information, 1 / sqrt(sum(column^2 / sigma^2)) at the data's
sigma (#739 step 8): never a zero error.

**The line test, the fallback and the limits** (``ElementsOptions.line_test``; #739 step 8). ``'off'`` (the default:
today's fit, every built-in bit for bit) takes the series fit's line as it is found. ``'on'`` runs Fit lines' own
chain on the series' sum before anything else, calling Fit lines' functions (``fluorescence``) with its thresholds:

- the detector's noise measured once from the elastic peak on the series' sum (``measure_run_noise``, #459) where
  ``noise_from_run`` (Fit lines' ``width_from_run``), a beam energy (``beam_kev``; its median where one per point is
  given) and a noise not set (``noise_set``; None: a ``noise_kev`` other than 0.12 keV counts as set); that noise is
  then the detector's width everywhere below;
- the family's lines just beyond the box (``edge_options``, #365) with ``family`` and the beam, where
  ``family_lines`` is 'none', or 'edge' where it places no group: peaks of their own, the box widened (under 'window'
  only the groups the sum shows, card s99's flag, so where it shows none there are none at the edge either, as in the
  per-element fit under 'window'); where it places groups
  (``_family``: 'window' by card s99's rule and flag, 'edge' by Fit lines'; #739 (c)), the box widened past them and
  their energies among the centres, so that the series fit that is checked and held fits them all, as #365's edge
  lines (not the per-element fit's start on the box asked for, card s106: there each point's centre and width are
  pulled, here they are held, and a group's spill past the box's edge, unfitted, sets them wrong), each group held at
  its table distance from the line and at the detector's width ratio, as each point's fit holds it
  (``peaks.fit_series``' ``ties``; card s112: with its centre free, a weak group left its energy for the line's and
  split it), and the plan handed to each point's fit; where it places none, the numbers are Fit lines' to the bit
  (rung 0);
- the Si escape fitted on the sum ('fit', 'auto') as Fit lines fits it;
- Fit lines' series fit (``peaks.fit_series``), the check that its line can be the element's (``credible_line``,
  #259) and is not another element's line, or the scatter peak, that the sum shows (``other_element_line``, #762, the
  owner's choices of 2026-12-24: a refused line falls back at the asked energy, never at the line found, and the
  fallback fits that element's lines in the box beside it, ``other_lines_options``) and, where its width was fitted,
  the line test (``line_delta_chi2`` above ``LINE_DELTA_CHI2``, the owner's
  rule of 2026-12-04);
- where the sum's line is refused or there is none, Fit lines' fallback (``_fallback_fits``, ``fallback``): the line
  at the detector's width at the asked energy, its core the user's (``fallback_core`` 'preset', the default since the
  owner's answer of 2026-12-19; 'gaussian' sets it aside, and the notes say so; the tail and step,
  the held scatter, the family's groups, the escape and the weights as set), the centre held there, every element at
  the same width; where that shape misfits the sum, at the sum's own line ('centre'), else each of the sum's errors
  times sqrt(its own chi2/dof) where above 1 ('scaled', #799 item 1: the sum only, as Fit lines; the elements' errors
  are not scaled);
- the sum's 95 % limits at each point (``line_limits``, ``limits``), where the line was refused or fell back;
- the area's error from the width's own uncertainty, its own column (``width_err``, #420; the width measured from the
  run, ``measured_fwhm_err``, #459 and #799 item 2): the sum's as Fit lines; each element's where it is fitted at the
  sum's width (the fallback, the detector's width), else None (an element's own sum's width records no error).

The series' shape found is the one every point holds (with ``centre`` 'held', or the fallback): rung 0's model (the
centre held, the width from the sum, the series' peaks, ``line_test`` 'on') through this engine is Fit lines' fit at
every point, bit for bit (tests/test_line_test.py). Where Fit lines gives no number the engine does not refuse (the
owner: a fit never refuses): the line asked for outside the box gives the area at the asked energy with its error and
a note; a fallback whose error comes out zero or not finite is solved here with its errors floored (above). It stops,
with Fit lines' reason, only on missing input (no line energy or no box, and no line in the sum). With ``fallback``
False, where Fit lines refuses, it gives the unchecked fit's number (the sum's line as found, else the line at the
detector's width at the asked energy) and says so: "line test failed; fallback off; this number is the unchecked fit"
(main man, 2026-12-18). The record is ``ElementsFit.line_test``; the series fit of the sum (Fit lines' 'ref', or its
fallback's) is ``ElementsFit.series_ref``. ``'nocheck'`` (internal; #739 step 9a, main man's Q4 b) is Fit lines' chain
with ``credible`` False, the recommender's plain methods: the sum's line as found, the fallback and the limits only
where the sum shows none ('off' keeps its own start there, unchanged). ``fallback_core`` (step 9a, an option for the
owner's batch, D2 of step 8): 'preset', the default since the owner's answer of 2026-12-19 (#739 comment
7879611576, "the fallback keeps the user's core"), keeps the user's core as Fit lines' fallback now does, a
pseudo-Voigt's eta fitted on the series' sum at the fallback's centre and width; 'gaussian' a Gaussian whatever the
core (both fallbacks before). With the core a Gaussian, the default, the two are one. Neither ``line_test`` nor these
fields are fit options of the window yet: ``fitcore.model`` (step 9a) maps rung 0's preset to them, and their rows
come with gui man's pull request on #738.

**Each point as it is made** (``fit_elements``' ``on_point``; #739 step 9a, for LSS_Reader2 #743's live rows):
``on_point(k, PointFit)`` after point k's final fit, in order, with the result's own objects; it shows progress only.

**Fit lines is this engine** (#739 step 9b; the owner, 2026-12-17: one engine): ``fluorescence.fit_line_series`` runs
rung 0 (``fit_lines_options`` from its own arguments) on the series as the sum alone (no elements) and reads its
result from the run (``fluorescence.engine_result``). Every number it gave before is unchanged (tests/
test_fit_lines_engine.py holds it to its old chain, tests/fit_lines_chain.py, in every field); only its refusals became
numbers with notes (``line_test``'s, above). For that, rung 0 takes Fit lines' ``target`` (the noise mask's family),
``detector_at_kev`` (the detector's width with no line asked for) and a measured noise handed in
(``fit_elements``' ``measured_noise``); its sum's fit at each point carries Fit lines' words and options
(``_is_rung0``); missing input stops with ``LineTestStop``, whose record is Fit lines' result there.
"""
import math
from collections import namedtuple
from dataclasses import dataclass, field, fields, replace

import numpy as np
from scipy.special import erfc, erfcx

from . import peaks
from ._deps import Cancelled, ensure, parallel_map
from . import scatter as scatter_model
from . import target as targets
from .fluorescence import EDGE_STRENGTH, detector_fwhm, edge_lines, family_rows, guess_family, measure_run_noise,     strip_escape
from .fluorescence import compton_kev, escape_mode, escape_template, fit_escape
from . import fluorescence as _fl                       # #739 step 8: Fit lines' line test, fallback and limits

METHOD = 'the sum free, then each element from it, free (the owner, 2026-12-10)'
# 'own' with the default terms (a constant and a slope) is the straight background the method's words named before
# the terms came (#59); with any other set they say OWN_TERMS, and the method's words list the terms
BACKGROUNDS = {'own': "own (each element its own straight background)",
               'scale': "scale (the sum's background x a free scale)",
               'held': "held (the sum's background x the element's share of the side bands; its error carried)"}
OWN_TERMS = "own (each element its own background, of the background terms given)"
LINE_SHAPES = {'gauss': 'a Gaussian',
               'gstep': 'a Gaussian and a step (not in the area)',
               'gtail': 'a Gaussian and a low-side tail (in the area), no step',
               'tail': 'a Gaussian, a low-side tail (in the area) and a step (not in the area)'}
# the background's terms and their powers of u = (x - x0) / xs; any subset (LSS_Reader2 #636: every component able to
# be left out, in any combination); the default, a constant and a slope, is the straight background of today's fit
TERMS = peaks.TERMS
SCATTER_PARTS = ('elastic', 'compton')
SCATTERS = {'none': 'not held (the straight background takes it)',
            'model': "held: the model from the element's below-edge sum, sized away from the line (rung 4)",
            'model_rate': "held: the model blurred by the count-rate law, sized away from the line (rung 5)"}
ESCAPE_IN_WINDOW = 0.25   # keV: the scatter's Si escape is fitted in its shape only when it peaks this far inside the
#                           shape's window (E0 - 1.74 keV above E0 - lo); otherwise nothing there sets it, and it is
#                           held (at 0 after the escape strip, else at Reed's fraction)
#: the line's core (``ElementsOptions.core``; LSS_Reader2 #739 step 2, module docs "The line's core"): the names are
#: Fit lines' shapes (``peaks.SHAPES``), so that a preset's one shape sets both fits
CORES = {'gaussian': 'a Gaussian', 'lorentzian': 'a Lorentzian',
         'pseudo-voigt': 'a pseudo-Voigt (a share eta Lorentzian, the rest Gaussian, of one FWHM)'}
# where the line's width comes from (module docs, "Where the width comes from"; #739 step 3)
WIDTHS = {'pulled': "free at each point, pulled toward the series fit's",
          'sum': "held at the series' sum's (each element's own sum's)",
          'detector': "held at the detector's (Fano and the noise)",
          'fixed': 'held at a fixed FWHM'}
# several peaks and the family's lines (module docs, "Several peaks and the family's lines"; #739 step 4)
PEAKS = {'line': "the element's line only (the series' sum's other peaks left to the background)",
         'series': "the series' sum's other peaks too, each at its centre and width from the series fit"}
FAMILY_MODES = {'none': 'not fitted',
                'edge': "the family's line groups just beyond the window (Fit lines' rule, #365), the window widened "
                        "one detector width past them",
                'window': "the family's line groups inside the window, the window widened past those just beyond it "
                          "(card s99's rule, the built-ins' since 2026-12-19), where the series' sum shows one of "
                          "them (card s99's flag)"}
FAMILY_RATIOS = {'table': "held at the line table's ratios to the line", 'free': 'each group its own height',
                 'group': "one scale on the line table's ratios"}
FAMILY_MIN = 0.01        # of the family's strongest group: weaker groups are left to the background (the spec's 1 %)
# 'window''s widening (#739 (c), the owner 2026-12-19; card s99's rule, ``_widened``): a group of at least
# FAMILY_WIDEN of the family's strongest (their mean intensities over the points) within FAMILY_REACH detector widths
# (at the group) past an edge takes the edge one detector width (at the line) beyond it; then any such group within one
# width past the new edge does too, at most FAMILY_PASSES times
FAMILY_WIDEN = 0.05
FAMILY_REACH = 2.0
FAMILY_PASSES = 6
# 'window''s gate (#739 (c); card s99's flag, card s106; ``_family_seen``): the family is placed only where the series'
# sum shows one of its groups. A group counts that is at least FAMILY_SEEN_REL of the line's own group (their mean
# intensities over the points) and lies inside the box asked for, more than one detector width (at the line) from the
# line, or within FAMILY_SEEN_NEAR detector widths (at the group) past its edge. It is seen where it lies within
# FAMILY_SEEN_CLOSE widths of the line (the sum cannot part them), or where its net counts on the sum (a band one width
# wide, less the mean of the bands 1 to 1.5 widths either side) stand at FAMILY_SEEN_SIGMA or more, their ratio to the
# line's within 1/FAMILY_SEEN_RATIO to FAMILY_SEEN_RATIO times the table's; a group under the scatter peak (from
# FAMILY_SEEN_SCATTER widths below the Compton, at 90 degrees, to as many above the beam, both at the median beam) only
# needs its lower bound, the scatter adding counts there
FAMILY_SEEN_REL = 0.05
FAMILY_SEEN_NEAR = 2.0
FAMILY_SEEN_CLOSE = 1.5
FAMILY_SEEN_SIGMA = 5.0
FAMILY_SEEN_RATIO = 2.0
FAMILY_SEEN_SCATTER = 2.0
_SHAPE_PARS = {'gauss': (), 'gstep': ('step',), 'gtail': ('tail', 'tail_kev'), 'tail': ('tail', 'tail_kev', 'step')}
_TAILED = ('gtail', 'tail')
_STEPPED = ('gstep', 'tail')
# the study's bounds (LSS_Reader2 #565, card s48's table): a tail share up to 0.8, its length 5 to 500 eV, a step up
# to 1 per keV (raised from 0.2 at card s43 so that no shape is held back by it); a pseudo-Voigt's Lorentzian share
# eta 0 to 1 (Fit lines' bounds, peaks.fit)
_SHAPE_BOUNDS = {'tail': (0.0, 0.8), 'tail_kev': (0.005, 0.5), 'step': (0.0, 1.0), 'eta': (0.0, 1.0)}
#: what ``ElementsOptions.shape_pull`` pulls toward (``shape_pull_target``)
PULL_TARGETS = ('held', 'law')
#: how each point is weighted (``ElementsOptions.weights``; #739 step 6, module docs "The weights"): Fit lines'
#: names (``peaks.WEIGHTS``)
WEIGHTS = {'poisson': 'Poisson likelihood', 'data': "least squares on the spectrum's own sigma"}
#: where the line's centre is at each point (``ElementsOptions.centre``; #739 step 7, module docs "The centre and the
#: linear solver"); no preset row holds it
CENTRES = {'pulled': "free at each point, pulled toward the series fit's", 'held': "held at the series' shape"}
#: the line test (``ElementsOptions.line_test``; #739 step 8, module docs "The line test, the fallback and the
#: limits"); no preset row holds it yet
LINE_TESTS = {'off': "the series fit's line as found", 'on': "Fit lines' check, line test, fallback and limits",
              'nocheck': "Fit lines' chain without the check and the line test (its credible=False): the sum's line "
                         "as found, the fallback and limits only where the sum shows none"}
#: the fallback's line core (``ElementsOptions.fallback_core``; #739 step 9a, D2 of step 8, an option for the owner's
#: batch): no preset row holds it yet
FALLBACK_CORES = {'gaussian': "a Gaussian whatever the core (the user's core set aside, with a note; both "
                              "fallbacks before 2026-12-19)",
                  'preset': "the preset's core, as Fit lines' fallback keeps it (the owner, 2026-12-19), its "
                            "pseudo-Voigt eta fitted on the series' sum at the fallback's centre and width"}
#: the note where the fallback is off and the line test failed (main man, 2026-12-18: never a refusal)
UNCHECKED = 'line test failed; fallback off; this number is the unchecked fit'
# eta starts at 0.5, as in Fit lines' fit (peaks.fit)
_SHAPE_STARTS = {'tail': (0.02, 0.1, 0.3), 'tail_kev': (0.02, 0.05, 0.15), 'step': (1e-3,), 'eta': (0.5,)}
_G = 4 * math.log(2)
_FLOOR = 1e-9
_S2 = math.sqrt(2.0)
_GAREA = math.sqrt(math.pi / _G)                 # the area of a Gaussian of unit height and unit FWHM
_LAREA = math.pi / 2                             # the area of a Lorentzian of unit height and unit FWHM


def _pars_of(shape, core='gaussian'):
    """The line's shape parameters for the shape ``shape`` (``LINE_SHAPES``) on the core ``core`` (``CORES``): the
    shape's own (``_SHAPE_PARS``) and, for a pseudo-Voigt core, its Lorentzian share ``eta`` last."""
    return _SHAPE_PARS[shape] + (('eta',) if core == 'pseudo-voigt' else ())


@dataclass
class ElementsOptions:
    """How ``fit_elements`` fits (module docs). ``line_options``: the Fit lines options (window ``x_range``, the
    line ``centres[0]``); ``pull_share``: flag where the pull carries more than this share of the centre's or the
    FWHM's information; ``prior_kev``: the pull's widths on the centre and the FWHM (keV; ``math.inf`` for no pull
    on that one; None: no pull); ``shape``: the line's shape, one of ``LINE_SHAPES`` (module docs, "The line's
    shape"); ``shape_free``: free the shape's parameters at every point (True: all of them; False: held, the sum's fit
    at the series' sum's values and each element's at its own sum's; or a tuple of the names to free, e.g.
    ``('step',)``, the rest held); ``terms``: the polynomial background's terms, any subset of ``TERMS`` (none
    included: no background), for the sum at each point and for each element ('own'), or the sum's that 'scale' and
    'held' follow; ``scatter``: one of ``SCATTERS``, with ``beam_kev``, ``edge_kev``
    and, for rung 5, ``rate_law`` and ``rates`` (module docs, "The scatter peak held under the line");
    ``scatter_parts``: the scatter's parts held, any of ``SCATTER_PARTS`` (both are sized at each point either way);
    ``scatter_shapes``: the shapes already fitted, [the sum's, each element's] ``scatter.ScatterShape`` (an earlier
    fit's ``ElementsFit.scatter['shapes']``), so that they are not fitted again (None: fitted here);
    ``scatter_lines``: more lines in the scatter's sizing window, [(edge keV or None, [(keV, relative intensity),
    ...]), ...], each group one column at the points whose beam is above its edge (e.g. the line's own family, subshell
    by subshell: ``scatter.py``'s caveats); ``strip_escapes``: the Si escape (module docs, "The Si escape"; Fit
    lines' names): True or 'strip' (the default) strips it, False or 'none' leaves it, 'fit' fits it on the series'
    sum and frees its size at each point, 'auto' fits it where it matters and stands apart from the line, else strips
    it; ``escape_scale``: the factor on Reed's fraction that the escape strip
    (``strip_escapes``) takes, the scan's own from ``fluorescence.escape_scale`` (#548; 1: Reed's); ``shape_pull``:
    None, or {name: width} soft pulls on the shape's parameters freed at each point (``shape_free``), each toward the
    value held from the series' sum (the sum's fit) or the element's own sum (the element's), in the parameter's
    units, e.g. ``{'tail_kev': 0.01}`` (LSS_Reader2 #773: a freed tail length wanders at the weakest points);
    ``shape_pull_target``: what the pulls pull toward, ``'held'`` (the held values above) or ``'law'`` (each series'
    own law: a first pass with nothing pulled, then at each point the value its strong points give there, a smooth
    curve in the input rate, ``_pull_targets``; card s92: the held value moves with what goes into the series' sum,
    the law does not); ``core``: the line's core under the shape's tail and step, one of ``CORES`` (module docs,
    "The line's core"; 'gaussian', the default, is today's fit, bit for bit; a pseudo-Voigt's ``eta`` is one of the
    shape's parameters, held or freed as the others); ``width``: where the line's width comes from, one of ``WIDTHS``
    (module docs, "Where the width comes from"; 'pulled', the default, is today's fit, bit for bit), with
    ``fixed_fwhm_kev`` (keV, 'fixed''s width), ``noise_kev`` (keV, the detector's electronic noise FWHM, for
    'detector') and ``noise_from_run`` ('detector': the noise measured from the elastic peak on the series' sum where
    ``beam_kev`` is given); ``peaks``: one of ``PEAKS``, ``family_lines``: one of ``FAMILY_MODES``, ``family``: the
    line's family (a key of the line table, 'Cu K', 'Nd L'; None: guessed from the line asked for and the beam),
    ``family_ratios``: one of ``FAMILY_RATIOS`` (module docs, "Several peaks and the family's lines"; 'line' and 'none',
    the defaults, are today's fit, bit for bit; the family's lines need ``beam_kev``, each point's beam energy);
    ``weights``: one of ``WEIGHTS`` (module docs, "The weights"; 'poisson', the default, is today's fit, bit for
    bit); ``centre``: one of ``CENTRES`` (module docs, "The centre and the linear solver"; 'pulled', the default, is
    today's fit, bit for bit; no preset row holds it). ``line_test``: one of ``LINE_TESTS`` (module docs, "The line
    test, the fallback and the limits"; 'off', the default, is today's fit); with 'on', ``fallback`` (Fit lines'
    fallback where the sum's line is refused; False: the unchecked fit there, with a note), ``limits`` (the sum's
    95 % limits where it is refused or falls back) and ``noise_set`` (True where the noise is the user's; None: a
    ``noise_kev`` other than 0.12 keV counts as set) act as Fit lines' ``fallback``, ``limits_when_refused`` and
    ``noise_set``, and ``noise_from_run`` as its ``width_from_run``; 'nocheck' (internal: the recommender's methods
    run without the check, #739 step 9a) is Fit lines' chain with ``credible`` False. ``fallback_core``: one of
    ``FALLBACK_CORES`` ('preset', the default since 2026-12-19, keeps the core as Fit lines' fallback
    does). ``target`` and
    ``detector_at_kev`` (#739 step 9b, so that rung 0 is Fit lines' fit for every input ``fit_line_series`` takes):
    ``target``, Fit lines' own, the family the user chose ('Nd L'): the noise mask's family where ``family`` is None;
    ``detector_at_kev``: with ``width`` 'detector' and no line asked for, the energy (keV) the detector's width is
    taken at (Fit lines: XeRay's median centre; None: no energy, so the width is the series fit's, as in Fit
    lines). ``sum_rates`` and ``n_elements`` (#739, width law C; for the sum alone, Fit lines, where no element's
    spectra are given): the sum's output rate at each point (counts per second: its elements' weighted by their counts
    in the box) and the detector's number of elements, which the law in the rate reads (its rate term, and its default
    level, 0.090 keV on a detector of more than one element where the rates are known). With elements given, their
    ``rates`` and their number are used instead. ``width_law`` (#739, width law C's switch, "Line width follows the
    count rate"; the owner, 2026-12-21: "Just make it optional, and on by default"): True, the law holds the width
    wherever a fit holds it (the fallback, the line test's expected width, the family's groups' width ratio, the
    width 'detector'); False, each is held as before the law: the detector's width at the noise as it is, no rate
    term, and the width 'detector' on a series the detector's, not the series' own. The rates are then not read for
    the width (the rate blur still reads ``rates``)."""
    line_options: peaks.FitOptions = None
    background: str = 'own'
    prior_kev: tuple = (0.015, 0.015)
    fwhm_bounds: tuple = (0.03, 0.5)
    strip_escapes: object = True
    escape_scale: float = 1.0
    dt_factors: object = None
    shifts_kev: object = None
    rates: object = None
    pull_share: float = 0.5
    shape: str = 'gauss'
    shape_free: object = False
    scatter: str = 'none'
    beam_kev: object = None
    edge_kev: object = None
    rate_law: object = None
    scatter_shapes: object = None
    scatter_lines: object = None
    terms: tuple = ('constant', 'slope')
    scatter_parts: tuple = SCATTER_PARTS
    shape_pull: object = None
    shape_pull_target: str = 'held'
    core: str = 'gaussian'
    width: str = 'pulled'
    fixed_fwhm_kev: float = 0.0
    noise_kev: float = 0.12
    noise_from_run: bool = False
    peaks: str = 'line'
    family_lines: str = 'none'
    family: object = None
    family_ratios: str = 'table'
    weights: str = 'poisson'
    centre: str = 'pulled'
    line_test: str = 'off'
    fallback: bool = True
    limits: bool = True
    noise_set: object = None
    fallback_core: str = 'preset'
    target: object = None
    detector_at_kev: object = None
    sum_rates: object = None
    n_elements: object = None
    width_law: bool = True

    def check(self):
        escape_mode(self.strip_escapes)                  # True, False or one of ESCAPE_MODES; raises otherwise
        if not (np.isfinite(self.escape_scale) and self.escape_scale > 0):
            raise ValueError('escape_scale %r: a factor on Reed\'s fraction above 0' % (self.escape_scale,))
        if self.background not in BACKGROUNDS:
            raise ValueError('background %r: use one of %s' % (self.background, ', '.join(BACKGROUNDS)))
        if self.shape not in LINE_SHAPES:
            raise ValueError('shape %r: use one of %s' % (self.shape, ', '.join(LINE_SHAPES)))
        if self.core not in CORES:
            raise ValueError('core %r: use one of %s' % (self.core, ', '.join(CORES)))
        pars = _pars_of(self.shape, self.core)
        if self.scatter not in SCATTERS:
            raise ValueError('scatter %r: use one of %s' % (self.scatter, ', '.join(SCATTERS)))
        # sets of names are lists or tuples: a string is refused, and a dict or an iterator would be used up by the
        # check itself (the fit would then have no background, nothing freed or nothing held, silently)
        if not isinstance(self.terms, (list, tuple)) or any(t not in TERMS for t in self.terms) or \
                len(set(self.terms)) != len(self.terms):
            raise ValueError('terms %r: distinct names among %s (none: no background)' % (self.terms,
                                                                                         ', '.join(TERMS)))
        if not isinstance(self.shape_free, bool) and self.shape_free is not None:
            if not isinstance(self.shape_free, (list, tuple)) or \
                    any(nm not in pars for nm in self.shape_free):
                raise ValueError('shape_free %r: True, False or a tuple of names among %s (shape %r, core %r)' % (
                    self.shape_free, ', '.join(pars) or 'none', self.shape, self.core))
        if not isinstance(self.scatter_parts, (list, tuple)) or \
                any(q not in SCATTER_PARTS for q in self.scatter_parts) or \
                len(set(self.scatter_parts)) != len(self.scatter_parts):
            raise ValueError('scatter_parts %r: distinct names among %s' % (self.scatter_parts,
                                                                           ', '.join(SCATTER_PARTS)))
        if self.scatter != 'none' and not len(self.scatter_parts):
            raise ValueError("scatter %r with no scatter_parts: hold at least one part, or use scatter 'none'" %
                             self.scatter)
        if self.scatter != 'none' and self.beam_kev is None:
            raise ValueError("scatter %r: give beam_kev, each point's beam energy (keV)" % self.scatter)
        if self.scatter != 'none':
            b = np.asarray(self.beam_kev, float)
            if np.any(np.isfinite(b)) and float(np.nanmax(b)) > 200.0:
                raise ValueError('beam_kev up to %g: give it in keV (it looks like eV)' % float(np.nanmax(b)))
            if self.edge_kev is not None and not 0.0 < float(self.edge_kev) < 200.0:
                raise ValueError('edge_kev %r: give it in keV, finite and positive' % (self.edge_kev,))
        if self.shape_pull is not None:
            if not isinstance(self.shape_pull, dict) or any(nm not in pars or not (np.isfinite(v) and v > 0)
                                                            for nm, v in self.shape_pull.items()):
                raise ValueError('shape_pull %r: a dict of positive widths by the names among %s (shape %r, core %r)'
                                 % (self.shape_pull, ', '.join(pars) or 'none', self.shape, self.core))
        if self.shape_pull_target not in PULL_TARGETS:
            raise ValueError('shape_pull_target %r: one of %s' % (self.shape_pull_target, ', '.join(PULL_TARGETS)))
        if self.prior_kev is not None and (len(self.prior_kev) != 2 or min(self.prior_kev) <= 0):
            raise ValueError('prior_kev %r: two positive widths (keV), or None' % (self.prior_kev,))
        lo, hi = self.fwhm_bounds
        if not 0 < lo < hi:
            raise ValueError('fwhm_bounds %r: 0 < low < high' % (self.fwhm_bounds,))
        if self.width not in WIDTHS:
            raise ValueError('width %r: use one of %s' % (self.width, ', '.join(WIDTHS)))
        if self.width == 'fixed' and not (np.isfinite(self.fixed_fwhm_kev) and self.fixed_fwhm_kev > 0):
            raise ValueError("width 'fixed' with fixed_fwhm_kev %r: give the FWHM, keV, above 0"
                             % (self.fixed_fwhm_kev,))
        if not (np.isfinite(self.noise_kev) and self.noise_kev >= 0):
            raise ValueError("noise_kev %r: the detector's noise FWHM, keV, 0 or above" % (self.noise_kev,))
        for name, value, allowed in (('peaks', self.peaks, PEAKS), ('family_lines', self.family_lines, FAMILY_MODES),
                                     ('family_ratios', self.family_ratios, FAMILY_RATIOS),
                                     ('weights', self.weights, WEIGHTS), ('centre', self.centre, CENTRES),
                                     ('line_test', self.line_test, LINE_TESTS),
                                     ('fallback_core', self.fallback_core, FALLBACK_CORES)):
            if value not in allowed:
                raise ValueError('%s %r: use one of %s' % (name, value, ', '.join(allowed)))
        if self.family is not None and not targets.known(self.family):
            raise ValueError("family %r: a family of the line table ('Cu K', 'Nd L'), or None" % (self.family,))
        if self.target is not None and not targets.known(self.target):
            raise ValueError("target %r: a family of the line table ('Cu K', 'Nd L'), or None" % (self.target,))
        if self.detector_at_kev is not None and not (np.isfinite(float(self.detector_at_kev)) and
                                                     float(self.detector_at_kev) > 0):
            raise ValueError('detector_at_kev %r: an energy, keV, above 0, or None' % (self.detector_at_kev,))
        if self.n_elements is not None and not (float(self.n_elements) == int(self.n_elements) and
                                                int(self.n_elements) >= 1):
            raise ValueError('n_elements %r: the detector\'s number of elements, 1 or more, or None'
                             % (self.n_elements,))
        if self.family_lines != 'none' and self.beam_kev is not None:
            b = np.asarray(self.beam_kev, float)
            if np.any(np.isfinite(b)) and float(np.nanmax(b)) > 200.0:
                raise ValueError('beam_kev up to %g: give it in keV (it looks like eV)' % float(np.nanmax(b)))
        return self


#: one peak of a ``_Shape``: its centre and FWHM with their errors (keV), its profile (``peaks._profile``'s name)
#: and eta
_ShapePeak = namedtuple('_ShapePeak', 'centre centre_err fwhm fwhm_err shape eta')


@dataclass(frozen=True)
class _Shape:
    """The series' shape every point holds, found by the line test (``ElementsOptions.line_test`` 'on'; #739 step 8,
    module docs "The line test, the fallback and the limits"): Fit lines' series fit, or its fallback's shape. Private:
    #739 step 7's interim ``HeldShape`` handed in from outside, and step 8 removed it once the engine chose the shape
    itself.

    The shape only, never an area, a height or an error of one: ``peaks``, each a ``_ShapePeak`` (centre and FWHM with
    their errors, as Fit lines' spectra carry the series sum's, #627; the profile and eta), in the series fit's order;
    ``line``, the line's index among them; ``window`` and ``x0``, ``xs`` (the background's scale, u = (x - x0) / xs);
    ``fix_centres``, the centres held at the asked energies (Fit lines' fallback: their errors nan, as Fit lines');
    ``fallback``, Fit lines' fallback kind ('' none, 'asked', 'centre', 'scaled'), for the words."""
    peaks: tuple
    line: int
    window: tuple
    x0: float
    xs: float
    fix_centres: bool = False
    fallback: str = ''

    @classmethod
    def of(cls, fit, line=None, fallback=''):
        """The shape of ``fit``, a ``peaks.FitResult`` (e.g. Fit lines' sum, ``fit_line_series``' 'ref'), with its line
        at index ``line`` (None: ``peaks.line_index`` of its options' centres) and Fit lines' ``fallback`` kind."""
        o = fit.options
        j = peaks.line_index(fit, o.centres if o is not None else ()) if line is None else int(line)
        return cls(tuple(_ShapePeak(float(p.centre), float(p.centre_err), float(p.fwhm), float(p.fwhm_err), p.shape,
                                    float(p.eta)) for p in fit.peaks),
                   j, (float(fit.window[0]), float(fit.window[1])), float(fit.x0), float(fit.xs),
                   bool(o is not None and o.fix_centres), str(fallback or ''))


@dataclass
class ElementsFit:
    method: str
    total: list
    each: list
    combined: list
    flags: list
    point_flags: list
    shape: tuple
    window: tuple
    options: ElementsOptions
    notes: str = ''
    line_shape: dict = field(default_factory=dict)   # kind, free, the sum's and each element's shape parameters
    scatter: dict = field(default_factory=dict)      # kind; the sum's and each element's source and ScatterShape
    # each fit's degrees of freedom (its window's channels less its fitted parameters, at least 1; the pull's two
    # residuals not counted): 'total' per point, 'each' [element][point] (None where absent); with chi2_dof, the
    # Pearson chi2 itself (LSS_Reader2 #636's compare: the F test between nested presets and the QAIC)
    dof: dict = field(default_factory=dict)
    # each fit's fitted parameters, as 'dof' (the dof's clamp at 1 aside, the window's channels less the dof)
    fitted: dict = field(default_factory=dict)
    # each fit's count scale k (sigma^2 / value, with the dead-time factor), as 'dof': the fit's counts are value / k,
    # so its Pearson residuals are (value - model) / sqrt(k model) and its deviance is taken on value / k
    scale: dict = field(default_factory=dict)
    # what the series fixes for every point (the line's window and shape, the sum's start at each point, the held
    # scatter and its record, the line shape's parameters, the method's words): ``held_from`` / ``fit_point``
    series: dict = field(default_factory=dict)
    # the line test's record (#739 step 8; empty with line_test 'off'): refused (Fit lines' reason where the sum's
    # line was not used, as Fit lines reports it: '' where its fallback gave a number), fallback (its words),
    # fallback_kind ('', 'asked', 'centre', 'scaled'), fit_lines_refuses (Fit lines would give no number here; the
    # engine does), unchecked ('' or, with the fallback off where the line test failed, 'found': the sum's line as
    # found, 'asked': at the asked energy), delta_chi2, limits (``line_limits``' rows, the sum's), width_err (the sum's
    # per point, or None), width_err_each ([element][point], or None), noise (dict kev, source, measured), edge_lines
    # (keV), notes; and, for Fit lines' result (#739 step 9b), options (the series fit's options as used), width_at
    # (keV, where the width was the detector's; else None) and j (the line's index in ``series_ref``)
    line_test: dict = field(default_factory=dict)
    # the series fit of the sum (a peaks.FitResult: Fit lines' 'ref'; with the line test, its 'ref' or its fallback's;
    # None where the series' sum could not be fitted or a series was handed in; #739 step 9a, for fitcore.model)
    series_ref: object = None


@dataclass
class ShapedFitResult(peaks.FitResult):
    """A ``peaks.FitResult`` whose line has a step and maybe a low-side tail, or a core other than a Gaussian
    (``line_shape``: ``kind`` and its parameters ``tail``, ``tail_kev``, ``step``; ``core`` and ``eta`` where the core
    is not a Gaussian), so that ``model`` draws them. Its peak's ``height`` is the core's, its ``shape`` and ``eta``
    the core's (as Fit lines' peaks), its ``area`` the line's (the core and the tail, never the step: module docs).
    With the scatter held
    (``held``: its energies and values in the spectrum's units on the window; ``scatter``: its shift, sizes and
    sizing fit), ``model`` adds it, ``held_at`` gives it alone, and ``background_at`` stays the straight background.
    With the Si escape fitted (#739 step 5; ``escape``: x and y, its term on the window in the spectrum's units; size,
    the factor on Reed's fraction, and its error; shift, keV from Reed's place), ``model`` adds it too and
    ``escape_at`` gives it alone."""
    line_shape: dict = field(default_factory=dict)
    held: tuple = ()
    scatter: dict = field(default_factory=dict)
    escape: dict = field(default_factory=dict)

    def held_at(self, x):
        x = np.asarray(x, float)
        if not self.held:
            return np.zeros_like(x)
        return np.interp(x, self.held[0], self.held[1], left=0.0, right=0.0)

    def escape_at(self, x):
        """The fitted Si escape's term at ``x`` (zeros without one, and outside the window)."""
        x = np.asarray(x, float)
        if not self.escape:
            return np.zeros_like(x)
        return np.interp(x, self.escape['x'], self.escape['y'], left=0.0, right=0.0)

    def model(self, x):
        x = np.asarray(x, float)
        p = self.peaks[0]
        out = self.background_at(x) + _line(x, p.height, p.centre, p.fwhm, self.line_shape['kind'], self.line_shape)
        for q in self.peaks[1:]:                        # #739 step 4: the family's groups and the other peaks
            out = out + _line(x, q.height, q.centre, q.fwhm, self.line_shape['kind'], self.line_shape)
        out = out + self.held_at(x)
        return out + self.escape_at(x) if self.escape else out


def _sigma_of(w):
    return w / math.sqrt(8 * math.log(2))


def _powers(terms):
    """The background's powers of u, increasing, for ``terms`` (names of ``TERMS``)."""
    return tuple(sorted(TERMS[t] for t in terms))


def _columns(u, powers):
    """The background's columns, u**p for each power (p 0: ones, p 1: u itself, so that the straight background
    computes as today's, bit for bit)."""
    return [np.ones_like(u) if p == 0 else u if p == 1 else u ** p for p in powers]


def _poly(coef, cols, u):
    """sum coef_i cols_i (zeros like ``u`` with no term)."""
    if not len(cols):
        return np.zeros_like(u)
    out = coef[0] * cols[0]
    for c, col in zip(coef[1:], cols[1:]):
        out = out + c * col
    return out


def _dense(coef, powers):
    """Coefficients over ``powers`` as one vector in increasing powers from 0, zeros where a power is left out (as
    ``peaks.FitResult.background``)."""
    if not len(powers):
        return np.zeros(0)
    out = np.zeros(max(powers) + 1)
    out[list(powers)] = np.asarray(coef, float)
    return out


def _free_names(opt):
    """The shape's parameters freed at each point (``ElementsOptions.shape_free``), in ``_pars_of`` order."""
    if opt.shape_free is True:
        return _pars_of(opt.shape, opt.core)
    if not opt.shape_free:
        return ()
    return tuple(nm for nm in _pars_of(opt.shape, opt.core) if nm in opt.shape_free)


def _unit_area(sp):
    """The line's core's area per unit height and unit FWHM, for the shape parameters ``sp`` (``core``, absent for a
    Gaussian, and a pseudo-Voigt's ``eta``): the Gaussian's, the Lorentzian's (pi / 2), or the pseudo-Voigt's mix of
    the two (Fit lines' areas, ``peaks._area``)."""
    core = sp.get('core', 'gaussian')
    if core == 'gaussian':
        return _GAREA
    if core == 'lorentzian':
        return _LAREA
    eta = float(sp['eta'])
    return eta * _LAREA + (1.0 - eta) * _GAREA


def _core_profile(d, w, g, sp):
    """The core of unit height at the distances ``d`` from its centre, of FWHM ``w``, for ``sp``'s core: the Gaussian
    ``g`` itself, the Lorentzian 1 / (1 + (2 d / w)^2), or the pseudo-Voigt eta L + (1 - eta) g (Fit lines' profiles,
    ``peaks._profile``)."""
    core = sp.get('core', 'gaussian')
    if core == 'gaussian':
        return g
    lor = 1.0 / (1.0 + (2.0 * d / w) ** 2)
    if core == 'lorentzian':
        return lor
    eta = float(sp['eta'])
    return eta * lor + (1.0 - eta) * g


def _pull_words(pr):
    if pr is None or not any(math.isfinite(v) for v in pr):
        return 'no pull'
    return 'pull: ' + ', '.join('%.0f eV on the %s' % (1e3 * v, nm) if math.isfinite(v) else 'none on the %s' % nm
                                for v, nm in zip(pr, ('centre', 'FWHM')))


def _line(x, h, c, w, kind, sp):
    """The line's counts per channel at ``x``: a core of height ``h``, centre ``c`` and FWHM ``w`` (``sp``'s ``core``:
    a Gaussian where absent, a Lorentzian, or a pseudo-Voigt of Lorentzian share ``eta``), with the shape ``kind``'s
    step and tail (``sp``: ``tail``, ``tail_kev``, ``step``). The line's area L (the core and the tail) is
    h w a / (1 - tail), a the core's area per unit height and FWHM (``_unit_area``); the step's height below the line
    is step x L per keV; the tail is the Hypermet exponential convolved with the Gaussian of the line's FWHM,
    t L exp(d/b + s^2/2b^2) erfc(d/(sqrt2 s) + s/(sqrt2 b)) / 2b, written as exp(-d^2/2s^2) erfcx(z) where z >= 0 so
    that it cannot overflow (the two forms are equal). The step and the tail are the detector's, so they keep that
    Gaussian whatever the core (module docs, "The line's core")."""
    d = x - c
    g = np.exp(-_G * d ** 2 / w ** 2)
    if 'core' in sp:
        g = _core_profile(d, w, g, sp)
    if kind == 'gauss':
        return h * g
    t = float(sp.get('tail', 0.0)) if kind in _TAILED else 0.0
    area = h * w * _unit_area(sp) / (1.0 - t)
    s = _sigma_of(w)
    out = h * g + float(sp['step']) * area * 0.5 * erfc(d / (_S2 * s)) if kind in _STEPPED else h * g
    if kind in _TAILED:
        b = float(sp['tail_kev'])
        z = d / (_S2 * s) + s / (_S2 * b)
        val = np.empty_like(d)
        pos = z >= 0
        val[pos] = np.exp(-d[pos] ** 2 / (2 * s * s)) * erfcx(z[pos])
        val[~pos] = np.exp(d[~pos] / b + s * s / (2 * b * b)) * erfc(z[~pos])
        out = out + t * area * val / (2 * b)
    return out


class _Model:
    """mu = line(x; h, c, w, shape) + background (counts), u = (x - x0) / xs. ``kind`` 'own': sum_p b_p u^p over
    ``powers`` (today's, (0, 1): b0 + b1 u); 'scale': beta B(u), B the sum's background over the same powers with
    coefficients ``B``; 'held': s B(u) with s held. ``shape``: one of ``LINE_SHAPES`` ('gauss' on the Gaussian
    core: h g, today's model, with its analytic derivatives); ``core``: one of ``CORES``; ``sp``: the shape's held
    parameters; ``free``: the shape's parameters fitted instead, appended to theta after the background's in this
    order; ``fixed``: counts per channel added and not fitted (the held scatter), or None; ``held_w``: the FWHM held
    (keV; theta keeps its place, the model ignores it and its derivative is 0: ``_poisson_map`` leaves it out of
    the fit), or None (fitted); ``comp``: the family's line groups beside the line (#739 step 4), dict(de (keV from
    the line's centre, moving with it), ratio (the table's intensity over the line's at this point), s (the detector
    width's ratio there over the line's), how (``FAMILY_RATIOS``)), or None; ``others``: other peaks of the series'
    sum, [(centre, FWHM)] held, each its own height. Their parameters follow the shape's in theta: a height per group
    ('free') or one scale ('group'; 'table' adds none), then a height per other peak. Each takes the line's shape.
    ``tmpl``: the Si escape's template on the window, in the fit's counts (#739 step 5: ``fluorescence.escape_template``
    at the series' sum's offset), or None; its parameter is theta's last (``t_idx``), after all the others. The model
    holds the template scaled to a peak of 1 (``t_scale``, ``_t_scale``), so that its column weighs like the others':
    unscaled, a template of a few hundredths of a count (an energy scan's low beams) fell under the pseudo-inverse's
    cut and its error came out 0. Theta holds the size times ``t_scale``: ``esc_size`` and ``esc_param`` convert."""

    def __init__(self, x, u, kind, B=None, held=None, shape='gauss', sp=None, free=(), fixed=None, powers=(0, 1),
                 core='gaussian', held_w=None, comp=None, others=(), tmpl=None, held_c=None):
        self.x, self.u, self.kind = x, u, kind
        self.held_c = None if held_c is None else float(held_c)     # #739 step 7: the centre held, or None
        self.fixed = None if fixed is None else np.asarray(fixed, float)
        self.powers = tuple(powers)
        self.cols = _columns(u, self.powers)
        self.B = None if B is None else _poly(B, self.cols, u)
        self.Bc, self.held = B, held
        self.shape, self.sp, self.free = shape, dict(sp or {}), tuple(free)
        self.core = core
        self.plain = shape == 'gauss' and core == 'gaussian'        # today's model, with its analytic derivatives
        self.nb = {'own': len(self.powers), 'scale': 1, 'held': 0}[kind]
        self.held_w = None if held_w is None else float(held_w)
        self.comp = comp if comp is not None and len(comp['de']) else None
        self.others = tuple(others)
        self.n_comp = 0 if self.comp is None else {'table': 0, 'free': len(self.comp['de']), 'group': 1}[
            self.comp['how']]
        self.extra0 = 3 + self.nb + len(self.free)            # theta's first companion parameter
        self.t_scale = 1.0 if tmpl is None else _t_scale(tmpl)
        self.tmpl = None if tmpl is None else np.asarray(tmpl, float) / self.t_scale
        self.t_idx = self.extra0 + self.n_comp + len(self.others)    # the escape's size, where there is a template
        if self.comp is not None or self.others:
            self.plain = False

    def esc_size(self, th):
        """The escape's size at ``th`` (the template's factor: x Reed's fraction where the template is his)."""
        return float(th[self.t_idx]) / self.t_scale

    def esc_param(self, size):
        """Theta's escape parameter for the size ``size``."""
        return float(size) * self.t_scale

    def comp_heights(self, th):
        """Each family group's height at ``th``."""
        c = self.comp
        base = th[0] * np.asarray(c['ratio'], float) / np.asarray(c['s'], float)
        if c['how'] == 'table':
            return base
        if c['how'] == 'group':
            return th[self.extra0] * base
        return np.asarray(th[self.extra0:self.extra0 + len(c['de'])], float)

    def _lines(self, th):
        """The line and its companions, counts per channel."""
        w, sp = self._w(th), self.shape_of(th)
        out = _line(self.x, th[0], th[1], w, self.shape, sp)
        if self.comp is not None:
            for hg, de, sg in zip(self.comp_heights(th), self.comp['de'], self.comp['s']):
                out = out + _line(self.x, hg, th[1] + de, w * sg, self.shape, sp)
        for i, (co, wo) in enumerate(self.others):
            out = out + _line(self.x, th[self.extra0 + self.n_comp + i], co, wo, self.shape, sp)
        return out

    def extra_peaks(self, th, cov):
        """[(centre, its error, FWHM, its error, height, its error, area, its error)] of the companions (the family's
        groups, then the other peaks), counts per channel; the errors from the covariance by the gradients (central
        differences)."""
        th = np.asarray(th, float)
        sp = self.shape_of(th)
        out = []

        def grad(f):
            g = np.zeros(len(th))
            for i in range(len(th)):
                step = 1e-6 * max(abs(th[i]), 1e-3)
                qp, qm = th.copy(), th.copy()
                qp[i] += step
                qm[i] -= step
                g[i] = (f(qp) - f(qm)) / (2 * step)
            return g

        def err(f):
            g = grad(f)
            return math.sqrt(max(float(g @ cov @ g), 0.0))

        def area_of(h, w, q):
            sq = self.shape_of(q)
            t = sq.get('tail', 0.0) if self.shape in _TAILED else 0.0
            return h * w * _unit_area(sq) / (1.0 - t)
        if self.comp is not None:
            for g, (de, sg) in enumerate(zip(self.comp['de'], self.comp['s'])):
                fh = lambda q, g=g: float(self.comp_heights(q)[g])                       # noqa: E731
                fa = lambda q, g=g, sg=sg: area_of(fh(q), self._w(q) * sg, q)            # noqa: E731
                out.append((float(th[1] + de), math.sqrt(max(float(cov[1, 1]), 0.0)), float(self._w(th) * sg),
                            float(sg) * math.sqrt(max(float(cov[2, 2]), 0.0)), fh(th), err(fh), fa(th), err(fa)))
        for i, (co, wo) in enumerate(self.others):
            k = self.extra0 + self.n_comp + i
            fa = lambda q, k=k, wo=wo: area_of(q[k], wo, q)                              # noqa: E731
            out.append((float(co), 0.0, float(wo), 0.0, float(th[k]), math.sqrt(max(float(cov[k, k]), 0.0)),
                        fa(th), err(fa)))
        return out

    def _w(self, th):
        return th[2] if self.held_w is None else self.held_w

    def shape_of(self, th):
        """The shape's parameters at ``th`` (held and free), with ``kind`` (and ``core`` where it is not a
        Gaussian)."""
        sp = dict(self.sp, kind=self.shape)
        if self.core != 'gaussian':
            sp['core'] = self.core
        for i, nm in enumerate(self.free):
            sp[nm] = float(th[3 + self.nb + i])
        return sp

    def _bg(self, th):
        if self.kind == 'own':
            return _poly(th[3:3 + self.nb], self.cols, self.u)
        if self.kind == 'scale':
            return th[3] * self.B
        return self.held * self.B

    def area(self, th):
        """The line's area (counts x keV per channel, as peaks') and its gradient in theta."""
        h, w = th[0], self._w(th)
        sp = self.shape_of(th)
        t = sp.get('tail', 0.0) if self.shape in _TAILED else 0.0
        a = _unit_area(sp)
        g = np.zeros(len(th))
        g[0], g[2] = w * a / (1 - t), (h * a / (1 - t) if self.held_w is None else 0.0)
        if 'tail' in self.free:
            g[3 + self.nb + self.free.index('tail')] = h * w * a / (1 - t) ** 2
        if 'eta' in self.free:
            g[3 + self.nb + self.free.index('eta')] = h * w * (_LAREA - _GAREA) / (1 - t)
        return h * w * a / (1 - t), g

    def parts(self, th):
        h, c, w = th[0], th[1], self._w(th)
        g = np.exp(-_G * (self.x - c) ** 2 / w ** 2)
        if self.kind == 'own':
            bg = _poly(th[3:3 + self.nb], self.cols, self.u)
        elif self.kind == 'scale':
            bg = th[3] * self.B
        else:
            bg = self.held * self.B
        return h, c, w, g, bg

    def mu(self, th):
        if self.comp is not None or self.others:
            out = self._lines(th) + self._bg(th)
        elif not self.plain:
            out = _line(self.x, th[0], th[1], self._w(th), self.shape, self.shape_of(th)) + self._bg(th)
        else:
            h, c, w, g, bg = self.parts(th)
            out = h * g + bg
        if self.tmpl is not None:                        # #739 step 5: the escape's term, its size theta's last
            out = out + th[self.t_idx] * self.tmpl
        return out if self.fixed is None else out + self.fixed

    def jac(self, th):
        J = self._jac_line(th)
        J = J if self.tmpl is None else np.column_stack([J, self.tmpl])
        if self.held_c is not None:                      # #739 step 7: a held centre is no parameter, as a held FWHM
            J = np.array(J, float)
            J[:, 1] = 0.0
        return J

    def _jac_line(self, th):
        """Every column of the Jacobian but the escape's (``jac``)."""
        if self.comp is not None or self.others:
            return self._jac_extra(th)
        if not self.plain:
            return self._jac_shaped(th)
        h, c, w, g, bg = self.parts(th)
        d = self.x - c
        cols = [g, h * g * 2 * _G * d / w ** 2,
                h * g * 2 * _G * d ** 2 / w ** 3 if self.held_w is None else np.zeros(len(self.x))]
        if self.kind == 'own':
            cols += self.cols
        elif self.kind == 'scale':
            cols += [self.B]
        return np.column_stack(cols)

    def _jac_shaped(self, th):
        """The line is linear in h; its centre, FWHM and free shape parameters by central differences (steps of 1e-6
        of the parameter's scale, at least 1e-9; the line is smooth in each, also just past a bound)."""
        th = np.asarray(th, float)
        sp = self.shape_of(th)
        line = lambda q: _line(self.x, q[0], q[1], self._w(q), self.shape, self.shape_of(q))   # noqa: E731
        cols = [_line(self.x, 1.0, th[1], self._w(th), self.shape, sp)]
        idx = [1, 2] + [3 + self.nb + i for i in range(len(self.free))]
        num = {2: np.zeros(len(self.x))} if self.held_w is not None else {}
        for i in idx:
            if i in num:
                continue
            step = 1e-6 * max(abs(th[i]), 1e-3)
            qp, qm = th.copy(), th.copy()
            qp[i] += step
            qm[i] -= step
            num[i] = (line(qp) - line(qm)) / (2 * step)
        cols += [num[1], num[2]]
        if self.kind == 'own':
            cols += self.cols
        elif self.kind == 'scale':
            cols += [self.B]
        cols += [num[i] for i in idx[2:]]
        return np.column_stack(cols)

    def _jac_extra(self, th):
        """With companions: every line parameter (the height, centre, FWHM, the free shape's, the companions') by
        central differences of the line and its companions (``_jac_shaped``'s steps), the background's analytic."""
        th = np.asarray(th, float)
        idx = [0, 1, 2] + list(range(3 + self.nb, self.t_idx))
        num = {2: np.zeros(len(self.x))} if self.held_w is not None else {}
        for i in idx:
            if i in num:
                continue
            step = 1e-6 * max(abs(th[i]), 1e-3)
            qp, qm = th.copy(), th.copy()
            qp[i] += step
            qm[i] -= step
            num[i] = (self._lines(qp) - self._lines(qm)) / (2 * step)
        cols = [num[0], num[1], num[2]]
        if self.kind == 'own':
            cols += self.cols
        elif self.kind == 'scale':
            cols += [self.B]
        cols += [num[i] for i in range(3 + self.nb, self.t_idx)]
        return np.column_stack(cols)

    def background_coef(self, th):
        """The background's coefficients in u from power 0 up, counts (zeros for a power left out)."""
        if self.kind == 'own':
            return _dense(th[3:3 + self.nb], self.powers)
        s = th[3] if self.kind == 'scale' else self.held
        return s * _dense(self.Bc, self.powers)


def _bounds(kind, window, fwhm_bounds, free=(), n_own=2, n_extra=0):
    """Each parameter's bounds; ``n_own``: the 'own' background's number of terms; ``n_extra``: the companions'
    parameters after the shape's (unbounded: heights and a scale may go negative, as the line's height)."""
    lo = [-np.inf, window[0], fwhm_bounds[0]] + {'own': [-np.inf] * n_own, 'scale': [-np.inf], 'held': []}[kind]
    hi = [np.inf, window[1], fwhm_bounds[1]] + {'own': [np.inf] * n_own, 'scale': [np.inf], 'held': []}[kind]
    lo += [_SHAPE_BOUNDS[nm][0] for nm in free] + [-np.inf] * n_extra
    hi += [_SHAPE_BOUNDS[nm][1] for nm in free] + [np.inf] * n_extra
    return np.array(lo, float), np.array(hi, float)


def _poisson_map(m, n, th0, lo, hi, prior, shape_prior=None, sig=None):
    """Poisson maximum likelihood of ``m`` on counts ``n`` from ``th0``, with ``prior`` (c0, w0, sc, sw) or None: least
    squares on the deviance residuals (their sum of squares is the Cash statistic less a constant) plus the prior's.
    ``sig``: None (Poisson), or each channel's sigma in the same counts (#739 step 6, the weights 'data',
    ``_data_sigma``): least squares on (n - model) / sig instead, with no floor (#705's rule and its profile are
    Poisson's), the chi2/dof the weighted one.
    ``shape_prior``: None, or [(index, target, width)] pulls on freed shape parameters (``ElementsOptions.shape_pull``),
    added the same way. Returns (theta, covariance, chi2/dof (Pearson), dof, [indices at a bound], converged, the
    prior's share of the centre's and of the FWHM's information, the chi2/dof over the live channels: Pearson's over
    the channels whose model is above the floor, on the same dof, #810's live-channel guard; the weighted one with
    ``sig``). A model with its FWHM held (``m.held_w``, #739 step
    3) leaves the FWHM out: theta holds the held value there, the covariance's row and column are 0, the dof count
    one parameter fewer, and the prior pulls the centre only. A held centre (``m.held_c``, #739 step 7) is left out
    the same way, and the prior pulls the FWHM only."""
    from scipy.optimize import least_squares
    held_w = getattr(m, 'held_w', None)
    held_c = getattr(m, 'held_c', None)
    keep = None                                      # the parameters fitted: all, or all but a held FWHM or centre
    if held_w is not None or held_c is not None:
        keep = np.ones(len(th0), bool)
        if held_w is not None:
            keep[2] = False
        if held_c is not None:
            keep[1] = False
        if prior is not None:
            prior = (prior[0], held_w if held_w is not None else prior[1],
                     math.inf if held_c is not None else prior[2], math.inf if held_w is not None else prior[3])

    def res(th):
        raw = np.asarray(m.mu(th), float)
        if sig is not None:                      # #739 step 6: data weights, no floor
            r = (n - raw) / sig
        else:
            mu = np.maximum(raw, _FLOOR)
            t = np.where(n > 0, n * np.log(np.maximum(n, _FLOOR) / mu), 0.0)
            d = np.maximum(2 * (mu - n + t), 0.0)
            r = np.sign(n - mu) * np.sqrt(d)
            under = raw < _FLOOR                 # #705: below the floor, a model the data cannot have costs more
            if under.any():                      # the further it goes (as above it), so the fit is pushed back
                r = np.where(under, np.where(n > 0, 1.0, -1.0) * np.sqrt(d + 2 * np.maximum(_FLOOR - raw, 0.0)), r)
        if prior is not None:
            r = np.concatenate([r, [(th[1] - prior[0]) / prior[2], (th[2] - prior[1]) / prior[3]]])
        if shape_prior:
            r = np.concatenate([r, [(th[i] - t) / sw for i, t, sw in shape_prior]])
        return r

    span = np.where(np.isfinite(hi - lo), hi - lo, 0.0)
    inside = lambda t: np.clip(np.asarray(t, float), lo + 1e-6 * span, hi - 1e-6 * span)   # noqa: E731
    th0 = inside(th0)
    if held_c is not None:                           # the held centre stays exactly where it is held
        th0[1] = held_c
    if sig is None and _floored(m, n, th0, every=True):     # #705: a start on the floor's plateau never moves
        th0 = inside(_data_start(m, n, th0))

    def fit(t):
        try:
            if keep is None:
                r = least_squares(res, t, bounds=(lo, hi), method='trf', x_scale='jac', max_nfev=4000)
                return r.x, bool(r.success)
            full = np.array(t, float)                # a held FWHM is no parameter: a constant column slows trf

            def res_k(q):
                full[keep] = q
                return res(full)
            r = least_squares(res_k, full[keep], bounds=(lo[keep], hi[keep]), method='trf', x_scale='jac',
                              max_nfev=4000)
            out = np.array(t, float)
            out[keep] = r.x
            return out, bool(r.success)
        except (ValueError, np.linalg.LinAlgError):
            return t, False
    th, ok = fit(th0)
    if sig is None and _floored(m, n, th):       # #705: still on the floor where there are counts: from the data
        th2, ok2 = fit(inside(_data_start(m, n, th)))
        if not _floored(m, n, th2) or np.sum(res(th2) ** 2) < np.sum(res(th) ** 2):
            th, ok = th2, ok2
        ok = ok and not _floored(m, n, th)
    raw = np.asarray(m.mu(th), float)
    mu = np.maximum(raw, _FLOOR)
    J = m.jac(th)
    live = _live(raw) if sig is None else np.ones(len(raw), bool)
    if sig is not None:                          # #739 step 6: data weights' information
        info = J.T @ (J / (sig * sig)[:, None])
    elif live.all():
        info = J.T @ (J / mu[:, None])
    else:                                        # #705: a channel on the floor adds no curvature to the fit's objective
        info = J[live].T @ (J[live] / mu[live, None])
    pinfo = np.zeros_like(info)
    if prior is not None:
        pinfo[1, 1], pinfo[2, 2] = 1 / prior[2] ** 2, 1 / prior[3] ** 2
    for i, _t, sw in shape_prior or ():
        pinfo[i, i] += 1 / sw ** 2
    cov = np.linalg.pinv(info + pinfo)
    if not live.all():
        cov = _profiled(res, th, cov, lo, hi, keep)
    share = (0.0, 0.0)
    if prior is not None:
        share = (float(pinfo[1, 1] / max(info[1, 1] + pinfo[1, 1], 1e-300)),
                 float(pinfo[2, 2] / max(info[2, 2] + pinfo[2, 2], 1e-300)))
    dof = max(len(n) - len(th) + (held_w is not None) + (held_c is not None), 1)
    if sig is not None:
        chi2 = float(np.sum(((n - raw) / sig) ** 2) / dof)
        chi2_live = chi2
    else:
        chi2 = float(np.sum((n - mu) ** 2 / mu) / dof)
        # #810, the live-channel guard: one count where the model is held at the floor adds 1/_FLOOR (1e9) to Pearson's
        # sum; the guard
        # judges the channels above it, as the information does (#705)
        chi2_live = chi2 if live.all() else float(np.sum((n[live] - mu[live]) ** 2 / mu[live]) / dof)
    at = [i for i in range(len(th)) if span[i] > 0 and (th[i] - lo[i] < 1e-5 * span[i] or hi[i] - th[i] < 1e-5 * span[i])]
    for i, t, _sw in shape_prior or ():          # #773: ended on the bound its pull's target sits on (module docs, 5)
        if i in at and ((th[i] - lo[i] < 1e-5 * span[i] and t - lo[i] < 1e-5 * span[i]) or
                        (hi[i] - th[i] < 1e-5 * span[i] and hi[i] - t < 1e-5 * span[i])):
            at.remove(i)
    if held_w is not None:
        th = np.array(th, float)
        th[2] = held_w
        cov = np.array(cov, float)
        cov[2, :] = 0.0
        cov[:, 2] = 0.0
        at = [i for i in at if i != 2]
    if held_c is not None:
        th = np.array(th, float)
        th[1] = held_c
        cov = np.array(cov, float)
        cov[1, :] = 0.0
        cov[:, 1] = 0.0
        at = [i for i in at if i != 1]
    return th, cov, chi2, dof, at, ok, share, chi2_live


def _floored(m, n, th, every=False):
    """#705 (the per-element fits' errors near 1e-9): whether the model at ``th`` is at its floor (``_FLOOR``) in the
    channels with counts: in every one of them (``every``), or in any. On that floor the deviance residuals do not
    change with theta, so a start there never moves (``least_squares`` stops at once, 'converged'), and the Fisher
    information, divided by a model of 1e-9, makes the errors about 1e-5 of the honest ones."""
    has = np.asarray(n) > 0
    if not has.any():
        return False
    low = np.asarray(m.mu(th), float)[has] <= _FLOOR
    return bool(low.all() if every else low.any())


def _live(raw):
    """#705: the channels where the model ``raw`` (before the floor) is above the floor. Only they give the fit's
    objective curvature; one on the floor gave the Fisher information a term divided by 1e-9."""
    return np.asarray(raw, float) > _FLOOR


def _profiled(res, th, cov, lo, hi, keep=None):
    """#705: the covariance ``cov`` of the fit at ``th`` (residuals ``res``, bounds ``lo``, ``hi``) where the model
    reached its floor somewhere. There the deviance is not quadratic in the line's height (a negative line dug into
    channels with no counts at almost no cost), and the information's error was up to 11 times too small on a real
    scan. The height's error becomes the larger of the information's and the profile likelihood's half-width (the
    deviance up by 1, the other parameters refitted, the wider side: errors that err large, as the owner prefers), and
    the covariance's row and column of the height are scaled to it, keeping its correlations. ``keep``: the parameters
    fitted (None: all; a held FWHM is left out, #739 step 3).

    #789 (a fit must never refuse): each refit starts from the fit's own parameters, nudged 1e-6 of their span inside
    their bounds. Where one sits on its bound with a steep deviance (a synthetic edge scan with a wide box: deviance
    1.2e7, a shape parameter at 0.5), that nudge alone cost 1.94, the refit could not climb back, and the profile at
    the fitted height read +0.94 above the fit plus 1 instead of -1: ``brentq`` got no sign change and raised. So the
    refit at the fitted height is done first, and where it lands more than half a unit above the fit, the profile is
    measured from it (like with like; elsewhere the reference is the fit's own deviance, as before, to the bit). A
    bracket that has no sign change all the same takes the half-width as far as it was followed, as a flat profile
    does: it errs large, never refuses."""
    from scipy.optimize import brentq, least_squares
    sd = math.sqrt(max(float(cov[0, 0]), 0.0))
    step = sd if np.isfinite(sd) and sd > 0 else max(abs(float(th[0])), 1.0) * 1e-3
    d0 = float(np.sum(res(th) ** 2))
    span = np.where(np.isfinite(hi - lo), hi - lo, 0.0)
    idx = np.arange(1, len(th)) if keep is None else np.flatnonzero(np.asarray(keep, bool)[1:]) + 1
    lo1, hi1 = np.asarray(lo, float)[idx], np.asarray(hi, float)[idx]
    st = np.clip(np.asarray(th, float)[idx], lo1 + 1e-6 * span[idx], hi1 - 1e-6 * span[idx])

    def at(h, t):
        if keep is None:
            return np.r_[h, t]
        q = np.array(th, float)
        q[0], q[idx] = h, t
        return q

    def height(sgn, f):
        return min(max(float(th[0]) + sgn * f * step, float(lo[0])), float(hi[0]))

    def excess(h):
        try:
            r = least_squares(lambda t: res(at(h, t)), st, bounds=(lo1, hi1), method='trf', x_scale='jac',
                              max_nfev=2000)
            return float(np.sum(r.fun ** 2)) - d0 - 1.0
        except (ValueError, np.linalg.LinAlgError):
            return 1e300
    base = excess(float(th[0]))                  # #789: the refit at the fitted height, -1 where it finds the fit again
    if -0.5 < base < 1e299:                      # it lands above the fit: the profile is measured from it
        d0 += base + 1.0
    half = 0.0
    for sgn in (1.0, -1.0):
        g = 1.0
        while True:
            h = height(sgn, g)
            e = excess(h)
            if e >= 0 or h in (float(lo[0]), float(hi[0])) or g >= 1e4:
                break
            g *= 2
        if e >= 0:
            try:
                f = brentq(lambda f: excess(height(sgn, f)), g / 2 if g > 1 else 0.0, g, xtol=0.05)
                half = max(half, abs(height(sgn, f) - float(th[0])))
            except ValueError:                   # #789: no sign change after all: as far as it was followed
                half = max(half, abs(h - float(th[0])))
        else:                                    # flat to a bound, or very far: as far as it was followed
            half = max(half, abs(h - float(th[0])))
    if half <= sd:
        return cov
    cov = np.array(cov, float)
    if sd > 0:
        cov[0, :] *= half / sd
        cov[:, 0] *= half / sd
    else:
        cov[0, 0] = half ** 2
    return cov


def _data_start(m, n, th):
    """#705: a start from the data where the seeded one lies on the model's floor, as the fits start without a seed:
    the line's height at least 0, an own background's constant term at the median count less the held part (at
    least a tenth of the mean count, so that the model is above 0 wherever there are counts) and its other terms at
    0, a scaled background at a scale of at least 1."""
    th = np.array(th, float)
    n = np.asarray(n, float)
    th[0] = max(th[0], 0.0)
    if m.kind == 'own' and m.nb:
        rest = n if m.fixed is None else n - m.fixed
        b0 = max(float(np.median(rest)), 0.1 * float(np.mean(n)))
        th[3:3 + m.nb] = [b0 if p == 0 else 0.0 for p in m.powers]
    elif m.kind == 'scale':
        th[3] = max(th[3], 1.0)
    return th


def _area_and_error(th, cov, k, m=None):
    if m is not None and not m.plain:
        a, g = m.area(th)
        return a * k, math.sqrt(max(float(g @ cov @ g), 0.0)) * k
    h, w = th[0], th[2]
    a = peaks._area(1.0, 1.0, 0.0, 'gaussian')            # area of a unit Gaussian of unit FWHM
    g = np.zeros(len(th))
    g[0], g[2] = a * w, a * h
    return a * h * w * k, math.sqrt(max(float(g @ cov @ g), 0.0)) * k


def _result(m, th, cov, chi2, dof, k, x0, xs, window, words, options, extra_err=0.0, held=None, escape=None,
            chi2_live=None):
    area, area_err = _area_and_error(th, cov, k, m)
    area_err = math.sqrt(area_err ** 2 + extra_err ** 2)
    sp = m.shape_of(th)
    eta = {'gaussian': 0.0, 'lorentzian': 1.0}.get(m.core, None)       # Fit lines' convention (peaks.fit)
    eta = float(sp['eta']) if eta is None else eta
    p = peaks.Peak(float(th[1]), math.sqrt(max(cov[1, 1], 0.0)), float(th[2]), math.sqrt(max(cov[2, 2], 0.0)),
                   float(th[0] * k), math.sqrt(max(cov[0, 0], 0.0)) * k, float(area), float(area_err), m.core, eta)
    more = []
    if m.comp is not None or m.others:                  # #739 step 4: the family's groups, then the other peaks
        more = [peaks.Peak(c, ce, w, we, h * k, he * k, a * k, ae * k, m.core, eta)
                for c, ce, w, we, h, he, a, ae in m.extra_peaks(th, cov)]
    args = ([p] + more, m.background_coef(th) * k, x0, xs, chi2, tuple(window), int(len(m.x)), True, '; '.join(words),
            options)
    if m.plain and m.fixed is None and m.tmpl is None:
        return peaks.FitResult(*args, chi2_live=chi2_live)
    extra = {} if m.fixed is None else dict(held=(np.asarray(m.x, float), m.fixed * k), scatter=dict(held or {}))
    if m.tmpl is not None:                              # #739 step 5: the escape's term, in the spectrum's units
        t = m.t_idx
        extra['escape'] = dict(x=np.asarray(m.x, float), y=float(th[t]) * m.tmpl * k, size=m.esc_size(th),
                               error=math.sqrt(max(float(cov[t, t]), 0.0)) / m.t_scale,
                               shift=float((escape or {}).get('shift', 0.0)))
    return ShapedFitResult(*args, line_shape=sp, chi2_live=chi2_live, **extra)


def _fit_shape(x, n, window, shape, c0, w0, fwhm_bounds, fixed=None, powers=(0, 1), core='gaussian', held_w=None,
               with_width=False, comp=None, others=(), tmpl=None, tmpl0=1.0):
    """The line's shape on a series' sum (``n``: counts on ``x``): every parameter free, a background of ``powers``
    (today's straight one: (0, 1)), on the core ``core``, from each start of ``_SHAPE_STARTS``. Kept: the converged
    start of the best deviance (of any start if none converged; a start whose fit is not finite is never kept). Returns
    (the shape's parameters, words: any at a bound or not converged), and with ``with_width`` the FWHM fitted too
    (keV; the held one where ``held_w`` is given). ``fixed``: counts on ``x`` held in the model (the summed scatter),
    or None; ``held_w``: the FWHM held (keV, #739 step 3), or None (fitted); ``comp``, ``others``: the family's groups
    and the series' other peaks fitted beside the line (``_Model``; #739 step 4), or None and (); ``tmpl``: the
    summed Si escape template on ``x`` (#739 step 5), a free term started at ``tmpl0``, or None."""
    wm = (x >= window[0]) & (x <= window[1])
    xw, nw = x[wm], n[wm]
    fw = None if fixed is None else np.asarray(fixed, float)[wm]
    tw = None if tmpl is None else _live_column(np.asarray(tmpl, float)[wm])
    x0, xs = 0.5 * (window[0] + window[1]), 0.5 * (window[1] - window[0])
    u = (xw - x0) / xs
    free = _pars_of(shape, core)
    rest = nw if fw is None else nw - fw
    tmpl0 = max(float(tmpl0), 0.0)                # the escape's size is never negative (module docs)
    rest = rest if tw is None else rest - tmpl0 * tw
    side = np.r_[rest[:5], rest[-5:]] if len(rest) >= 10 else rest
    b0 = float(np.median(side))
    w0 = min(max(w0, fwhm_bounds[0]), fwhm_bounds[1])
    h0 = max(float(nw.max() - (b0 if 0 in powers else 0.0)), 1.0)
    ex = _extra_start(comp, others, h0, [max(float(nw[int(np.argmin(np.abs(xw - co)))]) - b0, 1.0)
                                         for co, _ in others]) + ([] if tw is None else [float(tmpl0) * _t_scale(tw)])
    lo, hi = _bounds('own', window, fwhm_bounds, free, len(powers), len(ex))
    if tw is not None:
        lo[-1] = 0.0                                # the escape's size, theta's last
    starts = [[]]
    for nm in free:
        starts = [s + [v] for s in starts for v in _SHAPE_STARTS[nm]]
    bs = [b0 if p == 0 else 0.0 for p in powers]
    got = []
    for st in starts:
        m = _Model(xw, u, 'own', shape=shape, free=free, fixed=fw, powers=powers, core=core, held_w=held_w,
                   comp=comp, others=others, tmpl=tw)
        th, cov, chi2, dof, at, ok, share, _live = _poisson_map(m, nw, [h0, c0, w0] + bs + st + ex, lo, hi, None)
        mu = np.maximum(m.mu(th), _FLOOR)
        dev = float(2 * np.sum(mu - nw + np.where(nw > 0, nw * np.log(np.maximum(nw, _FLOOR) / mu), 0.0)))
        if np.isfinite(dev) and np.all(np.isfinite(th)):
            got.append((dev, m, th, at, ok))
    if not got:                                 # never a refusal: the shape's starts, as words say
        sp0 = {nm: _SHAPE_STARTS[nm][0] for nm in free}
        words = ['the shape on the sum: no start gave a finite fit; held at its starting values']
        return (sp0, words, held_w if held_w is not None else w0) if with_width else (sp0, words)
    pool = [g for g in got if g[4]] or got
    dev, m, th, at, ok = min(pool, key=lambda g: g[0])
    sp = m.shape_of(th)
    names = ['height', 'centre', 'fwhm'] + ['b%d' % p for p in powers] + list(free) + _extra_names(m)
    words = ['the shape on the sum: ' + w for w in _words(at, names, ok, (0.0, 0.0), 1.0)]
    if with_width:
        return {nm: sp[nm] for nm in free}, words, float(th[2])
    return {nm: sp[nm] for nm in free}, words


def _extra_start(comp, others, h0, other_heights):
    """The companions' starting parameters (``_Model``'s order): the family's groups' (none at the table's ratios;
    one scale 1 for 'group'; each group's table height for 'free', from the line's start ``h0``), then the other peaks'
    heights ``other_heights``."""
    out = []
    if comp is not None and len(comp['de']):
        if comp['how'] == 'group':
            out.append(1.0)
        elif comp['how'] == 'free':
            out += [h0 * r / sg for r, sg in zip(comp['ratio'], comp['s'])]
    return out + [float(v) for v in other_heights]


def _extra_names(m):
    """The names of ``m``'s companion parameters, for the words (they are unbounded, so a name is never at a bound)."""
    names = []
    if m.comp is not None:
        names += {'table': [], 'group': ["the family's scale"],
                  'free': ['%s height' % nm for nm in m.comp.get('names', [''] * len(m.comp['de']))]}[m.comp['how']]
    names += ['peak at %.3f keV height' % co for co, _ in m.others]
    return names + (["the escape's size"] if getattr(m, 'tmpl', None) is not None else [])


def _family_groups(fam, beams, noise_kev):
    """The family ``fam``'s lines under each point's beam (``beams``, keV; ``fluorescence.family_rows``), gathered into
    the groups the detector cannot part: sorted by energy, a line within half a detector width (``detector_fwhm`` at
    its energy, ``noise_kev``) of the one before joins its group. Returns [dict(name (its strongest line's), kev (each
    point's intensity-weighted energy; the group's mean over the points where it is absent), inten (each point's
    summed relative intensity, 0 where absent))], or None where the family has no line under any point's beam."""
    rows_at = {}
    for b in beams:
        key = round(float(b), 4) if np.isfinite(b) else None
        if key not in rows_at:
            rows_at[key] = family_rows(fam, key) if key is not None else []
    energy, strength = {}, {}
    for rows in rows_at.values():
        for nm, e, i in rows:
            energy.setdefault(nm, float(e))
            strength[nm] = max(strength.get(nm, 0.0), float(i))
    if not energy:
        return None
    order = sorted(energy, key=lambda nm: energy[nm])
    members = [[order[0]]]
    for nm in order[1:]:
        if energy[nm] - energy[members[-1][-1]] <= 0.5 * detector_fwhm(energy[nm], noise_kev):
            members[-1].append(nm)
        else:
            members.append([nm])
    out = []
    for grp in members:
        kev, inten = np.full(len(beams), np.nan), np.zeros(len(beams))
        for k, b in enumerate(beams):
            rows = {nm: (e, i) for nm, e, i in rows_at[round(float(b), 4) if np.isfinite(b) else None]}
            got = [rows[nm] for nm in grp if nm in rows]
            if got and sum(i for _, i in got) > 0:
                inten[k] = sum(i for _, i in got)
                kev[k] = sum(e * i for e, i in got) / inten[k]
        mean = np.nanmean(kev) if np.any(np.isfinite(kev)) else float(np.mean([energy[nm] for nm in grp]))
        kev[~np.isfinite(kev)] = mean
        out.append(dict(name=max(grp, key=lambda nm: strength[nm]), kev=kev, inten=inten))
    return out


def _widened(centre, x_range, groups, main, at, beam_kev, noise_kev):
    """'window''s box (#739 (c), the owner's choice of 2026-12-19; card s99's rule, its census's wide fit): the box
    ``x_range`` about the line asked for (``centre``) widened past the family's groups that lie just beyond it, so that
    none is half in it. ``groups`` (``_family_groups``), ``main`` (the line's group), ``at`` (each group's keV), the
    median beam ``beam_kev``. A group other than the line's of at least ``FAMILY_WIDEN`` of the strongest (their mean
    intensities over the points) lying within ``FAMILY_REACH`` detector widths (``detector_fwhm`` at the group) past an
    edge moves that edge one detector width (at the line) beyond it; then, at most ``FAMILY_PASSES`` times, any such
    group within one width past the new edge does too. As Fit lines' rule (``fluorescence.edge_lines``), the top stays
    clear of the beam: a group is taken past the top only where it plus a width is at most the beam energy less the
    box's half-width. Returns (lo, hi), keV; the box as given where no group is near."""
    lo0, hi0 = min(x_range), max(x_range)
    fw = detector_fwhm(centre, noise_kev)
    mean = np.array([float(np.mean(g['inten'])) for g in groups])
    top = float(np.max(mean)) if len(mean) else 0.0
    near = [g for g in range(len(groups)) if g != main and top > 0 and mean[g] >= FAMILY_WIDEN * top]
    ceiling = float(beam_kev) - max(abs(centre - lo0), abs(hi0 - centre))
    lo, hi = lo0, hi0
    for g in near:
        d, reach = at[g], FAMILY_REACH * detector_fwhm(at[g], noise_kev)
        if hi0 < d <= hi0 + reach and d + fw <= ceiling:
            hi = max(hi, d + fw)
        elif lo0 - reach <= d < lo0:
            lo = min(lo, d - fw)
    for _ in range(FAMILY_PASSES):
        moved = False
        for g in near:
            d = at[g]
            if hi < d <= hi + fw and d + fw <= ceiling:
                hi, moved = d + fw, True
            elif lo - fw <= d < lo:
                lo, moved = d - fw, True
        if not moved:
            break
    return lo, hi


def _family_seen(groups, main, at, box, total, noise_kev, beam_kev):
    """'window''s gate (card s99's flag, its census's "seen"; #739 (c), card s106): the family's groups that the
    series' sum shows, by the rule at ``FAMILY_SEEN_REL`` (those within ``FAMILY_SEEN_CLOSE`` widths of the line
    count as seen). ``groups``, ``main``, ``at``: ``_family``'s; ``box``: the box asked for (lo, hi), keV; ``total``:
    the sum's spectra, one (n, 3) array per point (x, counts, sigma); ``beam_kev``: the median beam. Returns (the
    seen groups' indices, the groups that counted)."""
    x = np.asarray(total[0][:, 0], float)
    y, v = np.zeros(len(x)), np.zeros(len(x))
    for d in total:                                       # the series' sum: the points' sums added
        if d is None or len(d) != len(x) or not np.allclose(d[:, 0], x):
            continue
        y += np.nan_to_num(d[:, 1])
        v += np.nan_to_num(d[:, 2]) ** 2

    def band(a, b):
        m = (x >= a) & (x <= b)
        return float(y[m].sum()), float(v[m].sum()), int(m.sum())

    def net(e, fw):                                       # net counts in one width about e, and their sigma
        c, var, n = band(e - fw / 2, e + fw / 2)
        lo_c, _, n_lo = band(e - 1.5 * fw, e - fw)
        hi_c, _, n_hi = band(e + fw, e + 1.5 * fw)
        if n == 0 or n_lo == 0 or n_hi == 0:
            return 0.0, 0.0
        val = c - 0.5 * (lo_c / n_lo + hi_c / n_hi) * n
        return val, val / np.sqrt(max(var, 1e-300))

    mean = np.array([float(np.mean(g['inten'])) for g in groups])
    e1 = at[main]
    fw1 = detector_fwhm(e1, noise_kev)
    line_net = net(e1, fw1)[0]
    lo, hi = box
    seen, counted = [], []
    for g in range(len(groups)):
        if g == main or not mean[main] > 0:
            continue
        rel = mean[g] / mean[main]
        if rel < FAMILY_SEEN_REL:
            continue
        d, fw = at[g], detector_fwhm(at[g], noise_kev)
        inside = lo <= d <= hi and abs(d - e1) > fw1
        near = hi < d <= hi + FAMILY_SEEN_NEAR * fw or lo - FAMILY_SEEN_NEAR * fw <= d < lo
        if not (inside or near):
            continue
        counted.append(g)
        if abs(d - e1) < FAMILY_SEEN_CLOSE * fw1:
            seen.append(g)
            continue
        val, sig = net(d, fw)
        ratio = val / line_net if line_net > 0 else float('nan')
        scattered = compton_kev(beam_kev) - FAMILY_SEEN_SCATTER * fw <= d <= beam_kev + FAMILY_SEEN_SCATTER * fw
        near_table = np.isfinite(ratio) and rel / FAMILY_SEEN_RATIO <= ratio and (
            scattered or ratio <= FAMILY_SEEN_RATIO * rel)
        if sig >= FAMILY_SEEN_SIGMA and near_table:
            seen.append(g)
    return seen, counted


def _family(opt, o, total, given_window=None):
    """The family's lines for this fit (module docs, "Several peaks and the family's lines"): (the plan, or None where
    none is fitted; the line options, for 'edge' with the box widened one detector width past the groups just beyond
    it, as Fit lines does (#365), for 'window' widened by ``_widened`` (card s99's rule), and the groups' energies added
    to the series fit's centres; notes).
    ``given_window``: the window of a series fit given to ``fit_elements``, which is kept (nothing beyond it can be
    fitted). ``total``: the sum's spectra, one per point ('window''s gate, ``_family_seen``, reads their sum). The plan:
    dict(family, groups (``_family_groups``), main (the line's group), selected (the groups fitted), top (each point's
    strongest group's intensity), start (for 'window', the line options the series fit that starts the line takes: the
    ones asked for; else None), ties (one entry per centre of the line options returned, for ``peaks.fit_series``'
    ``ties``: None for a centre asked for, (offset, width ratio) for a group held at its table distance from the line
    and at the detector's width ratio, as each point's fit holds it, for the line test's series fit (card s112; the
    series fit that starts the per-element fit keeps them free: it is pulled, not held, and a group held under the
    scatter peak, which it does not model, can drag the line); None where no group is among the centres))."""
    if opt.family_lines == 'none':
        return None, o, []
    x, n_points = total[0][:, 0], len(total)
    asked = o
    say = "the family's lines (%s): " % opt.family_lines
    if not o.centres:
        return None, o, [say + 'no line asked for, so none is fitted (they are placed from it)']
    centre = float(o.centres[0])
    b = None if opt.beam_kev is None else np.asarray(opt.beam_kev, float).ravel()
    if b is None or not np.any(np.isfinite(b)):
        return None, o, [say + 'no beam energy given, so none is fitted (the line table needs it)']
    beams = b if len(b) == n_points else np.full(n_points, float(np.nanmedian(b)))
    med = float(np.nanmedian(beams))
    fam, how = opt.family, ''
    if fam is None:
        fam, how = guess_family(centre, med), ', the family guessed from the line asked for'
    if fam is None:
        return None, o, [say + 'no family given, and none could be guessed from the line asked for, so none is fitted']
    groups = _family_groups(fam, beams, opt.noise_kev)
    if groups is None:
        return None, o, [say + '%s has no line under the beam, so none is fitted' % fam]
    main = int(min(range(len(groups)), key=lambda g: abs(float(np.median(groups[g]['kev'])) - centre)))
    top = np.max([g['inten'] for g in groups], axis=0)
    at = [float(np.median(g['kev'])) for g in groups]
    strong = [g for g in range(len(groups)) if g != main and
              np.any(groups[g]['inten'] >= FAMILY_MIN * np.where(top > 0, top, np.inf))]
    fw = detector_fwhm(centre, opt.noise_kev)
    notes, selected, edges, edge_groups = [], [], [], []
    given = None if not o.x_range else (min(o.x_range), max(o.x_range))
    if given_window is not None:
        box = tuple(given_window)
        notes.append(say + "the series fit was given, so its window is kept: the family's groups beyond it are not "
                           "fitted")
    elif o.x_range and opt.family_lines == 'window':        # #739 (c), the owner 2026-12-19: card s99's rule
        widened = _widened(centre, o.x_range, groups, main, at, med, opt.noise_kev)
        if widened != (min(o.x_range), max(o.x_range)):
            o = replace(o, x_range=widened)
        box = _window(x, o)[1]
    else:
        box = _window(x, o)[1]
        if o.x_range:
            for e in edge_lines(centre, o.x_range, fam, med, opt.noise_kev):
                if not all(abs(e - float(c)) > 0.5 * fw for c in o.centres):
                    continue
                g = min(strong, key=lambda q: abs(at[q] - e)) if strong else None
                if g is not None and abs(at[g] - e) <= 0.5 * fw and g not in selected:
                    selected.append(g)
                    edges.append(e)
                    edge_groups.append(g)
    if opt.family_lines == 'window':
        selected += [g for g in strong if box[0] <= at[g] <= box[1] and g not in selected]
    if edges:
        lo, hi = min(o.x_range), max(o.x_range)
        for e in edges:
            lo, hi = min(lo, e - fw), max(hi, e + fw)
        o = replace(o, x_range=(lo, hi), centres=tuple(o.centres) + tuple(edges),
                    n_peaks=max(o.n_peaks, 1) + len(edges))            # 0 (as many as found) is the one line here
    inside = [at[g] for g in selected if at[g] not in edges and all(abs(at[g] - float(c)) > 0.5 * fw
                                                                     for c in o.centres)]
    fw_main = detector_fwhm(at[main], opt.noise_kev)

    def tie(e):     # card s112: a group held at its table distance from the line, its width at the detector's ratio
        return float(e - at[main]), float(detector_fwhm(e, opt.noise_kev) / fw_main)
    ties = ((None,) * len(asked.centres) + tuple(tie(at[g]) for g in edge_groups) + tuple(tie(e) for e in inside)
            if (edges or inside) else None)
    if inside:
        o = replace(o, centres=tuple(o.centres) + tuple(inside), n_peaks=max(o.n_peaks, 1) + len(inside))
    if not selected:
        notes.append(say + '%s%s: %s, so none is fitted' % (
            fam, how, 'no group of it at least %g %% of its strongest inside or just beyond the window'
            % (100 * FAMILY_MIN) if opt.family_lines == 'window' else
            "no group of it just beyond the window by Fit lines' rule (#365: within a detector width, at least %g of "
            "its strongest)" % EDGE_STRENGTH))
        return None, o, notes
    start = None
    if opt.family_lines == 'window' and given_window is None:     # card s99's flag (#739 (c), card s106)
        seen, counted = _family_seen(groups, main, at, given or _window(x, asked)[1], total, opt.noise_kev, med)
        if not seen:
            notes.append(say + '%s%s: %s, so none is fitted (card s99\'s flag)' % (
                fam, how, "no group of it at least %g %% of the line's near the window" % (100 * FAMILY_SEEN_REL)
                if not counted else "the series' sum shows none of its groups near the window (%s) at %g sigma "
                                    "near the table's ratio" % (', '.join(groups[g]['name'] for g in counted),
                                                                FAMILY_SEEN_SIGMA)))
            return None, asked, notes
        notes.append(say + "the series' sum shows %s (card s99's flag)" % ', '.join(groups[g]['name'] for g in seen))
        # the start (card s106): the box asked for and the groups inside it, as 'window' started it before s99's rule
        lo_a, hi_a = _window(x, asked)[1]
        inside_asked = [at[g] for g in selected if lo_a <= at[g] <= hi_a and
                        all(abs(at[g] - float(c)) > 0.5 * fw for c in asked.centres)]
        start = asked if not inside_asked else replace(asked, centres=tuple(asked.centres) + tuple(inside_asked),
                                                       n_peaks=max(asked.n_peaks, 1) + len(inside_asked))
    notes.append(say + '%s%s: the %s group(s) at %s keV, %s%s' % (
        fam, how, ', '.join(groups[g]['name'] for g in selected), ', '.join('%.3f' % at[g] for g in selected),
        FAMILY_RATIOS[opt.family_ratios], '; the window widened to %.3f to %.3f keV' % o.x_range
        if o.x_range and (min(o.x_range), max(o.x_range)) != given else ''))
    return dict(family=fam, groups=groups, main=main, selected=selected, top=top, beams=beams, start=start,
                ties=ties), o, notes


def _companions_at(plan, k, how, noise_kev, rate_mcps=0.0):
    """The family's groups beside the line at point ``k`` (``_Model``'s ``comp``): each selected group present there
    at least ``FAMILY_MIN`` of the strongest, its distance from the line's group, its intensity's ratio to it and the
    detector width's ratio; None where none is, or the line's own group is not excited at that point. #739, width
    law C: the width's ratio at the point's rate ``rate_mcps`` (the sum's; ``noise_kev`` then the law's level)."""
    if plan is None:
        return None
    g0 = plan['groups'][plan['main']]
    i0, e0 = float(g0['inten'][k]), float(g0['kev'][k])
    if not i0 > 0:
        return None
    de, ratio, sw, names = [], [], [], []
    for g in plan['selected']:
        gr = plan['groups'][g]
        if not gr['inten'][k] >= FAMILY_MIN * plan['top'][k]:
            continue
        de.append(float(gr['kev'][k]) - e0)
        ratio.append(float(gr['inten'][k]) / i0)
        sw.append(detector_fwhm(float(gr['kev'][k]), noise_kev, rate_mcps=rate_mcps) /
                  detector_fwhm(e0, noise_kev, rate_mcps=rate_mcps))
        names.append(gr['name'])
    return dict(de=de, ratio=ratio, s=sw, how=how, names=names) if de else None


def _summed(series, lo_w, hi_w):
    """The counts of a series (a list of (x, n) on the window, None where absent) added over the points, on the
    first present point's energies (a point on other energies is moved there by cumulative-count interpolation, so its
    counts are kept, and none is made up beyond its own energies). None if no point is present."""
    got = [q for q in series if q is not None]
    if not got:
        return None
    x = got[0][0]
    total = np.zeros(len(x))
    for xq, nq in got:
        total += nq if (len(xq) == len(x) and np.allclose(xq, x)) else _rebinned(xq, nq, x)
    return x, total


def _edges(x):
    m = 0.5 * (x[1:] + x[:-1])
    return np.concatenate([[x[0] - (m[0] - x[0])], m, [x[-1] + (x[-1] - m[-1])]])


def _rebinned(xq, nq, x):
    """Counts per channel on ``xq`` put on the channels ``x`` (cumulative counts interpolated at ``x``'s bin edges;
    zero beyond ``xq``'s)."""
    xq, x = np.asarray(xq, float), np.asarray(x, float)
    if len(xq) < 2 or len(x) < 2:
        return np.interp(x, xq, nq, left=0.0, right=0.0)
    cum = np.concatenate([[0.0], np.cumsum(nq)])
    return np.diff(np.interp(_edges(x), _edges(xq), cum, left=0.0, right=cum[-1]))


def _words(at, names, ok, share, pull_share):
    w = []
    if at:
        w.append('at its bound: ' + ', '.join(names[i] for i in at))
    if not ok:
        w.append('not converged')
    if max(share) > pull_share:
        w.append('pulled: the centre and width are mostly the pull\'s (a weak line; %.0f %% and %.0f %% of their '
                 'information)' % (100 * share[0], 100 * share[1]))
    return w


def _window(x, o):
    """The series' window: the box, from the line asked for to both edges (as ``fit_line_series``, #407)."""
    if o.x_range:
        lo, hi = min(o.x_range), max(o.x_range)
        if not o.window and (o.centres or o.n_peaks == 1):
            # from the line asked for to both edges; with none asked, from any point of the box (fit_line_series)
            o = replace(o, window=max(abs(float(o.centres[0]) - lo), abs(hi - float(o.centres[0])))
                        if o.centres else hi - lo)
        return o, (lo, hi)
    return o, (float(np.min(x)), float(np.max(x)))


def _series(total, o, templates=None, template_scale=0.0, weights='poisson', keep=None):
    """The series fit on the sum's spectra (the reader's fit today): the shape (centre, FWHM), the window and the
    start per point (height, background at x), or None where there is no line in the series' sum. ``templates``,
    ``template_scale``: the escape fitted (#739 step 5), as Fit lines passes them to ``peaks.fit_series``;
    ``weights``: ``peaks.fit_series``' (#739 step 6: the per-element fit's own); ``keep``: a dict given its 'ref', the
    series fit of the sum (None where it raised; #739 step 9a), and 'far' (its centre, the line asked for) where C1
    sets its line aside.

    C1 (#810, card s104): the series' line is the element's only within ``fluorescence.CENTRE_TOLERANCE`` of the
    detector's width (at the default noise) of the line asked for, Fit lines' own rule (``credible_line``). Farther,
    its centre ran onto something else in the box (the scatter peak, card s104: 0.9 keV above the line), and the start
    is the line asked for at the detector's width, as where the sum shows no line."""
    x = total[0][:, 0]
    o, box = _window(x, o)
    try:
        ref, each = peaks.fit_series(x, [d[:, 1] for d in total], [d[:, 2] for d in total], o, weights=weights,
                                     **({} if templates is None else dict(templates=templates,
                                                                          template_scale=template_scale)))
    except Exception:                                   # the start only: never let it stop the fit
        ref, each = None, []
    if keep is not None:
        keep['ref'] = ref
        keep.pop('far', None)
    j = peaks.line_index(ref, o.centres) if ref is not None and ref.ok and ref.peaks and each else None
    if j is not None and o.centres and abs(ref.peaks[j].centre - float(o.centres[0])) > \
            _fl.CENTRE_TOLERANCE * detector_fwhm(float(o.centres[0])):           # C1 (#810, card s104)
        if keep is not None:
            keep['far'] = (float(ref.peaks[j].centre), float(o.centres[0]))
        j = None
    if j is not None:
        lo, hi = ref.window
        window = (max(lo, box[0]), min(hi, box[1]))
        return (ref.peaks[j].centre, ref.peaks[j].fwhm), window, each, j, len(ref.peaks) - 1
    c = float(o.centres[0]) if o.centres else 0.5 * (box[0] + box[1])
    return (c, detector_fwhm(c)), box, None, None, 0


def _width_source(opt, o, shape, total):
    """The FWHM held at every point by the width 'detector' or 'fixed' (module docs, "Where the width comes from";
    #739 step 3), or None ('pulled', 'sum'), and its notes. ``o``: the line options; ``shape``: the series fit's
    (centre, FWHM); ``total``: the sum's spectra as given (the elastic's width is measured on them, as Fit lines'
    ``width_from_run`` measures it before the escape's strip). For 'detector' this is the width at the noise found
    here, before the law in the rate (``_law_widths``) moves it to each point."""
    if opt.width == 'fixed':
        return float(opt.fixed_fwhm_kev), ['the width held at %.4g keV, fixed' % opt.fixed_fwhm_kev]
    if opt.width != 'detector':
        return None, []
    noise, how, _src = _noise_of(opt, o, total)
    at = float(o.centres[0]) if o.centres else (float(opt.detector_at_kev) if opt.detector_at_kev is not None
                                                 else float(shape[0]))
    w = detector_fwhm(at, noise)
    return w, ["the width held at the detector's, %.4g keV FWHM at %.4g keV (the noise %.3g keV, %s)"
               % (w, at, noise, how)]


def _noise_of(opt, o, total):
    """(the noise in keV, how it was found, its source: 'set', 'given', 'run' or 'default') for the width
    'detector': as set, or measured from the elastic peak on the series' sum where ``noise_from_run`` asks."""
    noise, how = float(opt.noise_kev), 'as set'
    given = abs(noise - _fl.NOISE_KEV_DEFAULT) > 1e-12
    noise_set = given if opt.noise_set is None else bool(opt.noise_set)        # as the line test reads it
    src = 'set' if noise_set else 'given' if given else 'default'
    if opt.noise_from_run:
        b = None if opt.beam_kev is None else np.asarray(opt.beam_kev, float).ravel()
        b = None if b is None else b[np.isfinite(b)]
        if b is None or not len(b):
            how = 'as set: the noise from the run was asked, but no beam energy was given'
        elif float(b.max() - b.min()) > 0.5 * detector_fwhm(float(np.median(b)), noise):
            how = ("as set: the beam moves over the series (%.3g keV), so its elastic peak on the series' sum is not "
                   "one peak" % float(b.max() - b.min()))
        else:
            arrays = [np.asarray(d, float) for d in total]
            got = measure_run_noise(arrays[0][:, 0], arrays, float(np.median(b)), o)
            if got.get('used'):
                noise, how, src = float(got['noise_kev']), "measured from the elastic peak on the series' sum", 'run'
            else:
                how = 'as set: the elastic peak gave no measurement (%s)' % (got.get('why') or 'no reason given')
    return noise, how, src


def _hw_at(v, k):
    """A held width at point ``k``: ``v`` one width for every point, or one per point (the law in the rate)."""
    return float(v[k]) if isinstance(v, (list, tuple, np.ndarray)) else float(v)


_window_counts = _fl.window_counts


def law_rates(rates, spectra, total, x_range=None, sum_rates=None):
    """The rates the law in the rate reads (#739, width law C; the width 'detector' and the fallback), from ``rates``
    (elements x points, counts per second: each element's output rate, ``ElementsOptions.rates``) and the spectra as
    given (``spectra``, each element's; ``total``, the sum's): (dict(each=each element's (elements x points, Mcps; an
    element with no rate at a point takes the sum's there), total=the sum's per point (its elements' weighted by
    their counts in the box ``x_range``, the whole axis where None), series=the series' rate of the sum (the sum's
    weighted by its counts there), series_each=each element's series rate (its own weighted by its counts)), ''),
    or (None, why). With no element's spectra, ``sum_rates`` (the sum's per point, counts per second; the sum alone,
    Fit lines) is the sum's, each and series_each empty."""
    n_pt, n_el = len(total), len(spectra)
    lo_w, hi_w = (min(x_range), max(x_range)) if x_range else (-np.inf, np.inf)
    if not n_el and sum_rates is not None:
        s = np.asarray(sum_rates, float).ravel()
        if len(s) != n_pt:
            return None, 'sum_rates: %d rates for %d points' % (len(s), n_pt)
        s = np.where(np.isfinite(s) & (s >= 0), s, np.nan) / 1e6
        if not np.isfinite(s).any():
            return None, 'no rate is finite'
        s = np.where(np.isfinite(s), s, float(np.nanmedian(s)))
        tot = [np.asarray(d, float) for d in total]
        return dict(each=np.zeros((0, n_pt)), total=s, series=_fl.series_rate(tot, x_range, s), series_each=[]), ''
    if rates is None or not n_el:
        return None, 'no rates given'
    r = np.asarray(rates, float)
    if r.shape != (n_el, n_pt):
        return None, 'the rates are %s, not elements x points (%d x %d)' % (r.shape, n_el, n_pt)
    tot = [np.asarray(d, float) for d in total]
    els = [[None if d is None else np.asarray(d, float) for d in sp] for sp in spectra]
    rates = np.where(np.isfinite(r) & (r >= 0), r, np.nan) / 1e6
    if not np.isfinite(rates).any():
        return None, 'no rate is finite'
    c = np.array([_window_counts(sp, lo_w, hi_w) for sp in els])               # (elements, points)
    w = np.where(np.isfinite(rates), c, 0.0)
    sw = w.sum(axis=0)
    r_sum = np.where(sw > 0, np.sum(np.where(np.isfinite(rates), rates, 0.0) * w, axis=0) / np.where(sw > 0, sw, 1.0),
                     np.nan)
    if not np.isfinite(r_sum).any():
        return None, 'no element with a rate has counts in the window'
    r_sum = np.where(np.isfinite(r_sum), r_sum, float(np.nanmedian(r_sum)))
    rates = np.where(np.isfinite(rates), rates, r_sum[None, :])
    c_t = _window_counts(tot, lo_w, hi_w)
    r_w = float(np.sum(c_t * r_sum) / np.sum(c_t)) if np.sum(c_t) > 0 else float(np.mean(r_sum))
    r_we = [float(np.sum(c[e] * rates[e]) / np.sum(c[e])) if np.sum(c[e]) > 0 else r_w for e in range(n_el)]
    return dict(each=rates, total=r_sum, series=r_w, series_each=r_we), ''


def _law_widths(opt, o, shape, found, widths, lr, why_none, total, n_el, lt_noise=None):
    """The width 'detector' as the law in the rate (#739, width law C; ``fluorescence.law_level``): the sum's and each
    element's FWHM at each point, (dict(total=[per point], elements=[[per point] per element]), notes, the record).
    Each part's level is its own series sum's width at the line (``widths``: the sum's and each element's, fitted on
    the series' sums, as the width 'sum' holds them) at its series rate, the law anchored there (FWHM^2 = W^2 +
    b (r - r_W), ``fluorescence.anchored_fwhm``: the width itself at the series rate even where it lies below the
    law's Fano term), where it is credible (within Fit lines' band
    of the law's width at the noise; the sum's needs the series' line, ``found``); else the noise (as set or given,
    measured from the elastic where asked; by default 0.090 keV on a multi-element detector, 0.12 keV on one). ``lr``:
    ``law_rates``' rates, or None (then every point holds its part's series sum's width as it is: C0, the width
    'sum', to the bit). One spectrum is no series: it holds the noise's level (#334: one spectrum's free width trades
    off against its background). ``lt_noise``: the line test's noise record (dict(kev, source)), used instead of
    finding the noise again."""
    n_pt = len(total)
    found = found and n_pt > 1
    n_det = opt.n_elements or n_el                   # the detector's elements (the sum alone: as given)
    e_at = float(o.centres[0]) if o.centres else (float(opt.detector_at_kev) if opt.detector_at_kev is not None
                                                   else float(shape[0]))
    zero = np.zeros(n_pt)
    r_t = zero if lr is None else lr['total']
    r_e = [zero] * n_el if lr is None else list(lr['each'])
    s_t = 0.0 if lr is None else lr['series']
    s_e = [0.0] * n_el if lr is None else lr['series_each']
    given = abs(float(opt.noise_kev) - _fl.NOISE_KEV_DEFAULT) > 1e-12
    noise_set = given if opt.noise_set is None else bool(opt.noise_set)
    check = float(opt.noise_kev) if (noise_set or given) else (_fl.NOISE_KEV_MULTI if n_det > 1 and lr is not None
                                                               else _fl.NOISE_KEV_DEFAULT)
    lo_r, hi_r = _fl.WIDTH_RANGE
    noise = []                                       # (level, words, source) from the noise, made once if needed

    def from_noise(rate):
        if not noise:
            if lt_noise is not None:                       # the line test's (a measured noise is its 'run')
                n, src = float(lt_noise['kev']), lt_noise['source']
                how = {'run': "measured from the elastic peak on the series' sum"}.get(src, 'as ' + src)
            else:
                n, how, src = _noise_of(opt, o, total)
            lev, said = _fl.held_level(n, src, n_det, None if lr is None else s_t)  # the fallback's rule too
            if src == 'default':
                how = said or ('the default level, 0.12 keV on one element' if n_det <= 1 else
                               "the default level, 0.12 keV: no rates, so not the law's 0.090 keV of a detector of %d "
                               "elements (its level at no rate)" % n_det)
            elif said:
                how = '%s; %s' % (how, said)
            noise.append((lev, how, src))
        return noise[0]

    def level(w, rate, ok=True):
        """(the level, 'series' or the noise's source) for a part whose series sum's width is ``w``."""
        model = detector_fwhm(e_at, check, rate_mcps=rate)
        if ok and w is not None and np.isfinite(w) and lo_r <= w / model <= hi_r:
            return _fl.law_level(w, e_at, rate), 'series'
        n = from_noise(rate)
        return n[0], n[2]

    w_t = None if widths is None else float(widths[0])
    w_e = [None] * n_el if widths is None else [float(v) for v in widths[1]]
    lt_, src_t = level(w_t, s_t, found)
    le_ = [level(w_e[e], s_e[e], found) for e in range(n_el)]
    floored = [0]                                    # held widths at the anchored law's floor (main man, 2026-12-21)
    if lr is None:                                   # C0: a series' own width as it is, the noise's level at no rate
        total_w = [w_t if src_t == 'series' else detector_fwhm(e_at, lt_)] * n_pt
        each_w = [[w_e[e] if le_[e][1] == 'series' else detector_fwhm(e_at, le_[e][0])] * n_pt for e in range(n_el)]
    else:                                            # a series' own width: the law anchored there (anchored_fwhm)
        def at(w, how, lev, rate_at, rate):
            if how != 'series':
                return detector_fwhm(e_at, lev, rate_mcps=rate)
            floored[0] += w ** 2 + _fl.RATE_SLOPE * (max(rate, 0.0) - max(rate_at, 0.0)) < \
                _fl.anchored_floor(w, e_at) ** 2
            return _fl.anchored_fwhm(w, rate_at, rate, e_at)
        total_w = [at(w_t, src_t, lt_, s_t, float(r_t[k])) for k in range(n_pt)]
        each_w = [[at(w_e[e], le_[e][1], le_[e][0], s_e[e], float(r_e[e][k])) for k in range(n_pt)]
                  for e in range(n_el)]
    from_series = (src_t == 'series') + sum(s == 'series' for _, s in le_)
    words = ["the width held by the law in the rate (#739, width law C): FWHM^2 = n^2 + c E + %.3g keV^2 per Mcps x "
             "the element's own output rate (the sum's: its elements' weighted by their counts), n each part's own "
             "series sum's width moved to no rate at its series rate where credible (%d of the %d parts)"
             % (_fl.RATE_SLOPE, from_series, n_el + 1)]
    if noise:
        words.append('the level from the noise for the other parts: %.3g keV (%s)' % (noise[0][0], noise[0][1]))
    if lr is not None:
        words.append("the sum's width %.4g to %.4g keV over the points (its series rate %.3g Mcps)"
                     % (min(total_w), max(total_w), s_t))
        if floored[0]:
            words.append("%d held width(s) at the law's floor, the detector's narrowest width at the line (its Fano "
                         "term at a %.3g keV level and no rate) or the series' own width where narrower still: points "
                         "far under the series' rate" % (floored[0], _fl.LAW_LEVEL_FLOOR))
    else:
        words.append("%s: every point holds each part's level at no rate, the sum's %.4g keV" % (why_none, total_w[0]))
    rec = dict(level_kev=float(lt_), levels_kev=[float(v) for v, _ in le_], source=src_t,
               sources=[s for _, s in le_], at_kev=e_at, series_rate_mcps=s_t, slope=_fl.RATE_SLOPE,
               rates=lr is not None, floored=int(floored[0]))
    return dict(total=total_w, elements=each_w), words, rec


def _scale_k(y, s):
    pos = (y > 0) & (s > 0)
    return float(np.median(s[pos] ** 2 / y[pos])) if pos.any() else float(np.median(s) ** 2 or 1.0)


def _data_sigma(y, s, k):
    """#739 step 6, the weights 'data': each channel's sigma in the fit's counts (value / ``k``) from the spectrum's
    own ``s``: where not a positive number, the median of those that are (``peaks.noise_sigma``, Fit lines' rule); with
    none, the scatter of neighbouring channels; where even that is 0 (no counts at all), one count per channel, so that
    the fit always has a number and a finite error (module docs, "The weights")."""
    n = np.asarray(y, float) / k
    s = np.asarray(s, float) / k
    out = peaks.noise_sigma(n, s)
    if not (np.all(np.isfinite(out)) and float(np.min(out)) > 1e-200):     # noise_sigma's last resort: 1e-300
        out = np.ones(len(n))
    return out


def _series_k(tot, lo_w, hi_w):
    """The sum's count scale over the series (Fit lines' ``count_scale``, ``peaks.fit_series``; #626): the median
    over the points with counts of each one's median sigma^2 / y over its window's channels with counts; 1 where no
    point has any. A point with no count and no sigma takes it as its own (#739 step 9b: before, 1)."""
    ks = []
    for d in tot:
        x, y, s = d[:, 0], d[:, 1], d[:, 2]
        wm = (x >= lo_w) & (x <= hi_w)
        pos = (y[wm] > 0) & np.isfinite(s[wm]) & (s[wm] > 0)
        if pos.any():
            ks.append(float(np.median(s[wm][pos] ** 2 / y[wm][pos])))
    return float(np.median(ks)) if ks else 1.0


def _total_counts(d, k, els, f, lo_w, hi_w):
    """The sum's spectrum at point k on the window: (x, y, sigma, k_t), k_t its count scale with the elements'
    count-weighted dead-time factor (module docs, 6)."""
    x, y, s = d[:, 0], d[:, 1], d[:, 2]
    wm = (x >= lo_w) & (x <= hi_w)
    xw, yw, sw = x[wm], y[wm], s[wm]
    kt = _scale_k(yw, sw)
    if f is not None:
        n_el = len(els)
        wts = np.array([0.0 if els[e][k] is None else
                        max(float(els[e][k][(els[e][k][:, 0] >= lo_w) & (els[e][k][:, 0] <= hi_w), 1].sum()), 0.0)
                        for e in range(n_el)])
        kt *= float(np.sum(f[:, k] * wts) / wts.sum()) if wts.sum() > 0 else float(np.mean(f[:, k]))
    return xw, yw, sw, kt


def _element_counts(de, f_ek, lo_w, hi_w):
    """One element's spectrum at one point on the window: (x, y, sigma, k_e), with its dead-time factor ``f_ek``."""
    xe_all = de[:, 0]
    we = (xe_all >= lo_w) & (xe_all <= hi_w)
    xe, ye, se = xe_all[we], de[we, 1], de[we, 2]
    return xe, ye, se, _scale_k(ye, se) * f_ek


def _series_shapes(tot, els, f, window, shape, opt, held_t=None, held_e=None, held_w=None, comp=None, others=(),
                   escape=None):
    """The line's shape on the series' sum and on each element's own sum (module docs, "The line's shape"): (the
    sum's parameters, [each element's], notes, (the sum's FWHM, [each element's])). An element absent at every point
    takes the sum's. ``held_t``, ``held_e``: the held scatter per point on the window (the sum's; [element][point]),
    summed and held in the shape's fits too, or None; ``held_w``: the FWHM held in them (keV; #739 step 3, the width
    'detector' or 'fixed'), or None (fitted: the widths returned are the fits'); ``comp``, ``others``: the family's
    groups (at one point's ratios) and the series' other peaks fitted beside the line (#739 step 4), or None and ();
    ``escape``: the Si escape fitted on the series' sum (``fit_escape``'s record, used; #739 step 5): each sum's
    template added over the same points, a free term in its shape's fit, or None."""
    lo_w, hi_w = window
    n_el = len(els)
    tq, eq, tf, ef = [], [[] for _ in range(n_el)], [], [[] for _ in range(n_el)]
    ttq, tte = [], [[] for _ in range(n_el)]               # the escape's templates, where it is fitted
    for k, d in enumerate(tot):
        xw, yw, sw, kt = _total_counts(d, k, els, f, lo_w, hi_w)
        tq.append((xw, yw / kt))
        tf.append(None if held_t is None or held_t[k] is None else (xw, held_t[k]))
        ttq.append(None if escape is None else (xw, _escape_column(d, escape, lo_w, hi_w, kt)))
        for e in range(n_el):
            de = els[e][k]
            if de is None:
                eq[e].append(None)
                ef[e].append(None)
                tte[e].append(None)
                continue
            xe, ye, se, ke = _element_counts(de, f[e, k] if f is not None else 1.0, lo_w, hi_w)
            eq[e].append((xe, ye / ke))
            tte[e].append(None if escape is None else (xe, _escape_column(de, escape, lo_w, hi_w, ke)))
            ef[e].append(None if held_e is None or held_e[e][k] is None else (xe, held_e[e][k]))

    def with_held(q, fq):
        """(the counts added, the held scatter added or None): with any scatter held, over the points that hold it
        only (a point whose scatter could not be sized is left out of the shape's sum); with none, every point."""
        if not any(v is not None for v in fq):
            return _summed(q, lo_w, hi_w), None
        return (_summed([v if h is not None else None for v, h in zip(q, fq)], lo_w, hi_w),
                _summed(fq, lo_w, hi_w)[1])

    def tmpl_of(q, fq, tq_):
        """The escape's templates added over the points ``with_held`` adds (#739 step 5), or None without it."""
        if escape is None:
            return None
        use = q if not any(v is not None for v in fq) else [v if h is not None else None for v, h in zip(q, fq)]
        got = _summed([t if v is not None else None for t, v in zip(tq_, use)], lo_w, hi_w)
        return None if got is None else got[1]
    t0 = 1.0 if escape is None else float(escape['scale'])
    powers = _powers(opt.terms)
    (xt, nt), ft = with_held(tq, tf)
    sp_t, words, w_t = _fit_shape(xt, nt, window, opt.shape, shape[0], shape[1], opt.fwhm_bounds, fixed=ft,
                                  powers=powers, core=opt.core, held_w=held_w, with_width=True, comp=comp,
                                  others=others, tmpl=tmpl_of(tq, tf, ttq), tmpl0=t0)
    notes = ['the sum: ' + w for w in words]
    sp_e, w_e = [], []
    for e in range(n_el):
        got, fe_ = with_held(eq[e], ef[e])
        if got is None:
            sp_e.append(dict(sp_t))
            w_e.append(w_t)
            continue
        sp, words, we = _fit_shape(got[0], got[1], window, opt.shape, shape[0], shape[1], opt.fwhm_bounds, fixed=fe_,
                                   powers=powers, core=opt.core, held_w=held_w, with_width=True, comp=comp,
                                   others=others, tmpl=tmpl_of(eq[e], ef[e], tte[e]), tmpl0=t0)
        sp_e.append(sp)
        w_e.append(we)
        notes += ['element %d: %s' % (e + 1, w) for w in words]
    return sp_t, sp_e, notes, (w_t, w_e)


def _scatter_terms(tot, els, f, window, line, opt, progress=None, escape_fitted=False):
    """The held scatter (module docs, "The scatter peak held under the line"; ``scatter.py``): (the sum's per
    point, [element][point] (None where absent), each on its window's channels in the fit's counts; per point the
    sum's and [element][point] sizing records; the ``ElementsFit.scatter`` record; notes). ``progress``: a
    ``Progress`` (or None) stepped through the sum's shape, the elements' shapes and the sizing."""
    lo_w, hi_w = window
    n_pt, n_el = len(tot), len(els)
    beams = np.broadcast_to(np.asarray(opt.beam_kev, float), (n_pt,)).astype(float)
    rung5 = opt.scatter == 'model_rate'
    notes = []
    if opt.scatter_shapes is not None and len(opt.scatter_shapes) != n_el + 1:
        raise ValueError("scatter_shapes: the sum's and one per element, %d in all, not %d" %
                         (n_el + 1, len(opt.scatter_shapes)))
    rates = None if opt.rates is None else np.asarray(opt.rates, float)
    if rung5 and (opt.rate_law is None or rates is None or np.shape(rates) != (n_el, n_pt)):
        notes.append('scatter: rung 5 asked with no rate law or no rates (elements x points): held as rung 4, no '
                     'rate blur')
        rung5 = False
    # each source's whole spectra in the fit's counts (the window's count scale), index 0 the sum
    full, wins = [[] for _ in range(n_el + 1)], [[] for _ in range(n_el + 1)]
    ks = np.ones((n_el + 1, n_pt))                       # each source's count scale per point
    for k, d in enumerate(tot):
        kt = _total_counts(d, k, els, f, lo_w, hi_w)[3]
        ks[0, k] = kt
        full[0].append((d[:, 0], d[:, 1] / kt))
        wins[0].append((d[:, 0] >= lo_w) & (d[:, 0] <= hi_w))
        for e in range(n_el):
            de = els[e][k]
            if de is None:
                full[e + 1].append(None)
                wins[e + 1].append(None)
                continue
            ke = _element_counts(de, f[e, k] if f is not None else 1.0, lo_w, hi_w)[3]
            ks[e + 1, k] = ke
            full[e + 1].append((de[:, 0], de[:, 1] / ke))
            wins[e + 1].append((de[:, 0] >= lo_w) & (de[:, 0] <= hi_w))
    if rung5 and np.any(np.isfinite(rates)) and float(np.nanmax(rates)) < 1e3:
        notes.append('scatter: the rates are all below 1000 counts/s (are they in Mcps?): the rate blur is then '
                     'about none')
    rec = dict(kind=opt.scatter, rung5=rung5, sources=[], shapes=[])
    held = [[None] * n_pt for _ in range(n_el + 1)]
    info = [[{} for _ in range(n_pt)] for _ in range(n_el + 1)]
    plans = [_scatter_source(i, full[i], beams, line, opt, escape_fitted) for i in range(n_el + 1)]
    prog = ensure(progress)
    # The sum's shape first (it starts the elements'), then the elements' shapes side by side on threads (each the
    # same fit, alone, as in a plain loop; the results put back in source order: nothing depends on the threads).
    # The sizing stays a plain loop: its work is mostly Python, which threads only slow (on two real scans,
    # 2026-12-13, 8 threads took 15 to 18 % longer over it than one). The stages' weights, 1, 1 and 2 of 4, are
    # roughly their shares of the time on those scans (two runs each: the sum's shape 3.7 to 8.4 s, the elements'
    # shapes on threads 6.5 to 8.1 s, the sizing 15.7 to 17.3 s).
    with prog.stage(1, 1, "scatter: the sum's shape") as sp:
        shapes = [_scatter_shape(plans[0], None)]
        sp.step()
    sum_shape = shapes[0][0]
    shapes += parallel_map(lambda plan: _scatter_shape(plan, sum_shape), plans[1:], progress=prog.stage(1),
                           text="scatter: the elements' shapes")
    sp_size = prog.stage(2, n_el + 1, 'scatter: sizing at each point')
    for i in range(n_el + 1):
        name, plan = 'the sum' if i == 0 else 'element %d' % i, plans[i]
        if plan is None:                        # an element absent at every point
            rec['sources'].append('%s: absent' % name)
            rec['shapes'].append(None)
            sp_size.step()
            continue
        how, used = plan['how'], plan['used']
        sh, why = shapes[i]
        if sh is None:                          # never a refusal: no scatter held for this source, and words say why
            notes.append('scatter, %s: the shape could not be fitted (%s); nothing held' % (name, why))
            rec['sources'].append('%s: %s; not fitted' % (name, how))
            rec['shapes'].append(None)
            for k in range(n_pt):
                if full[i][k] is not None:
                    info[i][k] = dict(words=["scatter: %s's shape could not be fitted; nothing held" % name])
            sp_size.step()
            continue
        rec['sources'].append('%s: %s' % (name, how))
        rec['shapes'].append(sh)
        notes += ['scatter, %s: %s' % (name, w) for w in sh.words]
        r_src = None
        if rung5 and i:
            got = rates[i - 1, used]
            got = got[np.isfinite(got)]
            if len(got):
                r_src = float(np.mean(got))
            else:
                notes.append("scatter, %s: no finite rate at the shape's source points: not blurred" % name)
        for k in range(n_pt):
            if full[i][k] is None:
                continue
            x, n = full[i][k]
            kern, words, added = None, [], None
            if r_src is not None:
                if np.isfinite(rates[i - 1, k]):
                    step = float(np.median(np.abs(np.diff(x))))
                    added = (float(rates[i - 1, k]) - r_src) / 1e6
                    kern = opt.rate_law.kernel(added, step=step)
                else:
                    words.append('scatter: no finite rate at this point: not blurred')
            extra = [g for edge, g in (opt.scatter_lines or ()) if edge is None or beams[k] > float(edge)]
            try:
                hs = scatter_model.held_scatter(x, n, float(beams[k]), line, sh, kernel=kern, extra_lines=extra,
                                                parts=opt.scatter_parts)
            except Cancelled:
                raise
            except Exception as ex:             # never a refusal: nothing held at this point, and words say why
                info[i][k] = dict(words=words + ['scatter: not sized here (%s: %s); nothing held' %
                                                 (type(ex).__name__, str(ex)[:80])])
                continue
            # drawn, added (Mcps against the shape's source points) and the line: so that the held scatter can be
            # drawn again over a wide range (LSS_Reader2 #738's Background plot, background_pieces)
            info[i][k] = dict(shift_kev=hs.shift, elastic=hs.sizes[0], compton=hs.sizes[1], window=hs.window,
                              fitdev=hs.fitdev, blurred=kern is not None, words=words + list(hs.words),
                              drawn=hs.drawn, added_mcps=added, beam_kev=float(beams[k]), line_kev=float(line),
                              parts=tuple(opt.scatter_parts or SCATTER_PARTS))
            if hs.ok:
                held[i][k] = hs.scatter[wins[i][k]]
        sp_size.step()
    sp_size.finish()
    _reconcile_held(held, info, full, wins, ks, tot, els, opt.background if _powers(opt.terms) else 'own')
    n_held = sum(h is not None for row in held for h in row)
    n_here = sum(q is not None for row in full for q in row)
    rec['held'] = (n_held, n_here)
    if n_held < n_here:
        notes.append('scatter: held at %d of %d (source, point) pairs; the rest hold none (their flags say why)' %
                     (n_held, n_here))
    return held[0], held[1:], info[0], info[1:], rec, notes


def _scatter_source(i, full_i, beams, line, opt, escape_fitted=False):
    """Where source ``i``'s scatter shape comes from (index 0 the sum; ``_scatter_terms``): None when it is absent
    at every point, else {i, src: ``below_edge_sum``'s (x, counts, e0, points), lo: the shape's window below e0
    (keV), how: its words, used: the points, esc: the escape held (None: free), given: True when
    ``scatter_shapes`` gives the shapes, shape: the one given}."""
    n_pt = len(full_i)
    src = None
    if opt.edge_kev is not None:
        src = scatter_model.below_edge_sum(full_i, beams, float(opt.edge_kev))
    if src is not None:
        lo = 2.4
        how = 'below the edge, %d points' % src[3]
        used = [k for k in range(n_pt) if full_i[k] is not None and beams[k] < float(opt.edge_kev) - 0.03]
    else:
        used, spread = _one_beam(full_i, beams)
        src = scatter_model.below_edge_sum([full_i[k] if k in used else None for k in range(n_pt)], beams, np.inf,
                                           margin=0.0)
        if src is None:
            return None
        e0, npt = src[2], src[3]
        lo = max(e0 - (line + scatter_model.LINE_GAP), 0.3)
        how = "the series' own sum above the line, %d points (no point below the edge)" % npt
        if len(used) < sum(q is not None for q in full_i):
            how += ("; the beam moves (over %.3f keV), so only the %d point(s) at %.3f keV, the most counts: "
                    "moved and added, the others would smear the line into the shape's window" % (spread, npt, e0))
    esc, given, shape = None, opt.scatter_shapes is not None, None
    if given:
        shape = opt.scatter_shapes[i]
        how += ', the shape given'
    elif escape_fitted:                                 # #739 step 5: the escape's template carries the scatter's too
        esc = 0.0
        how += "; the escape held at 0 (stripped before; the fit's escape term carries it)"
    elif lo < scatter_model.SI_KA_KEV + ESCAPE_IN_WINDOW:  # the escape peaks below the shape's window
        stripped = escape_mode(opt.strip_escapes) != 'none'    # stripped, or fitted and taken off (#739 step 5)
        esc = 0.0 if stripped else 1.0
        how += ("; the escape held at %g x Reed's fraction (%s), its peaks below the window" %
                (esc, 'stripped before' if stripped else 'not stripped'))
    return dict(i=i, src=src, lo=lo, how=how, used=used, esc=esc, given=given, shape=shape)


def _scatter_shape(plan, sum_shape):
    """A source's scatter shape from its ``_scatter_source`` plan (``sum_shape`` starts an element's fit): (the
    ``ScatterShape``, None), or (None, why) where there is none. Never raises for a shape that cannot be had."""
    if plan is None:
        return None, None
    try:
        if plan['given']:
            if plan['shape'] is None:
                raise ValueError('no shape given')
            return plan['shape'], None
        xs_, ys_, e0, _ = plan['src']
        return scatter_model.fit_scatter_shape(xs_, ys_, e0, lo=plan['lo'], start=sum_shape if plan['i'] else None,
                                               escape=plan['esc']), None
    except Cancelled:                           # a cancel is not a shape that cannot be had
        raise
    except Exception as ex:
        return None, '%s: %s' % (type(ex).__name__, str(ex)[:80])


def _one_beam(full_i, beams):
    """The points of one source for its shape when none lies below the edge: (their indices, the beams' spread keV).
    A fixed beam (every beam within one channel of the lowest): every point present. A moving beam: the band of beams
    within one channel with the most counts, since moving the others to it would smear the line, fixed in energy,
    into the shape's window."""
    present = [k for k in range(len(beams)) if full_i[k] is not None and np.isfinite(beams[k])]
    if not present:
        return [], 0.0
    x0 = np.asarray(full_i[present[0]][0], float)
    step = float(np.median(np.abs(np.diff(x0)))) if len(x0) > 1 else 0.0
    order = sorted(present, key=lambda k: beams[k])
    spread = float(beams[order[-1]] - beams[order[0]])
    groups = []
    for k in order:
        if groups and beams[k] - beams[groups[-1][0]] <= step:
            groups[-1].append(k)
        else:
            groups.append([k])
    best = max(groups, key=lambda g: sum(float(np.sum(full_i[k][1])) for k in g))
    return sorted(best), spread


def _reconcile_held(held, info, full, wins, ks, tot, els, background):
    """One model per point, whichever sources failed (in place; ``held`` [source][point], index 0 the sum):
    - the sum holds nothing at a point where every element present holds its scatter: it takes theirs, added (each
      moved to the sum's channels and count scale);
    - under the backgrounds 'scale' and 'held' (each element's straight background is the sum's x its share), an
      element follows the sum: where the sum holds nothing, neither does the element (the sum's background then
      carries the scatter), and an element with nothing to hold where the sum holds its scatter fits its own
      straight background instead (``info``'s 'background': 'own').
    Each change goes into that point's words."""
    n_el, n_pt = len(held) - 1, len(held[0])
    for k in range(n_pt):
        present = [e for e in range(1, n_el + 1) if full[e][k] is not None]
        if held[0][k] is None and present and all(held[e][k] is not None for e in present):
            xt = tot[k][wins[0][k], 0]
            acc = np.zeros(len(xt))
            for e in present:
                xe = els[e - 1][k][wins[e][k], 0]
                ne = held[e][k] * ks[e, k] / ks[0, k]
                acc += ne if (len(xe) == len(xt) and np.allclose(xe, xt)) else _rebinned(xe, ne, xt)
            held[0][k] = acc
            info[0][k] = dict(info[0][k], words=list(info[0][k].get('words', [])) +
                              ["scatter: the sum holds its elements' held scatters, added"])
        if background not in ('scale', 'held'):
            continue
        for e in present:
            if held[0][k] is None and held[e][k] is not None:
                held[e][k] = None
                info[e][k] = dict(info[e][k], words=list(info[e][k].get('words', [])) +
                                  ["scatter: the sum's not held here, so not this element's either (its background "
                                   "is the sum's)"])
            elif held[0][k] is not None and held[e][k] is None:
                info[e][k] = dict(info[e][k], background='own', words=list(info[e][k].get('words', [])) +
                                  ["scatter: not held for this element here; its own straight background instead "
                                   "of the sum's"])


def _run_beam(beam_kev):
    """The one beam energy (keV) Fit lines' noise from the run and edge lines take: ``beam_kev`` itself, or the median
    of its finite values where one per point is given; None where there is none."""
    if beam_kev is None:
        return None
    b = np.asarray(beam_kev, float).ravel()
    b = b[np.isfinite(b)]
    if not len(b):
        return None
    return float(b[0]) if b.size == 1 else float(np.median(b))


def _fallback_eta(x, fdata, o, centre, noise, rate_mcps=0.0):
    """A pseudo-Voigt fallback's share as Fit lines' fallback fits it (``fluorescence._fallback_eta``; width law C:
    ``noise`` the law's level, ``rate_mcps`` the series' rate), or None for another core."""
    return _fl._fallback_eta(x, fdata, o, centre, noise, rate_mcps)[0] if o.shape == 'pseudo-voigt' else None


def _no_core(opt, core):
    """``opt`` with the line's core ``core``, the freed and pulled shape parameters it has not left out."""
    pars = _pars_of(opt.shape, core)
    free = opt.shape_free
    if isinstance(free, (list, tuple)):
        free = tuple(nm for nm in free if nm in pars)
    pull = opt.shape_pull
    if isinstance(pull, dict):
        pull = {nm: v for nm, v in pull.items() if nm in pars} or None
    return replace(opt, core=core, shape_free=free, shape_pull=pull)


class LineTestStop(ValueError):
    """The line test stopped on missing input (``fit_elements``): no line in the series' sum, and no line energy, no
    box, or no channel in the box to fall back on. ``record``: what it found before it stopped, for Fit lines' result
    (#739 step 9b): ref (the series fit), options, width_at, j (None), refused (Fit lines' reason), delta_chi2,
    noise, edge_lines, escape."""

    def __init__(self, message, record):
        ValueError.__init__(self, message)
        self.record = record


def _is_rung0(opt):
    """True where the options are Fit lines' fit (rung 0, ``fit_lines_options``; #739 step 9b): the line test, the
    centre held at the series', its width the sum's or the detector's, the series' peaks, the line options' core
    with no tail, step, pull, scatter or dead-time factor, their background, its own at each point. Each point's fit
    of the sum is then Fit lines' own, solved by its step; it carries Fit lines' words and options."""
    o = opt.line_options or peaks.FitOptions(n_peaks=1)
    terms = tuple(o.terms) if getattr(o, 'terms', None) is not None else \
        TERM_ORDER[:peaks.BACKGROUNDS[o.background] + 1]
    return (opt.line_test in ('on', 'nocheck') and opt.centre == 'held' and opt.width in ('sum', 'detector') and
            opt.peaks == 'series' and opt.shape == 'gauss' and opt.core == o.shape and opt.background == 'own' and
            tuple(opt.terms) == terms and opt.scatter == 'none' and not opt.shape_free and opt.shape_pull is None and
            opt.family_lines == 'none' and opt.dt_factors is None)


def _line_test(spectra, total, opt, measured=None):
    """``line_test`` 'on' (module docs, "The line test, the fallback and the limits"; #739 step 8): Fit lines' chain
    on the series' sum, by Fit lines' own functions (``fluorescence.fit_line_series``' order and thresholds). Returns
    (the options the series is then fitted with: the noise as used, the box as widened, and with the fallback the
    centre held at its energy, the width fixed at the detector's there and a Gaussian core; the series tuple
    ``_series`` gives; the ``_Shape`` every point holds, or None for the centre pulled with the sum's line used; the
    record, ``ElementsFit.line_test``'s with the escape fitted and its notes). ``measured``: a ``measure_run_noise``
    result for these spectra, used instead of measuring again (Fit lines' ``measured_noise``)."""
    o0 = opt.line_options or peaks.FitOptions(n_peaks=1)
    data = [np.asarray(d, float) for d in total]
    x = data[0][:, 0]
    poisson = opt.weights == 'poisson'
    centre = float(o0.centres[0]) if o0.centres else None
    notes = []
    law = None                                                   # #739, width law C: the fallback's held widths
    noise = float(opt.noise_kev)                                 # #459: the detector's width from the run
    given = abs(noise - _fl.NOISE_KEV_DEFAULT) > 1e-12
    noise_set = given if opt.noise_set is None else bool(opt.noise_set)
    source = 'set' if noise_set else 'given' if given else 'default'
    beam = _run_beam(opt.beam_kev)
    given_measured, measured = measured, None
    if opt.noise_from_run and beam and not noise_set:
        measured = given_measured if given_measured is not None else \
            measure_run_noise(x, data, beam, o0, opt.family or opt.target)    # Fit lines' mask: family, else target
        if measured['used']:
            noise, source = float(measured['noise_kev']), 'run'
            notes.append("line test: the detector's noise %.3g keV, measured from the elastic peak on the series' sum "
                         "(#459)" % noise)
    box = o0.x_range
    o1, edges = o0, []
    fam_plan, fam_given = None, opt.family_lines != 'none'
    if fam_given:                                                # #739 (c): the family's lines in the Sum too
        prep = _prep(opt)                                        # the spectra as _fit_elements' _family reads them
        fam_plan, o_fam, fam_notes = _family(replace(opt, noise_kev=noise), o0, [prep(d) for d in data])
        notes += ['line test: ' + n for n in fam_notes]
        if fam_plan is not None:            # the box widened past the groups, theirs among the centres: the series fit
            o1 = o_fam                      # that is checked and held fits them all, as #365's edge lines (not the
            #                                 per-element fit's start on the box asked for: a group's spill past its
            #                                 edge, unfitted, sets the held line's width and centre wrong)
    if fam_plan is None:                                         # #365: the family's lines at the box's edge; under
        #                                                          'window' only the groups the sum shows (card s99's
        #                                                          flag), so none here, as the per-element fit there
        o1, edges = _fl.edge_options(o0, None if opt.family_lines == 'window' else opt.family, beam, noise)
        if edges:
            notes.append("line test: the family's lines at the box's edge fitted as peaks of their own, as Fit lines "
                         "fits them (#365): %s keV, the box widened to %.4g to %.4g keV"
                         % (', '.join('%.4g' % e for e in edges), min(o1.x_range), max(o1.x_range)))
    mode = escape_mode(opt.strip_escapes)
    escape, esc_notes = None, []
    if mode in ('auto', 'fit') and centre is not None and o1.x_range:     # as Fit lines: else stripped
        escape, esc_notes = _series_escape(total, replace(opt, noise_kev=noise), o1, None, None)
    templates, scale = None, 0.0
    if escape is not None and escape['used']:
        fdata = data
        templates, scale = [escape_template(d, escape['shift']) for d in data], escape['scale']
    elif mode == 'none':
        fdata = list(data)
    else:
        fdata = [strip_escape(d, opt.escape_scale) for d in data]
    n_el, n_pt = opt.n_elements or len(spectra), len(data)       # #739, width law C: the law's inputs
    lr = law_rates(opt.rates, spectra, total, o0.x_range, opt.sum_rates)[0] if opt.width_law else None   # switch
    rate_w = 0.0 if lr is None else lr['series']
    law_kw = dict(n_elements=n_el) if lr is None else dict(n_elements=n_el, rates_mcps=lr['total'],
                                                            series_rate_mcps=rate_w)
    level, level_words = _fl.held_level(noise, source, n_el, None if lr is None else rate_w)
    o, width_at = o1, None
    if opt.width == 'detector' and (centre is not None or opt.detector_at_kev is not None):   # its detector_width
        width_at = centre if centre is not None else float(opt.detector_at_kev)
        if n_pt == 1 or not opt.width_law:                       # #334: one spectrum at the detector's width; the
        #                                                          law's switch off: a series too, as before the law
            o = replace(o, fwhm=detector_fwhm(width_at, level, rate_mcps=rate_w))
        # a series: its width fitted on its sum, the law anchored at it (#739, width law C; _law_widths)
    elif opt.width == 'fixed':                                   # Fit lines with a fixed width in its options
        o = replace(o, fwhm=float(opt.fixed_fwhm_kev))
    if o1.x_range and not o.window and (centre is not None or o.n_peaks == 1):   # #407: the window is the box
        lo, hi = min(o1.x_range), max(o1.x_range)
        o = replace(o, window=max(abs(centre - lo), abs(hi - centre)) if centre is not None else hi - lo)
    try:
        ref, each = peaks.fit_series(x, [d[:, 1] for d in fdata], [d[:, 2] for d in fdata], o, weights=opt.weights,
                                     templates=templates, template_scale=scale,
                                     ties=None if fam_plan is None else fam_plan['ties'])   # card s112
    except Exception as exc:                                     # never let it stop the fit: no line in the sum
        ref, each = None, []
        notes.append("line test: the series fit raised (%s): no line in the sum" % exc)
    j = peaks.line_index(ref, o.centres) if each else None
    refused, found_at, delta = '', None, None
    match, named, o1_plain, why_plain = None, [], o1, ''         # card s127 (7): the fallback without the named lines
    if each and j is not None and opt.line_test == 'on':        # 'nocheck': Fit lines' credible=False
        refused = _fl.credible_line(ref, j, centre, level, rate_mcps=rate_w)     # width law C: the law's width
        match = None if refused else _fl.other_element_match(ref, j, centre, data, beam, level,
                                                             opt.family or opt.target, rate_mcps=rate_w)   # #762
        other = match['words'] if match else ''                  # the owner 2026-12-24 (cards s126, s127)
        if other:                                                # another element's line or the scatter: refused,
            refused = why_plain = other                          # and the fallback never runs at it (no found_at);
            o1_plain = o1
            o1, named = _fl.other_lines_options(o1, match, level, rate_w)   # it fits that element's lines beside
            refused += _fl.other_lines_words(match, named)                  # the asked one ("Fit the other line too")
        elif not refused and not o.fwhm and centre is not None and o1.x_range:
            fw = detector_fwhm(centre, level, rate_mcps=rate_w)
            delta = _fl.line_delta_chi2(x, fdata, templates, scale, ref, j, at=(centre, fw))
            if not delta > _fl.LINE_DELTA_CHI2:                  # the owner's rule (#441, #446)
                refused = _fl.line_test_refusal(ref, j, fw, delta, centre)
        if refused and not other:
            found_at = float(ref.peaks[j].centre)
    used = bool(each) and j is not None and not refused
    asked = centre is not None and bool(o1.x_range)
    fl_each = None                                               # Fit lines' own fits of the spectra, where it has them
    sum_fit = None                                               # the sum's fit, where it is one (sum_dips)
    kind, words, fl_refused, fl_no_number = '', '', '', False
    changes = {}
    if opt.width == 'detector' and width_at is None:            # no line asked for, no energy: Fit lines fits the
        changes = dict(width='sum')                              # width on the sum, and every spectrum holds it
        notes.append("line test: the detector's width asked, but no line energy to take it at: the width is the "
                     "series fit's, as Fit lines takes it")
    msg = getattr(ref, 'message', '') if ref is not None else ''
    why = refused or ('no line in the sum (%s)' % msg if msg else 'no line in the sum')
    unchecked = ''                     # the fallback off (main man, 2026-12-18): the unchecked fit, never a refusal
    if not used and not opt.fallback:
        unchecked = 'found' if each and j is not None else 'asked'
    if used or unchecked == 'found':
        hs = _Shape.of(ref, j) if opt.centre == 'held' else None
        if unchecked:                                            # Fit lines refuses here: the sum's line as found
            fl_no_number, fl_refused = True, why
            notes.append("%s: %s; the line as the sum's fit found it (%.4g keV, %.3g keV wide), not checked (#739 "
                         "step 8)" % (UNCHECKED, why, ref.peaks[j].centre, ref.peaks[j].fwhm))
        lo_b, hi_b = _window(x, o)[1]                            # as _series: the box, or the data's range
        lo_r, hi_r = ref.window
        series = ((ref.peaks[j].centre, ref.peaks[j].fwhm), (max(lo_r, lo_b), min(hi_r, hi_b)), each, j,
                  len(ref.peaks) - 1)
        r_w, o_w, j_w, e_w = ref, o, j, width_at
        fl_each = each
        sum_fit = ref
    else:
        def stop(words):                                         # Fit lines' record where it gives no number
            r = ref if ref is None or (not refused and words == why) else replace(ref, ok=False, message=words)
            return dict(ref=r, options=o, width_at=width_at, j=None, refused=words, delta_chi2=delta,
                        noise=dict(kev=float(noise), source=source, measured=measured), edge_lines=list(edges),
                        escape=escape)
        if not asked:                                            # missing input: Fit lines' reason
            raise LineTestStop('line test: %s, and no line energy or no box to fall back on' % why, stop(why))
        lo, hi = min(o1.x_range), max(o1.x_range)
        if not np.any((x >= lo) & (x <= hi)):
            if not _fl._in_box(centre, box, noise):
                words = _fl.OUTSIDE_BOX % (centre, min(box), max(box))
            else:
                got = _fl._fallback_fits(x, fdata, templates, o1, centre, noise, poisson, why, found_at=found_at,
                                         noise_set=noise_set, measured=measured, **law_kw)
                words = '%s; %s' % (why, got if isinstance(got, str) else
                                    'the box (%.4g to %.4g keV) holds no channel' % (lo, hi))
            raise LineTestStop('line test: %s, and the box (%.4g to %.4g keV) holds no channel' % (why, lo, hi),
                               stop(words))
        if not _fl._in_box(centre, box, noise):                  # Fit lines refuses here; the engine does not
            fl_no_number = True
            why = fl_refused = _fl.OUTSIDE_BOX % (centre, min(box), max(box))
            notes.append("line test: in Fit lines %s; here the area at the asked energy with its error, from what the "
                         "box holds of the line (#739 step 8)" % why)
        got = None if unchecked else _fl._fallback_fits(x, fdata, templates, o1, centre, noise, poisson, why,
                                                        found_at=found_at, noise_set=noise_set, measured=measured,
                                                        **law_kw)
        if named and not unchecked:                              # card s127 (7): the named lines only where they
            got0 = _fl._fallback_fits(x, fdata, templates, o1_plain, centre, noise, poisson, why_plain,   # lower the
                                      found_at=found_at, noise_set=noise_set, measured=measured, **law_kw)   # BIC
            keep, more = _fl.other_lines_kept(None if isinstance(got, str) else got[0],
                                              None if isinstance(got0, str) else got0[0], match, named)
            if not keep:
                got, o1 = _fl.plain_fallback(got, got0, why_plain, more), o1_plain
                refused = why = why_plain + more
        if unchecked:                                            # no line in the sum, the fallback off: Fit lines
            fl_no_number, fl_refused = True, fl_refused or why   # refuses; the line at the asked energy, unchecked
            o_fb, ref_fb = _fl.fallback_shape(x, o1, centre, level, rate_w,
                                              eta=_fallback_eta(x, fdata, o1, centre, level, rate_w))
            e_used = float(centre)
            notes.append("%s: %s; the line at the detector's width (%.3g keV) at the asked energy (%.4g keV), not "
                         "checked (#739 step 8)" % (UNCHECKED, why, detector_fwhm(centre, level, rate_mcps=rate_w),
                                                    centre))
        elif isinstance(got, str):                               # no number in Fit lines: solved here, floored
            fl_no_number = True
            fl_refused = fl_refused or '%s; %s' % (why, got)
            o_fb, ref_fb = _fl.fallback_shape(x, o1, centre, level, rate_w,
                                              eta=_fallback_eta(x, fdata, o1, centre, level, rate_w))
            kind, e_used = 'asked', float(centre)
            words = ("%s; %s: in Fit lines no number; here each point at the line at the detector's width (%.3g keV) "
                     "at the asked energy (%.4g keV), any error that comes out zero floored (#739 step 8)"
                     % (why, got, detector_fwhm(centre, level, rate_mcps=rate_w), centre))
        else:
            ref_fb, _each_fb, _j_fb, o_fb, words, e_used, kind = got
            fl_each = _each_fb
            sum_fit = ref_fb
        hs = _Shape.of(ref_fb, 0, kind)
        fw_e = detector_fwhm(e_used, level, rate_mcps=rate_w)
        changes = dict(centre='held', width='fixed', fixed_fwhm_kev=fw_e)
        if lr is not None:                                       # #739, width law C: each point and element its own
            law = dict(level_kev=float(level), source=source, at_kev=float(e_used), series_rate_mcps=float(rate_w),
                       slope=_fl.RATE_SLOPE,
                       total=[detector_fwhm(e_used, level, rate_mcps=float(v)) for v in lr['total']],
                       elements=[[detector_fwhm(e_used, level, rate_mcps=float(v)) for v in row]
                                 for row in lr['each']])
        if not unchecked:
            notes.append("fallback ('%s'): %s" % (kind, words))
        if law is None:
            held = "its width at the detector's, %.4g keV" % fw_e
        else:                                                    # the sum alone (Fit lines): no elements' widths
            els = [v for row in law['elements'] for v in row]
            held = ("its width by the law in the rate (#739, width law C): %.4g keV at the series' rate (%.3g Mcps), "
                    "the sum's %.4g to %.4g keV%s over the points, each at its own rate"
                    % (fw_e, rate_w, min(law['total']), max(law['total']),
                       " and the elements' %.4g to %.4g keV" % (min(els), max(els)) if els else ''))
        if level_words:
            held += ' (%s)' % level_words
        notes.append("the %s holds the line's centre at %.4g keV and %s, for the sum and every element%s"
                     % ('unchecked fit' if unchecked else 'fallback', e_used, held,
                        '' if opt.peaks == 'series' else "; the other lines asked for are fitted with peaks 'series'"))
        lo_r, hi_r = ref_fb.window
        series = ((float(e_used), fw_e), (max(lo_r, lo), min(hi_r, hi)), None, 0, len(ref_fb.peaks) - 1)
        r_w, o_w, j_w, e_w = ref_fb, o_fb, 0, float(e_used)
    limits = []
    if (not used) and opt.limits and asked:                      # #261: the sum's limits, refused or fallen back
        try:
            limits = _fl.line_limits(data, centre, detector_fwhm(centre, noise), box,
                                     escape if escape is not None and escape['used'] else None,
                                     escape_scale=opt.escape_scale)
        except Exception as exc:
            notes.append('line test: the limits could not be made (%s)' % exc)
    width_err = width_err_each = None
    if (used or unchecked == 'found') and not o.fwhm:            # #420: the sum's width, fitted, has an error
        width_err = _fl.width_errors(x, fdata, templates, scale, o, ref, j, poisson)
    elif source == 'run' and e_w is not None:                    # #459: the width measured from the run
        sw = _fl.measured_fwhm_err(e_w, measured)                # #799 item 2: its error holds measure_noise's scale
        r_s = replace(r_w, peaks=[replace(q, fwhm_err=sw) if kk == j_w else q for kk, q in enumerate(r_w.peaks)])
        width_err = _fl.width_errors(x, fdata, templates, scale, o_w, r_s, j_w, poisson)
        width_err_each = []                                      # every element is fitted at that width
        for sp in spectra:
            out = [math.nan] * len(sp)
            idx = [kk for kk, d in enumerate(sp) if d is not None]
            if idx:
                raw = [np.asarray(sp[kk], float) for kk in idx]
                if escape is not None and escape['used']:
                    ed, et = raw, [escape_template(d, escape['shift']) for d in raw]
                else:
                    ed, et = (raw if mode == 'none' else [strip_escape(d, opt.escape_scale) for d in raw]), None
                vals = _fl.width_errors(ed[0][:, 0], ed, et, scale, o_w, r_s, j_w, poisson)
                for kk, v in zip(idx, vals):
                    out[kk] = float(v)
            width_err_each.append(out)
    if width_err is not None and width_err_each is None and used and opt.width == 'sum':
        notes.append("line test: width_err is the sum's; each element's width is its own sum's fit, which records no "
                     "error, so it has none")
    opt2 = replace(opt, line_options=o1, noise_kev=noise, noise_from_run=False, **changes)
    fallen = not used and unchecked != 'found'                   # the line held at the fallback's shape
    if fallen and opt.core != 'gaussian':
        if opt.fallback_core == 'gaussian':                      # the fallback's line a Gaussian, as asked
            opt2 = _no_core(opt2, 'gaussian')
            notes.append("the fallback's line is a Gaussian, as Fit lines': the core %r set aside" % opt.core)
        else:
            notes.append("the fallback's line keeps the core %r (fallback_core 'preset')%s" % (
                opt.core, "; its eta fitted on the series' sum at the fallback's centre and width"
                if opt.core == 'pseudo-voigt' else ''))
    dips = _fl.sum_dips(sum_fit, x, fdata)                       # #762's follow-up: the sum's model below zero is
    if dips and not fallen:                                      # said (the fallback's words say it already)
        notes.append('line test: ' + _fl.dip_words(dips, templates is not None))
    rec = dict(refused=fl_refused, fallback=words, fallback_kind=kind, fit_lines_refuses=fl_no_number,
               unchecked=unchecked, fallen=fallen, ref=r_w, options=o_w, width_at=e_w, j=j_w,
               fl_each=fl_each if _is_rung0(opt if fam_plan is not None else replace(opt, family_lines='none'))
               else None,
               delta_chi2=delta, limits=limits, width_err=width_err, width_err_each=width_err_each,
               noise=dict(kev=float(noise), source=source, measured=measured), edge_lines=list(edges), notes=notes,
               escape=escape, escape_notes=esc_notes, sum_dips=dips)
    if law is not None:                                          # with rates only: the record as before without
        rec['law'] = law
    rec['law_rates'] = lr                                        # for the engine (not in the result's record)
    if fam_given:                                                # #739 (c): what _fit_elements places (None: none)
        rec['family'] = fam_plan
    return opt2.check(), series, hs, rec


def fit_elements(spectra, total, options=None, series=None, progress=None, on_point=None, measured_noise=None):
    """The sum fitted with nothing held, then each element started from it, nothing held (with a line shape other
    than the Gaussian, the shape held unless ``shape_free``; module docs).
    ``spectra``: per element, the series of normalised spectra (each an (N, 3) array energy keV / value / sigma,
    the element's own energies; None where the element is absent at that point: its fit is then None, its flags
    ['absent'], and the combined adds the elements present); ``total``: the sum's series, the same points.
    ``series``: optional, a ``(shape, window, each, j, n_other)`` from an earlier series fit (``_series``), else made
    here. ``progress``: an ``lss_core.progress.Progress`` (or None; LSS_Reader2's status bar), started here and
    stepped through the parts (the series' sum fit, the scatter's shapes and sizing, the line's shapes, each point);
    ``Cancelled`` is raised between them once it is cancelled. It is finished however the fit ends, an error or
    ``Cancelled`` included, so a caller's stage counts its weight. The result does not depend on it, nor on the
    number of threads the scatter's fits run on (``_deps.parallel_map``). Returns an ``ElementsFit``.
    With ``line_test`` 'on' (module docs, "The line test, the fallback and the limits") the series is Fit lines' own
    and ``series`` must be None; that may stop, with Fit lines' reason, only on missing input (no line energy or no
    box and no line in the sum; ``LineTestStop``, a ValueError); 'nocheck' likewise. ``measured_noise``: with the
    line test, a ``fluorescence.measure_run_noise`` result for ``total``, used instead of measuring again (Fit lines'
    ``measured_noise``: the recommender measures once for all the fits it tries; #739 step 9b).
    ``on_point`` (a function, or None; #739 step 9a, for LSS_Reader2 #743's live rows): called as ``on_point(k,
    point)`` once point k is fitted, in order, with a ``PointFit`` of what the result holds at k (the same objects);
    with the #773 law pull, on the final pass only. It shows progress only: the result does not depend on it."""
    opt = (options or ElementsOptions()).check()
    hs = lt = None
    if opt.line_test in ('on', 'nocheck'):
        if series is not None:
            raise ValueError("series is made by the line test with line_test 'on': give None")
        opt, series, hs, lt = _line_test(spectra, total, opt, measured_noise)
    prog = ensure(progress)
    with prog:
        return _fit_elements(spectra, total, opt, series, prog, hs, lt, on_point)


#: the background polynomial's terms in order (``peaks.BACKGROUNDS``' order n: the first n + 1)
TERM_ORDER = tuple(sorted(TERMS, key=TERMS.get))


def fit_lines_options(line_options=None, poisson=True, detector_width=None, noise_kev=_fl.NOISE_KEV_DEFAULT,
                      strip_escapes=True, credible=True, limits_when_refused=True, fallback=True, noise_set=None,
                      family=None, beam_kev=None, width_from_run=True, escape_scale=1.0, target=None, n_spectra=None,
                      detector_at_kev=None, family_lines='none', family_ratios='table', sum_rates=None,
                      n_elements=None, width_law=True):
    """Rung 0 (#739 steps 8 and 9b): the options that make the engine Fit lines' fit, from ``fit_line_series``' own
    arguments, their names and meaning (``n_spectra``: the series' length, for ``detector_width`` None: the detector's
    width for a single spectrum, #334). The line test on ('nocheck' without ``credible``), the centre held at the
    series', the width the sum's or the detector's (``detector_at_kev``: where no line is asked for, XeRay's median
    centre), the series' peaks, the line options' core with no tail, step or scatter, their background polynomial
    (their ``terms``, else every term of their ``background``'s order), and Fit lines' escape, weights, fallback,
    limits, noise and families (``family_lines``, ``family_ratios``: 'none', the default, is rung 0; #739 (c));
    ``sum_rates`` and ``n_elements``: the law in the rate's (#739, width law C), and ``width_law`` its switch
    (``ElementsOptions.width_law``)."""
    o = line_options or peaks.FitOptions(n_peaks=1)
    if detector_width is None:
        detector_width = n_spectra == 1
    terms = tuple(o.terms) if getattr(o, 'terms', None) is not None else \
        TERM_ORDER[:peaks.BACKGROUNDS[o.background] + 1]
    return ElementsOptions(line_options=o, centre='held', width='detector' if detector_width else 'sum',
                           peaks='series', line_test='on' if credible else 'nocheck', core=o.shape, shape='gauss',
                           terms=terms, background='own', scatter='none', strip_escapes=strip_escapes,
                           escape_scale=float(escape_scale) if strip_escapes is not False else 1.0,
                           noise_kev=float(noise_kev), noise_set=noise_set, noise_from_run=bool(width_from_run),
                           beam_kev=beam_kev, family=family, target=target, weights='poisson' if poisson else 'data',
                           fallback=bool(fallback), limits=bool(limits_when_refused),
                           detector_at_kev=detector_at_kev, family_lines=family_lines,
                           family_ratios=family_ratios, sum_rates=sum_rates, n_elements=n_elements,
                           width_law=bool(width_law)).check()


def _prep(opt, escape=None):
    """The spectra as each point's fit takes them: the Si escape stripped (Reed's fraction times ``escape_scale``)
    unless ``strip_escapes`` is 'none'; as given there, and where the escape was fitted on the series' sum (``escape``,
    ``fit_escape``'s record, used: its template is then a free term at each point, #739 step 5)."""
    if escape_mode(opt.strip_escapes) == 'none' or (escape is not None and escape.get('used')):
        return lambda d: np.asarray(d, float)
    return lambda d: strip_escape(np.asarray(d, float), opt.escape_scale)


def _series_escape(total, opt, o, shape, window):
    """``strip_escapes`` 'fit' and 'auto' (module docs, "The Si escape"; #739 step 5): the Si escape fitted on the
    series' sum of the spectra as given (``fit_escape``), at the line asked for (else the series fit's centre) with
    the detector's width there (the noise ``noise_kev``), in the line options' box (else the series' window), as Fit
    lines fits it: 'fit' forced, 'auto' through the gate. Returns (``fit_escape``'s record, or None for 'strip' and
    'none'; notes)."""
    mode = escape_mode(opt.strip_escapes)
    if mode not in ('fit', 'auto'):
        return None, []
    arrays = [np.asarray(d, float) for d in total]
    tot = np.column_stack([arrays[0][:, 0], np.sum([d[:, 1] for d in arrays], axis=0),
                           np.sqrt(np.sum([d[:, 2] ** 2 for d in arrays], axis=0))])
    centre = float(o.centres[0]) if o.centres else float(shape[0])
    box = (float(min(o.x_range)), float(max(o.x_range))) if o.x_range else (float(window[0]), float(window[1]))
    esc = _fl.fit_escape(tot, centre, detector_fwhm(centre, opt.noise_kev), box, force=mode == 'fit',
                         strip_scale=opt.escape_scale)
    if esc['used']:
        why = esc['why'] + "; its size free at each point, the sum's and each element's, where its template reaches the window"
    else:
        why = esc['why'] if 'stripped' in esc['why'] else esc['why'] + '; stripped'
        if opt.escape_scale != 1.0:
            why += " at %.3g x Reed's fraction" % opt.escape_scale
    return esc, ['the Si escape (%s): %s' % (mode, why)]


def _escape_column(d, esc, lo_w, hi_w, k):
    """Spectrum ``d``'s Si escape template (``escape_template`` at the series' sum's offset) on the window's
    channels, in the fit's counts (over the count scale ``k``): the escape's term at a point (#739 step 5)."""
    x = d[:, 0]
    return escape_template(d, float(esc['shift']))[(x >= lo_w) & (x <= hi_w)] / k


def _live_column(t):
    """The escape's template ``t`` where it has counts in the window, else None: no term there (#739 step 5). An
    empty template (an energy scan's beam too low for anything to escape into the window) leaves the fit as it is, and
    its size would be no number at all."""
    t = np.asarray(t, float)
    return t if t.size and np.all(np.isfinite(t)) and np.any(np.abs(t) > 0) else None


def _t_scale(t):
    """The escape template's peak (``_Model``'s ``t_scale``): its largest absolute value, or 1 where that is 0."""
    s = float(np.max(np.abs(t))) if np.size(t) else 0.0
    return s if s > 0 and np.isfinite(s) else 1.0


def _method(opt, powers, free, sc_rec, fam_rec=None, esc_rec=None):
    """The method's words, as every combined row carries them: the background, the pull, the scatter held (from the
    scatter's record ``sc_rec``), the line's shape, the family's lines and the other peaks fitted (``fam_rec``,
    #739 step 4: dict(family, groups, ratios, others), or None), and the Si escape fitted (``esc_rec``, #739 step 5:
    ``fit_escape``'s record, or None)."""
    bg_words = OWN_TERMS if opt.background == 'own' and powers != (0, 1) else BACKGROUNDS[opt.background]
    pr = opt.prior_kev
    if opt.width != 'pulled' and pr is not None:         # a held width: the pull on the FWHM does nothing
        pr = (pr[0], math.inf)
    if opt.centre == 'held' and pr is not None:          # a held centre: nor the pull on the centre (#739 step 7)
        pr = (math.inf, pr[1])
    method = '%s; background: %s; %s' % (METHOD, bg_words, _pull_words(pr))
    if opt.width != 'pulled':
        method += '; width: %s' % (WIDTHS[opt.width] if opt.width != 'fixed' else
                                   'held at %.4g keV' % opt.fixed_fwhm_kev)
    if powers != (0, 1):
        method += '; background terms: %s' % (', '.join(t for t in TERMS if t in opt.terms) or 'none')
    if opt.scatter != 'none':
        n_held, n_here = sc_rec['held']
        if n_held == 0:
            method += '; the scatter peak not held (no source could be fitted or sized)'
        else:
            method += '; the scatter peak %s' % SCATTERS['model_rate' if sc_rec['rung5'] else 'model']
            if tuple(opt.scatter_parts) != SCATTER_PARTS:
                method += ' (%s part only; both sized)' % ' and '.join(opt.scatter_parts)
            if n_held < n_here:
                method += ' (not at every point and element: the flags say where)'
    if opt.shape != 'gauss' or opt.core != 'gaussian':
        pars = _pars_of(opt.shape, opt.core)
        if free and len(free) < len(pars):
            how = "%s free at each point, the rest held at the series' sum's (each element's own sum's)" % \
                ', '.join(free)
        elif free:
            how = 'its shape free at each point'
        elif pars:
            how = "its shape held at the series' sum's (each element's own sum's)"
        else:
            how = ''
        line = LINE_SHAPES[opt.shape]
        if opt.core != 'gaussian':
            line = line.replace('a Gaussian', CORES[opt.core], 1)
        method += '; line: %s%s' % (line, ', ' + how if how else '')
        pulled = [(nm, w) for nm, w in (opt.shape_pull or {}).items() if nm in free]
        if pulled:
            toward = ("each one's own law in rate from a first pass" if opt.shape_pull_target == 'law'
                      else 'the held values')
            method += ' (pulled toward %s: %s)' % (toward, ', '.join(
                '%s %g' % (nm, w) if nm != 'tail_kev' else 'tail length %.0f eV' % (1e3 * w) for nm, w in pulled))
    if fam_rec and fam_rec.get('groups'):
        method += "; the family's lines: %s's %s, %s" % (fam_rec['family'], ', '.join(fam_rec['groups']),
                                                         FAMILY_RATIOS[fam_rec['ratios']])
    if fam_rec and fam_rec.get('others'):
        method += "; %d other peak(s) of the series' sum, each at its centre and width from the series fit" % \
            fam_rec['others']
    if esc_rec is not None and esc_rec.get('used'):
        method += ("; the Si escape fitted on the series' sum (%+.0f eV from Reed's place, %.2f x his fraction), its "
                   "size free at each point where its template reaches the window" % (1e3 * esc_rec['shift'],
                                                                                     esc_rec['scale']))
    if opt.weights != 'poisson':                         # #739 step 6
        method += '; weights: %s' % WEIGHTS[opt.weights]
    if opt.centre != 'pulled':                           # #739 step 7
        method += '; centre: %s' % CENTRES[opt.centre]
        if opt.width != 'pulled' and not free:
            method += "; each point solved linearly (Fit lines' step)"
    return method


def _shape_prior(opt, free, first, held, target=None):
    """The pulls on the freed shape parameters (``opt.shape_pull``): [(index, its target, width)], the freed
    parameters starting at index ``first``; the target is this point's from ``target`` ({name: value}, the law's,
    ``_pull_targets``) where it has a finite one, else the held value. None without any."""
    if not opt.shape_pull:
        return None
    out = []
    for nm, w in opt.shape_pull.items():
        if nm in free:
            t = None if not target else target.get(nm)
            out.append((first + free.index(nm), float(t) if t is not None and np.isfinite(t) else float(held[nm]),
                        float(w)))
    return out or None


def _point_targets(s, which, k):
    """Point ``k``'s law targets ({name: value}) of the sum (``which`` 'total') or element ``which``, from what the
    series fixes (``s['pull_targets']``); None where the series has none."""
    tg = s.get('pull_targets')
    if not tg:
        return None
    got = tg['total'] if which == 'total' else tg['elements'][which]
    return {nm: a[k] for nm, a in got.items()} or None


def _law(x, y, w):
    """A smooth law of ``y`` (a freed shape parameter at each point) in ``x`` (each point's input rate, or None),
    from the points with a weight ``w`` (the line's area where the sum's line stands, else NaN) above half their
    median: a quadratic in x weighted by sqrt(w) (a straight line with 3 to 5 distinct rates; the weighted mean with
    fewer, or with no x), held flat beyond the rates it was fitted on, and the weighted mean where x is not finite.
    Returns (the law's value at every point, its degree), or (None, None) with no usable point."""
    y, w = np.asarray(y, float), np.asarray(w, float)
    ok = np.isfinite(y) & np.isfinite(w) & (w > 0)
    if not ok.any():
        return None, None
    ok &= w >= 0.5 * float(np.median(w[ok]))
    mean = float(np.sum(w[ok] * y[ok]) / np.sum(w[ok]))
    if x is None:
        return np.full(len(y), mean), 0
    x = np.asarray(x, float)
    okx = ok & np.isfinite(x)
    n_x = len(np.unique(x[okx]))
    deg = 2 if n_x >= 6 else 1 if n_x >= 3 else 0
    if deg == 0:
        return np.full(len(y), mean), 0
    m, sd = float(np.mean(x[okx])), float(np.std(x[okx]))
    c = np.polyfit((x[okx] - m) / sd, y[okx], deg, w=np.sqrt(w[okx]))
    lo, hi = float(np.min(x[okx])), float(np.max(x[okx]))
    fin = np.isfinite(x)
    out = np.full(len(y), mean)
    out[fin] = np.polyval(c, (np.clip(x[fin], lo, hi) - m) / sd)
    return out, deg


def _pull_targets(opt, s, first, f):
    """The law targets (``shape_pull_target`` 'law', card s92): from a first pass with nothing pulled (``first``:
    (the sum's results, [each element's results]) at every point), each series' law (``_law``) of each freed
    parameter in its input rate: the element's own (``opt.rates``, elements x points, counts/s), the sum's the
    elements' added; without rates, the dead-time factor (``f``, which rises with the rate); without either, a
    constant. The points are those where the sum's line stands (its area above 20 of its errors in the first pass),
    weighted by the series' own area there. Returns ({'total': {name: (P,)}, 'elements': [{name: (P,)}]}, notes)."""
    total1, each1 = first
    n_el, n_pt = len(each1), len(total1)
    names = list(s['free'])            # every freed one, so that one point may take a pull the series had not

    def area(r):
        return (np.nan, np.nan) if r is None or not r.peaks else (r.peaks[0].area, r.peaks[0].area_err)

    def par(rs, nm):
        return np.array([np.nan if r is None else float((getattr(r, 'line_shape', None) or {}).get(nm, np.nan))
                         for r in rs])
    at = np.array([area(r) for r in total1], float).reshape(n_pt, 2)
    strong = at[:, 0] > 20 * at[:, 1]
    # #810 (d): a point whose first-pass fit is degenerate (the guard is off in that pass) or that is below the edge
    # is left out of the law, instead of being refitted
    left_out = np.array([r is None or _degenerate(r) for r in total1], bool)
    if s.get('below') is not None:
        left_out |= np.asarray(s['below'], bool)
    strong &= ~left_out
    r = None if opt.rates is None else np.asarray(opt.rates, float)
    if r is not None and r.shape == (n_el, n_pt) and np.isfinite(r).any():
        xe, how = r, 'the input rate'
        xt = np.where(np.isfinite(r).any(axis=0), np.nansum(np.where(np.isfinite(r), r, 0.0), axis=0), np.nan)
    elif f is not None and np.shape(f) == (n_el, n_pt) and np.isfinite(f).any():
        xe, how = f, 'the dead-time factor (no rates given)'
        cnt = np.isfinite(f).sum(axis=0)
        xt = np.where(cnt > 0, np.nansum(np.where(np.isfinite(f), f, 0.0), axis=0) / np.maximum(cnt, 1), np.nan)
    else:
        xe, xt, how = None, None, 'none: a constant (no rates nor dead-time factors given)'
    out = dict(total={}, elements=[{} for _ in range(n_el)])
    degs, missing = set(), []
    for nm in names:
        law, deg = _law(xt, par(total1, nm), np.where(strong, at[:, 0], np.nan))
        if law is None:
            missing.append('the sum')
        else:
            out['total'][nm] = np.clip(law, *_SHAPE_BOUNDS[nm])
            degs.add(deg)
        for e in range(n_el):
            ae = np.array([np.nan if rr is not None and _degenerate(rr) else area(rr)[0] for rr in each1[e]], float)
            law, deg = _law(None if xe is None else xe[e], par(each1[e], nm), np.where(strong, ae, np.nan))
            if law is None:
                missing.append('element %d' % (e + 1))
            else:
                out['elements'][e][nm] = np.clip(law, *_SHAPE_BOUNDS[nm])
                degs.add(deg)
    notes = ['shape pull: %s each law over %s from a first pass (degree %s)'
             % ('toward' if opt.shape_pull else 'none asked; kept for one point\'s pull:', how,
                ', '.join(str(d) for d in sorted(degs)) or 'none')]
    if missing:
        notes.append('shape pull: no point where the line stands for %s: pulled toward the held value there'
                     % ', '.join(sorted(set(missing))))
    return out, notes


#: The guard on a degenerate point fit (module docs, 7; LSS_Reader2 #810, card s104): a point's fit whose chi2/dof is
#: above this (over its live channels since card s124: module docs, 7, what it judges) is flagged, and the guard picks a
#: model. It never scales an error. On the 65-scan census of real scans (455 fits, 2026-12-19) no built-in preset's fit
#: came near it: 3.3e3 at most at an element's point, 3.5e3 at the sum's; #789's "wide" reached 5e12.
GUARD_CHI2_DOF = 1e4
#: The held scatter is a degenerate fit's cause where its sum over the window is above the data's counts there by more
#: than this many of the window's noise (module docs, 7).
GUARD_HELD_SIGMA = 5.0
#: Below the edge (module docs, 8; #810, the owner's order of 2026-12-22, card s123): a point whose beam is more than
#: this below the edge that excites the line asked for has no line of that family to measure, and is fitted with the
#: cheap model (``_below_point``). The margin is the scatter's own for its points below the edge, so that the edge's
#: pre-edge features and a beam's calibration keep the full model.
BELOW_EDGE_KEV = 0.03
#: The beam (keV) under which the family of the line asked for is guessed where none is given: every line of the
#: table is excited there (``fluorescence.guess_family``)
_GUESS_BEAM_KEV = 100.0


def below_edge(line_kev, beam_kev, n_points, family=None):
    """Per point, whether its beam is more than ``BELOW_EDGE_KEV`` below the edge that excites the line asked for
    (``line_kev``): its family (``family`` where given, else the family whose strongest line lies nearest the line
    under a beam that excites every line, ``fluorescence.guess_family``) has no line within
    ``fluorescence.FAMILY_GUESS_KEV`` of it under that beam + ``BELOW_EDGE_KEV`` (``fluorescence.family_rows``).
    ``beam_kev``: each point's beam energy, or one for all. Returns a list of ``n_points`` bools, or None where the
    line, its family or the beams are not known (no point is then below: today's fit)."""
    if line_kev is None or beam_kev is None or not n_points:
        return None
    fam = family or guess_family(float(line_kev), _GUESS_BEAM_KEV)
    near = lambda rows: any(abs(float(r[1]) - float(line_kev)) <= _fl.FAMILY_GUESS_KEV for r in rows)
    if not fam or not near(family_rows(fam, _GUESS_BEAM_KEV)):   # the line asked for is not this family's
        return None
    b = np.broadcast_to(np.asarray(beam_kev, float).ravel(), (n_points,)) if np.size(beam_kev) in (1, n_points) \
        else None
    if b is None:
        return None
    out = []
    for e0 in b:
        if not (np.isfinite(e0) and e0 > 0):
            out.append(False)
            continue
        rows = family_rows(fam, float(e0) + BELOW_EDGE_KEV)
        out.append(not any(abs(float(r[1]) - float(line_kev)) <= _fl.FAMILY_GUESS_KEV for r in rows))
    return out


def _degenerate(res):
    """Whether a point's fit is degenerate (module docs, 7): its chi2/dof over the live channels (``chi2_live``) above
    ``GUARD_CHI2_DOF``, or its reported one where it carries none (the linear path, or a held scatter that is the
    cause: ``_judged``). NaN is not."""
    live = getattr(res, 'chi2_live', None)
    return bool(float(res.chi2_dof if live is None else live) > GUARD_CHI2_DOF)


def _judged(res, fixed, n):
    """``res`` as the guard judges it (module docs, 7, what it judges): where its held scatter ``fixed`` is the cause
    against the data ``n`` (``_held_is_the_cause``), its live chi2/dof dropped (None), so that the reported one judges
    it: a fit that cancels a held scatter above the data puts channels on the floor of its own (#810's real scan,
    card s104). Otherwise ``res`` as it is."""
    if getattr(res, 'chi2_live', None) is not None and _held_is_the_cause(fixed, n):
        return replace(res, chi2_live=None)
    return res


def _floor_made(res):
    """Whether only channels at the engine's floor lift ``res``'s reported chi2/dof above ``GUARD_CHI2_DOF``: its live
    chi2/dof is not above it (#810, card s113)."""
    live = getattr(res, 'chi2_live', None)
    return live is not None and float(res.chi2_dof) > GUARD_CHI2_DOF and not float(live) > GUARD_CHI2_DOF


def _floor_word(res):
    """The words of a fit whose reported chi2/dof only the floor lifts above the guard's level (``_floor_made``)."""
    return ("chi2/dof %.3g comes from channels where the model is at the engine's floor (%.0e counts, #705); over the "
            "live channels it is %.3g, under the guard's %.0e: not degenerate, the error is the fit's own (#810, the "
            "live-channel guard)"
            % (float(res.chi2_dof), _FLOOR, float(res.chi2_live), GUARD_CHI2_DOF))


def _held_excess(fixed, n):
    """The held scatter ``fixed`` (counts on the window's channels, or None) against the data ``n`` (counts there):
    (its sum over the data's positive counts, its sum less theirs in the window's noise, the square root of the
    counts with each channel at least one count)."""
    if fixed is None:
        return 0.0, -math.inf
    n = np.asarray(n, float)
    h, d = float(np.sum(fixed)), float(np.sum(np.clip(n, 0.0, None)))
    noise = math.sqrt(float(np.sum(np.maximum(n, 1.0))))
    return (h / d if d > 0 else math.inf), (h - d) / noise


def _held_is_the_cause(fixed, n):
    """Whether a degenerate fit's held scatter is its cause (module docs, 7): its sum over the window above the data's
    counts there by more than ``GUARD_HELD_SIGMA`` of the window's noise. A model whose parts are each at least zero
    cannot have one above all of the data. (The guard decides it so until a measure of the parts' cancellation is
    in, #810's D2.)"""
    return _held_excess(fixed, n)[1] > GUARD_HELD_SIGMA


def _with_word(res, word):
    """``res`` with ``word`` added to its message (its words)."""
    return replace(res, message=(res.message + '; ' + word) if res.message else word)


def _refit_word(old, new, fixed, n):
    """The guard's words where it took the refit without the held scatter (module docs, 7)."""
    return ('the guard (#810): chi2/dof %.3g above %.0e, the held scatter %.3g x the data in the window: refitted '
            'without it, the line with its straight background alone (chi2/dof %.3g; its error that fit\'s own)' %
            (float(old.chi2_dof), GUARD_CHI2_DOF, _held_excess(fixed, n)[0], float(new.chi2_dof)))


def _misfit_error(res, stat, refit):
    """The guard's fallback (module docs, 7): ``res`` with its area kept and its error widened to cover the line absent
    and ``refit``'s area (the refit without the held scatter, or None where none was made). #799 item 10 (new,
    2026-12-19): a misfit-driven error term, for the error audit. The error is (its own) (+) max |area -
    alternative| in quadrature, so never below its own. ``stat``: its statistical error alone (an element's, for
    Combined), widened the same way, or None. Returns (the result, the widened ``stat``, the words)."""
    p0 = res.peaks[0]
    alts = [0.0] + ([] if refit is None else [float(refit.peaks[0].area)])
    mis = max(abs(float(p0.area) - a) for a in alts)
    err = math.hypot(float(p0.area_err), mis)                    # #799 item 10 (new, 12-19)
    he = float(p0.height_err) * err / float(p0.area_err) if p0.area_err > 0 else float(p0.height_err)
    why = (', and the refit without the held scatter is degenerate too (chi2/dof %.3g)' % float(refit.chi2_dof)
           if refit is not None else ', with no held scatter above the data to drop')
    word = ('the guard (#810): chi2/dof %.3g above %.0e%s: the area kept, its error widened from %.3g to %.3g to '
            'cover the line absent%s (#799 item 10)' % (float(res.chi2_dof), GUARD_CHI2_DOF, why, float(p0.area_err),
                                                       err, ' and the refit' if refit is not None else ''))
    out = replace(res, peaks=[replace(p0, area_err=err, height_err=he)] + list(res.peaks[1:]))
    return out, (None if stat is None else math.hypot(float(stat), mis)), word


def _point(k, d, els_k, opt, s):
    """Point ``k`` of the series: the sum, then each element started from it (module docs, 1 to 4). ``d``: the sum's
    spectrum and ``els_k`` each element's (None where absent), both prepared (``_prep``); ``opt``: the checked
    options; ``s``: what the series fixes (``ElementsFit.series``). Returns (the sum's result, its words, [each
    element's result or None], [each element's flags], the combined row, (dof, fitted, scale) of the sum, [(dof,
    fitted, scale) of each element, or None where absent])."""
    if s.get('below') is not None and s['below'][k]:     # #810: below the edge, the cheap model (card s123)
        return _below_point(k, d, els_k, opt, s)
    if s.get('linear'):                                  # #739 step 7: every parameter left is linear
        return _linear_point(k, d, els_k, opt, s)
    o, x0, xs, (lo_w, hi_w), shape = s['line_options'], s['x0'], s['xs'], s['window'], s['shape']
    f, powers, nb_t, free, names = s['dt_factors'], s['powers'], s['n_terms'], s['free'], s['names']
    sp_t, sp_e, info_t, info_e = s['shape_total'], s['shape_elements'], s['info_total'], s['info_elements']
    held_t, held_e, starts, j = s['held_total'], s['held_elements'], s['starts'], s['j']
    pr = opt.prior_kev
    n_el = len(els_k)
    xw, yw, sw, kt = _total_counts(d, 0, [[q] for q in els_k], None if f is None else f[:, k:k + 1], lo_w, hi_w)
    n = yw / kt
    data_w = opt.weights == 'data'                       # #739 step 6: each channel's sigma, in the fit's counts
    sig_t = _data_sigma(yw, sw, kt) if data_w else None
    u = (xw - x0) / xs
    ft = None if held_t is None else held_t[k]
    hw = s.get('held_width')                             # #739 step 3: the FWHM held at every point, or None
    comps = s.get('companions')                          # #739 step 4: the family's groups at each point, and
    comp = None if not comps else comps[k]               # the series' other peaks
    others, o_idx = tuple(s.get('others') or ()), list(s.get('other_index') or ())
    esc = s.get('escape')                                # #739 step 5: the escape fitted on the series' sum, or None
    esc = esc if esc is not None and esc.get('used') else None
    tm = None if esc is None else _live_column(_escape_column(d, esc, lo_w, hi_w, kt))
    hc = float(shape[0]) if opt.centre == 'held' else None  # #739 step 7: the centre held, with the width free

    def fit_sum(fixed):
        """The sum's fit at this point, with ``fixed`` its held scatter (its counts) or None (the guard's refit)."""
        ms = _Model(xw, u, 'own', shape=opt.shape, sp=sp_t, free=free, fixed=fixed, powers=powers, core=opt.core,
                    held_w=None if hw is None else _hw_at(hw['total'], k), comp=comp, others=others, tmpl=tm,
                    held_c=hc)
        if starts is not None:
            r0 = starts[k]
            h0 = r0.peaks[j].height / kt
            ho = [r0.peaks[i].height / kt for i in o_idx]
            bgs = r0.background_at(xw) / kt - (0.0 if fixed is None else fixed)
            bs = list(np.linalg.lstsq(np.column_stack(_columns(u, powers)), bgs, rcond=None)[0]) if powers else []
        else:
            b0 = float(np.median(n))
            bs = [b0 if p == 0 else 0.0 for p in powers]
            h0 = max(float(n.max() - (b0 if 0 in powers else 0.0)), 1.0)
            ho = [max(float(n[int(np.argmin(np.abs(xw - co)))]) - b0, 1.0) for co, _ in others]
        ex = _extra_start(comp, others, h0, ho) + ([] if tm is None else [ms.esc_param(max(esc['scale'], 0.0))])
        lo, hi = _bounds('own', s['window'], opt.fwhm_bounds, free, nb_t, len(ex))
        if tm is not None:
            lo[ms.t_idx] = 0.0                           # the escape's size is never negative (module docs)
        prior = None if pr is None else (shape[0], shape[1], pr[0], pr[1])
        th0 = [h0, shape[0], min(max(shape[1], opt.fwhm_bounds[0]), opt.fwhm_bounds[1])] + bs
        th0 += [sp_t[nm] for nm in free] + ex
        ths, cov, chi2, dof, at, ok, share, live_t = _poisson_map(ms, n, th0, lo, hi, prior, _shape_prior(
            opt, free, 3 + nb_t, sp_t, _point_targets(s, 'total', k)), sig=sig_t)
        words = _words(at, names['own'] + _extra_names(ms), ok, share, opt.pull_share) + list(
            info_t[k].get('words', []))
        rt = _result(ms, ths, cov, chi2, dof, kt, x0, xs, s['window'], words, o, held=info_t[k], escape=esc,
                     chi2_live=live_t)
        return ms, ths, cov, chi2, dof, words, rt
    ms, ths, cov, chi2, dof, words, rt = fit_sum(ft)
    rt = _judged(rt, ft, n)
    if _degenerate(rt) and not s.get('guard_off'):       # the guard (#810; module docs, 7; off: (d))
        r1 = fit_sum(None) if _held_is_the_cause(ft, n) else None
        if r1 is not None and not _degenerate(r1[-1]):
            word = _refit_word(rt, r1[-1], ft, n)
            ms, ths, cov, chi2, dof, words, rt = r1
            ft = None                                    # the side bands below take the sum as refitted
        else:
            rt, _, word = _misfit_error(rt, None, None if r1 is None else r1[-1])
        words = words + [word]
        rt = _with_word(rt, word)
    elif _floor_made(rt):                                # #810: the floor's channels alone, said (card s124)
        word = _floor_word(rt)
        words = words + [word]
        rt = _with_word(rt, word)
    xn = _extra_names(ms)
    at_t = (int(dof), len(ths) - (hw is not None) - (hc is not None), float(kt))
    ct, wt = ths[1], ths[2]
    sidemask = np.abs(xw - ct) > 1.5 * wt
    if comp is not None:                                 # the side bands leave out the companions too (#739 step 4)
        for de, sg in zip(comp['de'], comp['s']):
            sidemask &= np.abs(xw - ct - de) > 1.5 * wt * sg
    for co, wo in others:
        sidemask &= np.abs(xw - co) > 1.5 * wo
    prior_e = None if pr is None else (ct, wt, pr[0], pr[1])
    perts = []
    if nb_t:
        lam, vec = np.linalg.eigh(cov[3:3 + nb_t, 3:3 + nb_t])
        perts = [np.sqrt(max(l, 0.0)) * vec[:, i] for i, l in enumerate(lam)]
    areas, errs, offsets, excess, d_bg = [], [], [], [], np.zeros(len(perts))
    each_k, flags_k, at_e = [], [], []
    for e in range(n_el):
        de = els_k[e]
        if de is None:                                   # the element is absent at this point
            each_k.append(None)
            flags_k.append(['absent'])
            at_e.append(None)
            continue
        xe, ye, se, ke = _element_counts(de, f[e, k] if f is not None else 1.0, lo_w, hi_w)
        ne = ye / ke
        sig_e = _data_sigma(ye, se, ke) if data_w else None
        ue = (xe - x0) / xs
        tsum = float(yw.sum())
        share_e = float(ye.sum() / tsum) if tsum > 0 else 1.0 / n_el
        fe_ = None if held_e is None else held_e[e][k]

        def side_of(fixed):
            """This element's share of the sum's straight background in the side bands, ``fixed`` its held scatter
            (its counts) or None."""
            ys_, yws = ye, yw
            if fixed is not None and ft is not None and len(ye) == len(yw):
                ys_, yws = ye - fixed * ke, yw - ft * kt         # the side bands' straight background only
            if sidemask.any() and float(yws[sidemask].sum()) > 0 and len(ye) == len(yw):
                return float(ys_[sidemask].sum() / yws[sidemask].sum())
            return share_e
        r_kt = kt / ke
        B = ths[3:3 + nb_t] * r_kt                           # the sum's background in this element's counts
        kind = info_e[e][k].get('background', s['background_kind'])
        w_e = None if hw is None else _hw_at(hw['elements'][e], k)
        tme = None if esc is None else _live_column(_escape_column(de, esc, lo_w, hi_w, ke))

        def fit_el(fixed):
            """This element's fit at this point, with ``fixed`` its held scatter (its counts) or None (the guard's
            refit). Returns (the parameters, chi2/dof, dof, the background's perturbations (or None), the words, the
            result, the statistical error alone)."""
            side_e = side_of(fixed)
            me = _Model(xe, ue, kind, B=B, held=side_e, shape=opt.shape, sp=sp_e[e], free=free, fixed=fixed,
                        powers=powers, core=opt.core, held_w=w_e, comp=comp, others=others, tmpl=tme,
                        held_c=None if hc is None else ct)
            seed = [ths[0] * r_kt * share_e, ct, wt]
            t0 = seed + {'own': [ths[3 + i] * r_kt * side_e for i in range(nb_t)], 'scale': [side_e],
                         'held': []}[kind]
            t0 += [sp_e[e][nm] for nm in free]
            # the companions from the sum's: a scale as it is, heights in this element's counts at its share
            t0 += [v if comp is not None and comp['how'] == 'group' and i == 0 else v * r_kt * share_e
                   for i, v in enumerate(ths[ms.extra0:ms.t_idx])]
            # the escape's size from the sum's (a factor, the same in any counts), or the series' where the sum had
            # none
            t0 += [] if tme is None else [me.esc_param(max(ms.esc_size(ths) if tm is not None else esc['scale'],
                                                           0.0))]
            lo_e, hi_e = _bounds(kind, s['window'], opt.fwhm_bounds, free, nb_t,
                                 len(ths) - ms.extra0 - (tm is not None) + (tme is not None))
            if tme is not None:
                lo_e[me.t_idx] = 0.0
            sh_e = _shape_prior(opt, free, 3 + {'own': nb_t, 'scale': 1, 'held': 0}[kind], sp_e[e],
                                _point_targets(s, e, k))
            the, cove, chi2e, dofe, ate, oke, sharee, live_e = _poisson_map(me, ne, t0, lo_e, hi_e, prior_e, sh_e,
                                                                            sig=sig_e)
            extra, dd = 0.0, None
            if kind == 'held':
                a_e = _area_and_error(the, cove, ke, me)[0]
                dd = []
                for i, dp in enumerate(perts):
                    mp = _Model(xe, ue, 'held', B=B + dp * r_kt, held=side_e, shape=opt.shape, sp=sp_e[e],
                                free=free, fixed=fixed, powers=powers, core=opt.core, held_w=w_e, comp=comp,
                                others=others, tmpl=tme, held_c=None if hc is None else ct)
                    thp = _poisson_map(mp, ne, the, lo_e, hi_e, prior_e, sh_e, sig=sig_e)[0]
                    dd.append(_area_and_error(thp, cove, ke, mp)[0] - a_e)
                extra = math.sqrt(float(np.sum(np.square(dd))))
            we_words = _words(ate, names[kind] + xn, oke, sharee, opt.pull_share) + list(
                info_e[e][k].get('words', []))
            re_ = _result(me, the, cove, chi2e, dofe, ke, x0, xs, s['window'], we_words, o, extra_err=extra,
                          held=info_e[e][k], escape=esc, chi2_live=live_e)
            return the, chi2e, dofe, dd, we_words, re_, _area_and_error(the, cove, ke, me)[1]
        the, chi2e, dofe, dd, we_words, re_, stat = fit_el(fe_)
        re_ = _judged(re_, fe_, ne)
        if _degenerate(re_) and not s.get('guard_off'):  # the guard (#810; module docs, 7; off: (d))
            r1 = fit_el(None) if _held_is_the_cause(fe_, ne) else None
            if r1 is not None and not _degenerate(r1[5]):
                word = _refit_word(re_, r1[5], fe_, ne)
                the, chi2e, dofe, dd, we_words, re_, stat = r1
            else:
                re_, stat, word = _misfit_error(re_, stat, None if r1 is None else r1[5])
            we_words = we_words + [word]
            re_ = _with_word(re_, word)
        elif _floor_made(re_):                           # #810: the floor's channels alone, said (card s124)
            word = _floor_word(re_)
            we_words = we_words + [word]
            re_ = _with_word(re_, word)
        if dd is not None:
            d_bg += np.array(dd)
        each_k.append(re_)
        flags_k.append(we_words)
        at_e.append((int(dofe), len(the) - (hw is not None) - (hc is not None), float(ke)))
        areas.append(re_.peaks[0].area)
        errs.append(stat)
        offsets.append(1e3 * (the[1] - ct))
        excess.append(chi2e - 1)
    bg_err = float(np.sqrt(np.sum(d_bg ** 2)))
    combined = dict(area=float(np.sum(areas)), area_err=float(math.sqrt(np.sum(np.square(errs)) + bg_err ** 2)),
                    bg_err=bg_err, method=s['method'], n_elements=len(areas), centre_offsets_ev=offsets,
                    excess_elements=float(np.sum(excess)), excess_total=float(chi2 - 1))
    if s.get('scale_by_misfit'):                         # #799 item 1: Fit lines' fallback 'scaled', the sum only
        rt = _fl._times_sqrt_chi2(rt)
    return rt, words, each_k, flags_k, combined, at_t, at_e


def _profile_name(core):
    """``peaks._profile``'s and ``peaks._area``'s name of a line's core."""
    return core if core in ('gaussian', 'lorentzian') else 'pseudo-voigt'


def _escape_data(d, esc, lo_w, hi_w):
    """Spectrum ``d``'s Si escape template on the window's channels, in the spectrum's own units (as Fit lines hands
    it to ``peaks.fit_series``; ``_escape_column`` is it over the count scale), or None where it is empty there."""
    x = d[:, 0]
    return _live_column(escape_template(d, float(esc['shift']))[(x >= lo_w) & (x <= hi_w)])


def _linear_fit(x, y, sig, k, c, w, opt, sp, s, comp, kind='own', guard=True, held_refit=None, **kw):
    """``_linear_fit_one`` with the guard on a degenerate fit (module docs, 7; #810), where ``guard``; ``held_refit``:
    the held background's share for the refit without the held scatter (None: ``held``'s). Returns its (result,
    dict); the dict's 'guard' is 'refit' where the refit without the held scatter was taken, 'widened' where the area
    was kept and its error widened, and its 'guard_word' the words; neither where the guard did nothing."""
    res, got = _linear_fit_one(x, y, sig, k, c, w, opt, sp, s, comp, kind, **kw)
    if not guard or s.get('guard_off') or not _degenerate(res):
        return res, got
    scat = kw.get('scat')
    n = np.asarray(y, float) / float(k)                  # the window's counts, as _point fits them
    fixed = None if scat is None else np.asarray(scat, float) / float(k)
    r1 = None
    if not s.get('no_refit') and _held_is_the_cause(fixed, n):   # #810 (a): no refit below the edge
        r1 = _linear_fit_one(x, y, sig, k, c, w, opt, sp, s, comp, kind, **dict(
            kw, scat=None, held=kw.get('held') if held_refit is None else held_refit))
        if not _degenerate(r1[0]):
            word = _refit_word(res, r1[0], fixed, n)
            return _with_word(r1[0], word), dict(r1[1], guard='refit', guard_word=word)
    new, _, word = _misfit_error(res, None, None if r1 is None else r1[0])
    return _with_word(new, word), dict(got, area_err=float(new.peaks[0].area_err), guard='widened', guard_word=word)


def _linear_fit_one(x, y, sig, k, c, w, opt, sp, s, comp, kind='own', bd=None, bdense=None, held=None, scat=None,
                    tmpl=None, errs=(math.nan, math.nan), info=None, esc=None, words=(), eta=None):
    """One spectrum at a linear point (#739 step 7; module docs, "The centre and the linear solver"): the line held at
    centre ``c`` and FWHM ``w``; its height, the family's groups (``comp``), the series' other peaks, the background
    and the escape's size solved by Fit lines' step (``peaks.solve_linear``), in the spectrum's own units (``y``,
    ``sig``; ``k``, its count scale). ``sp``: the shape's held parameters. ``kind``: the background 'own' (u^p over the
    powers), 'scale' (``bd``, the sum's background on these channels, times a fitted scale) or 'held' (``held`` times
    ``bd``, added and not fitted); ``bdense``: the sum's background's coefficients (dense, its units), which 'scale'
    and 'held' report scaled; ``scat``: the held scatter in the spectrum's units, added and not fitted, or None;
    ``tmpl``: the escape's template in the spectrum's units, or None; ``errs``: the centre's and the FWHM's errors to
    report (the held shape's); ``eta``: a pseudo-Voigt's eta (None: ``sp``'s, the spectrum's own held one). Returns
    (the result, dict(area, area_err (the line's, from its height alone), bg_cov (the 'own' background's covariance),
    dof, solved))."""
    powers = s['powers']
    j = s.get('j')
    o_idx = list(s.get('other_index') or ())
    others = tuple(s.get('others') or ())
    shapes = s.get('peak_shapes')                         # per series peak: (profile name, eta), or None
    perrs = s.get('peak_errs')
    plain = opt.shape == 'gauss'                          # no tail or step: Fit lines' profiles
    name = _profile_name(opt.core)
    if eta is None:                                       # a pseudo-Voigt's eta: this spectrum's own held one
        eta = float(sp.get('eta', s.get('line_eta', 0.5))) if opt.core == 'pseudo-voigt' else \
            float(s.get('line_eta', 0.0))
    spk = dict(sp, kind=opt.shape)
    if opt.core != 'gaussian':
        spk['core'] = opt.core
        if opt.core == 'pseudo-voigt':
            spk['eta'] = eta
    t = float(spk.get('tail', 0.0)) if opt.shape in _TAILED else 0.0

    def unit(xc, wc, nm, et):
        """A line of unit height at ``xc``, FWHM ``wc``."""
        if plain:
            return peaks._profile(x, xc, wc, et, nm)
        return _line(x, 1.0, xc, wc, opt.shape, spk)

    def area(h, wc, nm, et):
        """A line's area for height ``h``."""
        if plain:
            return peaks._area(h, wc, et, nm)
        return h * wc * _unit_area(spk) / (1.0 - t)

    # the line and the series' other peaks in the series' order (Fit lines' columns), then the family's groups
    order = sorted([(0 if j is None else j, None)] + [(i, n) for n, i in enumerate(o_idx)], key=lambda q: q[0])
    cols, roles = [], []
    for i, n in order:
        if n is None:
            col = unit(c, w, name, eta)
            if comp is not None and comp['how'] == 'table':      # the groups at the table's ratios to the line
                for de, ra, sg in zip(comp['de'], comp['ratio'], comp['s']):
                    col = col + (float(ra) / float(sg)) * unit(c + de, w * sg, name, eta)
            roles.append(('line', None))
        else:
            nm, et = shapes[i] if shapes is not None else (name, eta)
            col = unit(others[n][0], others[n][1], nm, et)
            roles.append(('other', n))
        cols.append(col)
    if comp is not None and comp['how'] == 'group':               # one scale on the table's ratios, times the height
        grp = None
        for de, ra, sg in zip(comp['de'], comp['ratio'], comp['s']):
            term = (float(ra) / float(sg)) * unit(c + de, w * sg, name, eta)
            grp = term if grp is None else grp + term
        cols.append(grp)
        roles.append(('group', None))
    elif comp is not None and comp['how'] == 'free':
        for g, (de, sg) in enumerate(zip(comp['de'], comp['s'])):
            cols.append(unit(c + de, w * sg, name, eta))
            roles.append(('free', g))
    n_lines = len(cols)
    u = (x - s['x0']) / s['xs']
    if kind == 'own':
        cols += [u ** p for p in powers]
    elif kind == 'scale':
        cols.append(bd)
    nb = len(cols) - n_lines
    if tmpl is not None:
        cols.append(tmpl)
    off = scat
    if kind == 'held':
        hb = float(held) * bd
        off = hb if off is None else off + hb
    A = np.column_stack(cols)
    n_par = A.shape[1]
    sg_ = np.asarray(sig, float) if sig is not None else np.zeros(len(y))
    if not np.any(y) or not (np.any(y > 0) or np.any(np.isfinite(sg_) & (sg_ > 0))):
        # no count (#626): heights 0, each line's error one count. Also where no channel has a count or a sigma, only
        # the escape strip's residue (1e-8 of a count below zero on an empty element, card s123): the noise of
        # neighbouring channels would make that residue the data, at chi2/dof 7e17 and an error 1e-18
        one = float(k) * (float(np.median(np.abs(np.diff(x)))) if len(x) > 1 else 1.0)
        coef, chi2 = np.zeros(n_par), 0.0
        err = np.zeros(n_par)
        for q, (role, _) in enumerate(roles):
            per = abs(area(1.0, w, name, eta)) if role != 'other' else 0.0
            err[q] = one / per if per > 0 else 0.0
        cov = np.diag(err ** 2)
    else:
        sk = sig
        if opt.weights == 'data':                         # #739 step 6's rule where no sigma can be had: one count
            se = peaks.noise_sigma(y, sig)
            if not (np.all(np.isfinite(se)) and float(np.min(se)) > 1e-200):
                sk = np.full(len(y), float(k))
        coef, cov, chi2, err = peaks.solve_linear(A, y, sk, opt.weights, offset=off)
        bad = ~(np.isfinite(err) & (err > 0))
        if bad.any():                                     # #739 step 8: never a zero error (module docs)
            sd = peaks.noise_sigma(y, sk)
            info = np.sum(np.square(A / sd[:, None]), axis=0)
            big = np.finfo(float).max
            with np.errstate(divide='ignore', over='ignore'):
                floor = np.where(info > 0, 1.0 / np.sqrt(np.where(info > 0, info, 1.0)), big)
            err = np.where(bad, np.minimum(floor, big), err)
            words = tuple(words) + ("an error came out zero or not a number: floored at the line's own information "
                                    "(#739 step 8)",)
    eta_r = {'gaussian': 0.0, 'lorentzian': 1.0}.get(opt.core, eta)
    li = roles.index(('line', None))
    h, he = float(coef[li]), float(err[li])
    a_line, e_line = area(h, w, name, eta), abs(area(he, w, name, eta))
    line = peaks.Peak(float(c), errs[0], float(w), errs[1], h, he, a_line, e_line, opt.core, eta_r)
    more = []
    if comp is not None:                                  # the family's groups, then the other peaks (as _result)
        for g, (de, ra, sg) in enumerate(zip(comp['de'], comp['ratio'], comp['s'])):
            if comp['how'] == 'table':
                hg, eg = h * float(ra) / float(sg), he * float(ra) / float(sg)
            elif comp['how'] == 'group':
                q = roles.index(('group', None))
                hg, eg = float(coef[q]) * float(ra) / float(sg), float(err[q]) * float(ra) / float(sg)
            else:
                q = roles.index(('free', g))
                hg, eg = float(coef[q]), float(err[q])
            wg = float(w * sg)
            more.append(peaks.Peak(float(c + de), 0.0, wg, 0.0, hg, abs(eg), area(hg, wg, name, eta),
                                   abs(area(eg, wg, name, eta)), opt.core, eta_r))
    for n, (co, wo) in enumerate(others):
        i = o_idx[n]
        q = roles.index(('other', n))
        nm, et = shapes[i] if shapes is not None else (name, eta)
        ce, we = perrs[i] if perrs is not None else (0.0, 0.0)
        ho, eo = float(coef[q]), float(err[q])
        more.append(peaks.Peak(float(co), ce, float(wo), we, ho, eo, area(ho, wo, nm, et), abs(area(eo, wo, nm, et)),
                               nm if shapes is not None else opt.core, et if shapes is not None else eta_r))
    if kind == 'own':
        bgc = peaks._dense(coef[n_lines:n_lines + nb], powers)
    else:
        bgc = (float(coef[n_lines]) if kind == 'scale' else float(held)) * np.asarray(bdense, float)
    dof = max(len(y) - n_par, 1)
    args = ([line] + more, bgc, s['x0'], s['xs'], chi2, tuple(s['window']), int(len(x)), True, '; '.join(words),
            s['line_options'])
    if plain and scat is None and tmpl is None:
        res = peaks.FitResult(*args)
    else:
        extra = {} if scat is None else dict(held=(np.asarray(x, float), scat), scatter=dict(info or {}))
        if tmpl is not None:                              # the escape's term, in the spectrum's units
            extra['escape'] = dict(x=np.asarray(x, float), y=float(coef[-1]) * tmpl, size=float(coef[-1]),
                                   error=float(err[-1]), shift=float((esc or {}).get('shift', 0.0)))
        res = ShapedFitResult(*args, line_shape=spk, **extra)
    bg_cov = cov[n_lines:n_lines + nb, n_lines:n_lines + nb] if kind == 'own' else None
    return res, dict(area=a_line, area_err=e_line, bg_cov=bg_cov, dof=dof, solved=n_par)


def _linear_point(k, d, els_k, opt, s):
    """``_point`` where every parameter left is linear (#739 step 7; module docs, "The centre and the linear
    solver"): the sum, then each element, by Fit lines' step (``_linear_fit``), with the side bands, the held
    background's perturbations and the combined row as ``_point`` makes them. Returns what ``_point`` does."""
    lo_w, hi_w = s['window']
    f, powers = s['dt_factors'], s['powers']
    sp_t, sp_e, info_t, info_e = s['shape_total'], s['shape_elements'], s['info_total'], s['info_elements']
    held_t, held_e, hw = s['held_total'], s['held_elements'], s['held_width']
    comps = s.get('companions')
    comp = None if not comps else comps[k]
    others = tuple(s.get('others') or ())
    esc = s.get('escape')
    esc = esc if esc is not None and esc.get('used') else None
    n_el = len(els_k)
    xw, yw, sw, kt = _total_counts(d, 0, [[q] for q in els_k], None if f is None else f[:, k:k + 1], lo_w, hi_w)
    if s.get('k_total') is not None and not np.any((yw > 0) & (sw > 0)):    # no count, no sigma: the series' scale,
        kt = float(s['k_total'])                                            # as Fit lines' one count (#626, 9b)
    c, w_t = float(s['shape'][0]), _hw_at(hw['total'], k)
    ft = None if held_t is None else held_t[k]
    words = list(info_t[k].get('words', []))
    rt, got_t = _linear_fit(xw, yw, sw, kt, c, w_t, opt, sp_t, s, comp, 'own',
                            scat=None if ft is None else np.asarray(ft, float) * kt,
                            tmpl=None if esc is None else _escape_data(d, esc, lo_w, hi_w), errs=s['line_errs'],
                            info=info_t[k], esc=esc, words=words, eta=s['line_eta'])
    if got_t.get('guard'):                               # the guard (#810; module docs, 7)
        words.append(got_t['guard_word'])
        if got_t['guard'] == 'refit':
            ft = None                                    # the side bands below take the sum as refitted
    at_t = (int(got_t['dof']), int(got_t['solved']), float(kt))
    bg_t = np.asarray(rt.background, float)               # the sum's background, dense, in its units
    sidemask = np.abs(xw - c) > 1.5 * w_t
    if comp is not None:
        for de, sg in zip(comp['de'], comp['s']):
            sidemask &= np.abs(xw - c - de) > 1.5 * w_t * sg
    for co, wo in others:
        sidemask &= np.abs(xw - co) > 1.5 * wo
    perts = []
    if got_t['bg_cov'] is not None and len(powers):
        lam, vec = np.linalg.eigh(got_t['bg_cov'])
        perts = [np.sqrt(max(l_, 0.0)) * vec[:, i] for i, l_ in enumerate(lam)]

    def bg_on(coef, ue):
        """A background's coefficients (dense) on channels at ``ue``."""
        out = np.zeros_like(ue)
        for p in powers:
            out = out + float(coef[p]) * ue ** p
        return out
    areas, errs, offsets, excess, d_bg = [], [], [], [], np.zeros(len(perts))
    each_k, flags_k, at_e = [], [], []
    for e in range(n_el):
        de = els_k[e]
        if de is None:                                   # the element is absent at this point
            each_k.append(None)
            flags_k.append(['absent'])
            at_e.append(None)
            continue
        xe, ye, se, ke = _element_counts(de, f[e, k] if f is not None else 1.0, lo_w, hi_w)
        if s.get('k_total') is not None and not np.any((ye > 0) & (se > 0)):   # no count, no sigma: the series'
            ke = float(s['k_total']) * (f[e, k] if f is not None and np.isfinite(f[e, k]) else 1.0)   # (as the sum)
        tsum = float(yw.sum())
        share_e = float(ye.sum() / tsum) if tsum > 0 else 1.0 / n_el
        fe_ = None if held_e is None else held_e[e][k]

        def side_of(fixed):
            """This element's share of the sum's straight background in the side bands, ``fixed`` its held scatter
            (its counts) or None."""
            ys_, yws = ye, yw
            if fixed is not None and ft is not None and len(ye) == len(yw):
                ys_, yws = ye - fixed * ke, yw - ft * kt         # the side bands' straight background only
            if sidemask.any() and float(yws[sidemask].sum()) > 0 and len(ye) == len(yw):
                return float(ys_[sidemask].sum() / yws[sidemask].sum())
            return share_e
        side_e = side_of(fe_)
        kind = info_e[e][k].get('background', s['background_kind'])
        ue = (xe - s['x0']) / s['xs']
        bd = bg_on(bg_t, ue) if kind != 'own' else None
        we = list(info_e[e][k].get('words', []))
        kw = dict(kind=kind, bd=bd, bdense=bg_t, held=side_e, held_refit=side_of(None),
                  scat=None if fe_ is None else np.asarray(fe_, float) * ke,
                  tmpl=None if esc is None else _escape_data(de, esc, lo_w, hi_w), errs=s['line_errs'],
                  info=info_e[e][k], esc=esc, words=we)
        re_, got_e = _linear_fit(xe, ye, se, ke, c, _hw_at(hw['elements'][e], k), opt, sp_e[e], s, comp, **kw)
        if got_e.get('guard'):                           # the guard (#810; module docs, 7)
            we.append(got_e['guard_word'])
            if got_e['guard'] == 'refit':                # its background's perturbations below, as refitted
                kw = dict(kw, scat=None, held=kw['held_refit'])
        extra = 0.0
        if kind == 'held' and perts:                     # the sum's background's error, carried through (as _point)
            dd = []
            for dp in perts:
                dpd = np.zeros_like(bg_t)
                dpd[list(powers)] = dp
                kp = dict(kw, bd=bg_on(bg_t + dpd, ue), bdense=bg_t + dpd)
                dd.append(_linear_fit(xe, ye, se, ke, c, _hw_at(hw['elements'][e], k), opt, sp_e[e], s, comp,
                                      guard=False, **kp)[1]['area'] - got_e['area'])
            d_bg += np.array(dd)
            extra = math.sqrt(float(np.sum(np.square(dd))))
            p0 = re_.peaks[0]
            re_ = replace(re_, peaks=[replace(p0, area_err=float(math.sqrt(p0.area_err ** 2 + extra ** 2)))] +
                          list(re_.peaks[1:]))
        each_k.append(re_)
        flags_k.append(we)
        at_e.append((int(got_e['dof']), int(got_e['solved']), float(ke)))
        areas.append(re_.peaks[0].area)
        errs.append(got_e['area_err'])
        offsets.append(0.0)                              # every element at the held centre
        excess.append(re_.chi2_dof - 1)
    bg_err = float(np.sqrt(np.sum(d_bg ** 2)))
    combined = dict(area=float(np.sum(areas)), area_err=float(math.sqrt(np.sum(np.square(errs)) + bg_err ** 2)),
                    bg_err=bg_err, method=s['method'], n_elements=len(areas), centre_offsets_ev=offsets,
                    excess_elements=float(np.sum(excess)), excess_total=float(rt.chi2_dof - 1))
    if s.get('scale_by_misfit'):                         # #799 item 1: Fit lines' fallback 'scaled', the sum only
        rt = _fl._times_sqrt_chi2(rt)
    return rt, words, each_k, flags_k, combined, at_t, at_e


def _bic(res, at):
    """A linear fit's BIC, chi2 + k ln n (Pearson chi2, k the parameters solved, n the channels; ``at``: (dof,
    solved, scale) as ``_linear_point`` gives it). Compared only between fits of the same channels."""
    dof, solved = int(at[0]), int(at[1])
    return float(res.chi2_dof) * dof + solved * math.log(max(dof + solved, 2))


#: Below the edge (module docs, 8): the resonant Raman peak is tried where it lies this many of the line's widths or
#: more from the line. Nearer, it and the line trade and the BIC cannot tell it from the background's misfit: at 0.25,
#: on test_below_edge's scan (no Raman peak drawn) it was taken in four tests and the line read -3.2 to -3.6 sigma
#: (card s123).
RAMAN_APART = 1.0


def _exciting_edge(line_kev, family, e0, span=3.0, tol=1e-3):
    """The lowest beam (keV) above ``e0`` that excites a row of ``family`` within ``fluorescence.FAMILY_GUESS_KEV`` of
    ``line_kev`` (``below_edge``'s rule, by bisection to ``tol``), or None where none does within ``span`` keV."""
    if not family or not (np.isfinite(e0) and e0 > 0):
        return None
    near = lambda b: any(abs(float(r[1]) - float(line_kev)) <= _fl.FAMILY_GUESS_KEV for r in family_rows(family, b))
    lo, hi = float(e0), float(e0) + span
    if near(lo) or not near(hi):
        return None
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if near(mid) else (mid, hi)
    return hi


def _below_point(k, d, els_k, opt, s):
    """Point ``k`` below the edge (``below_edge``; #810, card s123): the cheap model, by the linear path
    (``_linear_point``): the line at the energy asked for, its core the preset's, held at the width the series holds
    there (else the detector's at the line), with no tail, no step and none of the family's lines (the same
    element's, unexcited too), on the series' background terms, with the escape and any held scatter as the series
    has them; each fit then keeps the lowest BIC of that model with the background up to the cubic, the resonant
    Raman peak and the scatter's escape (module docs, 8). Every parameter left is linear, so each spectrum is solved
    by Fit lines' step: no start, no iteration. The guard widens a degenerate fit's error to cover the line absent and
    never refits there (way out (a)). Returns what ``_point`` does, each fit's words saying so."""
    b = s['below_model']
    e0 = float(b['beams'][k])
    lo_w, hi_w = s['window']
    held_t = s.get('held_total')
    word = b['word'] % (e0,)
    # the box clear of the scatter's own features, which the cheap model does not follow: its top at most
    # scatter.LINE_GAP (0.45 keV) above the line, where the scatter's sizing window starts, and its bottom above the
    # scatter's escape (the beam - Si Kalpha, 1.5 of its widths), never nearer the line than 1.5 of the line's widths.
    # Card s123's census: under #789's 'wide' (the line -0.9 to +1.0 keV) 32 % of the moved fits were worse by BIC,
    # their misfit at the box's bottom; bounding it took that to 8.5 %, at the line. A built-in's box (the line
    # -0.53 to +0.425 keV) is left as it is: a box at the line +-0.45 doubled gauss's worse fits there.
    reach = scatter_model.LINE_GAP
    w_l = _hw_at(b['held_width']['total'], k)
    e_esc = e0 - _fl.SI_KA_KEV
    lo_b = lo_w
    if e_esc < b['centre']:
        lo_b = max(lo_w, min(e_esc + 1.5 * detector_fwhm(e_esc, opt.noise_kev), b['centre'] - 1.5 * w_l))
    hi_b = min(hi_w, b['centre'] + reach)
    held_e = s.get('held_elements')
    if lo_b > lo_w or hi_b < hi_w:
        def cut(xs_, h):
            """A held part on the box's channels (``h`` on the series' window's)."""
            if h is None:
                return None
            xw_ = xs_[(xs_ >= lo_w) & (xs_ <= hi_w)]
            return np.asarray(h, float)[(xw_ >= lo_b) & (xw_ <= hi_b)]
        if held_t is not None:
            held_t = list(held_t)
            held_t[k] = cut(d[:, 0], held_t[k])
        if held_e is not None:
            held_e = [list(r) for r in held_e]
            for e, de in enumerate(els_k):
                if de is not None:
                    held_e[e][k] = cut(de[:, 0], held_e[e][k])
        lo_w, hi_w = lo_b, hi_b
        word += "; the box %.4g to %.4g keV, clear of the scatter peak and its escape" % (lo_w, hi_w)
    if held_t is None or held_t[k] is None:
        # no scatter held here: the box stops below the scatter peak (where scatter.SIZE_LO puts its sizing window's
        # start, 0.5 keV under the beam), never nearer the line than 1.5 of its widths
        top = max(min(hi_w, e0 - scatter_model.SIZE_LO), b['centre'] + 1.5 * _hw_at(b['held_width']['total'], k))
        if top < hi_w:
            hi_w = top
            word += "; the box's top at %.4g keV, below the scatter peak (no scatter held)" % top
    sc = dict(s, linear=True, shape=(b['centre'], b['fwhm']), held_width=b['held_width'], companions=None, others=(),
              other_index=[], j=None, peak_shapes=None, peak_errs=None, line_errs=(math.nan, 0.0), line_eta=b['eta'],
              shape_total={}, shape_elements=[{} for _ in els_k], free=(), no_refit=True, below=None,
              window=(lo_w, hi_w), held_total=held_t, held_elements=held_e)
    oc = replace(opt, shape='gauss', shape_free=(), shape_pull=None)
    # The model's extra parts, each fit (the sum's, each element's) keeping the one of lowest BIC (chi2 + k ln n) of a
    # few made alike (the owner, 2026-12-22: changes "justified by chi squared and information criterion"; card s123's
    # census judged each fit on its own BIC, so an element does not take terms only the sum gains by):
    # - the background's order, from the series' terms up to the cubic (a background of 'none' is the user's). Where
    #   no scatter is held nothing models its low side, which rises across the box: a straight background read it as
    #   a line at -48 sigma (chi2/dof 2249) on test_below_edge's scan;
    # - the resonant Raman peak, at the line less the beam's distance under the edge that excites it, and the
    #   scatter's escape (the beam - Si Kalpha), each where it lies in the box a width or more from the line (card
    #   s123: under 'wide' the escape's strip residue sat at the box's bottom, and the old model's family lines took
    #   it; nearer the line a peak and the line trade: a Raman peak 0.43 of a width off took the synthetic scan's
    #   background misfit, the line then -3.6 sigma).
    # An element whose background is the sum's ('held', 'scale') takes the sum's choice.
    orders = [tuple(s['powers'])]
    if len(s['powers']):
        for p in [q for q in range(4) if q not in s['powers']]:
            orders.append(tuple(sorted(orders[-1] + (p,))))
    w_line = _hw_at(b['held_width']['total'], k)
    edge = _exciting_edge(b['centre'], b['family'], e0)
    known = []
    if edge is not None:
        known.append(('the resonant Raman peak', b['centre'] - (edge - e0), w_line, RAMAN_APART))
    e_esc = e0 - _fl.SI_KA_KEV
    known.append(("the scatter's escape", e_esc, detector_fwhm(e_esc, opt.noise_kev), 1.0))
    known = [q[:3] for q in known if lo_w + 0.5 * q[2] <= q[1] <= hi_w - 0.5 * q[2] and
             abs(q[1] - b['centre']) >= q[3] * w_line]
    extras = [()] + [(q,) for q in known] + ([tuple(known)] if len(known) > 1 else [])
    tried = []
    for pw in orders:
        for ex in extras:
            others = tuple((float(c_q), float(w_q)) for _, c_q, w_q in ex)
            sc_c = dict(sc, powers=pw, n_terms=len(pw), others=others, other_index=list(range(1, len(others) + 1)))
            said = []
            if pw != tuple(s['powers']):
                said.append('its background in u^%s' % ', u^'.join(str(q) for q in pw))
            said += ['%s at %.4g keV' % (n_q, c_q) for n_q, c_q, _ in ex]
            tried.append((_linear_point(k, d, els_k, oc, sc_c), said))
    i_t = int(np.argmin([_bic(g[0], g[5]) for g, _ in tried]))
    rt, words, _e, _f, combined, at_t, _a = tried[i_t][0]
    each_k, flags_k, at_e, said_e = list(_e), list(_f), list(_a), [tried[i_t][1]] * len(els_k)
    swap = 0.0
    for e in range(len(els_k)):
        if each_k[e] is None or s['info_elements'][e][k].get('background', s['background_kind']) != 'own':
            continue
        bics = [_bic(g[2][e], g[6][e]) if g[2][e] is not None else np.inf for g, _ in tried]
        i_e = int(np.argmin(bics))
        if i_e != i_t:
            g = tried[i_e][0]
            swap += float(g[2][e].peaks[0].area_err) ** 2 - float(each_k[e].peaks[0].area_err) ** 2
            combined = dict(combined, area=combined['area'] - each_k[e].peaks[0].area + g[2][e].peaks[0].area,
                            excess_elements=combined['excess_elements'] - each_k[e].chi2_dof + g[2][e].chi2_dof)
            each_k[e], flags_k[e], at_e[e], said_e[e] = g[2][e], g[3][e], g[6][e], tried[i_e][1]
    if swap:
        combined = dict(combined, area_err=float(math.sqrt(max(combined['area_err'] ** 2 + swap, 0.0))))
    tail = lambda said: '' if not said else '; %s (the lowest BIC)' % '; '.join(said)
    w_t = word + tail(tried[i_t][1])
    rt = _with_word(rt, w_t)
    each_k = [None if r is None else _with_word(r, word + tail(sd)) for r, sd in zip(each_k, said_e)]
    flags_k = [fl if r is None else list(fl) + [word + tail(sd)] for r, fl, sd in zip(each_k, flags_k, said_e)]
    return rt, list(words) + [w_t], each_k, flags_k, combined, at_t, at_e


def _fit_elements(spectra, total, opt, series, prog, hs=None, lt=None, on_point=None):
    """``fit_elements``' work, with its checked options; ``prog`` is started here."""
    # each part's weight: roughly its share of the time (with the scatter held, its shapes and its sizing take most
    # of it)
    w_scatter = 80 if opt.scatter != 'none' else 0
    shaped = bool(_pars_of(opt.shape, opt.core))             # the shape has parameters to fit on the series' sums
    shaped = shaped or opt.width == 'sum'                    # or the width is fitted there (#739 step 3)
    law_c = opt.width_law and opt.width == 'detector' and (hs is None or (lt is not None and not lt['fallen']))
    shaped = shaped or law_c                                 # #739 width law C (its switch on, width_law): each
    #                                                          part's series sum's width moved by the rate, fitted
    #                                                          on the series' sums as for 'sum' (the line test's kept)
    law = opt.shape_pull_target == 'law' and bool(_free_names(opt))
    # #810 (the owner's order of 2026-12-22; card s123): the points below the edge take the cheap model; where no
    # point is above it, the series' shape fits and the law's first pass have no line to fit and are not made. The
    # engine's own path only: the line test (Fit lines' fit, rung 0) has its own rule for a line that is absent.
    o_line = opt.line_options
    line_c = float(o_line.centres[0]) if o_line is not None and o_line.centres else None
    below = below_edge(line_c, opt.beam_kev, len(total), opt.family) if lt is None and hs is None else None
    if below is not None and not any(below):
        below = None
    all_below = below is not None and all(below)
    if all_below:
        shaped, law, law_c = False, False, False
    w_shapes = 5 if shaped else 0
    w_first = 10 if law and two_passes(opt) else 0          # the law's first pass, when a pull follows it
    # the sum alone (Fit lines through the engine, #739 step 9b; a single spectrum): Fit lines' words on the bar
    alone = not spectra
    prog.start(5 + w_scatter + w_shapes + w_first + 10, 'Fitting lines' if alone else 'Fitting the elements')
    at_each = 'each spectrum' if alone else 'each point'
    o = opt.line_options or peaks.FitOptions(n_peaks=1)
    prep = _prep(opt)
    tot = [prep(d) for d in total]
    els = [[None if d is None else prep(d) for d in sp] for sp in spectra]
    if lt is not None and 'family' in lt:       # #739 (c): the line test placed the family (or none) on the Sum
        fam_plan, fam_notes = lt['family'], []
    else:
        fam_plan, o, fam_notes = _family(opt, o, tot, None if series is None else series[1])
    # 'window', where it places the family (card s106): the series fit that starts the line is the one before the
    # widening, on the box asked for with the groups inside it; the window is the box widened
    o_start = None if fam_plan is None else fam_plan.get('start')

    def started(fit):
        if o_start is None:
            return fit
        return fit[0], _window(tot[0][:, 0], o)[1], fit[2], fit[3], fit[4]

    with prog.stage(5, text="the series' sum"):
        keep = {}                               # #739 step 9a: the series fit of the sum, for the result
        shape, window, starts, j, n_other = series if series is not None else started(
            _series(tot, o if o_start is None else o_start, weights=opt.weights, keep=keep))
    if lt is not None:                          # #739 step 8: the line test fitted it, as Fit lines does
        escape, esc_notes = lt['escape'], list(lt['escape_notes'])
    else:
        escape, esc_notes = _series_escape(total, opt, o, shape, window)     # #739 step 5: 'fit' and 'auto'
    tot_s, els_s, fitted_esc = tot, els, None   # the scatter's spectra (stripped); the escape where it is fitted
    if escape is not None and escape['used']:   # every other fit takes the spectra as given, the template free
        fitted_esc = escape
        prep = _prep(opt, escape)
        tot = [prep(d) for d in total]
        els = [[None if d is None else prep(d) for d in sp] for sp in spectra]
        if series is None:                      # Fit lines' own series fit with the escape
            templates = [escape_template(d, escape['shift']) for d in tot]
            shape, window, starts, j, n_other = started(_series(tot, o if o_start is None else o_start, templates,
                                                                escape['scale'], weights=opt.weights, keep=keep))
    ref_peaks = None if starts is None else starts[0].peaks  # the series' peaks: its fit's, or the shape handed in
    if hs is not None:                          # #739 step 8: the shape the line test found (or its fallback's)
        box = _window(tot[0][:, 0], o)[1]
        shape = (float(hs.peaks[hs.line].centre), float(hs.peaks[hs.line].fwhm))
        window = (max(float(hs.window[0]), box[0]), min(float(hs.window[1]), box[1]))
        j, n_other, starts, ref_peaks = hs.line, len(hs.peaks) - 1, None, hs.peaks
    lo_w, hi_w = window
    x0, xs = 0.5 * (lo_w + hi_w), 0.5 * (hi_w - lo_w)
    if hs is not None:
        x0, xs = float(hs.x0), float(hs.xs)
    f = None if opt.dt_factors is None else np.asarray(opt.dt_factors, float)
    powers = _powers(opt.terms)
    nb_t = len(powers)
    bg_kind = opt.background if powers else 'own'          # with no term there is nothing to scale or hold
    names = {'own': ['height', 'centre', 'fwhm'] + ['b%d' % p for p in powers],
             'scale': ['height', 'centre', 'fwhm', 'scale'], 'held': ['height', 'centre', 'fwhm']}
    notes = []
    far = keep.get('far') if series is None and hs is None else None
    if far is not None:                                     # C1 (#810, card s104)
        notes.append("the series' sum's line at %.4g keV is %.3g keV from the %.4g keV asked for, farther than %g of "
                     "the detector's width (Fit lines' rule): set aside, so the line starts at the energy asked for, at "
                     "the detector's width" % (far[0], abs(far[0] - far[1]), far[1], _fl.CENTRE_TOLERANCE))
    if not powers and opt.background != 'own':
        notes.append("background %r with no term: there is no background to %s, so the sum and each element are "
                     "fitted with none" % (opt.background, 'scale' if opt.background == 'scale' else 'hold'))
    if opt.core != 'gaussian' and o.shape != opt.core:
        notes.append("the series fit that starts the line and centres its pull is a %s, the line's core a %s"
                     % (o.shape, opt.core))
    if lt is not None:                                      # #739, width law C: the rates (the line test's: the box
        law_lr = lt.get('law_rates')                        # as asked, before any widening)
        law_why = '' if law_lr is not None else 'no rates given'
    elif opt.width_law:
        law_lr, law_why = law_rates(opt.rates, spectra, total, None if opt.line_options is None else
                                    opt.line_options.x_range, opt.sum_rates)
    else:                                                   # the switch off: no rate for the width (#739)
        law_lr, law_why = None, ''
    if not law_c:
        law_lr, law_why = None, ''
    fb_law = None if lt is None else lt.get('law')         # the fallback's widths by the law (its line test)
    c_rates, c_level = None, None                           # the family's groups' width ratio at each point's rate
    if fb_law is not None:
        c_rates, c_level = lt['law_rates']['total'], fb_law['level_kev']
    elif law_lr is not None:
        if lt is not None:
            n_c, src_c = float(lt['noise']['kev']), lt['noise']['source']
        else:                                               # a noise asked from the run is not measured for a ratio
            given_c = abs(float(opt.noise_kev) - _fl.NOISE_KEV_DEFAULT) > 1e-12
            n_c = float(opt.noise_kev)
            src_c = ('set' if (given_c if opt.noise_set is None else opt.noise_set) else
                     'given' if given_c else 'default')
        c_rates, c_level = law_lr['total'], _fl.held_level(n_c, src_c, opt.n_elements or len(spectra),
                                                            law_lr['series'])[0]
    comps, others, o_idx, fam_rec = None, (), [], None      # #739 step 4: the family's groups, the other peaks
    if fam_plan is not None:
        line_g = fam_plan['groups'][fam_plan['main']]
        e0 = float(np.median(line_g['kev']))
        kept = [g for g in fam_plan['selected']
                if lo_w <= shape[0] + float(np.median(fam_plan['groups'][g]['kev'])) - e0 <= hi_w]
        if len(kept) < len(fam_plan['selected']):
            fam_notes.append("the family's lines: %s left out, beyond the series' window" % ', '.join(
                fam_plan['groups'][g]['name'] for g in fam_plan['selected'] if g not in kept))
        fam_plan = dict(fam_plan, selected=kept) if kept else None
    if fam_plan is not None:
        comps = [_companions_at(fam_plan, k, opt.family_ratios, opt.noise_kev) if c_rates is None else
                 _companions_at(fam_plan, k, opt.family_ratios, c_level, rate_mcps=float(c_rates[k]))
                 for k in range(len(tot))]
        if not any(c is not None for c in comps):
            fam_notes.append("the family's lines: none at least %g of the strongest at any point, so none is fitted"
                             % FAMILY_MIN)
            comps = None
    fw0 = detector_fwhm(float(shape[0]), opt.noise_kev)
    taken = []                                              # the series' peaks that are the family's groups
    if ref_peaks is not None and n_other:
        for i, pk in enumerate(ref_peaks):
            if i != j and comps is not None and any(
                    abs(pk.centre - shape[0] - float(np.median(fam_plan['groups'][g]['kev'])) +
                        float(np.median(fam_plan['groups'][fam_plan['main']]['kev']))) <= 0.5 * fw0
                    for g in fam_plan['selected']):
                taken.append(i)
        if opt.peaks == 'series':
            o_idx = [i for i in range(len(ref_peaks)) if i != j and i not in taken]
            others = tuple((float(ref_peaks[i].centre), float(ref_peaks[i].fwhm)) for i in o_idx)
    elif opt.peaks == 'series' and ref_peaks is None:
        notes.append("peaks 'series': the series fit found no peaks, so none but the line is fitted")
    left = n_other - len(taken) - len(others)
    if left:
        notes.append('%d other peak(s) of the series\' sum are not fitted here' % left)
    if taken:
        notes.append("%d peak(s) of the series' sum fitted as the family's lines" % len(taken))
    if others:
        notes.append("%d other peak(s) of the series' sum fitted at each point, each at the series fit's centre and "
                     "width, its height its own" % len(others))
    notes += fam_notes + esc_notes
    if comps is not None or others:
        fam_rec = dict(family=None if comps is None else fam_plan['family'], ratios=opt.family_ratios,
                       groups=[] if comps is None else [fam_plan['groups'][g]['name'] for g in fam_plan['selected']],
                       others=len(others))
    n_el = len(els)
    free = _free_names(opt)
    held_t = held_e = None
    info_t, info_e, sc_rec = [{}] * len(tot), [[{}] * len(tot) for _ in range(n_el)], {}
    if opt.scatter != 'none':
        with prog.stage(w_scatter, 4, 'the scatter peak') as sp:
            listed = float(o.centres[0]) if o.centres else shape[0]       # C2 (#810, card s104): the line asked for
            held_t, held_e, info_t, info_e, sc_rec, sc_notes = _scatter_terms(tot_s, els_s, f, window, listed, opt,
                                                                              progress=sp,
                                                                              escape_fitted=fitted_esc is not None)
        notes += sc_notes
    uses = (["the held width's law in the rate (#739, width law C)"] if law_lr is not None or fb_law is not None
            else []) + \
        (["the scatter's rate blur (rung 5)"] if opt.rates is not None and sc_rec.get('rung5') else [])
    if uses:
        first = ["rates: used for %s%s, not to align the line" % (' and '.join(uses), ' only' if len(uses) == 1 and
                                                                  'rung 5' in uses[0] else '')]
        if opt.shifts_kev is not None:
            first.append('shifts_kev is recorded, not used by this method')
    elif opt.shifts_kev is not None or opt.rates is not None:
        first = ['shifts_kev and rates are recorded, not used by this method']
    else:
        first = []
    notes = first + notes
    sp_t, sp_e = {}, [{} for _ in range(n_el)]
    held_w, width_notes = (None, []) if law_c else _width_source(opt, o, shape, total)   # law C: fitted below
    widths = None
    if shaped:
        with prog.stage(w_shapes, text="the line's shape"):
            k_mid = 0 if comps is None else int(np.argsort(fam_plan['beams'], kind='stable')[len(tot) // 2])
            sp_t, sp_e, shape_notes, widths = _series_shapes(tot, els, f, window, shape, opt, held_t, held_e, held_w,
                                                             None if comps is None else comps[k_mid], others,
                                                             fitted_esc)
        notes += shape_notes
    held_width = None                                       # #739 step 3: the FWHM held at every point, or None
    law_rec = None                                          # #739, width law C: how the law made them
    if fb_law is not None:                                  # the fallback's: each point and element at its rate
        held_width = dict(total=list(fb_law['total']), elements=[list(v) for v in fb_law['elements']])
        law_rec = dict(fb_law, rates=True)
        width_notes = ["the width held by the law in the rate at the fallback's level, %.3g keV (#739, width law C): "
                       "the sum's %.4g to %.4g keV over the points" % (fb_law['level_kev'], min(fb_law['total']),
                                                                      max(fb_law['total']))]
    elif opt.width == 'sum' and widths is not None:        # (none where no point is above the edge, #810)
        held_width = dict(total=float(widths[0]), elements=[float(w) for w in widths[1]])
        width_notes = ["the width held at the series' sums' fits: the sum's %.4g keV%s" % (
            held_width['total'], ', the elements\' %.4g to %.4g keV' % (min(held_width['elements']),
                                                                       max(held_width['elements']))
            if n_el else '')]
    elif law_c:
        held_width, width_notes, law_rec = _law_widths(opt, o, shape, j is not None,
                                                       widths if hs is None else (float(shape[1]), widths[1]),
                                                       law_lr, law_why, total, n_el,
                                                       lt_noise=None if lt is None else lt['noise'])
    elif held_w is not None:
        held_width = dict(total=held_w, elements=[held_w] * n_el)
    if hs is not None and opt.width == 'sum':              # the sum's width at each point: the line test's shape
        held_width['total'] = float(shape[1])
        width_notes = ["the width held at the series fit's, %.4g keV, for the sum; each element's at its own sum's "
                       "fit" % shape[1]]
    if held_width is not None:
        notes += width_notes + ["a held width is not fitted: the areas' errors leave out its own uncertainty"]
    linear = opt.centre == 'held' and held_width is not None and not free     # #739 step 7
    line_errs, peak_shapes, peak_errs, line_eta = (math.nan, math.nan), None, None, 0.0
    if opt.centre == 'held':
        if hs is not None:
            lp = hs.peaks[hs.line]
            line_errs = (math.nan if hs.fix_centres else float(lp.centre_err), float(lp.fwhm_err))
            peak_shapes = [(p.shape, float(p.eta)) for p in hs.peaks]
            peak_errs = [(math.nan if hs.fix_centres else float(p.centre_err), float(p.fwhm_err)) for p in hs.peaks]
        elif starts is not None and j is not None:          # the series fit's errors, as Fit lines' spectra (#627)
            line_errs = (float(starts[0].peaks[j].centre_err), float(starts[0].peaks[j].fwhm_err))
            peak_errs = [(float(p.centre_err), float(p.fwhm_err)) for p in starts[0].peaks]
        law_series = law_c and law_rec is not None and law_rec['source'] == 'series'   # C: at the series' width
        if opt.width == 'fixed' or (opt.width == 'detector' and not law_series):
            line_errs = (line_errs[0], 0.0)                 # held there by choice
        elif (opt.width == 'sum' or law_series) and hs is None:
            line_errs = (line_errs[0], math.nan)            # the sums' shape fits record no error
        if opt.core == 'lorentzian':
            line_eta = 1.0
        elif opt.core != 'gaussian':
            # the series' sums' own eta, or the line test's: Fit lines' sum fit's, or its fallback's, which keeps the
            # user's core and fits its eta on the sum (#739, the owner 2026-12-19), so that rung 0 is Fit lines'
            own = hs is None
            line_eta = float(sp_t.get('eta', 0.5)) if own else float(hs.peaks[hs.line].eta)
        notes.append("the line's centre held at the series' shape, %.4f keV, at every point%s%s" % (
            shape[0], "; each point solved linearly by Fit lines' step" if linear else '',
            '' if hs is None else "; the shape from the line test%s" % (
                " (Fit lines' fallback '%s')" % hs.fallback if hs.fallback else '')))
    if lt is not None:
        notes += list(lt['notes'])
    method = _method(opt, powers, free, sc_rec, fam_rec, escape)
    names = {kd: v + list(free) for kd, v in names.items()}
    # what the series fixes for every point (held_from, fit_point)
    s = dict(line_options=o, window=(lo_w, hi_w), x0=x0, xs=xs, shape=shape, starts=starts, j=j, dt_factors=f,
             powers=powers, n_terms=nb_t, background_kind=bg_kind, names=names, free=free, held_total=held_t,
             held_elements=held_e, info_total=info_t, info_elements=info_e, shape_total=sp_t, shape_elements=sp_e,
             scatter_record=sc_rec, method=method, n_points=len(tot), held_width=held_width, companions=comps,
             others=others, other_index=o_idx, family_record=fam_rec, escape=escape, linear=linear,
             line_errs=line_errs, peak_shapes=peak_shapes, peak_errs=peak_errs, line_eta=line_eta,
             scale_by_misfit=bool(lt is not None and lt['fallback_kind'] == 'scaled'),
             fit_lines_each=None if lt is None else lt.get('fl_each'), k_total=_series_k(tot, lo_w, hi_w),
             held_width_law=law_rec)
    if below is not None:                                   # #810: the cheap model below the edge (_below_point)
        fw_b = detector_fwhm(line_c, opt.noise_kev)
        hw_b = held_width if held_width is not None else dict(total=fw_b, elements=[fw_b] * n_el)
        eta_b = line_eta if opt.centre == 'held' else (1.0 if opt.core == 'lorentzian' else float(
            sp_t.get('eta', 0.5)) if opt.core == 'pseudo-voigt' else 0.0)
        beams_b = [float(v) for v in np.broadcast_to(np.asarray(opt.beam_kev, float).ravel(), (len(tot),))]
        fam_b = opt.family or guess_family(line_c, _GUESS_BEAM_KEV)
        s.update(below=list(below), below_model=dict(
            centre=line_c, fwhm=fw_b, held_width=hw_b, eta=eta_b, beams=beams_b, family=fam_b,
            word="below the edge (the beam %.4g keV): the cheap model, the line held at the energy asked for, solved "
                 "linearly (#810)"))
        notes.append("below the edge: %d of %d points, their beam more than %g eV under the edge that excites %s's line "
                     "at %.4g keV, fitted with the cheap model: the line at that energy, %s, with no tail, step or "
                     "family lines, on the background%s, its order and the resonant Raman peak and the scatter's "
                     "escape each taken where the BIC of the sum's fit is lower, solved linearly; the guard widens a "
                     "degenerate fit's error and never refits there (#810)%s" % (
                         sum(below), len(below), 1e3 * BELOW_EDGE_KEV, fam_b, line_c,
                         'its width held as the series holds it' if held_width is not None else
                         "at the detector's width, %.4g keV" % fw_b,
                         ' and the held scatter' if held_t is not None else '',
                         "; no point is above it, so the series' shape fits and the law's first pass are not made"
                         if all_below else ''))
    if law:                                                 # card s92: a first pass with nothing pulled
        # #810 (d): where the pulled pass follows, the first pass only feeds the law's targets: its guard is off and a
        # point degenerate there is left out of the law (_pull_targets), not refitted
        first = _points(tot, els, replace(opt, shape_pull=None), dict(s, guard_off=True) if opt.shape_pull else s,
                        prog.stage(w_first or 10, len(tot), at_each + ', first pass'),
                        None if opt.shape_pull else on_point)
        s['pull_targets'], law_notes = _pull_targets(opt, s, (first[0], first[2]), f)
        notes += law_notes
        got = _points(tot, els, opt, s, prog.stage(10, len(tot), at_each), on_point) if opt.shape_pull \
            else first
    else:
        got = _points(tot, els, opt, s, prog.stage(10, len(tot), at_each), on_point)
    total_fits, point_flags, each, combined, flags, dof_t, dof_e, np_t, np_e, k_t, k_e = got
    prog.finish()
    line_shape = dict(kind=opt.shape, free=bool(free), free_names=tuple(free), total=sp_t, elements=sp_e)
    if opt.core != 'gaussian':
        line_shape['core'] = opt.core
    return ElementsFit(method, total_fits, each, combined, flags, point_flags, (float(shape[0]), float(shape[1])),
                       (float(lo_w), float(hi_w)), opt, '; '.join(notes), line_shape, sc_rec,
                       dict(total=dof_t, each=dof_e), dict(total=np_t, each=np_e), dict(total=k_t, each=k_e), s,
                       {} if lt is None else {kk: v for kk, v in lt.items()
                                              if kk not in ('escape', 'escape_notes', 'ref', 'fl_each', 'family',
                                                            'law_rates')},
                       series_ref=lt['ref'] if lt is not None else keep.get('ref'))


def _points(tot, els, opt, s, sp_points, on_point=None):
    """Every point of the series (``_point``), stepping ``sp_points``; ``on_point(k, PointFit)`` after each, where
    given (``fit_elements``). Returns (the sum's results, its words, [each
    element's results], the combined rows, [each element's flags], and the sum's and each element's dof, number fitted
    and scale)."""
    n_el = len(els)
    total_fits, point_flags, combined = [], [], []
    each = [[] for _ in range(n_el)]
    flags = [[] for _ in range(n_el)]
    dof_t, dof_e = [], [[] for _ in range(n_el)]
    np_t, np_e = [], [[] for _ in range(n_el)]
    k_t, k_e = [], [[] for _ in range(n_el)]
    for k, d in enumerate(tot):
        if k:
            sp_points.step()
        rt, words, each_k, flags_k, comb, at_t, at_e = _point(k, d, [els[e][k] for e in range(n_el)], opt, s)
        fl = s.get('fit_lines_each')
        if fl is not None and k < len(fl):          # rung 0 (#739 step 9b): the sum's fit says what Fit lines' said
            rt = replace(rt, message=fl[k].message, options=fl[k].options)
        total_fits.append(rt)
        point_flags.append(words)
        dof_t.append(at_t[0])
        np_t.append(at_t[1])
        k_t.append(at_t[2])
        for e in range(n_el):
            each[e].append(each_k[e])
            flags[e].append(flags_k[e])
            dof_e[e].append(None if at_e[e] is None else at_e[e][0])
            np_e[e].append(None if at_e[e] is None else at_e[e][1])
            k_e[e].append(None if at_e[e] is None else at_e[e][2])
        combined.append(comb)
        if on_point is not None:
            on_point(k, PointFit(rt, each_k, flags_k, words, comb,
                                 dict(total=at_t[0], each=[None if a is None else a[0] for a in at_e]),
                                 dict(total=at_t[1], each=[None if a is None else a[1] for a in at_e]),
                                 dict(total=at_t[2], each=[None if a is None else a[2] for a in at_e])))
    sp_points.finish()
    return total_fits, point_flags, each, combined, flags, dof_t, dof_e, np_t, np_e, k_t, k_e


# --- one point alone (LSS_Reader2 #738: the Fit setup panel's previews refit a few points of a fitted series) ---

#: the options only the per-point step reads; with a Gaussian line, ``fwhm_bounds`` too (``point_options``)
POINT_OPTIONS = ('prior_kev', 'pull_share', 'shape_pull')


@dataclass
class PointFit:
    """One point fitted alone (``fit_point``): what ``fit_elements`` puts at that point."""
    total: object           #: the sum's result (``ElementsFit.total[k]``)
    each: list              #: each element's result, None where absent (``ElementsFit.each[e][k]``)
    flags: list             #: each element's flags (``ElementsFit.flags[e][k]``)
    point_flags: list       #: the sum's words (``ElementsFit.point_flags[k]``)
    combined: dict          #: the combined row (``ElementsFit.combined[k]``)
    dof: dict               #: {'total': int, 'each': [int or None]}, as ``ElementsFit.dof`` at k
    fitted: dict            #: as ``ElementsFit.fitted`` at k
    scale: dict             #: as ``ElementsFit.scale`` at k


def point_options(options):
    """The names of ``ElementsOptions`` that only the per-point step reads, for these options: ``prior_kev``,
    ``pull_share`` and ``shape_pull``, and ``fwhm_bounds`` where the line is a Gaussian (with another shape the series'
    shapes are fitted within it too). With the law target (``shape_pull_target`` 'law' and a shape freed at each
    point) ``prior_kev`` is not among them: the first pass that sets the law fits every point with it. "A Gaussian"
    here: a line whose shape has no parameters to fit on the series' sums (the Gaussian or the Lorentzian core with no
    tail or step), and whose width is not fitted there (``width`` 'sum' fits it on the series' sums within the bounds,
    #739 step 3)."""
    names = POINT_OPTIONS
    if options.shape_pull_target == 'law' and _free_names(options):
        names = tuple(nm for nm in names if nm != 'prior_kev')
    plain = not _pars_of(options.shape, options.core) and getattr(options, 'width', 'pulled') != 'sum'
    return names + (('fwhm_bounds',) if plain else ())


def two_passes(options):
    """Whether ``fit_elements`` fits every point twice with these options: the law's first pass with nothing pulled
    (card s92), then the pulled pass. That needs the law target (``shape_pull_target`` 'law'), a shape parameter freed
    at each point and a pull on it (``shape_pull``); with the law target and no pull the first pass is the fit. The
    first pass's guard is off (module docs, 7: way out (d)), and where no point is above the edge it is not made
    (module docs, 8); the progress bar weighs it by this."""
    return bool(options.shape_pull_target == 'law' and _free_names(options) and options.shape_pull)


def held_from(fit):
    """What the series fixes for every point of an ``ElementsFit``, for ``fit_point``: the line's window and shape
    from the series' sum, the sum's start at each point, the held scatter at each point and element with its record,
    the line shape's parameters of the sum and each element, and the options the series was fitted with
    (``'options'``). Raises ValueError for a fit that carries no such record (fit the series again)."""
    if not fit.series:
        raise ValueError("this ElementsFit carries no record of what its series fixes: fit the series again "
                         "(fit_elements) before fitting one point alone")
    return dict(fit.series, options=fit.options)


def _same(a, b):
    """Two option values are the same (arrays by value, NaN equal to NaN; anything not comparable is different)."""
    if a is b:
        return True
    if a is None or b is None:
        return False
    try:
        aa, bb = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
        return aa.shape == bb.shape and bool(np.array_equal(aa, bb, equal_nan=True))
    except (TypeError, ValueError):
        pass
    try:
        return bool(a == b)
    except Exception:                                   # e.g. lists of objects holding arrays
        return False


def fit_point(total_k, spectra_k, held, k, options=None):
    """Point ``k`` of a fitted series alone, as ``fit_elements`` fits it there: the sum's spectrum ``total_k`` and
    each element's ``spectra_k`` as ``fit_elements`` takes them at that point ((N, 3) energy keV / value / sigma, None
    where an element is absent), with what the series fixes, ``held`` (``held_from``). ``options``: None (the
    series' own), or ``ElementsOptions`` that differ from the series' only in ``point_options`` (``prior_kev``,
    ``pull_share``, ``shape_pull``; ``fwhm_bounds`` with a Gaussian line). Any other difference raises ValueError
    naming it: those
    change what the series fixes, so fit the series again and take ``held_from`` of the new fit.
    With the series' own options the result equals ``fit_elements``' at point k to the bit; with point-level changes
    it equals what ``fit_elements`` with those options gives at k. Returns a ``PointFit``."""
    base = held['options']
    if options is None:
        opt = base
    else:
        opt = options.check()
        allowed = point_options(base)
        diff = [fd.name for fd in fields(ElementsOptions)
                if fd.name not in allowed and not _same(getattr(opt, fd.name), getattr(base, fd.name))]
        if diff:
            raise ValueError("fit_point: %s differ(s) from the series' options and change what the series fixes; "
                             "fit the series again (fit_elements) and take held_from of it. Only %s may differ "
                             "for one point" % (', '.join(diff), ', '.join(allowed)))
    if not 0 <= k < held['n_points']:
        raise IndexError('point %r: the series has points 0 to %d' % (k, held['n_points'] - 1))
    s = held
    if opt is not base and not (_same(opt.prior_kev, base.prior_kev) and _same(opt.shape_pull, base.shape_pull)):
        s = dict(held, method=_method(opt, held['powers'], held['free'], held['scatter_record'],
                                      held.get('family_record'), held.get('escape')))
    prep = _prep(opt, held.get('escape'))
    d = prep(total_k)
    els_k = [None if q is None else prep(q) for q in spectra_k]
    rt, words, each_k, flags_k, comb, at_t, at_e = _point(k, d, els_k, opt, s)
    return PointFit(rt, each_k, flags_k, words, comb,
                    dict(total=at_t[0], each=[None if a is None else a[0] for a in at_e]),
                    dict(total=at_t[1], each=[None if a is None else a[1] for a in at_e]),
                    dict(total=at_t[2], each=[None if a is None else a[2] for a in at_e]))
