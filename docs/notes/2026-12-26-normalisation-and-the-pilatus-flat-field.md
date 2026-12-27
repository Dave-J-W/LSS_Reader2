# 2026-12-26: what "fixed normalisation" means, and the PILATUS3 flat field

The owner, on the "Monitors and detectors" mockup (#918, the norm badge's dialog for the Experiment layout):

> "I think the GUI mockup is close to right. There's no mention of the Pilatus correction of the bright field, which I
> believe is active in code. So that needs a look. What do you mean by fixed normalisation?"

Everything below was read in the code on 2026-12-26; nothing was measured for this note.

## The flat field is active
- **Camserver's arithmetic** (`lss_core/pilatus3.py`, measured on the 200K for #394):
  - c = round(T inc_LUT(raw / T)) is the rate correction;
  - stored = round(q c), where q is the flat field FF on a 1/1024 grid.
- **Where camserver loses it:** wherever c < 1 / (2 |1 - q|), its rounding undoes the flat field. That is 34 to 171 counts per pixel for FF 0.985 to 1.013, and every count at the module edge.
- **What the reader does:** since #390 (2026-12-03), `images.read_pilatus` applies the flat field exactly by default, FF round(stored / q) (`pilatus3.exact_flat_field`).
  - It does this for detectors whose DECTRIS flat field is in `lss_core/data/pilatus`.
  - Simulated, the bias goes from up to ±1.5 % to 0.000 %.
- **It travels with three other readings,** all on by default, and all switched off together by the preference `pilatus_ff_legacy` ("PILATUS3: as camserver stored, sqrt errors (legacy)"):
  - each pixel's σ from camserver's arithmetic instead of √value (#388, `TwoDDetector._camserverErrors`);
  - camserver's bad-pixel mask, kept out of the boxes as tiers (#391);
  - full counters found exactly (#389).
- **In the Experiment layout** the preference is greyed (`expgui/prefs.py`: not followed yet). The layout takes its value at start through `images.FLAT_FIELD_EXACT`, which the old window sets.
- **Not found:** an error term for the flat field map's own uncertainty. `errors.py`, `error_budget.py` and `covariance_export.py` name none.

## "Fixed normalisation"
In the Experiment layout, four experiments have no control for what they divide by; their recipe sets it:
- **Reflectivity:** each frame ÷ Monc counts. `Experiment.reflectivity` takes no gain or per-photon argument. The patch scales each scan onto the one before, and R is normalised to 1 below Qc, so neither the gain nor a per-photon factor changes R.
- **GIXOS and GISAXS:** each frame ÷ Monc × the gain correction S_ref/S (`monitor_gain=True`), never per photon (`per_photon=False`). GISAXS can show raw counts by a preference.
- **GID** (corrected 2026-12-27, found while building #921): each frame ÷ Monc, **without** the gain correction. `GIDParams.normalise` 'monitor' scales a frame by 1; `monitor_gain` reached only the background image's scale. This line first said GID took the gain like GIXOS and GISAXS.

The other two pages differ:
- **Fluorescence and Alignment** keep their own monitor, gain and per-photon settings. Alignment has a monitor row; Fluorescence's setting can't be edited in the layout yet.
- **The old GUI** has one window-wide choice in its norm badge's menu, for every tab that uses Monc: Monc or Monc Photons, and the gain correction.

So the dialog's Monitors tab, as drawn, would reach Fluorescence and Alignment at once. Reflectivity, GID, GIXOS and GISAXS need their recipes opened to it: the parity table's `normalisation` gap.

## In the mockup
- **The Pilatus tab** gets the flat field, and one "As measured" tick for the four readings above: the legacy preference, shown the positive way round.
- **Open with the owner:** should GID, GIXOS and GISAXS follow the Monitors tab (Monc Photons, for an absolute scale), or keep Monc × gain?
