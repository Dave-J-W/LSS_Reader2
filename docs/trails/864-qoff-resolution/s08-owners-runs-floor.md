---
after: s07
date: 2026-12-22
who: perf session
question: With the floor (a width read below 1e-4 left out of the run's median), are the owner's runs' medians all in the beamline's range, with the studies' spread between a run's edges?
baby step: The same private test on the PC runner at 73cf765 (the floor in), the same 24 runs.
data: real
figures:
found: 760 edges as before: 214 read a width, 217 read none, 8 read below the floor, 320 have no frames on the PC, 1 could not be fitted. The run s07 found at 5.0e-5 now has fewer than 4 widths, so no median. The 8 runs with 4 widths or more, all at 10 keV: medians 3.64 to 5.70e-4, 4.58e-4 at the median (quartiles 4.45 to 4.91e-4), an angle spread of 45 urad (44 to 48), against the studies' run medians of 2.8 to 5.4e-4 and their 37 urad. The spread between a run's edges, (Q3 - Q1)/median, is 0.11 at the median (quartiles 0.09 to 0.39): the studies' about ±15 %. The per-edge test gives the same numbers as at 10df4b3 (card s04).
decision: adopt 73cf7657 (the floor) with the run's median
fork: no
---
private: 2 passed on 73cf765 (the PC runner, run 50976196335 of LSS_Reader2-private's real-data workflow). Derived
numbers only, from the tests' own summaries: no file, scan or date (docs/PRIVACY.md). No figure: the runner returns
numbers only.

The medians sit a little above the studies' (4.58 against 3.8 × 10⁻⁴ at the median) because this set holds every run,
older and released ones included, where the studies kept the 0.04 mm edges of the main runs; card s04 found the same
over single edges (4.44 × 10⁻⁴).
