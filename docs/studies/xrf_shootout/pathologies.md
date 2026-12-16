# The shootout's bad fits, and whether a misfit test catches them (#144)

The scores in `summary.md` say how far each method lands from the truth over a thousand spectra. This page
shows what a bad fit looks like on one spectrum, why XeRay's error bars mislead, and whether a misfit test
on the fit would have warned. Synthetic spectra only: the committed run's own spectra, redrawn from its
seeds.

    python -m engines.xrf_pathologies --out docs/studies/xrf_shootout/pathologies    # in xrf-fitbench

It runs in the shootout's environment (`README.md`), about 2 minutes on 28 workers, with
`--parts check,xeray,gallery,chi2`. **Check** (measured): the redrawn spectra reproduce the committed
scores exactly. XeRay at 14 keV gives bias −0.11 % and pull SD 1.196, the reader's best gives Br at 14 keV
−4.9 %, as in `run/scores.csv`. The XRF session wrote the figure code as prototypes on 2026-11-26
(`parked/xrf_pathologies/`, branch `claude/local-data-xrf-pathologies`). Here it is one script, with two
changes:

- **Gallery panel (e)** uses Larch with the beam in keV, as fixed in #144 (section "Larch with the beam in
  keV" of `summary.md`).
- **Labels:** the plain Poisson fit is labelled "the default until 2026-11-26" (F110).

The reader's misfit numbers in `chi2_summary.json` differ from the prototype's by at most 4 percentage
points of flagged spectra, because the reader's fits changed after 2026-11-26. XeRay's are unchanged.

## PX1: XeRay wins, but its error bars are too small

![PX1](pathologies/PX1_xeray_wins.png)

- **The case:** the hard case under a 14 keV beam, one of XeRay's 4 wins (hard case at 12 and 14 keV, Fe
  far from the scatter, Er L).
- **What it shows:** XeRay is accurate, with bias −0.11 % over 1000 spectra. But its error bar,
  √(all counts in the window), is 20 % smaller than the real spread (pull SD 1.196). The reader's best,
  *Poisson fit + fixed width + escapes removed*, has bias −0.65 % and honest error bars (pull SD 1.010).

## PX2: XeRay fails under harder scatter

![PX2](pathologies/PX2_xeray_fails.png)

- **The cases:** the hard case (+529 %) and Br at 14 keV (+1032 %).
- **What happens:** the same unweighted fit takes the scatter for line, and its error bar cannot show it:
  its answers sit many of its own error bars from the truth.
- **Panel (e):** over all 40 conditions, where XeRay is biased its pull SD is also far above 1. Its error
  bar never warns.

## PX3: a gallery of bad fits by other methods

![PX3](pathologies/PX3_gallery.png)

One spectrum each (series 0, spectrum 0); "over the run" is the committed bias.

- **(a) Window sum, the hard case:** +825 % over the run; 89 % of what it adds up is scatter.
- **(b) The reader's Poisson fit** refuses 80 % of the hard case's series. Its peak runs to the window's edge
  and the model doesn't describe the data. It is an honest failure: no number rather than a wrong one.
- **(c) PyMca (default SNIP):** −21 %. Its scatter model runs low up the rising side.
- **(d) PyXRF:** −100 %. Its scatter shape sits above the data under the line, and Zn cannot go negative.
- **(e) Larch, each spectrum alone, Lu L at 10 keV:** −75 % over the keV run. Its scatter model cannot
  follow the rising scatter, and the line amplitude trades against the misses. Before the keV fix this
  panel showed a runaway amplitude (+8676 %).
- **(f) The reader with the old data weights, 60 photons:** −31 % (the Poisson fit +3 %). A channel with
  1 count claims ±1, so the low channels pull the curve down.

## PX4: does the misfit give XeRay away?

![PX4](pathologies/PX4_xeray_chi2.png)

The misfit is the Poisson deviance of XeRay's fit in the line window, per degree of freedom (1 is noise
only). It was measured on all 39 100 spectra of the run's 40 conditions (some conditions have shorter series) (`chi2_rows.csv`, about 3 MB, made
by the run and not committed; `chi2_summary.json` per condition). A spectrum is flagged at p < 0.01.

| | conditions | XeRay's bias | median misfit | flagged |
|---|---|---|---|---|
| **caught:** the scatter fools it | 23 of the 29 where XeRay is off by more than 2 % | | 3.9–55 | > 90 % |
| **missed:** a neighbouring line | Co beside Fe | +148 % | 1.06 | 3 % |
| | As under Pb Lα | +88 % | 1.07 | 5 % |
| | Fe with Mn Kβ | +11 % | 1.08 | 4 % |
| | Ga beside Zn | +557 % | 1.46 | 55 % |
| **missed:** few counts | 30 photons | +35 % | 1.15 | 4 % |
| **false alarms** on right answers | clean; 10⁴ photons | within 2 % | 1.21 | 28 % |
| | 3000 photons | within 2 % | 1.14 | 11 % |

- **So the misfit test catches every scatter failure and none of the neighbour-line ones.** A Gaussian
  that swallows a neighbouring line still fits the data.
- **At high counts it rejects right answers.** Likely (reasoned, not tested): Kα1 and Kα2, 23 eV apart,
  are not one Gaussian, and 10⁴ photons show it.
- **Use the Poisson deviance, not Pearson's χ².** Pearson's blows up where the model is near 0 and a
  channel holds a count (the XRF session's finding).
