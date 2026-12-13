# Fitcore syncs whenever a fitbench change is ready (#486 scrapped)

- **Date:** 2026-12-13
- **How known:** the owner's words, in chat to main man.

## Question

#486 (2026-12-06, closed) held that xrf-fitbench's `fitcore/` was copied into the reader's `lss_core/fitcore/`
only at a release, or for a defect a user sees, so that the recommender's rule table stayed frozen between
releases. The owner had just approved an early sync of the line-model ladder (#632) "for my testing", an exception
to that rule, as #572's seven-element fit had been.

## Answer

The owner: "Scrap 486, we don't need that rule."

## What changes

- A fitcore sync (`tests/tools/sync_fitcore.py`) may come whenever a fitbench change is ready, not only at a
  release. AGENTS.md's `lss_core/fitcore/` row says so.
- What stays: fitcore is still edited only in xrf-fitbench (`tests/test_fitcore_pin.py`). A sync that changes
  output numbers still brings its `docs/OUTPUT_DECISIONS.md` row and its test on real data (rule 16).
- The Preferences tooltip of "Choose the fit method from the conditions" no longer calls the rule table frozen.
- Older notes and decision rows that cite #486 are history and stay as written.
