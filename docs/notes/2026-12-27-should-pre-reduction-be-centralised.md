# 2026-12-27: should the pre-reduction be centralised? (the owner's question)

## The question
The owner, after #921's two rounds ([#923](https://github.com/Dave-J-W/LSS_Reader2/pull/923), the divisor on every
reduction, and [#924](https://github.com/Dave-J-W/LSS_Reader2/pull/924), no exceptions and the absorbers switch):

> "It seems like what you just did was a lot of work. Is that because we have spaghetti code? My comment about there
> only being three kinds of data was motivated by this concern. Even though we only have a few things (pilatus
> images, vortex spectra, counts from a monitor) to do the basic pre-reduction modifications to (monitors,
> absorbers, flatfield, deadtime), it seems the code is more complicated than that, and perhaps it should not be. Is
> there some downside to a more centralized approach to the data processing? One upside besides maintainability (in
> theory) is that generating flow charts and other documentation is simpler. Though each experiment type does other
> things with the data, beforehand there are only a few processing chains. Thoroughly investigate whether some
> refactoring is worth doing."

## Short answer
- **Not spaghetti, but a missing middle layer.** The arithmetic is shared already: one frame normalisation
  (`normalise.normalise_frame`), one spectrum normalisation (`fitcore.fluorescence.normalise_spectrum`), one
  attenuation (`absorbers.attenuation`), one gain and one photon factor.
- **What is not shared is the decision.** Which divisor, gain, absorbers, flat-field reading and dead-time model a
  given frame, spectrum or column gets is decided inside each reduction. It is then carried as four to six loose
  keywords through about thirty functions. Some decisions have been copied, and the copies have drifted.
- **Worth doing:** centralise the decisions and the per-record factors, in one settings object and one factor
  function per data kind. Each experiment keeps its own way of combining frames. That holds every number to the bit
  and serves the documentation the owner wants.
- **Not worth doing:** one shared "apply" step that every reduction must go through. The experiments combine their
  data in genuinely different, correct ways, and the legacy files pin their arithmetic.

## What the code does today (read, and counted where marked)
Three kinds of data, as the owner says. The steps before any experiment's own work:

| Step | Pilatus frames | Vortex spectra | SPEC columns (monitors, counters) |
|---|---|---|---|
| Flat field, rate (dead-time) correction | camserver, before the file is written; the reader rebuilds each pixel's error from camserver's arithmetic (`TwoDDetector._camserverErrors`, `pilatus3`) | — | — |
| Flat-field reading mode | a module global, `images.FLAT_FIELD_EXACT`, set only by the old GUI from its preference; the layout does not set it, and no recipe records it | — | — |
| Bad pixels | `TwoDDetector.removeBadPix`: offered by Reflectivity, the cut, GID and the burns; not by GIXOS, GISAXS or the GID Raw view (they open frames without it) | — | — |
| Dead time | (in camserver) | real/live: computed in 4 places (`normalise_spectrum`, and 3 in `exafs.py`) | — |
| Divide by the monitor | 3 implementations: `TwoDDetector` (Reflectivity, the old GUI), `normalise_frame` (cut, GIXOS, GISAXS; by design bit for bit `TwoDDetector.sumFiles`), GID's monitor weights in the pinhole merge; plus the GID Raw view's own | `normalise_spectrum`; EXAFS does its own | `Experiment.curve`, the timeline's height fits, `dose.height_scan_data` |
| Which divisor (#921) | `divisor.scan_values` via `frames()` | Monp from the scan's column (Fluorescence), and twice in `exafs.py` (round 2) | the curve's monitor column; the timeline |
| Gain | `_scan_gain`, `monitor_factor`, `divisor.gain`, GID's `frame_scale` | `monitor_factor`, `normalise_spectrum(gain=)` | `curve` |
| Absorbers: energy → foil model | 4 lookups (`absorber_model`, `dose.absorber_factor`, `exafs._absorber`, `gid.frame_scale`) with three error types, and since round 2 a fifth behaviour (keep them in, with a note) | | |
| Monitor rule (#601) | one judge (`monitordoubt.py`) with a witness per experiment: the shape recommended below, already | | |

**Counted with Python's `ast` and `git diff`:**
- 32 functions take two or more of the five normalisation keywords (`absfac`, `monitor_gain`, `per_photon`,
  `divide_by`, `absorbers_out`); 23 take four of them; 42 take `divide_by`.
- 13 recipe writers spell these keywords out, and the layout has 6 adapters turning its one setting into each
  reduction's keyword shape (`core_kw`, `absorbers_kw`, `gid_params`, `align_settings` and two `tool_kw`s).
- 40 test files pass these keywords directly (214 lines).

## Where #921's work went (measured on the two diffs; added code lines, comments left out)
- **Round 1** ([#923](https://github.com/Dave-J-W/LSS_Reader2/pull/923)): +802 lines, about a third of them threading
  keywords (250 matched; the pattern includes "gain", so a few are logic). In `experiment.py` it was 105 of 158.
- **Round 2** ([#924](https://github.com/Dave-J-W/LSS_Reader2/pull/924)): +820 lines, 137 threading (17 %). Most of
  the rest was new UI the owner asked for: the Absorbers dialog alone is 185 lines.
- **What a central layer would have saved:** the threading (about a quarter of both rounds' code), most of the
  per-path tests, and three of round 2's bugs. Each came from a path deciding for itself: typed join factors
  converted twice, the unknown-factor refusal, and EXAFS's divisor written twice.
- **What it would not have saved:**
  - the UI: the badge, the dropdown and the dialogs;
  - the records;
  - the experiments' real physics decisions: Reflectivity's patch and prior, EXAFS's witness on Monc, the beam
    width on counts, the dose.

## Drift found (read in the code)
- **The calibrated-foils preference:** the dose's absorber factor ignores it. `dose.absorber_factor` always uses the
  calibrated foils where they exist, while `absorber_model` follows the preference.
- **Zero counts:** EXAFS floors a window's counting error at one count; `normalise_spectrum` does not.
- **The bad-pixel pass** is offered on some Pilatus paths and not others (table above).
- **The flat-field reading mode** is hidden global state. It is invisible to recipes, so a result can depend on
  whether the old GUI ran in the same process.

None of these is large, but each is the kind of difference a central decision makes impossible. Removing each would
be a decision of its own, with its row in OUTPUT_DECISIONS.

## Downsides and constraints of centralising (each checked)
1. **Bit-exactness.** The house rules ask a refactor to hold every number to the bit (rule 1), and the legacy export
   fixtures to 0.18 ppm (rule 3).
   - Measured: multiplying gain × absorber factor first, instead of in today's order (counts × a / M, then × gain),
     changes the last bit of 42 % of a frame's pixels, by at most 3.3e-16.
   - Physically nothing, but enough to fail bit-exact tests. So a central layer must hand each path its separate
     factors and leave the arithmetic as written.
   - A throwaway central factor function on NX gave the same factors as the cut path (scans 6–9, 15) and GID's
     `frame_scale` (scan 11) in 8 of 8 cases, bit for bit. NX records a gain of 1, so the gain's order was not tested
     there.
2. **The experiments combine their data differently, and correctly.**
   - GID merges frames as a ratio of sums (counts over monitor/scale weights in the pinhole merge).
   - The cut and GIXOS normalise each frame first.
   - Reflectivity's patch measures each scan's scale, which makes its absorbers cosmetic (I57).
   - These are different estimators. Forcing one "apply" step on all of them would change numbers, and in places
     the physics.
   - pyFAI, a central preprocessing design, keeps signal and normalisation as separate sums for exactly this reason
     ([pyFAI statistics](https://pyfai.readthedocs.io/en/latest/statistics.html)).
3. **Correlated uncertainties must stay out of per-pixel errors.** The monitor's error is one number per frame,
   shared by its pixels: the budget model carries it as `MonitorTerms`, applied to whole sums. A foil's thickness
   error is shared by every frame at that setting: it enters only the patch's prior. A layer that folds either into
   per-pixel σ would get the covariance wrong. The layer must return them as separate terms, as `normalise_frame`
   does now.
4. **Speed.** Dividing every 1M-pixel image up front costs memory traffic that Reflectivity (ROI sums first) and GID
   (sums, then weights) avoid today. Central factors cost nothing; central application could.
5. **Recipes and scripts.** Saved recipes and users' scripts use the flat keywords (`monitor_gain=False`,
   `absfac=1.0`, `divide_by='time'`). They must keep working, so the old keywords stay as aliases.
6. **The old GUI** is bug-fixes only. `TwoDDetector` and its arithmetic stay, so two frame normalisations remain
   (`normalise_frame` mirrors `TwoDDetector.sumFiles` on purpose).
7. **A shared, busy file.** `experiment.py` (3292 lines) is edited by several lanes. A large change there needs small
   pull requests and a notice on #55. Core reduction is main man's lane.
8. **A god object.** A settings object that knows every detector's quirks can become a dumping ground. Keep it as
   data (one section per kind of data), with the logic in small functions beside it.

## Recommendation: centralise the decisions and the factors, not the estimators
1. **One settings object** (`lss_core/prereduce.py`, a dataclass `PreReduction`):
   - the divisor and its gain, per photon, the absorbers (out or in, the model and the calibrated-foils
     preference);
   - for Pilatus, the flat-field reading mode (out of the global) and the bad-pixel pass;
   - for Vortex, the dead-time model, real/live today.
   - Every reduction takes `pre=`, and the old keywords stay as aliases that fill it in, so no recipe, script or
     test changes.
   - A recipe names only what differs from the default. The layout passes one object everywhere, so its six
     adapters go.
2. **One factor function per kind of data**: `frame_factors`, `spectrum_factors`, `column_factors`.
   - Each returns the separate factors (divisor value, gain, absorber factor, photon factor, real/live) with their
     notes and correlated error terms.
   - Each reduction asks for them instead of working them out, and keeps its arithmetic as written. The numbers
     hold to the bit; the factor check above shows the factors already agree.
   - One absorber lookup and one real/live replace the copies, with one stated policy for an unknown factor.
3. **The chains as data.** Each kind of data's steps listed in one place, each step naming its function and its
   setting:
   - a test checks that the list and the code agree, as the parity table's test does;
   - the flow charts and the manual's chain pages are generated from it, so they cannot drift from the code;
   - each result records the factors it was made with (its provenance), as Mantid's `NormaliseToMonitor` can return
     its normalisation factors
     ([Mantid docs](https://mantidproject.github.io/docs-nightly/algorithms/NormaliseToMonitor-v1.html)).
4. **Then, one decision at a time:** fold in the drifted copies (EXAFS's spectrum arithmetic and zero-count floor,
   the dose's foils, the bad-pixel pass on every Pilatus path). Each change that moves a number gets an
   OUTPUT_DECISIONS row.
5. **Not recommended:**
   - forcing every reduction through one combination rule;
   - rewriting `TwoDDetector`;
   - doing all of this in one pull request.

## Effort, payoff, order
- **Effort:** steps 1–3 are about the size of one more round like #921's (two or three pull requests of
  ~500–800 lines), mostly mechanical, with bit-exact checks.
- **Payoff:** #921's parts 2 and 3, the Pilatus and SDD/Vortex tabs, are next. Their options (flat-field mode,
  bad-pixel pass, the dead-time model of the brief, pile-up, the live-channel guard) would otherwise each be threaded
  through the same ~25 signatures, recipe writers and layout adapters again. With the layer, each touches the
  settings object and one factor function.
- **Order:** do steps 1–3 before #921's parts 2 and 3, not after.
- **Lane:** core reduction is main man's lane. This is a proposal for the owner to assign: main man, or the perf
  session if the owner gives it.

## Follow-up: what if the bit-for-bit requirement were dropped? (the owner, 2026-12-27)
> "What would change about your recommendations if the byte identical requirement were dropped?"

"Byte identical" here is rule 1's "hold numbers to the bit" for a refactor. The legacy export fixtures are held to
0.18 ppm (rule 3), and rounding-level changes (about 1e-16) are far inside that.

**What dropping it frees (measured in this session, on synthetic frames and the public NX file):**
1. **One combined scale per record** instead of separate factors. The 42 % of pixels whose last bit moves when
   gain × 1/T(n) is multiplied first no longer matter.
2. **One representation for the three kinds of data:** raw counts, their counting variance, and one normalisation
   number per frame, spectrum or point (M / (gain × 1/T(n) × …)), with the monitor's and the foils' correlated terms
   beside them. This is pyFAI's signal/normalisation split.
   - Combining is then Σcounts / Σnormalisation. That is already your rule for the cut's Sum All (F91, "sum the
     signals, sum the monitor/normalizer, then do the normalization") and GID's merge.
   - Today the cut gets there by normalising every pixel of each frame (to stay bit for bit with the old GUI's
     `sumFiles`) and then weighting each frame back by its monitor.
   - The direct ratio of sums equals today's Sum All to 2.2e-16 (2.4 % of pixels differ in the last bit).
3. **Factors applied late,** after the region sums. Measured:
   - per 1M frame, 0.04 ms instead of 16–20 ms;
   - an NX 100K frame normalises in 1.85 ms against a 27 ms uncached read.
   - With frames cached (`read_pilatus`'s default), a switch of divisor or absorbers re-normalises every pixel of
     every frame: about 6 s for 300 1M frames. Re-dividing cached region sums takes milliseconds. This is what would
     make the norm badge's dropdown quick.
4. **One frame normalisation in the core.** `normalise.py` no longer has to copy `TwoDDetector.sumFiles` operation by
   operation, and EXAFS's own spectrum arithmetic folds into the spectrum chain.
5. **Bigger steps.** Equivalence is checked at a stated tolerance (say 1e-12 relative) on NX and the legacy
   fixtures, not bit by bit.

**What stays, because it is not about bits:**
- **Estimators that differ in their mathematics:**
  - the legacy mean (the old GUI's `sumFiles` averages normalised frames, ÷ count; the cut's `sum_mode='mean'`)
    against the ratio of sums;
  - Reflectivity's patch;
  - GISAXS's raw counts;
  - EXAFS's witness on Monc.
  - Changing any of these moves numbers beyond rounding: each is a decision with its OUTPUT_DECISIONS row.
- **Correlated uncertainties** stay out of per-pixel errors.
- **The legacy error model's per-pixel I²/M³ monitor term** stays an option: it is a different number, not a
  rounding.
- **The old GUI** is bug fixes only (#795), so `TwoDDetector` stays. The core simply stops copying its order of
  operations.
- **Recipes** keep remaking: the remake tests compare at 1e-12.

**The recommendation, revised:**
- **Unchanged:** stage 1 (one settings object) and stage 3 (the chains as data, the generated flow charts and
  provenance).
- **Stage 2 grows.** The layer applies the factors itself, in the counts / variance / normalisation form, for every
  path in the per-record and ratio-of-sums family: the cut, GIXOS, GISAXS, GID, the tracks, the Raw views, the
  spectra and the curves. Reflectivity's patch, the legacy mean and the legacy error model stay as they are.
- **New:** each frame's region sums of raw counts are cached, so a change of divisor or absorbers re-divides
  numbers, not images.
- **Relax bit-for-bit for this refactor only,** with a stated tolerance (1e-12 relative) recorded once in
  OUTPUT_DECISIONS. Keep "a changed number is a bug or a decision" as the default elsewhere: a bit comparison is the
  cheapest guard against an accidental change.
- **Cost:** tests that pin two code paths bit-equal would take that tolerance where the refactor moves rounding. The
  suite has 702 `array_equal` lines in 192 files, and the core states a bit-for-bit commitment 66 times in 23 files.
  Most concern other code (the fits). The tests that compare the core with the old GUI's arithmetic already use
  1e-12 in places (`test_gioxs_core`).
- **Effort:** about the same in total, but more of it lands once in the shared layer and less on each path. The
  speed-up is the new payoff.
