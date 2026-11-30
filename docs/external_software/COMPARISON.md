# Other reflectometry and scattering software, compared with the reader

**Status: preliminary, first pass, 2026-11-30.** Nothing was installed or run in the first pass; the rows tagged [C] or [X] were checked later the same day (#277, #280). Facts come from search
results (abstracts, documentation pages, project sites) read once, from this repository, or from memory; each
claim says which. Committed to the repository on 2026-11-30 at the owner's request; the live task list is the GitHub issues named in `TODO_DRAFT.md`.

## How to read the evidence tags

| Tag | Meaning |
|---|---|
| **[S]** | Seen in a search result or page summary on the date in the last column of the tool's card; the link is given. An abstract or documentation page, not the full text. |
| **[R]** | Read in this repository (file named). |
| **[M]** | From the author's memory, not checked. Treat as a lead to verify, not a fact. |
| **[?]** | Unknown; a question to answer before relying on the row. |
| **[C]** | Read in the tool's own source code (package and version named), not run (added 2026-11-30, #277, #280). |
| **[X]** | Installed and run on files the reader wrote (versions named; added 2026-11-30, #280). |

## 1. The list, and what each is for

From the owner's software menu (screenshot, 2026-11-30), plus **reductus**, which the owner asked to add.
"Reduces" means turns raw detector data into R(Q) or I(Q) with uncertainties; "fits" means refines a model of
the sample against reduced data; the reader (this project) reduces and is **not** a fitting program
(`AGENTS.md`, [R]).

| Tool | Reduces | Fits | Mainly for | Comparable to the reader how? | Priority to study |
|---|---|---|---|---|---|
| **reductus** (NIST) | yes | no | Neutron reflectometry reduction at NCNR, in a browser | The closest relative: a reduction pipeline with uncertainty propagation | **High** |
| **Mantid** | yes | (some) | Neutron data reduction framework; reflectometry algorithms | Reduction methods (summation, normalisation) to compare; NeXus/HDF5 handling | Medium |
| **Refl1D** (NIST/ISIS/ORNL) | no | yes | Layer-model fitting of neutron and X-ray reflectivity | A downstream consumer of our reflectivity files | Medium |
| **refnx** | no | yes | Reflectometry fitting in Python/Jupyter, Bayesian | A downstream consumer; scripting model to compare with `lss_core` | Medium |
| **GenX** | no | yes | X-ray (and neutron) reflectivity refinement by differential evolution | A downstream consumer; popular with X-ray users | Medium |
| **RAT / RasCAL, RasCAL2 / RAT Nightly** (ISIS) | no | yes | Multi-contrast neutron reflectivity fitting | Consumer; the RasCAL2 GUI as a design reference | Low |
| **Reflectorch** | no | yes (neural net) | Fast ML analysis of reflectivity with prior bounds | A consumer; a different philosophy of fitting | Low |
| **BornAgain** | no | yes | Simulating and fitting GISAS, off-specular scattering and reflectometry (DWBA) | A candidate library for our GISAXS and GIOXS upgrade (F104) | **High** (for F104) |
| **SasView** | (limited) | yes | Small-angle scattering model fitting | Mostly outside our scope; GISAXS cross-check | Low |
| **McStas** | no | no | Monte Carlo ray-tracing simulation of neutron instruments (McXtrace for X-rays) | A way to simulate beam and footprint, not a reducer | Low |
| Conda, Python virtual environments, Jupyterlab, Jupyter notebook, Matlab | no | no | Environments the above run in | The context our scripting API (`docs/SCRIPTING.md`) is used in | n/a |
| HDFView | no | no | Looking inside HDF5 files | Useful for Stage 4's HDF5/bluesky input (F29) | Low |
| Grace | no | no | 2D plotting | None | n/a |
| JournalViewer, Journal Viewer 2 | [?] | [?] | Not looked up; the name suggests a viewer of logs or journals | [?] | Ask the owner |
| "Nightly", "Example" and "Terminal" entries (RAT Nightly, RasCAL2 Nightly, Refl1D-nightly, Reflectorch Example, Reflectorch Terminal) | | | Nightly builds, an example and a terminal launcher of the same tools | Same as their tool | n/a |

## 2. What the reader does today (for the right-hand column of every comparison)

All **[R]** from `docs/ACCOMPLISHMENTS.md`, `docs/OUTPUT_DECISIONS.md` and the notes unless stated.

- **Reduction:** monitor normalisation with Poisson error propagation; absorber (foil) factors from the
  header; a "Budget" error model that adds a Gaussian monitor term of 0.04 % (Student-t optional).
- **Reflectivity patching:** scans joined by a joint fit of the overlaps (the default since 2026-11-22), with
  the legacy ratio method as a preference; a covariance of the chained scale factors is exported as a sidecar
  or combined file (`lss_core.covariance_export`).
- **Qc and Qoff:** Qc from the subphase, Qoff proposed from the data (F79), never applied automatically.
- **GID:** a pinhole-geometry patch of detector frames into maps; fluorescence line fits (MCA); burn tests
  (drift rate, dose, time).
- **Around it:** a per-SPEC Excel workbook that saves results and tracks stale ones, live updates while a
  scan runs, a scripting API that reproduces the window's files byte for byte, ORSO export (`.ort`, a box on by
  default; Qz, R, dR columns), packaged Windows and macOS builds.
- **Qz resolution:** since 2026-11-29 the `.ort` file can carry σ_Q (sQz), one value per curve found by
  fitting the critical edge (`orso.edge_sqz`, issue #232; `docs/notes/2026-11-29-orso-sqz-from-edge.md`). It is
  constant in Qz and leaves out the wavelength spread; it is refused where the edge fit is flagged (NX school
  scans 6–9 are refused, so their file keeps three columns). The `_ref.txt` and `_rrf.txt` files carry no
  resolution column. **[R, issue text and note; not rerun]** *(Corrected 2026-11-30: the first draft of this
  document said no resolution was computed, which was out of date.)*
- **Not done:** model fitting of reflectivity (left to xmodfit).

## 3. Feature matrix (preliminary)

`yes` / `no` / `?` with the tag of the evidence; blank = not examined.

| Feature | Reader | reductus | Mantid | refnx | Refl1D | GenX | RAT/RasCAL2 | Reflectorch | BornAgain |
|---|---|---|---|---|---|---|---|---|---|
| Reduces raw instrument data | yes [R] | yes [S] | yes [S] | no [S] | no [S] | no [S] | no [S] | no [S] | no [S] |
| Fits layer models | no [R] | no [S] | ? | yes [S] | yes [S] | yes [S] | yes [S] | yes [S] | yes [S] |
| Uncertainty from instrument settings | yes (Poisson, monitor term) [R] | yes: Poisson counts and monitor, linear, points independent, no covariance [C, reductus 1.0.1] | ? | n/a | n/a | n/a | n/a | n/a | n/a |
| Neutron | no | yes [S] | yes [S] | yes [S] | yes [S] | yes [S] | yes [S] | yes [S] | yes [S] |
| X-ray | yes [R] | ? (the NIST instruments are neutron [S]) | ? | yes [S] | yes [S] | yes [S] | ? | yes [S] | yes [S] |
| Grazing-incidence (GID/GISAXS) | GID yes [R] | no [M] | ? | no [M] | no [M] | no [M] | no [M] | no [M] | GISAS yes [S] |
| Off-specular | no | ? | ? | no [M] | no [M] | no [M] | no [M] | no [M] | yes [S] |
| Browser or notebook front end | desktop window (PyQt) [R] | browser [S] | desktop [?] | Jupyter [S] | ? | desktop [M] | PyQt6 GUI (RasCAL-2) [S] | scripts, YAML [S] | GUI + Python [S] |
| Scripted / reproducible workflow | yes (`lss_core`, Script pane) [R] | yes (git hash reproduces a reduction) [S] | yes [M] | yes ("To code") [S] | yes [M] | ? | Python and MATLAB APIs [S] | yes [S] | yes [S] |
| Bayesian / MCMC | no | n/a | n/a | yes [S] | yes (via bumps) [M] | differential evolution [S] | ? | uncertainty from net [S] | ? |
| Open source | yes [R] | yes [S] | yes [M] | yes [S] | public domain [S] | GPL [S] | yes [S] | yes [S] | yes [S] |
| Data format in/out | SPEC + Pilatus/MCA; `.ort` out [R] | NCNR NeXus, Candor, lab X-ray `.raw`/`.ras`/`.xrdml`; no SPEC [C, reductus 1.0.1] | NeXus [M] | reads our `.ort` [X] | crashes on our `.ort` (its bug) [X] | reads `.ort` [C] | reads `.ort` [C] | ? | ? |

## 4. Tool cards

Each card: what it is, what to compare, what to try, what is unverified. Add the date when you update one.

### reductus (NIST) — high priority
- **What:** a web data-reduction service: users build a pipeline as a dataflow diagram in a browser, the
  Python backend caches intermediate results, and reduced data can be downloaded without handling raw files.
  Written by Maranville, Ratcliff and Kienzle, *J. Appl. Cryst.* **51**, 1500–1506 (2018). It replaced the
  older Reflpak for the three NCNR reflectometers. A reduction is reproducible from the source tree's git
  hash. **[S]**
  Links: [paper (IUCr)](https://journals.iucr.org/paper?po5131=), [arXiv 1804.11248](https://arxiv.org/abs/1804.11248),
  [NIST page](https://www.nist.gov/publications/reductus-stateless-python-data-reduction-service-browser-frontend),
  [NIST reflectometry software](https://www.nist.gov/ncnr/neutron-instruments/data-reduction-analysis/reflectometry-software).
- **Compare with the reader:**
  - how it propagates uncertainty from instrument settings against our Poisson + monitor model;
  - how it joins several incident-angle segments and scales overlaps: **answered 2026-11-30 (#277)**. It
    fits no overlap: repeated points are merged as ΣN/ΣM, and scans are put on one scale by a direct beam
    measured at matching slits (`divide_intensity`); attenuators come from the file or are set by hand
    **[C, reductus 1.0.1]** (`docs/notes/2026-11-30-reductus-joining-and-errors.md`);
  - its stateless, pipeline design against our per-SPEC workbook and stale flags;
  - how it records the reduction (git hash) against our `call` line in the ORSO header and the Script pane.
- **To try:** reduce the NX school scans 6–9 by hand in the public instance if it accepts SPEC-like input
  (**[?]**: it is built for NCNR data formats, so likely a conversion is needed); compare the joined curve with
  our joint fit.
- **Unverified:** whether it writes ORSO. Its loaders take laboratory X-ray formats but not SPEC or Pilatus
  **[C, reductus 1.0.1]**, so #278 needs a loader first.

### BornAgain — high priority for F104 (GISAXS and GIOXS)
- **What:** an open-source framework for simulating and fitting GISAS, off-specular scattering and
  reflectometry, built on the distorted-wave Born approximation (DWBA); reproduces IsGISAXS and adds an
  unrestricted number of layers and particles, rough interfaces, neutron polarisation. Python scripting plus
  a GUI for a subset. **[S]**
  Links: [2020 paper](https://journals.iucr.org/j/issues/2020/01/00/ge5067/), [project](https://bornagainproject.org/).
- **Why it matters:** the owner's first deliverables for the GISAXS upgrade include refraction-corrected q
  mapping (DWBA) and, for GIOXS, off-specular analysis ("needs more research on the science workflow and
  possible importable libraries", `docs/gui/questions.md`, answers of 2026-11-23). This is the obvious library
  to examine first. **[R]**
- **To try:** simulate a simple GISAXS pattern for a known film and compare its q axes and Yoneda position
  with `lss_core`'s mapping; check whether BornAgain can be called on a detector-geometry description like the
  Pilatus one.
- **Unverified:** licence terms for linking (the project's own pages say it is free and open source **[S]**; the
  exact licence **[?]**), install size in the packaged builds.

### Mantid
- **What:** a data-reduction framework; its `ReflectometryReductionOne` reduces one run, summing detector
  pixels onto a reference angle by the projection method of Cubitt et al. (*J. Appl. Cryst.* 2015), then
  normalising by monitor and direct beam, applying a transmission correction, and converting to Q; the
  Auto wrapper adds rebin and scale; the ISIS Reflectometry GUI sits in front. **[S]**
  Links: [ReflectometryReductionOne](https://docs.mantidproject.org/nightly/algorithms/ReflectometryReductionOne-v2.html),
  [ISIS Reflectometry](https://docs.mantidproject.org/nightly/techniques/ISIS_Reflectometry.html).
- **Compare:** the Cubitt summation against our ROI sum for the Pilatus; the direct-beam normalisation
  against our monitor-and-absorber route (ours uses the beam monitor and absorber factors; direct-beam
  normalisation is a different choice **[R/S]**).
- **Unverified:** version numbers (the docs disagree between v2 and v3 pages **[S]**); any X-ray use.

### refnx
- **What:** model-based neutron and X-ray reflectometry analysis in Python (Nelson and Prescott, *J. Appl.
  Cryst.* **52**, 193–200, 2019); a Jupyter-based GUI with a "To code" button that turns a GUI model into
  scripts; modular components in physical parameters; MCMC fitting; unit tests and benchmarks. **[S]**
  Links: [paper (PMC)](https://pmc.ncbi.nlm.nih.gov/articles/PMC6362611/), [IUCr](https://journals.iucr.org/j/issues/2019/01/00/rg5158/index.html).
- **Compare:** its "To code" button against our Script pane (both turn what the GUI did into reproducible
  Python). It **reads our `.ort`** (`refnx.dataset.OrsoDataset`) and converts sQz (σ) to FWHM. With no sQz
  column it silently uses dQ/Q = 5 % FWHM **[X, refnx 0.1.68, #280]**.

### Refl1D
- **What:** layer-model fitting for neutron and X-ray reflectivity, in the public domain; works with `bumps`
  for fitting; originally DANSE (2006–2011), maintained at NIST, and in 2024 NIST, ISIS and ORNL formed a
  collaboration; has distributed error-function roughness (Maranville and Kienzle). **[S]**
  Links: [NIST software page](https://www.nist.gov/ncnr/neutron-instruments/data-reduction-analysis/reflectometry-software),
  [documentation](https://refl1d.readthedocs.io/), [roughness paper (arXiv 1801.04975)](https://arxiv.org/abs/1801.04975).
- **Compare:** the interface it expects for data and resolution. Refl1D 1.0.1 **crashes on every `.ort` the
  reader writes**: its `parse_orso` reads `v.error.error_value` when the wavelength has no error. A `QProbe`
  built from orsopy works **[X, Refl1D 1.0.1, #280]**. Writing dλ/λ would avoid the crash (#290).
- **Unverified:** that `bumps` offers DREAM (I recall it **[M]**, the search did not confirm it).

### GenX
- **What:** an extensible X-ray reflectivity refinement program using differential evolution, with the Parratt
  recursion, fitting several data sets at once, GPL (Björck and Andersson, *J. Appl. Cryst.* **40**, 1174–1178,
  2007; method review Björck 2011, **44**, 1198–1204). **[S]**
  Links: [paper](https://journals.iucr.org/paper?aj5091=), [documentation](https://aglavic.github.io/genx/doc/tutorials/diffev.html).
- **Compare:** likely the fitting tool of our X-ray users. Its ORSO loader takes our fourth column as `res`
  (σ) **[C, GenX 3.8.16, #280]**.

### RAT / RasCAL-2
- **What:** RAT is a MATLAB toolbox (with a Python interface) for non-polarised neutron reflectivity; RasCAL-2
  is a PyQt6 GUI on the Python RAT API that will supersede RasCAL; the Zenodo record lists ISIS among author
  affiliations (the maintainer is inferred from that). **[S]**
  Links: [RAT on GitHub](https://github.com/RascalSoftware/RAT), [RasCAL-2](https://github.com/RascalSoftware/RasCAL-2),
  [RAT documentation](https://rascalsoftware.github.io/RAT-Docs/dev/index.html).
- **Compare:** the RasCAL-2 window as a design reference for a fitting GUI; not a reducer. ratapi 1.0.0
  passes an `.ort`'s columns through, and uses the fourth with a resolution of type `data`. Whether that
  means σ or FWHM was not confirmed **[C, ratapi 1.0.0, #280]**.

### Reflectorch
- **What:** a PyTorch package from the Schreiber lab (Tübingen) for X-ray and neutron reflectivity: neural
  networks trained with the prior bounds of the film parameters as an input, GPU simulation of curves, YAML
  configuration; used for on-the-fly analysis at ILL, with analysis two orders of magnitude faster than
  conventional tools (quoted by the search summary, not checked). **[S]**
  Links: [documentation](https://schreiber-lab.github.io/reflectorch/intro.html), [JOSS paper](https://joss.theoj.org/papers/10.21105/joss.08169),
  [GitHub](https://github.com/schreiber-lab/reflectorch).
- **Compare:** our live updates (D57) next to its on-the-fly fits: a live reduction could feed a live fit.
  A fast fit also needs a trustworthy error bar on each point, which is what our Budget model and covariance
  export are for. **[R, inference]**

### SasView
- **What:** free software for small-angle scattering analysis in 1D and 2D: model fitting with polydispersity
  and instrument smearing, constrained and simultaneous fits, P(r) inversion, SLD calculator, a scripting route
  through `sasmodels` and `bumps`; reads NXcanSAS HDF5. **[S]**
  Links: [about](https://www.sasview.org/about/), [GitHub](https://github.com/SasView/sasview).
- **Compare:** GISAXS cross-check only. The SLD calculator is a possible comparison for our Qc from
  subphase (F79).

### McStas
- **What:** a Monte Carlo ray-tracing package for neutron instrument simulation; instruments are written in its
  own language and compiled to C; McXtrace is the X-ray sibling; GPL. **[S]**
  Links: [manual](https://www.mcstas.org/documentation/manual/mcstas-manual.pdf), [McCode on GitHub](https://github.com/mccode-dev/McCode).
- **Compare:** a way to simulate the beam footprint and slit effects (open questions OQ-1 to OQ-3 on the beam
  size, `docs/gui/questions.md`); not a reduction tool.

## 5. Methodological questions to answer first

1. **Overlap joining:** reductus's rule against our joint fit. Does either have the interpolation bias the
   legacy ratio method had (P1 in `docs/PHYSICS_ISSUES.md`)? Needs the reductus source or a run.
2. **Normalisation:** monitor and absorber factors (ours) against direct-beam normalisation (Mantid). Different
   instruments, so the question is which quantity each treats as the reference.
3. **Resolution:** our `.ort` can carry one σ_Q per curve from the edge fit (constant in Qz), and `_ref.txt`
   none; Refl1D, refnx and GenX can use a resolution (**[M]**, check). Needed: how each tool takes its
   resolution (a column, a constant, a function of Q), and whether one constant per curve is enough for them.
4. **Exchange format:** ORSO (`.ort`) is the shared one; which of the fitting tools read it?
5. **GISAXS/GIOXS (F104):** can BornAgain's DWBA q mapping and cuts replace or check ours? Can it be a
   dependency of a packaged build?

## 6. Keeping it

- **One card per tool, and a row in the feature matrix.** When you check something, change its tag from [M]
  or [?] to [S] with a link, and put the date on the card.
- **Add a tool:** a row in section 1, a column in the matrix if it is a comparator, a card in section 4.
- **When a tool is run, not only read:** add a "Run on <date>" line to its card with what was run, on which
  data (public data only, `sample_data/NX_school/`) and the result; larger results go in a note under
  `docs/notes/` and are linked from here.
- **Do not paste private data or peak positions here** (`AGENTS.md`).

## 7. Where this lives

In the repository, `docs/external_software/` (committed 2026-11-30 at the owner's request: "there's nothing
harmful about it"). It was first kept untracked while it was a draft. The tasks it led to are GitHub issues
#277 to #287 (listed in `TODO_DRAFT.md`); work them there, and put findings in `docs/notes/` (`AGENTS.md`
rule 5), then update the matching card here.

Sources used for this first pass (all searched 2026-11-30): the pages linked above.
