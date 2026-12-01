# The burn figures differ on GitHub's runner because of the runner, not the code

- **Date, who:** 2026-12-01, main man (#309, the release suite; the owner: "make the committed figures on GitHub's
  runner ... check the runner explicitly").
- **Answer:**
  - **The difference:** the release test `test_a_figure_tool_reproduces_its_committed_figures[burn_figures]` finds
    the four burn figures 5.3–6.1 % of pixels away from the committed ones on GitHub's runner (rows 15–752: the
    whole plot area).
  - **The runner check:** the audit, run on the runner by the workflow "figures on the runner" (run 46657683719,
    on 931e16c), ran the products' own commit there too. The old code draws on the runner what today's code draws
    there: **environment 4**. The code did not change the figures.
  - **The cause is not found.** In this container the figures come out byte for byte the same under each of these:
    - CI's numpy 2.5.5 instead of 2.5.3;
    - CI's Pillow 13.0.0 instead of 12.3.0;
    - the Haswell and Zen OpenBLAS kernels, and a single BLAS thread;
    - numpy's AVX-512 paths turned off;
    - another timezone.

    Both machines draw with matplotlib 3.11.2's bundled DejaVu Sans. What remains different is the machine: an AMD
    EPYC 7763 without AVX-512 on the runner, an Intel Xeon with it here, and other system libraries.
  - **The three tables also differ on the runner** (`estimators.csv`, `values_14.csv`, `values_15.csv`; the release
    test compares only the images). They change in the last digits here too under another BLAS kernel.
- **How it is known:**
  - run: the workflow's log (the audit table and `runner.txt`);
  - runs in this container: `tests/tools/burn_figures.py` under each setting above, compared with `cmp`.
- **Numbers that changed:** none. The runner's figures replace the committed PNGs through the workflow itself
  (owner, 2026-12-01: "let the workflow open the PR with the figures"; this session's network refuses the
  artifact host): it commits the images the audit calls 'environment' on `claude/figures-on-runner` and
  opens a pull request. The tables stay as committed.
