# Scope: a fluorescence-fitting bench, staged here and then split into its own repository

Written 2026-11-29 with the owner, from a brainstorming session. The owner's decisions are quoted or marked
"(owner)". No code is to be written until the owner gives the go for each phase (section 9).

## 1. Why

The XRF shootout and its follow-ups in this repository (`docs/studies/xrf_shootout/`, `docs/studies/xrf_models/`)
compared the reader's line fits with XeRay, PyMca, PyXRF and Larch, on synthetic spectra and on real blanks. They
found that the answer depends on the conditions:
- which method is most accurate changes with the counts, with how close the line sits to the excitation scatter,
  with the other lines nearby, and with the detector;
- how fair the comparison is depends on details of the setup. Taking the line shapes from the sum of a series was
  worth 5 conditions to the reader's default. Locking PyMca's width cost it on real lines. Giving every library
  the same series step reversed the lead on real data (`fairness.md`, `series.md`).

The owner's goal: "provide the best fits and most accurate uncertainty across all conditions, such that hybrid
approaches are determined and recommended". Here a hybrid means recognising the conditions of a fit (low counts,
close to the excitation scatter, several fluorescence lines, several elements) and using the best method for each,
for the peak area and for its uncertainty.

To get there, the studies need:
- to be comprehensive: every test method, on real and synthetic data, in every combination;
- to be organised by experiment type, which sets what winning means and which constraints are appropriate;
- to accept data from others, with an automatic runner that updates the results.

They outgrow the reader, so they move to their own repository, staged here first.

## 2. Words used here

- **Excitation scatter:** the incident beam scattered by the sample, elastically (at the beam energy) and by
  Compton scattering (just below it), with its tails. It is the background under most fluorescence lines.
- **Blank:** a real spectrum measured with no fluorescence line in the region of interest: excitation scatter
  only.
- **Series:** several spectra of the same kind measured one after another: a time series, the points of an
  XFNTR curve, the energies of an EXAFS scan.
- **The series step:** fit the sum of a series first, to fix the line shapes (width, centre, and where
  appropriate the background's shape), then fit each spectrum with only the amplitudes free.
- **Accurate:** a method's mean answer is within 2 % of the truth (the shootout's definition). Each experiment
  type adds its own win condition (section 5).
- **Pull SD:** the spread of (answer − truth) / stated error. A value of 1 means honest error bars, above 1 means
  they are too small.
- **False signal:** the line a method reports on a blank, where there is none.

## 3. What it must achieve

1. **Coverage.** Every method is scored on every data source × condition × experiment type it can run on. A
   combination that cannot run is listed with its reason, never left out silently.
2. **Equal terms.** Every method is told the same things (calibration, beam energy, elements present, detector)
   and offered the same options wherever its library supports them: the series step, a free width, the same
   windows. Each remaining difference is a declared factor that the bench measures.
3. **Honest scores.** Tuning and the recommender are judged on data they never saw: held-out blanks, held-out
   contributors, held-out random draws.
4. **Uncertainty counts as much as the area.** The coverage of the error bar is scored beside the bias. A method
   can be recommended for the area but not for its error.
5. **The recommender earns its place.** It is scored as one more contestant and must match or beat the best
   single method for each experiment type, or the results say where it does not.
6. **Contributions update the results by themselves,** and every number traces back to its data, its method
   version and its random seed.

## 4. The test catalog: every combination of data, conditions and scores

A test is one combination of a data source, a set of conditions, and an experiment type (section 5), scored by
that type's win condition.

### 4a. Data sources and what the truth is for each

| data source | what the truth is | in this repository today |
|---|---|---|
| **Synthetic end to end** | exact: the generator knows every photon | the shootout's 43 conditions and 8 XFNTR curves |
| **Real blank with a synthetic line** | the line is exact, the excitation scatter is real | the blanks study: 10 public blanks, three beam energies, two detectors |
| **Real blank with a real line shape** | as above, with the line drawn in the shape measured on real lines of that detector | the line-shape study |
| **Real series checked against itself** | no absolute truth: each method is checked against resampled copies of the series' own sum (real shape, known answer), and methods are compared on the sums | the real-series study (private burn series, summary numbers only) |
| **Reference standard** | the certified amount of a standard sample: absolute truth | none yet (contributions wanted) |
| **Modelled excitation scatter** | synthetic excitation scatter drawn from a model fitted to one real blank. Its shape is close to that blank's, its truth is exact, and new draws are unlimited. How far it stays from the real blank is measured and reported as a floor | the scatter-models study ("twins" of the clean blanks) |

Contributed **detector responses** (measured resolution and line shapes) feed the synthetic, real-line-shape and
modelled sources.

### 4b. Conditions (the axes crossed for each source)

- **Signal:** the line's counts, from about 30 to 10⁴.
- **Closeness to the excitation scatter:** the line's distance from the elastic and Compton peaks, in units of
  the detector's resolution (FWHM), and how steeply the excitation scatter rises under it.
- **Several fluorescence lines:** the target family's other lines inside and beside the window (Kα and Kβ, the
  L lines).
- **Several elements:** another element's line at a given distance and strength.
- **Detector:** resolution and line shape (Gaussian or tailed).
- **Calibration error:** offset and gain errors in the energy scale.
- **Series:** its length, and whether the excitation scatter stays the same along it or changes (it changes
  along an XFNTR curve and an EXAFS scan).

### 4c. Scores

- bias;
- precision;
- pull SD and the coverage of the stated interval;
- for curves, the worst point after one free scale and its χ²;
- false signal, and detection power at low counts;
- failure and refusal rates, with refusals also scored as wrong answers;
- time per spectrum.

### 4d. What the existing studies become

Every study done here maps onto cells of this matrix, so none is lost:
- the shootout;
- the blanks;
- the real series;
- the scatter models;
- the line shapes;
- the tuning on synthetic and real data;
- the fairness probes;
- the series step for every library;
- the misfit test and the replicate pictures.

Each is reproduced from the new bench, with the same seeds, before anything new is added (phase 2).

## 5. Experiment types and what winning means for each

The experiment type decides which scores matter and which constraints are appropriate (owner).

| experiment type | what matters | win condition | appropriate constraints |
|---|---|---|---|
| **XFNTR curve** (fluorescence against Qz) | the shape of the curve; its scale is free | worst point and χ² of the shape after one free scale; honest errors per point | the excitation scatter changes along the curve, so no background shape fixed from the sum; line width and centre from the sum are fine |
| **Burn test / time series** | how the line changes over time | bias and precision of the trend (the rate); honest pulls | conditions are stable, so the series step is allowed and is a large gain |
| **Single spectrum / quantification** | the absolute amount | bias after calibration on a standard; coverage of the stated interval | no series step; the width and line-shape assumptions carry the weight |
| **Detection limit** | whether a line is present at all | false signal on blanks; detection power at low counts; calibrated p-values | refusals count as non-detections, not as dropped spectra |
| **EXAFS in fluorescence** (the line against incident energy across an absorption edge) | μ(E) and χ(k) after normalisation | fidelity of the edge step and of χ(k); the noise in χ(k) | the excitation scatter moves with the incident energy, so the background is fitted at every point as for XFNTR; the line's width stays the same |

For each type the runner:
- builds series of the right structure (a Qz curve, a time series, single spectra, blanks, an energy scan across
  an edge);
- scores them with that type's win condition;
- runs every method, but marks a combination that uses an inappropriate constraint as "not recommended for this
  type".

A new type is one registry entry: its series structure, its win condition and its appropriate constraints.

## 6. Methods, and the assumptions they make

### 6a. Engines

- the reader's line fit;
- XeRay;
- PyMca;
- PyXRF;
- Larch;
- **Sherpa**, X-ray astronomy's fitting library: Poisson fitting at low counts (the Cash and W statistics), with
  the background modelled from a separately measured background spectrum, which is what a blank is (owner:
  added);
- a **gamma-spectroscopy peak-fitting tool** (owner: added, after Sherpa);
- a **Bayesian fit** that samples the full posterior of the line area, for honest errors at low counts and near
  boundaries (owner);
- a **template fit** that uses a contributor's measured blank as the shape of the excitation scatter (owner);
- the **hybrid recommender** itself, as a contestant (owner);
- a **machine-learned recommender**, later (owner).

### 6b. Assumptions and constraints as separate choices

Each method is an engine plus a set of choices. These choices are the assumptions and constraints whose help or
harm the bench measures (owner: "catalog and check various assumptions/constraints on fitting that help or
hinder").

| choice | options |
|---|---|
| fit window | the main line ± a few FWHM / the target's lines ± 1 keV / the whole spectrum |
| background | a polynomial / a SNIP strip of a given width / a measured blank as template / none / a continuum whose amplitude is fitted |
| lines modelled | the main line only / the whole family at tabulated ratios / every element present |
| line shape | Gaussian / with tails / the detector's measured shape |
| width | free / fixed at the stated resolution / free but taken from the series' sum |
| centre and energy scale | free / fixed / refined |
| escape peaks | ignored / stripped / modelled |
| statistics | unweighted / weights from the data / Poisson likelihood / W statistic against a measured background |
| series | each spectrum alone / the series step / a joint fit of the whole series |
| error | from the fit / √counts / profile likelihood / posterior / bootstrap |
| refusal | never refuse / refuse a fit that cannot be made |

**Equal terms** (from `fairness.md`):
- every choice an engine supports is offered to every engine that supports it;
- what each method is told is declared once per data source and is the same for all;
- a choice that no engine can make is recorded as such, never skipped silently.

**How a choice is judged:** by the paired difference of the scores with and without it, for the same engine and
the same data. The differences are tabulated by condition and experiment type, for example: "width fixed at the
stated resolution: helps at low counts on synthetic data; hurts on real lines wider than the resolution".

## 7. The hybrid recommender

**Step 1, recognise the conditions.** These are measured from the data and its metadata, never from the truth:
- **Signal:** the line's estimated counts.
- **Closeness to the excitation scatter:** distance in FWHM, and the local slope and curvature of the
  background.
- **Several fluorescence lines:** the family's other lines in or beside the window.
- **Several elements:** neighbouring lines and their strength.
- **Detector:** resolution, and how far the line departs from a Gaussian.
- **Series:** whether the excitation scatter stays the same along it, tested by the misfit of a shape fixed from
  the sum.

**Step 2, look up the rule table.** For each experiment type and set of conditions, the table gives:
- the best method for the area, and separately the best method for the uncertainty;
- what to report when they differ, for example one method's area with a bootstrap error;
- a fallback order.

The table is derived from the results by a fixed, published rule: the experiment type's win condition first,
then the coverage of the error bar.

**Step 3, run** the chosen method or methods. Return the area, its uncertainty, the conditions recognised, and
why that method was chosen.

**How it is judged:**
- It is a contestant, scored with each experiment type's win condition on data held out from building the
  table.
- It reports how often it recognises the conditions wrongly, compared with the conditions the truth implies.
- **The machine-learned recommender** (later, owner) takes the same inputs and learns its choice instead of
  using a table. It enters as a second contestant once contributed data give enough variety, and is kept only
  if it beats the table on held-out data.

**In the reader** (owner: "the reader calls it"):
- LSS_Reader2 calls the recommender for its MCA fits.
- The method and the conditions it chose appear in a tooltip (house rule 9).
- The reader keeps its own fit as the fallback until the bench is released.

## 8. The repository, contributions and the runner

### 8a. The repository

Private under Dave-J-W first, public later (owner). Working name `xrf-fitbench`.

| folder | what it holds |
|---|---|
| `fitbench/` | the library: the registries, the engines, the choices, the condition recogniser, the recommender |
| `fitbench/engines/` | one adapter per fitting library |
| `data/` | contributed public data, each in its own folder with a manifest |
| `scenarios/` | the experiment types and the condition grids |
| `results/` | the results table (versioned) and the reports made from it |
| `docs/` | the catalog pages, generated from the registries |

### 8b. Contributing data

All four kinds are welcome (owner):
- blanks (excitation scatter only);
- real series with lines;
- reference standards;
- detector responses.

**A contribution is a pull request** that adds a folder under `data/`, with the spectra and a manifest. The
manifest gives:
- the kind of data;
- the detector, the energy calibration, the beam energy, the elements present and the experiment type;
- the licence (public);
- the contributor.

**Checks on every contribution** (GitHub Actions):
- the manifest's schema and the files' formats;
- a privacy scan (a configurable name list, and no detector images);
- a quick run of every engine on the new data with a few seeds;
- a summary posted on the pull request.

### 8c. The runner

Owner: hybrid. When data or a method changes on the main branch:
- a self-hosted runner on the owner's PC runs the part of the matrix that changed: the new data with every
  method, or a changed method on all data;
- it updates `results/` and the reports, and opens a results pull request showing which scores changed;
- results are keyed by the data's hash, the method's version and the seed, so a cell that has not changed is
  never recomputed;
- the full grid runs only on request.

The engines' environments are pinned (PyMca, scikit-beam, Larch, Sherpa). The checks on GitHub use a light
subset; the self-hosted runner has them all.

### 8d. Private data

Never in the repository, not even while it is private (owner).
- The self-hosted runner may read the owner's private data on the owner's PC.
- Only summary numbers enter `results/`, under anonymous labels, as in this repository today.
- The scan gate checks every commit.

## 9. Staging here, the split, and the phases

**Staging in LSS_Reader2** (owner: stage, then split):
- The XRF study code is gathered, with its history, into one folder, `fitbench/`: the shootout, blanks, scatter
  models, line shapes, tuning, fairness probes, series step, replicate pictures, pathologies, walkthrough, real
  series and scatter at other energies.
- `tests/tools/` keeps thin wrappers, so the Tools menu and its catalogue keep working.
- The studies' results stay where they are, as the record.

**The split:** when `fitbench/` runs on its own, it is split out with its history (`git filter-repo`) into the
private repository, with the scan gate on every commit. The reader then depends on the released package.

**The phases.** Each is its own pull request, and each needs the owner's go.

| phase | what it delivers |
|---|---|
| 0. Scope | this document |
| 1. Catalog | the existing tests, methods and choices written as registry entries; a generated catalog page; the list of gaps in the matrix |
| 2. Engine | the runner over the matrix and the results table. Check: today's study results reproduced from it, number for number |
| 3. Equal terms | every choice offered to every engine that supports it; the paired "helps or hinders" table for each experiment type |
| 4. New contenders | Sherpa, the template fit and the Bayesian fit; a gamma-spectroscopy tool later |
| 5. Experiment types | burn series, single spectra, detection limit and EXAFS beside XFNTR, each with its win condition |
| 6. Recommender | the condition recogniser and the rule table, scored on held-out data; the reader calls it, with its own fit as the fallback |
| 7. Split and contributions | the new repository, the manifest schema, the checks, the self-hosted runner, the results pull requests |
| 8. Public | release review, licence, contributor guide; later the machine-learned recommender and the gamma-spectroscopy tool |

## 10. Not in scope

- Fitting for GID or reflectivity.
- Changing the reader's default MCA fit before phase 6 shows that it should change.
- Publishing any private data.

## 11. Risks

- **The size of the matrix.** The full cross of sources, conditions, types, engines and choices is large.
  Handled by caching results, running only the part that changed, and running the full grid only on request.
- **Too little real data.** Too few real lines, standards and detectors to support a recommender everywhere. The
  results report where data are thin, and the machine-learned recommender waits for contributions.
- **Licences.** PyMca is MIT, Larch is BSD, Sherpa is GPL. To be checked before the repository goes public; the
  bench may call Sherpa as an optional engine rather than bundle it.
- **Fairness slipping back in.** A new engine may get options another lacks. The equal-terms rule (6b) is
  checked by a test that compares what each engine is told and offered.
