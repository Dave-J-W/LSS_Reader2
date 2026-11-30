# Which fitting tools read the reader's .ort, and what they do with its resolution column (#280)

- **Date, who:** 2026-11-30, main man (#280, from the owner's software comparison).
- **How it is known:**
  - **Run:** refnx 0.1.68, Refl1D 1.0.1 and orsopy 1.2.3 were installed in a scratch environment and loaded
    two files written by `lss_core.orso.write_ort`:
    - NX school scans 6–9 with `sqz='edge'`: the edge fit is refused there, so the file has three columns;
    - a synthetic curve with `sqz=3e-4`, four columns.
  - **Read only:** GenX 3.8.16 (`genx/plugins/data_loaders/orso.py`) and RAT's Python layer, ratapi 1.0.0
    (`ratapi/utils/orso.py`, `models.py`). Both were read from their PyPI packages, not run.
- **What the reader writes:**
  - the columns Qz (1/Å), R and sR (σ), and sQz as `ErrorColumn('Qz', error_type='resolution',
    value_is='sigma')`, one constant per curve, or no fourth column when the edge fit is refused;
  - `probe: x-ray`;
  - `wavelength: {magnitude: λ, unit: angstrom}` **with no error**;
  - `incident_angle` as a range.

## The table

| Tool | Reads the .ort? | Uses sQz? | With no sQz column | Needs more? |
|---|---|---|---|---|
| orsopy 1.2.3 (run) | yes, both files | the column as written | 3 columns | — |
| refnx 0.1.68 (run) | yes (`refnx.dataset.OrsoDataset`) | yes, per point, σ × 2.3548 → FWHM (3e-4 → 7.06e-4, as it should) | `x_err` is None and `ReflectModel` silently uses its default **dQ/Q = 5 % FWHM** | the user must set `dq` for a three-column file |
| Refl1D 1.0.1 (run) | **no: crashes on every reader file** (`AttributeError: 'NoneType' object has no attribute 'error_value'` in `load4.parse_orso`) | it would: the fourth column as σ (FWHM converted) | it would make a `QProbe` with dQ None | see below |
| GenX 3.8.16 (read) | yes (its ORSO data loader) | the fourth column becomes the data's `res`, as σ (`× to_sigma`), when its `error_of` names the first column, as ours does | no `res` | whether a fit uses `res` depends on the instrument's resolution setting in the model |
| RAT / ratapi 1.0.0 (read) | yes (`ratapi.utils.orso.ORSOData`), the columns passed through unchanged | only with a resolution of type `data` (the fourth column) | use a `constant` resolution | the core is compiled, so whether `data` means σ or FWHM, absolute or relative, was not confirmed; ratapi converts nothing from the header |

## Findings

1. **Refl1D cannot load the reader's files**, because of a bug in Refl1D:
   - The bug: `parse_orso` tests `hasattr(v, "error")` and then reads `v.error.error_value`. Every orsopy
     `Value` has an `error` attribute, `None` when no error is given, so a wavelength written without an error
     fails.
   - **A workaround that works (run):** load with orsopy and build the probe directly,
     `QProbe(Q, sQz, R=R, dR=sR)` from `orsopy.fileio.load_orso(path)[0].data`.
   - **Also:** Refl1D ignores ORSO's `probe: x-ray` and defaults to `radiation='neutron'`. That matters only
     when layers are given as materials (formulas) rather than SLDs; pass `radiation='xray'` then.
2. **One constant per curve is enough** for refnx, Refl1D and GenX. They read sQz as a per-point column, and a
   constant column is a valid one. None of them needs a function of Q.
3. **The weak case is the file with no sQz column**, as on NX 6–9 where the edge fit is refused. Each tool falls
   back to its own default, and refnx's 5 % FWHM is far from a synchrotron's resolution. The header's comment
   ("No sQz column: …") is the only warning, so the manual should tell users to set the resolution in their
   fitting program.
4. **On the reader's side:** writing the wavelength's spread (dλ/λ, `value_is: sigma`) into the header would
   do two things:
   - stop the Refl1D crash without any change to Refl1D;
   - supply the term `orso.py` says it leaves out (`Qz·dλ/λ`).

   Only the beamline knows dλ/λ, so it is asked of the owner in its own issue (#290). Nothing is guessed here.
