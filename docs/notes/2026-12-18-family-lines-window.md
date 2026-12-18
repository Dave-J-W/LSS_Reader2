# A line whose own family has a group just past the window reads low in today's default

- **Date, who:** 2026-12-18, gidder. Found while doing #739 step 4, the family's lines in the per-element fit. The
  census was main man's request.
- **Answer:** Take a line whose own family has a second group within about half an FWHM past the fit window, for
  example an L line's beta group. Today's default (the window as set, the family's lines off) lets the straight
  background take that group's low side, and reads the line low.
  - **The real case.** A real one-element XFNTR curve whose beta group sits one FWHM above the top of the listed
    window (-0.53 to +0.425 keV about the line, the private tests' window). The default reads the line 11.5 % below a
    fit over a window widened to +0.70 keV with the family's lines free (chi2/dof median 31 against 1.15).
  - **How common it is.** Over the owner's fixed-beam MCA files on hand, 249 lines in 238 of 449 files have such a
    group inside that window or within 2 FWHM past it. Where the wide fit is good (203 lines: chi2/dof under 2 and
    not above the default's), the default reads them -5.9 % (median; quartiles -11.0 and -1.4 %).
  - **By where the group lies:** -21.8 % with it inside the window (8 lines); -7.7 % within half an FWHM past the edge
    (94); -2.8 % at 0.5 to 1 FWHM (20); -1.4 % at 1 to 1.5 FWHM (72); -0.1 % at 1.5 to 2 FWHM (9).
  - **Fit quality.** The default's chi2/dof median is 1.59, the wide fit's 1.06.
  - **Caveats.** The wide fit is the better fit, not the truth. The extremes are misfits of one fit or the other and
    were not checked one by one.
- **Figure:** [s99b](../figures/family_lines/s99b-window-family-lines.png), the real case's strongest spectrum fitted
  both ways, with residuals and energies relative to the line. It is one spectrum of a private run, allowed since
  2026-12-15 (`docs/PRIVACY.md`), and nothing in it names the run or its element.
- **How it is known:** runs on the owner's PC: cards s98 (the real case, its figure s98a) and s99 (the census, its
  figure s99a) in LSS_Reader2-private's `studies/exafs_fit_lines/trail`. Their scripts (`s98_card.py`,
  `s99_census.py`, `s99_public_fig.py`) stay local with the private data. The default's numbers on the real case are
  the same to the bit before and after step 4.
- **Numbers that changed:** none. Step 4 adds the family's lines and the series' other peaks as options, and every
  default stays as it was. Whether the default window or the family's lines should change is a TO-CONSIDER on #739,
  for the owner. So are the Ratios row's default (the table's beta ratio is 12 % below the measured one on these
  curves) and 'edge' taking in a further group it does not fit.
