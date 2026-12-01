# Feldman and Cousins's unified confidence intervals, as reusable code

- **Date, who:** 2026-12-01, main man. The owner sent the paper (arXiv:physics/9711021v2) and asked for "most
  of it" as reusable code, after #261 needed a 95 % upper limit near zero.
- **Answer:** `lss_core/confidence.py` follows G. J. Feldman and R. D. Cousins,
  [Phys. Rev. D 57, 3873 (1998)](https://doi.org/10.1103/PhysRevD.57.3873), section by section:
  - **§IV B, a Gaussian with the mean ≥ 0:** `gaussian_acceptance`, `gaussian_interval` and `gaussian_intervals`
    (Eqs. 4.2–4.4), with the goodness-of-fit analogue of §IV C;
  - **§IV A and §VI, a Poisson signal on a known background:** Table I's ranking, the belt on the paper's µ
    grid, the sensitivity, and both of the paper's "mild pathologies": a set of µ that is not simply connected,
    and µ2 forced non-increasing in b;
  - **§III, the standard and flip-flop intervals:** for comparison;
  - **§V, the general construction:** −2 ln R in its Gaussian and Poisson forms (Eqs. 5.5 and 5.6), and a Monte
    Carlo Neyman construction for any model with physical bounds (Eqs. 5.4–5.7);
  - **left out:** only the neutrino-oscillation toy model of §V.
- **Reading the paper's tables** (`tests/reference/feldman_cousins/`, transcribed from the PDF):
  - **Table X:** all 248 cells equal after rounding to 0.01.
  - **Table I:** every column equal.
  - **Tables II–IX:** of the 1680 intervals, every lower end and 1645 upper ends are equal. 35 upper limits are
    0.01 below the table's, never above.
  - **Where the 35 sit:** all where µ2 jumps with b (the second pathology), and none goes away with a longer or
    finer search of b. The paper's search (0.001 steps over [0, 25] "with some additional searching") left them
    slightly longer than the least non-increasing µ2(b) computed here. Lengthening only adds coverage, so both
    are valid intervals.
  - **The printed ends** are the belt's edges between the 0.005 grid points, not the grid points: 3.8231
    prints 3.82 and 11.3187 prints 11.32, so the code bisects each edge.
- **Coverage, measured:**
  - **Gaussian:** within ±0.003 of 95 % at every µ tried;
  - **Poisson:** ≥ 90 % at every µ for b = 3, the worst near 90 %;
  - **flip-flopping:** 85 % at µ = 2, as the paper's Fig. 4 says;
  - **the Monte Carlo construction** reproduces Table X to the grid's 0.05.
- **How it is known:** tests `tests/test_confidence.py`, quick (Table X, Table I, a spread of Tables II–IX, the
  text's statements, coverage) and slow (all of Tables II–IX); the full comparison was also run in the session.
  Invariant I46 in `docs/physics_notes.md`.
- **Numbers that changed:** none; nothing in the reader uses it yet. #261's upper limit will. That limit's
  coverage problem on 6.1 keV blanks is the line model's, not the construction's (#261, 2026-12-01).
