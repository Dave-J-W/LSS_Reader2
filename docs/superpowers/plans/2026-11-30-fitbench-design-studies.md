# Fitbench: experiment-design studies (#276). Implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:dispatching-parallel-agents. Tasks 1, 2 and 3 run in
> parallel, each in its own new files; the controller does task 4.

**Goal:** answer the owner's experiment-design questions (2026-11-30, #276) from the bench, each with a page that
shows how each number is made:
1. For a 10 keV beam and a target XFNTR sensitivity, for which lines (or up to what energy below the excitation)
   is a Qz-sweep blank on clean water needed?
2. How does the moving excitation line affect EXAFS in fluorescence, and what k range does each method keep?
3. How long must the XFNTR bulk calibration (no surface enhancement) be counted, and how does its fit error carry
   into the surface excess?
4. Extending the benchmark for XFNTR sensitivity and accuracy: the surface excess recovered, and its detection
   limit.

**Source:** the backlog section "Requested by the owner, 2026-11-30" in `docs/superpowers/backlog/fitbench.md`.

## Global constraints

- plain language; "excitation scatter";
- no local, account or interpreter paths in any committed file;
- read no files outside the repository's public data (no network drives, no `sample_data/private/`);
- committed result files and the committed tools' default outputs never change;
- every fit goes through `xrf_tune.run_method` with the bench's method ids;
- the truth is read only by the scorers;
- agents touch only their own files and do not commit;
- the scan gate runs on every commit;
- one review round of fixes, the second review to the backlog, then the backlog fixed;
- **every page shows the chain:** what was simulated, what each method was told, how each number is scored, and
  the answer with its uncertainty. Each answer's figure follows the figures-that-cannot-lie rules: units on
  every number, the raw counts first, refusals stated.

---

### Task 1: When an XFNTR blank is needed

**Files:** create `tests/tools/xrf_blank_need.py`, `tests/test_xrf_blank_need.py` and
`docs/studies/fitbench/design/blank_need.md` (generated).

1. **The curves:** synthetic XFNTR curves at a 10 keV beam (`tests/synthetic/xfntr.py` and the shootout's XFNTR
   series machinery), with the line placed across a grid of energies below the excitation:
   - from about 3 keV up to just under the Compton peak, in steps of about 0.25 keV;
   - for each, line strengths giving a curve-point signal from 100 to 30 000 photons in the box.
   - Use real elements where one sits near a grid energy (the tables in `tests/synthetic/data/xrf_tables.json`).
     A Gaussian line of stated energy is acceptable between them, and is marked as such.
2. **The methods, two groups:**
   - without a measured blank: the reader's p1p3 and p1p2p3, the Bayesian fit with the width fixed, PyMca's
     base;
   - with one: the template fit with a blank per Qz point, and Sherpa's W if its environment is given. The blank
     is a clean-water Qz sweep: the same excitation scatter with no line, an independent draw.
3. **Score:** the curve's worst point and χ² of its shape after one free scale, against target sensitivities of
   0.5, 1 and 2 %.
4. **The answer:** a map of line energy against signal per point, showing where the best method without a blank
   misses the target and the best with one meets it. A table lists the elements and energies below 10 keV
   where a blank is needed at 1 %.

### Task 2: EXAFS and the moving excitation line

**Files:** create `tests/tools/xrf_exafs_range.py`, `tests/test_xrf_exafs_range.py` and
`docs/studies/fitbench/design/exafs_range.md`.

1. **Reuse** `tests/tools/xrf_exafs.py`, importing its truth and scorer, with scans for more targets and edges
   (Fe, Ni, Cu, Zn, Ga, Br K) and two beam ranges: to 600 eV and to 1000 eV above the edge.
2. **Per method,** χ(k)·k²'s bias and noise in bins of k, against the noise-free floor. The usable k range is
   where the noise stays below the truth's own RMS in that bin and the bias below half of it.
   - Report how close the Compton peak comes to the line, and to the family's Kβ, along the scan.
3. **The answer:** per target and method, the usable k range, and the energy where the excitation scatter
   crosses the family's lines. A figure of χ(k) noise against k, one panel per target.

### Task 3: XFNTR calibration and the surface excess

**Files:** create `tests/tools/xrf_surface_excess.py`, `tests/test_xrf_surface_excess.py` and
`docs/studies/fitbench/design/surface_excess.md`.

1. **The model:** `synthetic.xfntr`'s surface + bulk model. A bulk-only calibration curve has a known
   concentration and no surface excess; sample curves have a known surface excess Γ.
   - The bulk's yield is fitted from the calibration, and the sample's surface excess from the sample curve with
     the bulk term scaled from the calibration. Read `lss_core` for any existing XFNTR surface-excess fit and
     use it; else a plain least-squares fit of the two-term model, documented.
2. **Vary:** the calibration's counting time (×0.25 to ×4 the sample's), Γ (down to the detection limit) and the
   fit method of the spectra (the bench's ids, the same for the calibration and the sample, and also crossed).
3. **Score:**
   - Γ's bias and its pull;
   - the share of Γ's variance that comes from the calibration;
   - the smallest Γ found at 5 % false alarm on curves with Γ = 0.
4. **The answer:** how long to count the calibration for a given Γ sensitivity; which method pairing is best; the
   detection limit of Γ per method.

### Task 4: Pages, review, record (controller)

- [ ] Run each study (background, one at a time).
- [ ] Write the pages and one note.
- [ ] Add the clean-water Qz sweep at 10 keV to `docs/DATA_NEEDS.md`.
- [ ] The reviews, the backlog, the PR; report on #276.
