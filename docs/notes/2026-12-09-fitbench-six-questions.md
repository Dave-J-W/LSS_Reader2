# Fitbench, six questions: keep fitcore, stop the benchmark, test on real data

- **Date, who:** 2026-12-09, perf session. The owner asked six questions about xrf-fitbench (`main` 3c7a1f3).
  - Six agents investigated in parallel: the landscape, the code, the methods, the swap-ins, the history,
    and a hands-on trial on real data.
  - This session checked the claims below against the repositories.
- **How it is known:**
  - reading fitbench's code, docs, issues and git history, and the reader's;
  - one run on private data (the trial, below);
  - the literature from search summaries only. The journals' sites are blocked from this container, so no paper
    was opened (Sources).
- **The full reports**, with file and line for every claim, and the trial's figures and step card, are in
  LSS_Reader2-private, `studies/fitbench_review/`.

## 1. Can we make the best X-ray fluorescence fitting software, and prove it?

**"The best", proven: no. "Among the best", and "the best for our niche": yes, on real data.**

- **There is no accepted ranking to beat.**
  - The one systematic intercomparison of spectrum-analysis software found was the IAEA's of 2000, for PIXE.
    Seven programs (GeoPIXE, GUPIX and WinAXIL among them) were scored by z-scores of peak areas on shared test
    spectra. All made significant false hits and misses, and none was declared best [Blaauw 2002].
  - No head-to-head test of PyMca, PyXRF and MAPS against a known truth was found, nor one that scores error
    bars or detection limits.
  - A benchmark of our own would not count as proof.
- **What can be proven, each by a check that needs no known truth:**

  | Claim | Data | Metric |
  |---|---|---|
  | Honest error bars | repeats of one measurement; the 7 detector elements as near-replicates | pull SD ≈ 1; coverage at 68 % and 95 % |
  | Honest detection | real blanks (19 public in fitbench, and the owner's) | false alarms at the stated level; power, by thinning real spectra |
  | Never fails on a series | the 180 real energy scans; real XFNTR curves | refusals, NaNs, jumps beyond the error bars |
  | Better than the window sum for fluorescence EXAFS and XFNTR | the real scans, with repeats | χ(k) noise, scatter between repeat scans, edge step |

- **The last claim is the one worth making.**
  - Beamlines reduce fluorescence EXAFS with a window (ROI) sum and a dead-time correction. No published
    comparison of full-spectrum fitting against it was found, so a real-data win there would be new.
  - Competitors: the window sum (what is actually done), PyMca set up as its authors intend (it never was here;
    see 4), and the reader's present fit.
  - Certified thin films (NIST SRM 1832/1833, AXO, Micromatter) set the absolute scale but cannot rank fits:
    their geometry and cross-section uncertainties are larger than the differences between fits.

## 2. Should we scrap fitbench and start over?

**No: keep `fitcore`, archive the benchmark, and build the real-data front door first.** It is the owner's
decision.

- **`fitcore/` stays.**
  - It is 5.3k lines: the reader's fit code, byte for byte the same as `lss_core/fitcore/`.
  - About a dozen reader features run on it: Fit lines, peak fits on cuts and scans, edge and box fits, dynamics,
    burn tests, pinhole GID, preferences, the workbook and live remakes.
  - Its faults are in one function (`fit_series`) and in the process around it, not in its design.
  - Rewriting it would take weeks, and would repeat the synthetic trap unless real data came first.
- **The benchmark goes to an archive tag, with its history kept.** It is about 40k lines, and it measures
  synthetic data:
  - `fitbench/`: 11.6k lines (runner, grid, paired comparison, rule table, recommender, finish line);
  - `engines/`: 27.6k lines, about 40 studies;
  - the reader's frozen copy of fitbench's tests (`pytest -m fitbench`, #417).
- **What to keep:**
  - `fitcore/` and its tests;
  - `scripts/same_numbers.py`, a bit-for-bit guard for refactors;
  - `synthetic/`, as a fast unit-test floor, never as a reason to ship (rule 16);
  - the `reader_core` pin.
- **What to build first:** a small set of real cases for each experiment type (single spectrum, time series,
  XFNTR curve, EXAFS scan).
  - Find them as `tests/private_data.py` does.
  - Run them with `pytest -m private`, on the owner's PC or on the PC runner (#540).
- **Effort (estimates):**
  - archiving: 2–3 days;
  - the `fit_series` repair: 2–4 days of code;
  - the real-data tests: the longest part.

## 3. What is useful in fitbench

1. **`fitcore` itself** (2).
2. **The defects it found in that code.** Each was one defect, one test and one decision in the reader:
   - fit decisions that changed with the numerical library, 7 of 2,160 series, now none (#441, #446);
   - the detector's width measured from the run (#459);
   - the sign of a box fit (fitbench #33, #36);
   - "Fix A", a runaway width on a single spectrum (fitbench #42);
   - an optimiser step cut from 40 s to 0.1 s (fitbench #47);
   - Fit lines never refusing (#407).
3. **Real blanks:** 13 public excitation-scatter blanks, and 6 at new beam energies.
   - They gave its best physical result: the escape peak of the elastic line, misread as a fluorescence line
     (+22 % on one line's area). It is now stripped by default.
4. **Wrappers for PyMca, PyXRF, Larch, Sherpa and XeRay:** a start for a fair comparison, once they are set up
   properly (4).
5. **Scores that need no truth, already written:**
   - the real-series stage's sum rule (`self_bias`) and its successive-difference pull SD
     (`engines/xrf_real_series.py`);
   - μ(E) normalisation that takes any arrays (`engines/xrf_exafs.py`, `normalise`);
   - the XFNTR curve-shape scores after one free scale.
6. **Well-made private-run plumbing with nothing using it:**
   - a hash-checked contribution manifest;
   - a SPEC MCA reader, tested equal to the reader's (`fitbench/contrib.py`);
   - a private-folder finder.

## 4. Which methods got a fair shot

| Engine | Fair shot? | Why |
|---|---|---|
| The reader's fit (`p1`, `p1p3`, fallbacks, window) | partly | The most tuned engine, and the source of the rule table. Its series step holds the sum's centre and width. It was never scored on a real scan |
| XeRay (port of the MATLAB code) | yes, for what it is | A faithful port. It fits each spectrum alone, so its centre is free at each point, but it was never run on a real scan |
| PyMca (26 settings) | partly | Its Hypermet tails are bounded to the configured value ± delta and cannot reach a real tail: a 27.4 % miss, against 17.7 % for its Gaussian, on real tails (fitbench #30, open). Pile-up is off, the attenuators are zeroed, and the noise and Fano factor are fixed. Its own batch and map modes were never used. The figures' "best PyMca" was picked per condition from five settings, by closeness to the truth |
| PyXRF (scikit-beam) | partly; no for series | Its map mode was emulated with the calibration fixed, so it cannot follow a moving line |
| Larch | partly | Calibration and width fixed. Its scale factor moved 17 % across the synthetic scan |
| Sherpa, Bayes, template, reader ladder, series priors | yes as fits, but not independent | All are the reader's Gaussian-on-polynomial model with other statistics or priors. The template fit needs a blank at the same beam energy. The series priors share centre and width by design |
| Recommender | no | Built from the rule table, whose EXAFS and XFNTR rows are synthetic only. On the one private real blank set it was about 30 % worse than the plain fit (median \|bias\| 0.0266 against 0.0205, #488) |
| gamma, the learned recommender; XRF-Maps, GeoPIXE, GUPIX, AXIL | never | Planned only, or not wrapped |

**On real spectra the third-party engines did badly as set up, but because of the detector model, not because
of the engines.** With the width matched, they agreed with the reader's fit within about 2 % (Larch about 11 %
lower). See the trial, below.

**The method the real EXAFS scan needed was never set up.**
- No engine let the centre move along a scan as a smooth function of beam energy, or tied the background
  smoothly from point to point.
- The synthetic EXAFS truth holds the line's shape fixed ("the line's shape does not change across the scan; only
  its photons do", `engines/xrf_exafs.py:28`). So the bench could not have rewarded such a method.

## 5. What needs only a real-data swap-in

| Part | State | What it takes |
|---|---|---|
| The blank benches (`xrf_blanks`, `xrf_detect`) | ready | `--blank-dir` to a real blank set. Not yet on every stage type (fitbench #20) |
| `run_width`, `sum_fit_choice`, the line shapes | already real-data studies | nothing |
| `xrf_real_series` (sum rule and pull SD; no truth needed) | one loader away | Replace the private burn bundle's loader (`engines/xrf_real_series.py:20-29`) with a SPEC MCA reader; `fitbench/contrib.py` has one. About 1–2 days (estimate) |
| The EXAFS stage (`xrf_exafs`) | needs truth-free scores | `normalise` already runs on real data. Score the centre's stability, the background's smoothness in beam energy, the pre-edge flatness, the χ(k) noise between repeats, and the 7 elements as replicates |
| The XFNTR stages | need a real bulk curve | The existing shape scores, after one free scale, apply to a real bulk-solution curve |
| Shootout, tuning, grid, gauntlet, scatter twins, Compton-crossing kinematics | synthetic by nature | Unit tests at most |

**Every swap-in must measure the detector's width from the data.** Fitbench's default detector model belongs to
another detector. In the trial it doubled the spread between engines (below).

**How to run them.**
- The PC runner (`real-data.yml` in LSS_Reader2-private) runs only the reader's tests.
- Fitbench's own runner (label `fitbench`) was never registered, and its remake plan skips private runs
  (`scripts/remake_plan.py`).
- So the quickest route is a `private` test in the reader, with the scores in `lss_core`. It runs now on the
  owner's PC, and from any session on the PC runner (#540, working since 2026-12-09). A fitbench step on the same
  workflow can follow (#542).

## 6. Why the results were so useless

1. **A circular truth.**
   - The synthetic EXAFS scan keeps the line's shape fixed from point to point (`engines/xrf_exafs.py:28`). That
     is exactly the assumption the real scan broke.
   - A fit that holds the centre could not lose on it.
2. **A false premise that nobody checked.**
   - `engines/xrf_exafs.py:9` says "there are no real scans across an edge" (commit 5a95e58, 2026-11-30).
   - Two days earlier, the reader's detector inventory (#203) had counted about 180 seven-element energy scans.
   - The coverage table, the gap list and the rule table repeated the premise as fact.
3. **No scores that work without a truth.**
   - Bias and coverage are undefined on real data, and nothing was defined in their place. Residuals never enter
     a score.
   - The rule table's EXAFS row rests on 3 synthetic conditions, with "Error scores: none"
     (`docs/studies/fitbench/rules.md`).
4. **Volume without a question.**
   - 344 commits in 20 days (+498k and −112k lines).
   - A results table of 149,915 rows.
   - A gap list of 392 rows, 281 of them "not run". The condition grid made them, not a need.
   - The grid, the rule table, the gap counts and the error scales came from agents. What paid off came from the
     owner's own requests: never refuse, the width from the run, 10 keV, real blanks.
5. **The baby step never taken.**
   - No real EXAFS scan was fitted and plotted with its residuals before the machinery was built (the first card
     of #531's trail).
   - When the real batch did run (2026-12-08, 180 scans), it measured only whether every scan fits without a
     refusal. It left "which background is right" to "a known-truth study in xrf-fitbench"
     (`docs/notes/2026-12-08-exafs-fit-lines.md`): the same reflex.
6. **No way to run real data on request.**
   - Fitbench's runner was never registered, and it skips private runs (`docs/RUNNER.md`), so no agent could
     schedule a real-data test.
   - Nothing said when the bench was done (`docs/notes/2026-12-06-process-churn-and-fitbench.md`).
7. **An assumption carried from one kind of series to another.**
   - Fitbench records, as the owner's direction of 2026-12-02, that "XFNTR Qz curves, time series, EXAFS energy
     scans" share one line width and centre (`engines/xrf_series_prior.py:11-12`).
   - The energy of the emitted line does not depend on the beam energy, so it sounded right. On the real scan the
     fitted centre moved anyway.
   - Possible causes, none tested:
     - the detector's gain or width changing with count rate (the rate jumps at the edge; in the trial below,
       spectra of one detector differed in width by a third);
     - the scatter's tails moving under a background that cannot follow them;
     - seven elements with slightly different gains, summed into one spectrum.

     Fitting each element of one real scan separately would tell them apart.

**What did work:** one defect, one real or near-real test, one reader decision (3).

## The trial on real data (measured)

An agent ran fitbench's engines, as fitbench sets them up, on the one real fluorescence set in this container.
That set is seven single Vortex spectra from a private beamtime: a K line with its Kβ, escape and pile-up peaks,
and no energy scan.

- **The engines ran with about 90 lines of glue, and no change to fitbench.**
  - The way in is `engines/xrf_shootout.run_method(method, cond, spectra, counts)`.
  - No registered source reads a SPEC MCA file.
  - The wrappers return only an area and its error, so there is no fitted curve to plot.
  - Larch's and PyXRF's raw outputs become counts only through a scale factor taken from a synthetic twin.
- **Fitbench's default detector model belongs to another detector.** The real line was about a third wider (FWHM
  0.183 keV, against the model's 0.134 keV):

  | Fit | χ²/dof, as set up | χ²/dof, width matched |
  |---|---|---|
  | The reader's fit, width free (`p1`) | 2.8 | 3.4 |
  | The reader's fit, width fixed (`p1p2p3`) | 451 | 5.3 |
  | PyMca | 21.9 | 2.6 |
  | Larch | 70.5 | 1.9 |

  - As set up, the engines' estimates of the line's photons spread by a factor of two (191k to 411k).
  - Once the width was matched, they agreed within about 2 %, with Larch about 11 % lower.
  - So on real data the detector input decided the comparison, not the engine. Only the reader's free-width fit
    coped without help.
  - A real swap-in must therefore measure the detector's width from the data, as the reader does (#459).
- **A shape held across spectra whose shape differs gives the #531 pattern.**
  - Six of the spectra were fitted as one series by fitbench's own path (`fit_series`). Their widths differed,
    from 0.18 to 0.24 keV.
  - The sum's held width gave χ²/dof up to about 1,500, areas off by 4 to 16 %, and per-point backgrounds that
    flipped sign. Free fits gave χ²/dof of 2 to 14.
  - A series made by thinning one real spectrum showed none of it. That series has one shape by construction, as
    fitbench's synthetic series do.
  - **Caveat:** these six are separate measurements, with different counting times and calibration headers, not
    one scan. They show what a held shape does when the shape changes, not that a real scan's shape changes. Their
    centres were nearly constant (a scatter of ±0.6 eV).
- The figures and numbers are in the private study.

## Candidate issues, for the lanes to file or extend

1. **`fit_series` on energy scans** (#531, gidder):
   - an opt-in centre that follows the scan variable as a low-order function;
   - a background smooth in that variable: a low-order basis in beam energy, or a penalty on second differences;
   - a likelihood-ratio gate, so that a time series keeps its fixed centre unless its data ask otherwise;
   - the line's tail and step proportional to its area, as in Hypermet [Phillips 1976; Van Espen 2002], so that
     the line's own jump at the edge is not taken for background;
   - a real centre error in place of 0.0 (`fitcore/peaks.py:660`).
2. **Real cases for each experiment type** (rule 16): `private` tests in the reader. They assert scores that need
   no truth:
   - the sum rule;
   - the centre's stability and the background's smoothness;
   - χ²/dof against Poisson;
   - the spread between elements and between repeat scans.
3. **Why the centre moves:** fit each element of one real scan separately, and plot the centre against the count
   rate and the beam energy.
4. **Archive fitbench's benchmark** (the owner's decision): a tag, then remove `fitbench/`, most of `engines/` and
   the reader's frozen copy. Keep `fitcore`, `same_numbers` and `synthetic`.
5. **Correct fitbench's false statement:** `engines/xrf_exafs.py:9`, and the catalog and rule-table rows that
   repeat it.
6. **Optional, the owner's call:** the niche comparison (1). Fits against the window sum on the real EXAFS scans,
   with PyMca set up as its authors intend (fitbench #30 fixed).

**Status on 2026-12-12, for whoever files these:**
- **Item 1:** #531 took the owner's way instead.
  - At every point, the sum and each of the 7 elements are fitted free: `fitcore/elements.py` (xrf-fitbench #51),
    and the reader's `fit_elements` (#572).
  - It was checked on two real scans.
  - Still open from item 1:
    - `fit_series`'s centre error of 0.0 (`fitcore/peaks.py:660`, still there at fitbench 94833cf);
    - the line's shape (#565).
- **Item 2:** #531 has private real-data tests. XFNTR fits (#533) are next.
- **Item 3:** answered in part.
  - The SDD count-rate literature (#561).
  - #531's comparison, where the free width grows with the count rate.
- **Items 4 and 6:** they wait for the owner.
- **Item 5:** the statement is still there at fitbench 94833cf.

## Sources

The journals' pages were not opened here, since their hosts are blocked from this container. The details come from
search summaries and from memory.
- **[Solé 2007]** V.A. Solé et al., "A multiplatform code for the analysis of energy-dispersive X-ray fluorescence
  spectra", *Spectrochim. Acta B* 62 (2007) 63–68, [doi:10.1016/j.sab.2006.12.002](https://doi.org/10.1016/j.sab.2006.12.002)
  (PyMca).
- **[Blaauw 2002]** M. Blaauw et al., "The 2000 IAEA intercomparison of PIXE spectrum analysis software", *Nucl.
  Instrum. Methods B* 189 (2002) 113–122; also IAEA-TECDOC-1342 (2003), with the test spectra.
- **[Phillips 1976]** G.W. Phillips, K.W. Marlow, "Automatic analysis of gamma-ray spectra from germanium
  detectors", *Nucl. Instrum. Methods* 137 (1976) 525–536 (the Hypermet line shape).
- **[Van Espen 2002]** P. Van Espen, "Spectrum evaluation", in R. Van Grieken, A. Markowicz (eds.), *Handbook of
  X-Ray Spectrometry*, 2nd ed. (Marcel Dekker, 2002).
- **[Vogt 2003]** S. Vogt, "MAPS: a set of software tools for analysis and visualization of 3D X-ray fluorescence
  data sets", *J. Phys. IV* 104 (2003) 635–638, [doi:10.1051/jp4:20030160](https://doi.org/10.1051/jp4:20030160).
- **[Li 2017]** L. Li et al., "PyXRF: Python-based X-ray fluorescence analysis package", *Proc. SPIE* 10389 (2017)
  103890U, [doi:10.1117/12.2272585](https://doi.org/10.1117/12.2272585).
