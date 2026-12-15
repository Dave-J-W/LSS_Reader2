# Neither the MCA file's #Energy nor the SPEC #W is always the beam energy; the scatter peak tells

- **Date, who:** 2026-12-15, gidder (found while doing #658, the task on older MCA formats the reader misread)
- **Answer:** the two places a file records the beam energy fail in opposite cases.
  - In an energy scan (`escan`, `ascan en`) the MCA `#Energy` follows the beam point by point, and the scan's `#W`
    is the energy before the scan moved it (the start, or the previous position).
  - In some scans at one energy the MCA file writes a stale `#Energy`: the same wrong value at every point (a
    default, or the energy of an earlier set-up), while `#W` is right.
  - So the reader takes the `#Energy`, as before, except where it is constant over its scan, disagrees with `#W` by
    more than 0.05 keV, and the spectrum's scatter (elastic) peak is seen at `#W`'s energy and not higher, at the
    `#Energy`'s (`lss_core.fitlines.beam_of`, `scatter_seen`). The scatter peak is the highest-energy peak the beam
    makes, so the band just above a true beam energy is nearly empty.
- **How it is known:** run, on local copies of older MCA files with their SPEC files (private), where the two
  disagree: 34 energy-scan files (1430 spectra) keep their moving `#Energy`; 9 files of scans at one energy (125
  spectra) take `#W`'s energy, their scatter peak there; 4 files (10 spectra, no beam on them) keep the `#Energy`,
  as nothing can be checked. Tests: `tests/test_beam_check.py` (synthetic), `tests/test_private_mca_formats.py`
  (10 real files).
- **Numbers that changed** (rule 1): the beam of files with a stale `#Energy` only; the `OUTPUT_DECISIONS` row
  of 2026-12-15 on the beam energy (#658 part 3).
