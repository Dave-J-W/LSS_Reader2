# What "support" means in the Compare models tab, and why fits that look alike get 0 % and 100 %

- **Date, who:** 2026-11-29, the owner asked GUI manager: "What does 'support' mean in the legend? The position fits
  all look pretty good, but the percentage in legend is indicating what?"
- **Answer:**
  - **Support is each model's Akaike weight,** its share of the evidence among the models fitted, adding to 100 %
    per quantity: wᵢ = exp(−Δᵢ/2) / Σⱼ exp(−Δⱼ/2), with Δᵢ the model's AICc above the best one's. AICc is
    χ² + 2k + 2k(k+1)/(n − k − 1), for k parameters and n points.
  - **It compares models; it does not grade a fit.** It says how strongly the data prefer one model over the
    others, after a penalty for extra parameters. It does not say whether any model is good. That is χ²/dof, and
    the residuals.
  - **Why NX 15's position gives 0 % and 100 %:** the position's error bars are tiny (about 10⁻⁵ Å⁻¹). So
    deviations too small to see on the data plot are still a few σ. Linear and exponential leave a 2–3 σ wave in
    their residuals (χ²/dof 4.2–4.3), against 1.0 for the double exponential. On 21 points that is χ² 79.5
    (linear) against 17.0. Even after the penalty for the double exponential's two extra parameters, Δ AICc = 56.7,
    and exp(−56.7/2) ≈ 5 × 10⁻¹³ (exponential: Δ 58.3, 2 × 10⁻¹³). All the weight goes to the double exponential.
    (Its change time is suspect for another reason, flagged on #219.)
  - **Whether the choice matters** is the separate question the tab's summary line answers: how far apart the
    plausible models' change times are.
  - The tab's legend now reads "model: share of evidence"; the summary line explains it; a legend under the
    residual panels gives each model's line and the ±1 σ band.
- **References:** C. M. Hurvich and C.-L. Tsai, "Regression and time series model selection in small samples",
  Biometrika 76, 297 (1989), doi:10.1093/biomet/76.2.297 (AICc). K. P. Burnham and D. R. Anderson, *Model Selection
  and Multimodel Inference*, 2nd ed., Springer (2002), §2.9 (Akaike weights). E.-J. Wagenmakers and S. Farrell, "AIC
  model selection using Akaike weights", Psychon. Bull. Rev. 11, 192 (2004), doi:10.3758/BF03206482.
- **How it is known:** reading `lss_core/trends.py` (the criterion and weights); the NX 15 numbers by run
  (`Experiment.burn(15).trends['centre']`, ĉ = 1).
- **Numbers that changed:** none.
