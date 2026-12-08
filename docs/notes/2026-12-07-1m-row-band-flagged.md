# The 1M: a band along the beam's row stays in the net; flagged, not subtracted

- **Date, who:** 2026-12-07, main man (#506).
- **How it is known:** a run on the owner's PC over the 40 specular 1M scans of one newer private beamtime (only
  aggregates here), then the owner's answer to a menu with a private figure (three followed scans: the profile
  along the row, and the curve with and without the band). Tests on a synthetic band of known size
  (`tests/test_row_band.py`).

**The question (#506):** once the 1M's stage follows, the reflection is 8-17 px along the row from a spot by the
beam pixel. Does that spot's tail reach the 11 px signal box?

**What the frames show:** the tail is not the main thing.

- On some followed scans the reflection and the beam-pixel spot sit within a few pixels, and the box takes both.
- More often, a band runs along the row, flat over ±32 px and narrow across it. The background boxes sit across
  the row (the 1M's spot moves along it), so they never see the band, and it stays in the net.
- Its share of the box, read 16-32 px either side along the row, on settled frames where a spot was found:

  | Scans | Qz | Frames | Median | 75th percentile | 90th percentile |
  |---|---|---|---|---|---|
  | Followed | 0.4-0.6 | 13 | 0.07 | 0.31 | 0.55 |
  | Followed | 0.6-0.8 | 24 | 0.14 | 0.75 | 0.95 |
  | Followed | 0.8-1.25 | 6 | 0.08 | 0.34 | 0.69 |
  | Still | below 0.4 | 13 | 0.01 | 0.02 | 0.05 |

- On one followed scan the band was about the same height at every Qz, so the curve levelled off above Qz 0.6.
  With the band taken off, it kept falling. On two others the band changed little.

**The answer** (owner, 2026-12-07, choosing from: subtract it, flag it only, study it first, leave it):
"Flag it only." So the net is kept as measured. A frame whose box is half band or more is flagged in the
window, in `Experiment.reflectivity` and in the `.ort` export (`docs/OUTPUT_DECISIONS.md`, `docs/MANUAL_NOTES.md`).

**Open:** what the band is (direct beam, slit scatter or diffuse scattering) was not studied.
