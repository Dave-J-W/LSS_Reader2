# Single-spectrum line fit: the width is fixed at the detector's stated resolution by default

- **Date, who:** 2026-12-01, questor. Asked of the owner for #308 (item 2, #272, #273).
- **Answer:** Yes: for a **single spectrum** the Fit lines default fixes the line width at the detector's stated resolution (fitbench phases 3 and 4: it helped on 84 of 96 real-blank conditions and never hindered). The **series** default (width from the sum) is unchanged. The free-width fit stays selectable.
- **How it is known:** the owner's answer; the 84-of-96 figure is the fitbench report's, not rerun here.
- **Numbers that changed:** a change of a default that changes output numbers when built: it needs its OUTPUT_DECISIONS row with before and after values (AGENTS.md rules 1 and 11; rule 12 is paused).
