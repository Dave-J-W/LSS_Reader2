# The interleaved example run stays private in any form; an MCA block's #D is written after counting

- **Date, who:** 2026-11-28, GUI manager, asked of the owner while building #206 (F115) and hand-off 11.
- **Answers:**
  1. **The example run:** "Nothing back; synthetic only". GID guy had withdrawn #207 at the owner's request
     ("the example run's details stay private, in any form"), and the owner confirmed it. Hand-off 11 now
     describes a private tool. Its runner `tests/tools/dynamics_survey.py` writes nothing publishable about
     private files. The local-data lane gives #206 a synthetic run in the real file format, with different
     dynamics, elements and GID peaks, instead.
  2. **An MCA block's `#D`** (`getandsave_mca`, per-point files) is written **after counting, when the spectrum
     is saved**. `lss_core.dynamics` takes a spectrum's middle as `#D` − half its real time. This had been an
     open assumption; it is now the owner's rule (OUTPUT_DECISIONS).
- **How it is known:** the owner's answers.
- **Numbers that changed:** none (the code already assumed it).
