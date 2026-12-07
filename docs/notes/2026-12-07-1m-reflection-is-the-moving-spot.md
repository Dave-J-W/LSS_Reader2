# On followed 1M scans the reflection is the moving spot, not the one by the beam pixel

- **Date, who:** 2026-12-07, main man (#464, after the owner's ruling "use the prior information (frames in
  sequence with easy-to-find spot) and geometry (conic section)").
- **How it is known:** a run, on the owner's PC (`SpotTrack` old and new over 40 specular 1M scans of one newer
  private beamtime, and the brightest separate boxes along the beam's row of four of them). Only aggregates and
  offsets from the beam pixel are given here. Measured, not yet confirmed by the owner.

**What the frames show.** On a followed scan (the 1M's stage moves with the reflection), two things lie on the
beam's row:

- a spot 2-4 px from the beam pixel, there on the first frame, before the stage has moved. On that frame the
  reflection is about 145 px out (Qz 0.2), where a still 1M puts it, so this spot is not the reflection. It fades
  smoothly through the whole scan, and is most likely direct beam;
- a spot that moves as the geometry says: on the lag frames out along the row (about -145, -165, -186, -203 px at
  Qz 0.20-0.31), then, once the stage follows, 12-20 px from the beam pixel, fading with Qz.

**So:**
- the old track, which searched from the beam pixel to the last spot, took the beam-pixel spot on those frames, and
  hand-off 12's "a followed spot 3-4 px from the beam" (`docs/handoff_out/12-pilatus-1m-reflection.md`, the
  synthetic `following` preset) was most likely that spot;
- the geometric track (the coupling fitted per scan: 16 scans at -0.03 to 0.05, 24 at 0.93 to 1.04) follows the
  moving spot. Its net / error there is lower (median 16.9 against 42.3): the beam-pixel spot is the brighter.
- Once the stage follows, the reflection is only about 8-17 px along the row from the beam-pixel spot, so the
  signal box (11 px along the row) may take some of that spot's tail. Not yet checked.
