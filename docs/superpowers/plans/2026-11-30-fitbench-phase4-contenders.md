# Fitbench phase 4: new contenders. Implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:dispatching-parallel-agents. Tasks 1, 2 and 3 run in
> parallel, each in its own new file; the controller does task 4. Steps use checkbox (`- [ ]`) syntax.

**Goal:** three new engines on both benches, on the same draws and the same terms as the five already there:
- **a template fit:** a separately measured blank as the shape of the excitation scatter;
- **Sherpa:** X-ray astronomy's fitting library, with the Cash and W statistics;
- **a Bayesian fit:** it samples the posterior of the line area.

Each is scored in the paired table (phase 3) and beside the others.

**Spec:** `docs/superpowers/specs/2026-11-29-xrf-fitbench-design.md`, section 6a (engines) and section 9 (phase 4).
The gamma-spectroscopy tool comes later (the owner: "after Sherpa").

## What a measured blank is here (one rule for every engine)

The template fit and Sherpa's W statistic both need a background spectrum measured apart from the data. Neither
may see the truth or the very blank the line was added to:
- **synthetic bench:** an independent draw of the excitation scatter alone (no line), with the same exposure. It
  uses its own seed stream, so it is never one of the data's draws.
- **real-blanks bench:** another blank measured at the same beam energy (E6.1-a for E6.1-b, and so on), scaled
  by the ratio of their monitors. Where a beam energy has only one blank, there is no template: the method gives
  no number and says why.
- The template comes from one function in `tests/tools/xrf_template_source.py`, written by task 1. Sherpa's W
  statistic and the template fit both use it.

## Global constraints

- plain language; "excitation scatter";
- no local, account or interpreter paths in any committed file;
- standard library only in `fitbench/`;
- committed result files never change, and committed tools' default outputs never change;
- agents touch only their own files and do not commit;
- the scan gate runs on every commit;
- one review round of fixes, the second review to the backlog, then the backlog fixed.
- **Sherpa runs in its own environment.** Installing it into the fitting environment could move numpy or scipy
  and break the reproduction of every committed run.
- **Each new engine's function** has the tuned tools' signature: `name_t(cond, spectra, counts, **settings) ->
  list[(estimate, error) | None]`, one entry per spectrum, in counts like the others. Read
  `tests/tools/xrf_tune.py` (`xeray_t`, `pyxrf_t`, `reader_each`) and `tests/tools/xrf_shootout.py`
  (`run_method`, `reader`, what `cond` holds) first.
- **Never read the truth.** The only exception is the condition's stated line energy, resolution and calibration,
  which every engine is told. The AST test of phase 3 (`tests/test_fitbench_adapters.py`) is extended to the new
  functions.

---

### Task 1: The template source and the template fit

**Files:** create `tests/tools/xrf_template_source.py`, `tests/tools/xrf_template.py` and
`tests/test_xrf_template.py`.

1. **`template_for(cond, bench_context) -> (energy, counts) | None`** implements the rule above.
   - Find how a synthetic condition's excitation scatter is generated (`tests/synthetic/`, and
     `xrf_shootout`'s spectrum maker), and how the blanks bench loads a blank and its monitor
     (`tests/tools/xrf_blanks.py`).
   - The template's seed stream is derived from the condition's seed with a fixed, documented offset.
2. **`template_t(cond, spectra, counts, win='2', series='1')`** fits a·template + Gaussian lines by Poisson
   likelihood (scipy):
   - the window is the main line ± `win` FWHM;
   - with `series=1`, the width and centre come from the series' sum, then each spectrum is fitted for its two
     amplitudes;
   - the error comes from the curvature of the likelihood.
3. **Tests:**
   - it recovers a line on a noise-free case;
   - the template is never the data's own draw (a different seed stream; on the blanks, a different blank);
   - no number, with a reason, where a beam energy has one blank;
   - the defaults reproduce a recorded value.

### Task 2: Sherpa in its own environment

**Files:** create `tests/tools/xrf_sherpa.py`, `tests/test_xrf_sherpa.py` and `docs/notes/2026-11-30-sherpa-environment.md`
(how to make the environment, without paths).

1. **Make the environment:** a new venv next to the fitting environment, named `xrf-sherpa`, from the same base
   interpreter.
   - Pin the fitting environment's numpy and scipy versions, then `pip install sherpa` (a version whose wheel
     works with them).
   - Install what the tools import, read from `tests/tools/xrf_shootout.py`'s imports.
   - If Sherpa refuses those pins, pick the nearest that works, and write down the difference in the note.
   - Do not install anything into the fitting environment or the reader's environment.
2. **`sherpa_t(cond, spectra, counts, stat='cash', bkg='poly', win='2', series='1')`:**
   - the model is Sherpa's `NormGauss1D` lines plus a background:
     - `bkg=poly`: a polynomial;
     - `bkg=template`: the measured blank from task 1's `template_for`, as a scaled table model;
   - the statistic: `stat=cash` or `stat=wstat`. With wstat the template is the background spectrum, given to
     Sherpa as the background data set;
   - the error: Sherpa's `conf` (profile likelihood, 1σ).
   - The function must import task 1's `template_for`. Until it exists, code against this signature:
     `template_for(cond, bench_context) -> (energy, counts) | None`.
3. **Tests:**
   - they skip unless `sherpa` imports;
   - a noise-free line is recovered;
   - cash and wstat give finite results on one synthetic condition;
   - `conf` gives a finite error.
   - Run them in the new environment.

### Task 3: A Bayesian fit of the line area

**Files:** create `tests/tools/xrf_bayes.py` and `tests/test_xrf_bayes.py`. Use numpy and scipy only (no new
package).

1. **`bayes_t(cond, spectra, counts, win='2', series='1', prior='flat')`:**
   - The model is the reader's: a Gaussian on a quadratic over the main line ± `win` FWHM. With `series=1`, the
     centre and width come from the series' sum, as `lss_core.peaks.fit_series` does.
   - For each spectrum, sample the posterior of (area, three background terms) under a Poisson likelihood, with
     area ≥ 0. Use a plain random-walk Metropolis with a fixed seed derived from the condition's seed, and a
     documented number of steps and burn-in.
   - Report the posterior median as the estimate and half the central 68 % interval as the error.
   - Report the effective sample size. A chain with fewer than 200 effective samples gives no number.
2. **Speed:** at most about 0.2 s per spectrum (the grid fits tens of thousands). Measure it and say so.
3. **Tests:**
   - a noise-free line is recovered within its error;
   - at zero line photons the estimate is ≥ 0 and the interval covers 0;
   - the same seed gives the same numbers;
   - with the area well above the detection limit, the coverage of the 68 % interval on 200 synthetic spectra
     is between 0.6 and 0.76.

### Task 4: Register, run, page (controller)

- [ ] Wire the new functions in:
  - `xrf_tune.TUNED` and `available()`, with the library names `template`, `sherpa` and `bayes`;
  - `lss_toolbox/catalog.py`: they are libraries, not items;
  - `fitbench/engines.py`: status `in_repo` and the options each really supports;
  - `fitbench/methods.py`;
  - `fitbench/adapters.py`: `KNOBS` and the reference ids;
  - `fitbench/grid.py`: bases and one-factor changes. Sherpa's changes run in its own environment as a third
    grid run per bench, on the same seed.
- [ ] Extend the AST truth test to the new functions.
- [ ] Run the grid for the new engines on both benches, and the whole-bench comparison: all engines' bases side
  by side, ranked by each type's scores.
- [ ] Re-render the page, check-quick, the reviews, the backlog, the PR.
