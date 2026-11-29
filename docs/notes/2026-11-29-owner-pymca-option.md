# PyMca beside the reader's line fit: an option (the owner's answer)

- **Date, who:** 2026-11-29. The owner answered main man after the tuned XRF shootout (#240, C78).
- **Asked:** on real scatter, PyMca with a SNIP of 15 channels ties the reader's fit (25 of 96 conditions each),
  leads with real line shapes (22 against 19) and wins at 6.1 keV (13 of 48 against 5). It fails at 10 keV (0 of
  16), and its error bars are up to about 1.4× too small. On synthetic spectra the reader's fit leads (16 of 43
  against 7). Report PyMca beside it?
- **Answer:** "Yes, as an option only". A preference, off by default, adds PyMca's area beside the reader's fit;
  nothing changes unless it is switched on.
- **Built:**
  - `lss_core.xrf_pymca`; `fit_lines(pymca=True)`; the preference `mca_pymca_beside`; `_flu_pymca.txt`.
  - The reader's fit stays the value plotted, merged and exported.
  - Two differences from the shootout's call, where the reader lacks its known truth: the detector's noise and
    Fano factor are fitted, and normalised spectra are turned into effective counts.
  - PyMca5 is now in `requirements.txt` and the build.
- **How it is known:** the owner's words. Test `tests/test_xrf_pymca.py`: the port gives the shootout's own PyMca
  areas to 0.5 % (C81).
