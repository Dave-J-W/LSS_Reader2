# EXAFS output from energy scans, with the absorber factor point by point (F36, #150)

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
  - What the repo already records: `Monc` is upstream of the absorbers (owner, 2026-11-17 and 2026-11-24;
    measured in `docs/handoff_out/02-absorber-patch-check.md` §3). Below 10.52 keV the foils are Al, and a
    setting n is n × 50 µm in six binary-weighted foils (owner, 2026-11-18; `lss_core.absorbers`). SPEC's
    `escan` macro steps the energy only and leaves the absorbers in.
  - So an energy scan needs its absorber factor point by point. One unit's factor goes from 4.54 to 3.13
    across 6.06–6.68 keV, and eight units' by a factor 6. The default is `absorbers='point'`; `'scan'` (one
    factor at `#W`, as `Experiment.fluorescence`) is the option.
  - **Checked on the real scans with the scatter peak**, which has no edge. Per point: the counts in
    E − 0.45 … E + 0.15 keV (elastic and Compton) over `Monc`, the last 15 points over the first 15. In one
    run at 7.1–7.8 keV, settings 4–8, that ratio follows the foils' predicted change: a log-log slope of
    1.16 ± 0.04, where the per-point model says 1 and no foil dependence would give 0. A second group of
    settings gives 1.38 ± 0.31; a third, which mixes samples and angles, gives 0.38 ± 0.19.
  - **Left over:** a smooth factor of 1.7–1.9 between the scan's ends, the same at every setting: the
    monitor chamber's efficiency falling with energy, and the air between the sample and the detector.
    Neither is corrected here; Athena's or Larch's pre- and post-edge normalisation takes it out.
  - **A first check pointed the wrong way, and why.** The fluorescence edge's high-to-low ratio at settings
    3–6 stayed at 3.3–3.7 with one factor per scan and fell to 1.4–2.2 with the per-point factor. That
    compared different samples: a more concentrated one needs more absorbers and shows a flatter edge
    (self-absorption). The scatter has no such dependence on the sample's element.
- **How it is known:** test `tests/test_exafs.py` (synthetic energy scan with known mu, noiseless and
  Poisson); a run on the private energy scans: the scatter check above, and `exafs` with both settings. `synthetic.interleaved.mca_file` takes per-block energies and monitors now.
- **Numbers that changed:** none (a new output).
