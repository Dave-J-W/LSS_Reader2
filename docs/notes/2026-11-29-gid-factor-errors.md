# GID maps: the scan-join and level-join factor errors, propagated together (#245 items 2 and 3)

- **Date, who:** 2026-11-29, main man (#245, from Reflection guy's audit #244)
- **What was wrong:**
  - **Item 2:** the factors that join a level's scans along 2θ were fitted, applied and only logged. Their
    error reached neither the map nor the integrals.
  - **Item 3:** a bin shared by several levels took Σ_k g_k·(δf_k/f_k), the levels' shares times each level
    factor's own error, added linearly. That was linear where the factors are independent, and it left out
    that each level is fitted against the levels joined before it.
  - **Missing from both:** a level is fitted on cells whose scans were joined with noisy factors.
- **Now** (`pinhole.level_map`, `join_levels`, `chain_sensitivity`, `factor_rel`):
  - Each scan join's and each level join's own fit error is an independent noise. Every (level, scan) unit's
    log scale is a linear sum of these noises:
    - a scan's, through its level's chain of scan joins;
    - a level's factor λ_k, as its fit's noise, plus the reference units' scales weighted by their shares of
      the reference in the cells fitted, minus its own scans' scales weighted by their shares of the level
      there (a scan scaled too high makes the level read high, and its factor low).
  - A bin takes √(hᵀ C h), with h the units' shares of its weight. It is split by the noises' kind into a
    level part and a scan part, which add in quadrature (`level_join_err`, `scan_join_err`; `join_err` is
    their sum in quadrature).
  - The factors' part still adds linearly over cells in integrals and cuts (`gid.summed_error`).
  - `error_budget.gid` has the part `scan_joins`, and the error window's GID table says so.
- **How it is known:** a known-truth check, run in this session. The script is described below; the test is
  `tests/test_gid_factor_errors.py`, and its replicate test is marked slow.
  - **The data:** three Qz levels (β0 0.09°, 2°, 4°; the third overlaps both below it), each of two scans
    (Det_Th 14–16° and 15.5–18°, the second at 0.9 × the first's efficiency). The level efficiencies are 1,
    0.8 and 1.25; the monitor is 1e5 and the frames are Poisson.
  - **The measure:** the scatter, over replicates, of the whole map's sum and of the fitted factors, against
    what σ and the covariances say.

  | Replicates, design | Whole-map sum: replicate SD | σ old (levels only, linear) | σ, levels as a chain only | σ now | √Σσ² |
  |---|---|---|---|---|---|
  | 30, two scans per level | 1553 | 949 (0.61) | 1242 (0.80) | 1367 (0.88) | 461 (0.30) |
  | 30, one scan per level | 914 | — | 989 (1.08) | 989 (1.08) | 458 |
  | 100, two scans per level | 1543 | not rerun (the 30-replicate mean 949: 0.62) | not rerun | 1367 (0.89) | 461 (0.30) |

  - **The level factors, two scans, 100 replicates:** the replicate variance of ln f is 2.77e-7 (L2) and
    2.16e-7 (L3), against 1.79e-7 and 1.60e-7 now (SD 0.80 and 0.86 of the scatter). The old code reported
    1.02e-7 and 0.67e-7, with zero correlation. The replicate correlation is 0.71, against 0.55 now.
  - **The scan factors, 100 replicates:** replicate SD 4.1e-4, 3.8e-4 and 2.6e-4, against reported 3.5e-4,
    3.8e-4 and 2.8e-4. The first scan join's own `ratio_ml` error is 16 % low, about 2.3 σ at R = 100.
  - **One scan per level:** level variance 7.5e-8 and 8.6e-8 against 1.0e-7 reported; correlation 0.54
    against 0.58.
  - **What is still short:** 11 % in the whole-map SD with two scans (R = 100, the SD known to ±7 %). The
    propagation takes each fit's own error as given. Part of the shortfall is the fits' own errors: the first
    scan join's is 16 % low, likely because rows-summed profiles of two scans differ by more than counting at
    the same 2θ. A second-order term is also left out: the counts a level was fitted with sit in the reference
    of the next level's fit too. Both are left for #263.
- **On NX:** scans 11 + 12 are one scan per level and two levels, so nothing changes (`tests/test_gid_error_parts.py`
  holds). With NX scan 11 split into two scans (frames 0–20 and 15–40; join 0.9587 ± 0.0031):
  - per bin, σ changes by at most 0.04 %;
  - integrated over β, σ grows by 0.5 % (median), at most 3.1 %;
  - the scan part is 0.23 % of I, against 1.9 % for counting.
- **To rerun:** with `_two_scan_levels(seed)` of the test, for 30 or 100 seeds from 1000:
  - compare the SD over seeds of `np.nansum(I)` with the mean of √(Σ counting² + (Σ join)²);
  - compare the covariance over seeds of ln of `info['factors']` with the mean of `info['level_cov']['cov']`.
- **Numbers that changed** (rule 1): the `OUTPUT_DECISIONS` row of 2026-11-29 "GID maps: the scan joins' and
  the level chain's factor errors in σ"; COMPARISONS C86.
