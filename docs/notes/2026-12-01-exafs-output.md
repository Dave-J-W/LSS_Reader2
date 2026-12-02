# EXAFS output from energy scans, and what real scans say about the absorber factor (F36, #150)

- **Date, who:** 2026-12-01, Reflection guy (data session), for #150, at the owner's request. The fitting
  parts of #150 (the edge estimator; E0, pre- and post-edge lines, normalisation, χ(k)) are left to Athena or
  Larch, as Q-EXAFS-1 prefers, and to whoever takes the fitting work.
- **What was built:** `lss_core.exafs.exafs(exp, scans, window)`, per point of an energy scan:
  - the incident energy in eV, from the MCA block's `#Energy`;
  - I0, the monitor (gain-corrected as `fluorescence`);
  - IF, the line's window sum, × real/live time × the absorber factor, all elements summed by default (D49);
  - mu = IF / I0, and its error (counting, and the monitor's term of the error model).

  `merge` adds scans as ΣIF / ΣI0 at equal energies (F81's rule). `save` writes a column file whose last '#'
  line names the columns, which Athena and Larch read.
- **The real energy scans** (owner's PC, four runs of one group; read: header layout, scan commands, and the
  curves' high-to-low-energy ratios only): 151–159 points of 2 s, the 7-element Xspress3 (seven blocks per
  point), absorber settings 1 to 11, 35–64 scans per run with spectra. Another run's energy scans have no
  spectra, only the scaler columns.
- **The absorber factor along an energy scan:**
  - The reader's model says the foils sit after the monitor (owner, 2026-11-17) and one setting unit is 50 µm
    Al below 9.70 keV. If both held, an energy scan would have to be corrected point by point: one unit's
    factor goes from 4.54 to 3.13 across 6.06–6.68 keV, and eight units' by a factor 6.
  - **The real scans say no.** One edge was measured at settings 3, 4, 5 and 6. Its ratio of the
    high-energy to the low-energy level is 3.65, 3.50, 3.57 and 3.27 with one factor per scan, and 2.22,
    1.80, 1.56 and 1.45 with the per-point factor. One sample cannot change its edge step with the absorbers,
    so the per-point model is wrong for these scans. Settings 7 and 8 give 4.9 and 7.4 with one factor too;
    that is not explained.
  - **So the default is one factor per scan** (`absorbers='scan'`, at the scan's `#W` energy, as
    `Experiment.fluorescence`). It scales the curve and leaves its shape as measured. `absorbers='point'`
    stays as an option, for a beamline where the model holds.
  - **For the owner** (#150): where are the foils relative to the monitor, and what does a setting n mean
    below 9.7 keV? The same model sets the absorber factor of XFNTR scans below 9.7 keV.
- **How it is known:** test `tests/test_exafs.py` (synthetic energy scan with known mu, noiseless and
  Poisson); a run of `exafs` on the private energy scans with both settings (ratios of mean mu over the last
  and first 15 points). `synthetic.interleaved.mca_file` takes per-block energies and monitors now.
- **Numbers that changed:** none (a new output).
