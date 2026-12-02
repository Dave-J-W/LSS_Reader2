# sh scans: they belong to the series after them, and they get a category of their own

- **Date, who:** 2026-12-02, questor. Asked of the owner for #381 (an sh scan before a series is not listed as an
  alignment scan).
- **Answer (owner):**
  - **Attachment:** an sh scan belongs to **the series after it**. "Generally we do an sh scan and then an experiment
    right after." Occasionally a macro **intersperses an sh scan between other scans** in a long experiment; there it
    stays inside that series, as the reader already does (`'align'` aux scan).
  - **A category of its own:** "I do want there to be an sh-scan category, since they are so frequent." So the sh scan
    is not just a generic alignment scan: it gets its own role or kind, apart from other alignment scans
    (`ih`, `chi`, `th`).
  - The owner had already said that an `a2scan` of `sh` and `oh` is "most certainly" an sh scan (2026-12-02, in the
    report that opened #381).
- **Not answered, still open:** whether a range `ascan` of `oh` alone, or of `ih`, also counts as an sh scan
  (single-motor `ascan sh` is already treated as a height scan by `peaks.is_height_scan` and the timeline).
- **How it is known:** the owner's answer only; the current behaviour (an sh scan is attached only while a series is
  open) was read in `lss_core/series.py` and checked on invented scans, see #381.
- **Numbers that changed:** none (grouping and labels only).
