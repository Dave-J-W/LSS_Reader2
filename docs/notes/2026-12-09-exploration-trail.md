# Keeping fast exploration on track: step cards drawn as a flowchart; the reduction drawn from a traced run

- **Date, who:** 2026-12-09, perf session (asked by the owner)
- **The question:**
  - The owner fears that a session will go the way of fitbench: false moves that waste work, and obvious baby
    steps towards a goal overlooked.
  - The owner pictures a decision flowchart for the development, with figures at each step, and later one for
    the reduction pipeline. They had suggested well-commented code, turned into a flowchart by scripts.
  - "But what about when things are moving fast and gidder is just dumping figures and musing, changing code,
    running small studies, figuring something out, repeat?"
- **The answer (a proposal; nothing is built yet):**
  - **Keep the fast loop, but have each turn of it leave one step card:** one file per step, as with these
    notes, about eight lines, written at the moment of the decision. It holds:
    - the question;
    - the smallest real check that could answer it;
    - the data: real, or synthetic with the reason real data cannot answer;
    - the figures;
    - what was found;
    - the decision: next, drop, adopt with its commit, or ask the owner;
    - the step it came from.

    A script draws the cards as a flowchart with each figure at its node, and the Studies window shows it. A
    trail on private data stays in LSS_Reader2-private.
  - **Three checks on the cards, the ones fitbench lacked:**
    - **Real first:** a trail's first card is one real case, fitted and plotted with its residuals.
    - **Forks go to the owner:** a card that starts machinery (a grid, a benchmark, a synthetic known-truth
      study) names the real card that showed the simple way failing. Its link goes on the task's issue before
      the work starts.
    - **Nothing loose:** figures on no card, and cards with no decision, are listed.
  - **The reduction's flowchart, generated from a run rather than from comments, so that it cannot drift:**
    - Every saved result already carries its recipe, the one-line `lss_core` call that made it
      (`lss_core/live.py`).
    - A trace mode inside the core would record each named step's intermediate result and its docstring's
      one-line reason.
    - Running a recipe on NX, or on private data, then draws one figure per step.

    This is paused rule 13 made mechanical, and the figures double as a check of the reduction. It is best done
    after the methods settle, one flow at a time, reflectivity first.
  - **A trail's "adopt" cards are the steps that the reduction's flowchart later shows,** with their evidence.
- **How it is known:** reading only: fitbench's history, this repository's notes and recipes, and gidder's EXAFS
  study.
- **Numbers that changed:** none.
