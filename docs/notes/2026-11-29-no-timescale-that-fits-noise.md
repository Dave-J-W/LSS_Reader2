# Dynamic data: no default timescale that fits the noise, and the user picks the fit

- **Date, who:** 2026-11-29, main man (#219), from the owner's words of 2026-11-28: "In any case reader should
  display multiple fits of dynamic data and let the user decide which is correct. And clearly default fits should
  not be allowed timescales that overfit noise."
- **Answer, as built in the core (`lss_core.trends`):**
  - **The bound:** an exponential's or double exponential's time constant must span at least 3 point spacings
    (`MIN_TAU_FRAMES`). Both the trial grid and the refinement respect it.
  - **Fits at the bound:** a fit pressed against it wants a faster, noise-sized component. It is kept and drawn,
    but it is not the best model, the model for the scatter, or the model behind the change time.
  - **The user's model:** every model's fit stays available, and `choose(model)` takes the change time from the
    one the user picks (`Experiment.burn(choose={...})` in recipes). The dialog's choice is GUI manager's part of
    #219.
  - **On NX:** only burn 15 under the separated reading moves. Its limit goes 0.8 s → 39.1 s; it no longer rests
    on one high first frame. Every other NX number and every verdict stays the same.
- **How it is known:** test (`tests/test_trends_timescale.py`: on synthetic burns with one high first frame, the
  default never rests a 5 % change on that frame; the user's choice; NX 15) and run (C74).
- **Numbers that changed:** NX 15 separated's limit (OUTPUT_DECISIONS, 2026-11-29). The interim rule that takes the
  limit from the stretched reading (`burn.LIMIT_FROM`) is now for the owner to review: separated gives 39 s,
  stretched 56 s.
