# Burn trends: make the models easy to compare, rather than a choice to stress over

- **Date, who:** 2026-11-29, the owner to GUI manager, on #219's window part ("let the user decide which is
  correct", 2026-11-28): "Make it easy to compare fit models rather than stressing about which to trust."
- **What was built:** a **Compare models** tab in the burn dialog (`burncompare.py`), and in the core
  `lss_core.trends.model_rows`, `agreement` and `agreement_text`.
  - Every model of every quantity side by side: the curves in one style per model, their residuals in units of
    the errors, and a table with support (Akaike weight), χ²/dof, the change time each model gives, its
    parameters and notes.
  - One line per quantity: how far apart the plausible models' change times are (support ≥ 5 %, τ not at its
    noise-sized bound). When they agree, the choice hardly matters.
  - The best-supported model stays the default. A double-click uses another for that quantity's limit, and the
    recipe keeps it (`choose={...}`); nothing has to be chosen.
- **On NX:**
  - Burn 15's intensity and width: the plausible models agree within ×1.1 (58–62 s and 36–39 s).
  - Burn 14's intensity: a constant is plausible, so the plausible models run from 6.5 s to never.
  - Burn 15's position: the double exponential takes all the support. The other models leave a wave in their
    residuals.
- **Assumption:** "plausible" is 5 % Akaike support (`trends.PLAUSIBLE`).
- **How it is known:** the owner's words; the numbers by run and test (`tests/test_burn_compare.py`).
- **Numbers that changed:** none (a display of the existing fits; the Trends tab draws a chosen model thick).
