# Joins split by slit change (DATA_NEEDS 17c, part 4)

*Reflection guy (data session on the owner's PC), 2026-11-28. The owner: "What about slit changes? Partition along
slit change for all these".*

- **Data:** 1433 real joins at 10 keV from 14 later beamtimes, split into three classes:
  - **steady:** no slit blade moved, and Monc/Monp within 3 % (825 joins);
  - **S1 opened:** both S1 blades out by 0.02–0.05 mm (311);
  - **S1 + S4 opened:** the same, with S4 (the detector slit) out by 1.5 mm (280).
- **Left out:** 3 joins where S1 closed, and 14 where the monitor ratio changed with no slit move.
- **The two truths stay apart:** the same absorber on both scans (exactly 1), or across an absorber change
  (the foils).
- **Privacy:** pooled numbers only. The generator is private (`sample_data/private/xr/scripts/split17f_slits.py`).

**What a slit change should do.**
- **In principle, nothing to R.** R is normalised by Monc, which should follow the beam through S1: across
  these joins Monc/Monp rose a median 1.7×.
- **Where Monc misses part of the added beam,** the later scan comes out too bright by what it missed.
  `PHYSICS_ISSUES.md` P29 measured this: Monc missed about a third of the added beam in one configuration.
- **The reader's free join factor absorbs that step.** These joins are scored to see how large it is.

**F1_slit_partition.png:**

| truth, Qz | steady | S1 opened | S1 + S4 opened |
|---|---|---|---|
| same absorber, Qz ≥ 0.25 | 124 joins: 35 % miss, median d −1.5 %, X 5.8 % | 110 joins: **69 % miss, median d −17.6 %, X 32 %** | — |
| same absorber, 0.05–0.25 | 29: 48 %, X 0.84 % | 15: 40 %, X 1.8 % | — |
| foils, Qz < 0.05 | 293: 0.3 %, X 0 | — | — |
| foils, 0.05–0.25 | 335: 5 %, X 0 | 88: 12 %, X 0.65 % | 280: **31 %, median d −1.3 %, X 3.1 %** |
| foils, Qz ≥ 0.25 | 44: 18 %, X 5.6 % | 98: 33 %, median d −4.8 %, X 17 % | — |

(d = ln(fitted) − ln(truth); X = the extra step error that puts 68 % inside 1σ.)

- **At Qz 0.05–0.25, an S1 opening alone is nearly harmless.** Opening S4 as well biases the step by −1.3 %
  and makes 31 % of joins miss. That step follows the monitor ratio: d ≈ 0.22 ln(Monc/Monp), Theil–Sen
  [0.11, 0.37]. Part of it is what the wider detector slit lets in.
- **Above Qz 0.25, an S1 opening leaves a large, one-sided step.** The later scan reads 18 % too bright
  (median, same absorber), and the step follows the monitor ratio (Spearman 0.68).
- **It is a run-level fault, not the sample.** In 4 of the 14 beamtimes, the slit-change steps are −33 % to
  −45 %. In those runs the step's size equals the logarithm of the Monc/Monp change (d / ln ratio ≈ −1.0),
  with Monc/Monp rising only about 1.4×. In the other runs it stays within a few per cent (d / ln ratio
  −0.06 to −0.17, with Monc/Monp rising 1.8–1.9×). These 4 runs are the configuration P29 describes.
- **The slope test** flags 0–14 % of slit-moved joins (by class), against 2–45 % of steady ones, so the slit fault is a
  level step, not a change of shape.

**What this means.**
- **Across a slit change the join's free factor is the right tool.** The foil prior must not be used there,
  and the reader already refuses it: the monitor-ratio guard catches every slit move here.
- **The extra error a slit-moved join needs depends on the run.** With Monc following, it is about what
  steady joins need. In the P29 configuration the step is off by tens of per cent, while the fit's own error
  stays small.
- **`between_scans=True` is fitted on steady joins only.** It does not cover the P29 fault, and should not
  be widened to.
- **A per-run check would catch it:** the median step of a run's slit-moved joins against its Monc/Monp
  change. P29 asks the owner which scan of a pair is off; that question is still open.

| file | what |
|---|---|
| `F1_slit_partition.png` | miss share, median step error and needed extra error by Qz class, for steady, S1-opened and S1 + S4-opened joins, per truth |
| `slits.csv`, `numbers.json` | the same numbers, with the slope-change share, the median monitor ratio and the Spearman correlations with dose and with ln(Monc/Monp) |
