# The owner's answers on the absorber factor (after the audit)

- **Date, who:** 2026-11-29, the owner's answers to main man, after
  `docs/notes/2026-11-29-absorber-estimates-audit.md`.
- **Answers:**
  1. **GID Patch** (it applies no absorber factor):
     - "I'm interested in the photons out per photons in option, and the apply A(n) per frame option you
       recommend, so build both and make accessible in gui, but for now only warn on mixed settings."
     - So both options get built, a per-photon normalisation and A(n) per frame, and reached from the window.
     - The default stays per monitor, with a warning when a map mixes absorber settings.
  2. **Script defaults:** "Yes, follow the energy". `exp.cut` and `exp.fluorescence` take each scan's factor
     from its energy, as the window does (`OUTPUT_DECISIONS`, 2026-11-29).
  3. **Other energies:** "Yes, ask for joins at another energy". A data-session task fits the foils away from
     10 keV, to tell thickness from impurity (P28).
- **How it is known:** the owner's words (AskUserQuestion, 2026-11-29).
- **Numbers that changed:** scripts' absorber factor (2.); GID only by option (1.).
