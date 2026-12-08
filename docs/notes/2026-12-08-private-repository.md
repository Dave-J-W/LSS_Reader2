# The private repository for studies on private data, and Tools > Studies…

- **Date, who:** 2026-12-08, the perf session (cloud), at the owner's word: "Let's work through all your
  suggestions in order, but start with the private repo, since it is elegant and fast. Can we also have a reader
  auxiliary module that shows some study results and figures if one has downloaded the private repo". The
  proposal it follows: `2026-12-08-private-studies-layout.md`. Task: #510.
- **Answer, what is true now:**
  - `Dave-J-W/LSS_Reader2-private` exists: private, with issues off, since tasks stay in this repository. Its
    `README.md` gives the layout and a study's header (`status: private | candidate | released | never`); its
    `RELEASE.md` gives the owner's two tests and the steps of a release tranche.
  - Studies made from private data go there (`docs/PRIVACY.md`, "The private repository"). Only a release
    tranche brings anything from it here.
  - Tools > Studies… (`lss_toolbox/studies.py`, `studyview.py`) shows `docs/studies` and a clone's studies. A clone
    is found through `$LSS_PRIVATE_STUDIES`, a folder chosen in the window (preference `private_studies_dir`), or
    by its name beside this checkout or in the usual clone places under the home folder.
- **How it is known:**
  - run: the private repository's guard refused a TIFF, a SPEC file, an MCA file and a 51 MB file, and passed a
    summary; its CI ran the guard green on the first commit (6e9194db);
  - test: `tests/test_studies.py`;
  - run: the window was drawn offscreen with a demo layout.
- **Numbers that changed:** none.
