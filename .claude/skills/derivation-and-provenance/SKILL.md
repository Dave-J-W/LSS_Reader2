---
name: derivation-and-provenance
description: How LSS_Reader2 records how a result was made (lss_core.prereduce.Provenance, the .provenance.json sidecar, expgui.madewith) and writes its mathematics (lss_core.derivation, #960). Use when adding or changing a reduction, an experiment's formulas, a Provenance field, an export or save path, or a test that ties a formula to its numbers; when a Provenance read back has its values in the wrong fields; when a saved result's sidecar differs from the one written on show; when the push guard refuses a test full of LaTeX; or when several agents write formulas at once.
---

# Provenance and the derivation (what made the numbers, and their mathematics)

The owner, 2027-01-01: "We must make the reduction less black-boxed in all cases", and "Lay the groundwork for
flowcharts and auto-generated latex and other provenance metadata that fully explain the mathematical operations
performed on the data. But leave the GUI for later". Issue #960 is the derivation's plan. Issue #961 is the
black-box audit. Issue #969 lists where the code computes other than its words say.

## The pieces

- **`lss_core.prereduce.Provenance`**: one result's resolved settings (`pre`), its rows (`Factors`: divisor,
  gain, absorbers, n), notes and parts. Also:
  - the flat-field reading;
  - `error_model`, `monitor_rule` and `recipe` ({text, calls}, #967);
  - `left_out` (scan, point, why);
  - a 'background' part with `background_factor` (#968);
  - `results` (what a reduction found and used, such as GID's calibrated distance; version 4, on the branch named below).

  `to_dict()` and `from_dict()` round-trip it, and `save(stem)` writes `<stem>.provenance.json` with the
  derivation inside.
  - **`from_dict` builds the record positionally: add new fields at the END.** A field added in the middle put
    each later value in the wrong field (found merging #967 and #968).
  - Bump `PROVENANCE_VERSION` for a new key, and change `test_provenance`'s version check deliberately.
- **`expgui/madewith.py`** completes a record with how the run was made:
  - `complete(page, prov)` at File › Export…;
  - `complete_saved(model, prov)` at a save;
  - `completed_run(what, run, prov)` for a Dynamics save.

  A model says how its result was made through **`how_made()`**. **Never name it `made_with`:** that is each
  model's (scans, settings key) of the result on show, and it hid the method (saved results silently lost their
  recipe). A page whose exported result is not the model's own overrides `export_made` (`madewith.of_run`
  for the Dynamics pages). `complete` fills only the keys a page's record speaks to; it never borrows another
  page's recipe.
- **`lss_core/derivation.py`**: `derive(prov)` gives a `Derivation` of `Operation`s, each with
  `Math(value, error, symbols, applied, why, by, refs)`.
  - Formulas are registered in `MATH` under (kind, step) for the pre-reduction chains (`lss_core/chains.py`),
    and under (experiment, step) for the experiments' own steps.
  - `DONE` and `PARTLY` list the experiments written; the rest say `TO_COME`.
  - `Context` carries the recipe's calls, the background part, the error terms, the rows left out and the
    monitor rule. **It is built positionally in `own_context`:** keep its field order and that call in step.
  - Renderers: text, LaTeX (`tex()` maps the Unicode the words use; anything unmapped prints "?"), Mermaid and
    Graphviz. On the command line: `python -m lss_core.derivation X.provenance.json --latex out.tex`.

## Adding an experiment's formulas

1. **Read the code that does each step and write what it computes, not what it should compute.** Where the two
   differ, write the code's, and list the difference in the note and on issue #969; do not fix it there.
2. **A fit is written as what it minimises,** with its weights, and how its errors follow from the covariance.
   Say whether a misfit scaling (√χ²/ν) is applied. The owner ruled them out; issue #799 holds those left.
3. **Tie each formula to the numbers in a test,** as I60–I85 do: recompute a value from the formula's
   ingredients and compare.
   - Exact identities: 1e-12.
   - Anything through least squares, a fit or a difference of nearly equal numbers: about 100× what you measure
     here, with the reason in the test. CI's BLAS rounds differently: σ_D of GID's distance agreed to 5e-13 here
     and 5e-11 on CI.
   - Each identity that holds goes in the invariants table of `docs/physics_notes.md`.
4. **`Math.refs`:** only sources you are sure of. Prefer those already in the repository (Als-Nielsen and
   McMorrow; Bevington and Robinson; Cowan; Cash; Rousseeuw and Leroy). Never a DOI or URL not already seen in
   the repository.
5. **Write LaTeX in code and tests as raw strings with single backslashes.** The push guard reads two macros
   written with doubled backslashes in an ordinary string as a network-share path. It checks every file version
   in the unpushed commits, so a later fix commit is not enough: amend, or `git reset --soft <base>` and commit
   again. Check before each commit: `python3 .githooks/push_guard.py --check lss_core/derivation.py tests/test_derivation.py`.
6. **Run the tests that scan the sources for rules,** besides `tests/test_derivation.py`:
   - `tests/test_detector_sizes.py`: the pixel size 0.172 is written only in `lss_core/images.py`; use `images.PIXEL_MM`;
   - `tests/test_expgui_short_titles.py`, `tests/test_fluorescence_recommended.py`, `tests/test_packaging.py`,
     `tests/test_reader_package.py`.
7. **Records:** a `docs/MANUAL_NOTES.md` section (the sidecar's derivation changes), `docs/SCRIPTING.md`, one note
   in `docs/notes/`, and `card: none — …` in the pull request.

## Several agents at once

- **Give each agent its own range of invariant numbers.** They all edit `DONE`, the registry, the reduction maps,
  `tests/test_derivation.py`, the invariants table and MANUAL_NOTES. Resolve by keeping both sides in a fixed order.
- **Check the "still to come" tests after a merge:** each agent pointed its test at another's experiment.
- **Review each agent's commits before they go up:** the base, the attribution lines, the files, no private paths,
  no invented links, and the share pattern in every file version.
- **Push an agent's committed work before the container goes.** A worktree under `.claude/worktrees/` does not
  outlive the session.
- **An agent stopped by the usage limit keeps its work:** resume it with a message, not a new agent.
- **What this cost** (the owner asked which agent types were used, 2027-01-01):
  - 21 launches, read from the session's transcript:
    - 18 `general-purpose`, all in the background: 14 in a `worktree` (the ones that wrote code), and 4
      read-only audits and surveys without one;
    - 3 `web-fetch`, in the foreground, to read web pages for the dead-time brief of 2026-12-17.
  - None set `model`, so every one ran on the session's own model.
  - A code-writing agent cost about 0.4–0.6 million tokens: the formula waves about 0.58–0.59 M each, the
    provenance batches 0.41–0.47 M.
  - Plan the number of agents against the usage left. Four agents at once hit the 5-hour limit twice in one
    day.
  - **The owner's answer** (2027-01-01): the session's own model at max effort was not worth it for every task.
    Launch with `model: "opus"` (Opus 5.6) and `effort: "high"` (AGENTS.md, "Sessions and coordination").
    Opus 5.6 and 5.5 cost the same per token (the `claude-api` skill's price table of 2026-12-10), so what this
    saves is the effort: a lower one thinks less and makes fewer tool calls.

## Where it stands (2027-01-01)

- **Written and merged:** the pre-reduction chains; line cuts, GIXOS, GISAXS, Reflectivity (#970); EXAFS and
  Fluorescence (#971); GID (#972).
- **On `claude/perf-progress-threads-2`, unreviewed and not yet a pull request:**
  - GID's distance in `Provenance.results` (version 4);
  - Alignment's formulas;
  - the Dynamics and burn tests' formulas.
- **Still "formula to come":** the timeline.
- `docs/HANDOFF_perf.md` has the to-dos.
