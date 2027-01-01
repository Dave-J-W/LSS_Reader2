# The last three experiments' formulas, and GID's distance in the record (2027-01-01, #960 item 5, #969 item 24)

## The request

#960 item 5: the mathematics of each experiment's own steps, one experiment at a time, each tied to its numbers. After
seven experiments (Line cuts, GIXOS and the diffuse track, GISAXS, Reflectivity, GID, EXAFS, Fluorescence; the notes
`2027-01-01-experiment-formulas.md`, `-gid-formulas.md`, `-fluorescence-exafs-formulas.md`), this wave writes the last
three of `chains.EXPERIMENTS`: Alignment, Dynamics and burns, and the timeline. First it records one value the record
lacked, #969 item 24: GID's calibrated S4–detector distance. The owner's words for #960: "auto-generated latex and
other provenance metadata that fully explain the mathematical operations performed on the data". No number in any data
file changes: the formulas are written down, and no reduction changes.

## GID's distance in the record (#969 item 24)

- **`Provenance.results`** (new, the record's last field; `PROVENANCE_VERSION` 4): a dict of what the reduction found
  and then used, `{}` where it found nothing the record needs. A record of version 3 reads back with it empty.
  `to_dict` writes it and `from_dict` reads it by keyword, after `background_factor`.
- **A pinhole GID map** keeps `distance_mm`, `distance_error_mm` and `distance_source` (`gid.distance_results` of
  the map's `info['join']['distance']`, passed by `Experiment.gid` to `gid.provenance`): 'calibrated' with
  `set_distance`'s value and error; 'set' for a distance typed (or the worksheet's Fit), no error; 'header' for the
  frames' header value (None where the headers differ), no error. The legacy patch keeps none.
- **The derivation** (`Context.results`, from the record or its frames' part) writes D̂_p = value ± error in the
  Pinhole map's formula, D_p = D_p^hdr = value for the header's, and the value typed even where no recipe says it.
  The step's values show `D_p`. A record without it writes D̂_p as a symbol, as before, and says it was made before.

**Checked on the synthetic pinhole set (measured).** I77's set (one level of 11 frames drawn at 271 mm, header
276 mm, seed 1): calibrated, the record holds 271.44 ± 0.42 mm, equal to the map's `info['join']['distance']`, and
the map's bins are p/D wide at it (1e-12). 'header' keeps 276 mm and a typed 265.9 mm keeps 265.9 mm, both without an
error. The formula shows the value ± error for the record and for its JSON read back (I78).
