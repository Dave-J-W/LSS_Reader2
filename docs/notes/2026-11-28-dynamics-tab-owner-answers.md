# Interleaved GID and MCA runs over time: the owner's request and answers (F115)

- **Date, who:** 2026-11-28, GUI manager, asked by the owner ("higher priority than ngui").
- **The request:** the experiment switches detectors repeatedly: GID images, then MCA spectra, then GID, MCA,
  and so on until the dynamics are complete (the user judges this on the fly); then XFNTR and patched GID
  maps. "If we have a comprehensive way to plot gid data over time (both line cuts and reduced via fitting,
  all quantities of interest) then simply adding a fitted fluorescence line to the plot gives the whole
  story." That is scope 1 (#206). Scope 2 (#208) is other experiments in parallel with MCA (reflectivity,
  diffuse scattering). The owner plans to collect both signals on the same timestamps later (F53), but that
  is not set up yet.
- **Answers (GUI manager's questions, 2026-11-28):**
  1. **Where:** a new **Dynamics** tab in the main window, as stacked panels on one shared time axis.
  2. **One GID step:** one scan of **several frames at one detector angle** (like a burn test).
  3. **GID results over time, per fitted peak:** peak area and height; Qxy centre and d-spacing; FWHM and
     coherence length; the line cuts as a time map. Added by the owner: "Make default line cut display 5
     line cuts spread across the full time range, with a checkbox for plot all or plot selection".
  4. **Time axis:** clock time, with **dose as an option**.
- **The data:** the example run is in the private set on the owner's PC; its shape (counts only) is asked of
  the data session in #207. GID guy's detector inventory (`docs/studies/detector_inventory/summary.md`) shows
  such runs are separate scans, GID with `#B0` (Pilatus 200K) and MCA with `getandsave_mca` and `#V`, so
  scope 1 needs no scan holding both detectors.
- **How it is known:** the owner's answers; the file structure from the inventory (reading only).
- **Numbers that changed:** none.
