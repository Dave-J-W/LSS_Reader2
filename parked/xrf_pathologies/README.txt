Prototypes from the XRF shootout (2026-11-25/26): figures of pathological fits, the misfit test, the Larch
tuning. Read HANDOFF.md first: what each script does, how to run it, seeds, runtimes, what was learned.
Public data only (the committed synthetic run and the synthetic generator). Not tools yet (#144).

Run from anywhere, with the shootout environment (PyMca5, scikit-beam, xraylarch; PYTHONUTF8=1):
  check.py        the run's own seeds reproduce the committed scores (XeRay and the reader)
  fig_xeray.py    PX1 (XeRay wins: accurate, error bars 20 % small), PX2 (XeRay fails: +529 %, +1032 %)
  fig_gallery.py  PX3: six pathological fits, one spectrum each
  chi2_all.py     misfit (Poisson deviance) of XeRay and the reader on all 39 100 spectra -> out/chi2_rows.csv
  chi2_summary.py per condition: XeRay's misfit, flagged share, bias -> out/chi2_summary.json
  fig_chi2.py     PX4: does the misfit give XeRay away?
  larch_tune.py   Larch variants (beam in keV, starting amplitudes, second Compton, background, narrow
                  window, weights) on 15 conditions -> out/larch_<tag>.json; table.py prints them
common.py finds the clone ($LSS_REPO, else two folders up) and holds the XeRay fit with its curve.
To make it a proper tool: one script in tests/tools/, a catalogue item, a short page in docs/studies/xrf_shootout/.
