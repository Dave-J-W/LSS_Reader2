# Fit lines' result moves with the CPU's BLAS kernels (#407's three red tests)

- **Date, who:** 2026-12-03, perf session, while answering the owner's "What's next?" (`main`'s CI had been red
  on the same three `test_fluorescence_credible` tests since `b24dee5`).
- **Answer:** the three tests fail on CPUs whose OpenBLAS picks its AVX-512 kernels, and pass with its AVX2
  kernels. The outcome of the fit moves with them: a pull mean of −3.77 against under 0.3.
  - The three tests: `test_the_box_window_reads_a_strong_line_on_a_curved_background_honestly`,
    `test_the_fallback_reads_no_line_as_zero_with_its_sign` and `test_no_fallback_number_with_a_zero_error`.
  - Fit lines can therefore give different numbers on different PCs for such cases. The fit is fragile where
    the last bits of a BLAS call decide its path.
- **How it is known:**
  - Run: a cloud container (Intel Xeon with AVX-512, OpenBLAS 0.3.34 `DYNAMIC_ARCH`, `scipy-openblas`), at
    `009599a`. With the default kernels the three fail with CI's identical value (`3.770345768604256`); with
    `OPENBLAS_CORETYPE=Haswell` all four selected tests pass.
  - Read: both failing CI runners have AVX-512 (AMD EPYC 9V74, Intel Xeon 6975P-C), and the passing and failing
    runs restored the same installed-environment cache, so the packages were the same.
- **Where it goes:** #407 (gidder's, claimed; main man is investigating). What remains is to find the
  computation whose last bits decide the fit, and to make the fit robust to them. A wider tolerance in the
  tests would not do.
- **Numbers that changed:** none.
