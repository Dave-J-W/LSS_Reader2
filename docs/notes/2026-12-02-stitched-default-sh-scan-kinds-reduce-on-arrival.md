# Stitched export is the default; only a2scan sh+oh is an sh scan; reductions run on arrival and are saved

- **Date, who:** 2026-12-02, questor. Asked of the owner for #379, #381 and #368 (questions G1 and G4 of
  `docs/gui/experiment_layout.md` section 8).
- **Answer (owner):**
  - **#379, Ref Patch export:** **yes, the stitched export is the default** (fit all join factors, then merge
    measured points), for the data file and the sidecar. The averaged chain stays as an option and in the `_legacy`
    files. This is a deliberate change of the exported curve (measured points instead of interpolated averages).
  - **#381, what counts as an sh scan:** **only an `a2scan` of `sh` and `oh`.** A range `ascan` of `oh` alone or of
    `ih` is an ordinary alignment scan. (Single-motor `ascan sh` keeps its existing height-scan handling.) This closes
    the open item of `2026-12-02-sh-scan-category-and-attachment.md`.
  - **G4, reduce on arrival:** **all five pipelines run on arrival by default, and the results are saved
    automatically** to the Compare history, as reductions are today.
  - **G1, design A or B:** **no preference.** Still open; both prototypes stay.
- **Not asked yet:** G2, G3, G5, G6 (experiment layout) and the leftovers of #142 (legacy patch Σ, the legacy export's
  default and file names, what the workbook stores for a reflectivity, the foil prior, B3's "factor of 10").
- **How it is known:** the owner's answers only.
- **Numbers that changed** (rule 1): none yet. #379's change to the default export will need an `OUTPUT_DECISIONS` row
  when it lands.
