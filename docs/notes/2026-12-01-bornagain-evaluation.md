# BornAgain for the GISAXS and GIOXS upgrade (F104): what it would cost, and a recommendation

- **Date, who:** 2026-12-01, GUI manager, for #279. The owner's first GISAXS deliverables (F104, 2026-11-23):
  - cuts along qy and qz;
  - refraction-corrected q mapping (DWBA);
  - background and beam-stop masking;
  - "research on the science workflow and possible importable libraries".
- **BornAgain:** a GISAXS/GIOXS simulation and fitting library in the distorted-wave Born approximation (DWBA):
  [Pospelov et al., *J. Appl. Cryst.* 53, 262–276 (2020)](https://journals.iucr.org/j/issues/2020/01/00/ge5067/);
  [project site](https://bornagainproject.org/). Version 25.0.0 was installed in a scratch environment, outside
  the reader's.

## What was found

| | Found | How it is known |
|---|---|---|
| Licence | **GPL-3.0** (the wheel's `COPYING`). The reader is MIT (`LICENSE`). | read |
| Required libraries | **VTK** (a hard requirement), with matplotlib, numpy and packaging. `import bornagain` takes 1.9 s and does not load VTK, but pip installs it | run |
| Size | **BornAgain:** wheels 4.4 MB (Windows) and 6.4 MB (Linux); 22 MB installed on Linux. **VTK 9.7.2:** wheels 80 MB (Windows), 103–111 MB (macOS) and 140 MB (Linux); **564 MB installed** on Linux. Today's builds: Windows 129 MB, macOS 292 MB (`docs/PACKAGING.md`). | run (Linux), PyPI's file list |
| Platforms | PyPI has **no macOS wheel of BornAgain**, in 25.0.0 or any release back to 22.0.1; only Linux and Windows (Python 3.10–3.14). The reader builds for Windows and macOS (`.github/workflows/build.yml`). | PyPI's file list |
| API | Changed in version 25: `Sample`, `Layer.addDeposit2D(coverage, Dilute2D(density, particle))`, a material's colour as an RGB triple. Older examples (`ParticleLayout`, `MultiLayer`) no longer run | run |

## A known case: cylinders on water

- **The case:**
  - cylinders, R = H = 5 nm, dilute, on water;
  - the reader's Qc 0.0217 Å⁻¹, so δ = 2.29e-6;
  - 10.0 keV, α_i = 0.15°;
  - BornAgain's spherical detector, 0.0014° bins;
  - it simulates in 1.9 s.
- **Yoneda:** BornAgain's peak along α_f, off the rod, is at **0.1210°**, against α_c = 0.1227° from Qc. They
  differ by 0.0017°, about one bin. The Yoneda peak sits at the critical angle:
  [Yoneda, *Phys. Rev.* 131, 2010 (1963)](https://doi.org/10.1103/PhysRev.131.2010).
- **Against `lss_core`'s own mapping on a synthetic Pilatus 100K frame:**
  - the frame: BornAgain's map sampled at each pixel's angles, 0.172 mm pixels, 2 m from the sample (0.0049° a
    row);
  - read back through `lss_core.cuts.axis_values` (the window's GISAXS view uses the same formulas);
  - **Yoneda:** found in row 24 at β = 0.1204°. lss_core gives Qz = 0.02392 Å⁻¹, against k(sin α_i + sin α_c) =
    0.02412 Å⁻¹, which is within one row (0.00044 Å⁻¹).
  - **The cylinders' form-factor zero** (J₁(q R) = 0) along the Yoneda row: lss_core gives Qxy = 0.07670 Å⁻¹,
    against 3.8317/R = 0.07663 Å⁻¹, which is within one column.

  The reader's vacuum mapping therefore agrees with BornAgain's physics to within a pixel. The kinematics are
  [Renaud, Lazzari & Leroy, *Surf. Sci. Rep.* 64, 255 (2009)](https://doi.org/10.1016/j.surfrep.2009.07.002):

      q_xy = k √(cos²α_i + cos²α_f − 2 cos α_i cos α_f cos 2θ_f),   q_z = k (sin α_i + sin α_f)

- **What the reader lacks:** the refraction-corrected q_z. Inside the subphase at the Yoneda it is
  k√(sin²α_i − sin²α_c) = **0.00764 Å⁻¹**, a third of the vacuum value. This is the DWBA correction the owner
  listed. It is a formula of a few lines (k_z = k√(sin²α − sin²α_c) on each side, Renaud et al.), not a
  library.
- **The flat detector:** the reader takes β from the row and 2θ from the column separately. That is exact for
  practical purposes. At a 100K's corner, Qz is off by 0.02 % at 2 m, 0.09 % at 1 m and 0.35 % at 0.5 m.

## The two routes

- **Depend on BornAgain (bundle it):**
  - no physics code of our own for models;
  - but the distributed build would have to be offered under the GPL-3 as a whole, a licence decision for the
    owner and ChemMatCARS;
  - about +85 MB on Windows (VTK);
  - no macOS build from PyPI (conda or a source build would be needed);
  - an API that changed in version 25.
- **Our own:**
  - the refraction-corrected q_z and the qy/qz cuts with masks are small: formulas and the existing cut code;
  - a DWBA simulation of particle models (form factors, interference, layers) would be weeks of work and would
    duplicate BornAgain.

## Recommendation (the choice is the owner's)

**Borrow the formulas; don't bundle BornAgain.**

1. **In the reader:**
   - add the refraction-corrected q_z (Renaud et al.) to the GISAXS cuts and maps, beside the vacuum q;
   - add the qy/qz cuts with beam-stop and background masks, which the reader's cut code mostly has.

   That covers the owner's first deliverables with no new dependency.
2. **For model simulation and fitting:**
   - use BornAgain **outside** the reader, installed by the user where it runs (Windows or Linux by pip, macOS by
     its own installer);
   - the reader exports the cuts and maps it reads, from the workbook (#286, #287).

   Whether the reader may also import BornAgain when the user has it installed (never bundled) is a licence
   question to settle before building it.
3. **Recheck if BornAgain publishes macOS wheels or drops VTK as a requirement:** that would change the size
   and platform rows above, though not the licence.

- **How it is known:**
  - the runs above, in a scratch venv: `bornagain 25.0.0`, the sample in a 20-line script (cylinders on water,
    `SphericalDetector(1201, ±1.5°, 801, −0.05…1.05°)`), and the frame sampled and read through
    `lss_core.cuts` in the reader's environment;
  - the sizes and platforms from PyPI's file lists, 2026-12-01;
  - reading the licence files.

  Nothing was added to `requirements*.txt` or the build.
- **Numbers that changed:** none.
