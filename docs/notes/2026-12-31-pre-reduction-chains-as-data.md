# 2026-12-31: the pre-reduction chains as data (#938, first version), and what listing them found

- **Date, who:** 2026-12-31, a worker session on #938, stage 6 of the pre-reduction refactor (#929): the chains as
  data, so that flow charts and the manual's chain pages are made from one list that the tests hold to the code.
- **What was built:** `lss_core/chains.py` lists each kind of data's pre-reduction (Pilatus frames, 11 steps; Vortex
  spectra, 7; SPEC columns, 5) and ten experiments' own steps, each with its function, the `PreReduction` settings it
  reads and what it gives, and the step each experiment takes its data from. `python -m lss_core.chains` prints
  `docs/chains.md`, a table and a Mermaid chart per chain (the Tools item `chains`).
- **How it is known:** `tests/test_chains.py`, 11 tests in the quick suite and one release test, run here: every
  function named exists; a cut on NX, Fluorescence on a synthetic MCA set and a curve on NX are traced
  (`sys.setprofile`) and call every function of their chain; every `PreReduction` field is read by some step. The
  three charts were also parsed by Mermaid 11's own parser (`mermaid.parse` under jsdom), run here, not in the suite.

## Found on the way
1. **A factor given as `absfac` does not reach Reflectivity or the curves.** Measured on NX scans 6 and 7:
   `PreReduction(absfac=2.0)` changes a cut, but leaves `curve(6, 'L', 'Pilatus', pre=...)` and Reflectivity's
   per-scan rows as they were. `Experiment._absorber_factors` and `Experiment.curve` call `absorber_model` directly,
   and `prereduce.of` checks only the keywords, so the setting is dropped silently. The layout never sets `absfac`;
   only scripts meet this.
2. **An EXAFS file does not say what I0 is.** Measured on the synthetic escan: divided by the counting time, its header
   still reads "I0: the monitor (gain-corrected)", and its command line names neither the divisor nor per photon.
   Provenance (#938 item 4) would carry it.
3. **`dead_time` is never consulted** (read only). It has one value, 'real/live', which
   `fitcore.fluorescence.normalise_spectrum` and EXAFS's loop apply always.
4. **The prefetch computes the exact flat field and throws it away** (read; a trace agrees: a cut with
   `flat_field='stored'` still calls `pilatus3.read_header` from `read_pilatus`, twice). `images.prefetch` reads with
   the global mode, while only the raw frames are cached. Time only; no number moves.
5. **Dynamics finds its GID rows in a mean frame read with the global flat field** (read only): `dynamics.run` calls
   `exp.mean_frame(recs)` without `pre`, where `Experiment.burn` passes it.
