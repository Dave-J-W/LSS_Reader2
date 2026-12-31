# 2026-12-31: pre-reduction stage 1, one settings object (#933): what changed and what it showed

Stage 1 of the pre-reduction refactor ([#929](https://github.com/Dave-J-W/LSS_Reader2/issues/929)). The owner,
2026-12-31: "Let's implement everything you've just said to me, in a methodical fashion. Write up the issues if they
aren't extant. Then begin on all of them."

## What changed
- **`lss_core/prereduce.py`, `PreReduction`:** one frozen object for every reduction's normalisation. Its sections:
  - what is divided by: `by`, `gain`, `gain_monp`, the layout's own keys;
  - the absorbers: `absorbers`, `absfac`, `calibrated_foils`;
  - Pilatus: `flat_field`, the bad-pixel pass;
  - Vortex: `dead_time`.
- **Every reduction takes `pre=`.** The old keywords stay as aliases (`of`; both away from their defaults is a
  ValueError).
- **The inner helpers take the object** in place of four or five keywords: `_frame_normalised`, `_scan_gain`,
  `_background_image`, `_gioxs_frames` and Fluorescence's `_normalised`.
- **The flat-field mode reaches every detector the core makes** (`_pilatus(pre)`, `TwoDDetector.exact_flat_field`). It
  no longer comes only from the global `images.FLAT_FIELD_EXACT`, which the old GUI still sets and which None
  follows.
- **The layout's six adapters went into the object's methods:** `frame_kw`, `divisor_kw`, `reflectivity_kw`,
  `curve_kw`, `gid_params`. `expgui.divide.pre` builds the object.

## Measured (this session)
- **The object gives exactly what the adapters gave**, for all 40 layout settings × 6 keyword shapes. 240 comparisons
  agree; the old adapters are kept in `tests/test_prereduce.py` as the characterisation.
- **No number moved:**
  - pre= and the old keywords give the same arrays, bit for bit, on NX scan 6: the cut, GIXOS, Reflectivity 6–7, a
    curve;
  - 210 tests of the frame paths and 458 of the spectra, Reflectivity, burn, timeline and GID paths pass unchanged,
    the legacy export fixtures (0.18 ppm) and the live remakes among them.
- **The flat field follows `pre`, not the global:** on NX's PILATUS3 frames the two modes give different cuts, and
  `pre=PreReduction(flat_field='stored')` gives the stored one whatever the global holds.

## Found on the way (read in the code)
1. **The diffuse track's recipe never named `divide_by`** (`gioxs.track_script`, since #921), so a track divided by the
   counting time remade per Monc. Fixed here: the recipe names it, and a test remakes it.
2. **The GID page's burn ignores the absorbers badge in reflectivity geometry.** Its Dynamics tool passes `frame_kw`
   (absfac only), so `burn`'s reflectivity path keeps the absorbers in (`absorbers_out=False`) while the badge says
   out. The Reflectivity page's burn passes `absorbers_out`.
   - Left as it was here, since stage 1 moves no number.
   - The fix (pass the object to `burn`, both geometries then following the badge) scales a burn's intensities by
     one constant 1/T(n) and leaves its rates alone. It goes to stage 2
     ([#934](https://github.com/Dave-J-W/LSS_Reader2/issues/934)) as a decision.
3. **GID's own absorber lookup** (`gid.frame_scale` → `absorbers.for_energy(e)`) takes the calibrated foils whatever
   the preference, as the dose does. It is one of stage 2's four lookups.
4. **EXAFS's `monitor_gain` has two roles:** it scales the monitor rule's witness (Monc's gain, always) and it is the
   divisor's gain. So `exafs` rebinds its keywords from `pre` only where `pre` is given, and a call without it reads
   exactly as before.
5. **Fluorescence's `divide_by=None` means "`monitor` as given"**, where every other reduction's None means Monc; an
   explicit `divide_by='Monc'` forces Monc. This is kept: `fluorescence` resolves it before making the object.

## What stage 1 leaves for later
- **The layout passes the object's keywords, not the object.** Its recipe writers write those keywords, so every
  layout recipe reads as before.
  - It passes the object itself once its pages carry settings the keywords cannot say: the flat field and bad-pixel
    pass of the Pilatus tab, the dead-time model of the SDD/Vortex tab (#918, the tabbed dialog's design).
  - The recipe writers then take `pre` as `gisaxs` and the diffuse track already do (`prereduce.recipe`).
- **The 13 recipe writers still spell the keywords each its own way.** One writer is stage 6's
  ([#938](https://github.com/Dave-J-W/LSS_Reader2/issues/938), the chains as data and provenance).
