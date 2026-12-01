# GID joins: every scan and level fitted at once (an option), and what it shows on NX 11 + 12

- **Date, who:** 2026-12-01, main man (#263: why the GID join factors' own errors run ~15 % low).
- **Answer:**
  - **The option:** `GIDParams(join_method='joint')`, or `pinhole.join_levels(..., method='joint')`. It refits
    every (level, scan) unit's scale at once on the map's (2θ, β) cells (`pinhole.joint_scales`), one multinomial
    likelihood: in a cell the counts split among the units that see it in proportion to W·e^ψ. Cov(ψ) comes from
    its information matrix, so counts shared by several joins are counted once. The chain stays the default;
    making the joint fit the default is the owner's decision (questor, #308).
  - **On the known truth** (three levels × two scans, intensity rising 10 % per degree of β), the chain's scan
    joins read **+0.74, +0.87, +0.92 %** high, 20–24σ. A scan join fits rows-summed 2θ profiles, so two scans
    that see a 2θ bin over different rows compare different averages of a β-dependent intensity. The joint fit
    misses by 0.01–0.05 %, and its errors match the scatter (pull SD 0.95–1.15 per unit).
  - **Its small bias is deterministic:** at monitor 1e8 it is +0.025, +0.055, +0.008, +0.038, −0.011 %, the same
    as the replicates' means. The cause is the peak's slope inside a 2θ bin, which the units see at different
    places (χ²/dof by 2θ bin 1.46 at monitor 1e5, 676 at 1e8).
  - **On NX 11 + 12** (two levels, one scan each), the joint fit reads **1.057 ± 0.012** where the chain reads
    1.088 ± 0.014 (response 'fit', the default). The two levels' ratio is not constant along 2θ: per 2θ bin the
    upper level reads 0.67–1.23 of the fit, so no single factor describes the overlap. Per cell the χ² is near 1,
    because a cell holds a few counts; summed per 2θ bin it is 3.9 per dof. The chain weights each cell alike,
    the joint fit weights by counts, and most counts sit at high 2θ, where the ratio is lowest.
  - **The response model moves the NX factor more than the method does:**

    | response | chain | joint | χ²/dof by 2θ bin (joint) |
    |---|---|---|---|
    | none | 1.236 | 1.228 | 18.7 |
    | fit (default) | 1.088 | 1.057 | 3.9 |
    | physical | 1.127 | 1.116 | 2.2 |
    | physical+fit | 1.244 | 1.215 | 1.9 |

    The stated errors, 1.2–1.6 %, hold neither spread; C26 already lists the chain's column.
  - **So for #263:**
    - on the synthetic data the chain's errors fall short by about 15 %, and the joint fit's by about 8 % (within
      R = 30's ±6 % pooled);
    - on real data the larger term is the model, a level ratio that drifts along 2θ, which no fit error
      contains. `info['joint']['chi2_2theta_dof']` now reports it.
- **How it is known:**
  - tests in `tests/test_gid_joint_join.py`: the truth, the parts, the log, one level, an unlinked level, NX as
    coded, and 12 replicates (slow);
  - runs in the session: 30 replicates (seeds 1000–1029) and 12 (seeds 1100–1111) of
    `test_gid_factor_errors._two_scan_levels` with both methods, one at monitor 1e8, and NX 11 + 12 under four
    responses. To rerun, loop `join_levels(infos, method=...)` over the seeds as the slow test does.
- **Numbers that changed:** none. The default (chain) is unchanged; `level_map`'s `scan_chain` also keeps each
  scan's counts. COMPARISONS C88.
