# Data needs, addendum from XModJointFit (the reflectivity error excess)

An addendum to `docs/DATA_NEEDS.md`, written and kept by the XModJointFit side. It adds no
rows to that file, which this side does not edit. Started 2026-12-04.

**Who keeps it.** Its rows are numbered A1, A2 … so that they never collide with
`DATA_NEEDS` numbers. When a row is answered, the answering session records it as that file
asks (a study or note, dated, with how it was verified). It may tick the row here, or tell
us on the row's issue. Where a row is the same request as one in `DATA_NEEDS`, the
"`DATA_NEEDS`" column names it; that row stays the master.

**Privacy.** Every number below is derived. No peaks, curves or images. The NX school runs
are 2025-12 (scans 15–21, 2–30 s counting) and 2026-09 (`sample_data/NX_school/2026sep`
S6–S9).

## What is already known

The questions are about C63's within-scan excess (`DATA_NEEDS` 15). The default error since
2026-11-28 scales the counting part by 1.12 (`lss_core/errors.py`). We tested its source on
the NX DPPC scans, with C63's own `tests/tools/excess_scatter.py` estimators. We did not
re-implement them.

- **Over all the windows, the excess resembles a constant scale:** s 1.33 [1.20, 1.46], 133
  windows. A replay with counting noise alone reads 1.16 [1.07, 1.25] on these layouts.
- **But it rises with brightness.** Below 10⁵ counts per point, s is 1.16–1.17, the same as
  the replay. At 10⁵–10⁶ counts it is 1.84 [1.65, 2.01], against a replay of 0.95. A
  constant scale on σ does not reproduce that. A fixed fraction of R per point does, at
  0.25–0.3 % (C63's two-term model: X 0.31 % [0.23, 0.37], with s 1.07). We are not
  proposing either as a budget term: the source should be known first.
- **Ruled out on these data:**
  - detector pixel statistics and flat field (also #380), the #388 σ, box size and
    background boxes;
  - wild points;
  - spot motion and angle jitter: the centroid moves about 0.004 px between points, and
    regressing on it removes nothing;
  - the curve's own shape. The bright windows sit on the smooth stretch, and even truths
    sharper than the data allow leave z² ≈ 0 there.

  The monitor normalisation adds about 0.13 % per point, a minor part.
- **Not seen at a fixed position.** The still specular series 2025-12 S13 (Qz 0.5, 84 000
  counts per 10 s frame) reads s₆ = 0.78. It caps a per-point term at about 0.1 % per frame,
  where 0.3 % would read s₆ ≈ 1.6. S13 does drift, by about 0.5 % with τ ≳ 80 s. Frame sums
  to 20, 40 and 80 s show that drift is slow, with no part falling as 1/√T. C63's six-point
  windows cancel such a drift (C107).
- **A longer count does not visibly average it out.** At matched counts (≥ 10⁵) the per-point
  excess is 0.35 % at 2 s and 0.30 % [0, 0.38] at 5–7 s, from 18 and 9 windows. Averaging
  would predict 0.21 %.
- **Leading candidate (inferred, not shown):** something that does not repeat when the
  spectrometer moves from point to point.

Scripts and full tables: the XModJointFit audit (doc 29 there), available on request. The whole picture as of 2026-12-07, with the protocols for A1 and A2: `docs/EXCESS_ERROR_SUMMARY_XMODJOINTFIT.md`.

## Rows

| # | Need | Data wanted | Returned as | Goes in | Blocks | `DATA_NEEDS` | Status |
|---|---|---|---|---|---|---|---|
| A1 | **Still against moved frames** | 20–40 frames at one specular Qz, 10⁵–10⁶ counts a frame, 2 s, taken twice: once still (as S13), once with the spectrometer driven away and back to the same Qz before every frame (the motors an `hklscan` moves). Motor readbacks per frame where SPEC allows. At two Qz, near 0.05 and near 0.15 Å⁻¹ (footprint) | s₆ under C63's weights for each series. With u²N ≫ 1, s₆² − 1 = u²N gives the per-point u directly. Plus u against each motor's readback | `docs/studies/` (a new folder, or `within_scan_correlation/`) | Whether the excess comes from moving between points, and which motor | — | open; new beamtime |
| A2 | **Back-to-back repeats through a minimum** | As row 34, with at least one pair at high counts across a Kiessig minimum | As row 34 | As row 34 | As row 34. Also: whether the large bright windows repeat in d at the same Qz (an angle-tied effect) or not (noise). And the curve-shape leakage of C63's own layout, whose bright points sit just past a minimum | 34 (the master) | open |
| A3 | **One Qz range at two counting times, alternating** | One scan's Qz range at 2 s and at 5–10 s, same absorber, in alternating order (2, 5, 2, 5 s …). Or one scan whose counting time changes partway at constant absorber | The per-point excess X for each counting time at matched counts, each with its own counting-only replay | `docs/studies/` | Whether a longer count averages the excess out: a fast fluctuation predicts X ∝ 1/√T. In the NX scans T is fixed per scan, so it is confounded with scan, Qz and absorber | — | open; partial from the NX scans (above); #457 has counting time among its predictors |
| A4 | **Short-frame still series at a bright point** | 50 or more frames of 1–2 s at a bright specular Qz (about 0.05–0.10 Å⁻¹, ≥ 10⁵ counts a frame), at a fixed position | The frame-level excess u against summed frame length (1–2 s up to 80 s), with the log-log slope; also on pixel-set ratios within the box, which cancel what the whole spot shares | `docs/studies/` | Sample or beam fluctuations with 2 s ≲ τ ≲ 10 s: a 2 s scan point sees them, but 10 s frames average them out. The 10–80 s range is done (S13) | — (row 31 asks for 0.1–0.5 s bursts for the spot centroid; one series can serve both if its counts are high enough) | **done 2026-12-05** (#456, C113, `docs/studies/time_stability/summary.md`): bounded. A τ 2–10 s part adds ≤ 0.029 % at 2 s (95 %, median of 15 still series of one beamtime, Qz 0.20–0.22, not 0.05–0.10: no bright short series exists there); 2 of 15 show one at 0.022–0.032 %. The 2 s point's 0.106 % is mostly fast, partly the monitor's; pixel ratios show none of it |
| A5 | **A scan in reverse Qz order** | One series (or one absorber's scan) from high to low Qz, beside the usual order, on the same sample | s and X by counts and by position in the scan, for each order | `docs/studies/` | Whether the excess follows brightness or position in the scan. Bright points always come first, just after an absorber change, so the two cannot be separated now | — | open |
| A6 | **Bare water and a second film, same layout** | Reflectivity of bare water and of a film other than DPPC, with the NX layout and counting times | s and X per run, by counts | `docs/studies/` | Whether the excess follows the sample (surface motion) or the instrument. Both NX runs are DPPC | — | open |
| A7 | **The private runs per run** | No new data: C63's runs, each refitted with `estimate_scale` | s, X and their Δln L per run, and whether each run's brightest windows sit near minima | `docs/studies/excess_scatter/` | Whether C63's flat s across counts (1.05–1.14, X 0.10 %) holds run by run. On the NX runs X is 0.31 % with s near 1 | 15 (follow-up) | **done 2026-12-04** (#457, C112, `docs/studies/excess_scatter/per_run/summary.md`): it does not hold run by run. s over replay rises with counts in 11 of 17 runs; X is 0–0.31 % by run, with s 1.12 pooled |
| A8 | **Box-sum dispersion** | Row 33's frames | Row 33's per-pixel variance/mean, plus the same for the box sum and the neighbour covariance | As row 33 | The counting scale is applied to box sums, not to pixels | 33 | open (row 33 is worded per pixel) |
| A9 | **The excess by run cycle, and across the December 2025 beam upgrade** | No new data: C112's runs and C113's series, with each beamtime's run cycle (YYYY-N, a period of continuous operation in one set of settings) beside its hash, and a sub-label (2026-2a, 2026-2b …) where the settings are known to have changed within a cycle. (The owner allowed cycles for every beamtime, 2026-12-07, and each beamtime's order within its cycle) | Per beamtime, grouped by run cycle: s, X and s over replay by counts, each against its own replays. Δln L for one X per cycle against one per beamtime. The split before 2025-12-01 against on or after, at matched counts. The calibrated counting scale per group. Which cycle B079d is in | `docs/studies/excess_scatter/per_run/`, `docs/studies/time_stability/` (or `by_cycle/`) | Whether the spread of X between beamtimes is carried by the run cycle (the instrument's settings), the upgrade, or neither, and so which cycles the 1.12 default holds for. The NX runs, all after the upgrade, read X 0.31 %; C112's median is 0.13 %; B079d is about 10× quieter than NX S13 | — | **done 2026-12-07** (#504, C130, `docs/studies/excess_scatter/by_cycle/summary.md`): no beamtime is from before 2025-12-01, so the upgrade split can't be made; it needs a beamtime from before. By cycle X (c) is 0.312 / 0.184 / 0.082 / 0.070 % (2025-3 / 2026-1 / 2026-2 / 2026-3a). A cycle's beamtimes differ (Δln L 51.0 for 13; null 95 % 13.85), and the cycle grouping beats random groupings of whole beamtimes only at p 0.02–0.03, with no steady drift in time (Spearman ρ −0.038). The calibrated counting scale (model (c)'s s over its replays) is 0.946 / 1.095 / 1.097 / 1.071 by cycle and 1.082 pooled (truth M; 1.067 under S); model (a)'s, 1.226 to 1.098 by cycle (1.134 pooled), takes up X. B079d is 2026-3b: 30 keV, another detector arm and monitor gain, no C112 run. **The upgrade split, 2026-12-10** (#457, the archive's 72 older 10 keV runs, `studies/c131_archive` in LSS_Reader2-private): X at 10⁵–10⁶ counts is 0.182 % before against 0.131 % after, and unchanged at 10⁴–10⁵. Asked: the per-beamtime spread before and after |
| A10 | **Anorad stage in use, per beamtime** | No new data: one column per beamtime hash, `anorad` = yes / no / unknown, and the steering mirror where known (asked on #457, 2026-12-08) | `anorad` per beamtime; C131 item 5's rank tests and C130's X per beamtime with it in place of the stage labels; whether it agrees with U3 | `docs/studies/excess_scatter/setup_height/` | Whether C131's one lead (the faint scale lower in U2 and U3) is the stage. With Anorad on, one mirror of the harmonic-rejection pair steers the beam, so the flag also serves A11 | — | **done 2026-12-09** (#457; `docs/notes/2026-12-09-anorad-flag.md`): the owner set the rule, "if anorad moved". From the headers, 2 of 18 beamtimes are yes (B095e and Bbe45), exactly U3, so C131's U3 tests are the `anorad` tests. The steering mirror isn't recorded. #457 stays parked. The rule was later restated as the position grid of the motor the height scans drive, with the same values (`docs/notes/2026-12-09-anorad-by-position-grid.md`, #554). **The archive (2026-12-10)** adds one Anorad beamtime, B7177 (2021-3). It reads an ordinary 1.07 at 10³–10⁴, so like for like the three Anorad beamtimes rank 3, 4 and 50 (p 0.094), and the lead belongs to the two 2026 beamtimes. Asked on #457: whether the HHRM and crystal motors are listed and moving in each, to separate the stage from the mirror |
| A11 | **Harmonic content in the beam** | No new data for the first tests: the runs and joins, with absorber units, energy and A10's flag. For a future beamtime: counts with the PILATUS threshold above the fundamental, through the usual foil sets, once per beamtime | X against absorber units at matched counts; the overlap-step scatter against absorber difference; X by energy and `anorad`; any bending of foil attenuation, as a harmonic share per beamtime | `docs/studies/excess_scatter/` | Whether a fluctuating harmonic share carries part of X (amplified behind the foils, weighed differently by detector and monitor). Against: C113's fixed-position excess is from B079d at 30 keV. For: the join step rises +0.24 % ± 0.09 % per absorber unit | — | open (#536, filed 2026-12-08); parked by the owner 2026-12-09, beside #457 |

**Most informative first:** A1 and A2. Together they bear on every candidate left, for about
80 frames and one repeated scan. A3–A5 fit into the same beamtime. A7 needs no beamtime.
