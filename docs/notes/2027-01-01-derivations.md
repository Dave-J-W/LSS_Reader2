# How a result was made: derivations (2027-01-01, #960)

## The owner's request

On "How this was made…", proposed by the provenance audit of the same day (#961): "How it was made sounds great. Lay the
groundwork for flowcharts and auto-generated latex and other provenance metadata that fully explain the mathematical
operations performed on the data. But leave the GUI for later, it will need brainstorming."

## What was built

- **`lss_core/derivation.py`.** A result's `Derivation` is its `Operation`s in order. Each one is built from the
  result's `Provenance` and the chains of `lss_core.chains`, and has:
  - the chain step and the function that does it;
  - its `Math`: the value's equation and σ's propagation (LaTeX), the symbols, whether it applied and why, and who
    did it (camserver upstream, or the reader);
  - the settings that chose it and the values it used.

  An experiment that leaves its chain early, such as Reflectivity after "Monitor error model" or GID after "Gain",
  has its chain stopped there and its own steps after it.
- **`MATH`** holds the mathematics of all 25 pre-reduction steps (Pilatus frames 11, Vortex spectra 9, SPEC
  columns 5), one function per step, each choosing its variant from the resolved settings.
- **Renderers:** `to_latex()` (a document or a fragment; Unicode in the chains' words set in math mode), `mermaid()`
  and `dot()` (flow charts: a step that did not apply is dashed, with why), `to_dict()`/`from_dict()` and `text()`.
  `python -m lss_core.derivation` renders a sidecar.
- **`Provenance`** (version 2) records what a derivation needs and version 1 lacked:
  - `flat_field_reading`, as resolved when the result was made. A flat field of None follows the old GUI's global,
    which the record did not say (#961's first finding; a cut of NX scan 6 moves by up to 3.2 % per point between
    the readings, measured);
  - `errors`, the model's name;
  - `save()` writes the derivation into the sidecar.

## How it is checked

- **Every step of every chain has its mathematics, and nothing else does** (`tests/test_derivation.py`, as
  `tests/test_chains.py` keeps the chains and the code together).
- **The mathematics is the code's (invariant I60).** GISAXS's frame of one point of NX scan 6 has its absorbers at
  41 units, A(n) = 6.3e6. Its value times the n the "Normalise the frame" step writes, M / (A(n) g), is the
  frame's counts as read from its file, pixel by pixel, to 1e-12. This holds under Monc, Monp, the counting time,
  nothing, the absorbers kept in, the gain off, and per photon with and without the dark rate (measured).
- **The settings choose the formulas,** the chain stops where its experiment leaves it, JSON round-trips, the flow
  charts dash what did not apply, and the LaTeX compiles with every chain's words (where pdflatex is installed).

## What is left (#960 item 5, and the audit)

- **Each experiment's own steps** (the cut, GIXOS, GISAXS, Reflectivity's boxes and patch, GID's map and distance,
  Fluorescence, EXAFS, XFNTR, the burns) get their formulas one at a time, each with a test tying them to its
  numbers. Until then they say "formula to come".
- **The provenance still lacks the background subtracted and the frames left out** (#961, provenance audit rows 4
  and 9), so a derivation cannot yet show them. Reflectivity's record has no error-model name.
- **The pre-reduction formulas are written from the chains' words and the code.** A read-only extraction of the
  exact formulas from the code (camserver's step, the pixel errors) is being used to refine them.
