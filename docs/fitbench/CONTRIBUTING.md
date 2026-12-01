# Contributing data to the fitbench

Fitbench compares fluorescence-line fitting methods on data whose truth is known. Contributed data widen what
it can test: blanks, real spectra with a stated line, series, reference standards and detector responses.

**Contributions are private first.** Your data stay in your own data folder and never enter the repository,
not even while it is private. You commit one file, a **manifest**, that describes the data and gives each file's
SHA-256. The bench's runner reads the data where they are, on a machine that holds them, and only summary
numbers enter `results/`, under anonymous labels, and only if you allow it (`publish_derived`).

## 1. Write a manifest

A manifest is a JSON file. Every path in it is **relative to your data folder**, with forward slashes. It holds
no local path, no name and no e-mail: you are known by a handle.

This example is made up (the handle, the files and their hashes are invented):

```json
{
  "schema_version": 1,
  "id": "sdd_br_lines_15kev",
  "contributor": "beam-fan_7",
  "kind": "real_lines",
  "title": "Br lines on a silicon drift detector",
  "elements": ["Br"],
  "experiment": "XFNTR curve",
  "detector": {"type": "silicon drift", "model": "four-element SDD", "channels": 2048},
  "beam": {"energy_keV": 15.0},
  "readout": {"mode": "sum of four elements", "live_time_s": 9.5, "real_time_s": 10.0},
  "calibration": {"offset_keV": 0.0, "gain_keV_per_channel": 0.0101,
                  "method": "elastic line placed at the beam energy"},
  "files": [
    {"path": "br_curve/point_01_mca", "format": "mca",
     "sha256": "3f1c0d6e9a8b7c6d5e4f30211203f4e5d6c7b8a9f0e1d2c3b4a5968778695a4b",
     "truth": {"line": "Br Ka", "energy_keV": 11.92}},
    {"path": "br_curve/point_02.csv", "format": "csv",
     "sha256": "a0b1c2d3e4f5061728394a5b6c7d8e9f00112233445566778899aabbccddeeff",
     "reference": {"line": "Br Ka", "amount": 1.5, "unit": "ions per nm2", "uncertainty": 0.1}}
  ],
  "terms": {"licence": "collaborators only, no redistribution", "access": "collaborators"},
  "publish_derived": true
}
```

### The fields

| field | required | what it holds |
|---|---|---|
| `schema_version` | yes | `1` |
| `id` | yes | a short lower-case name for the contribution: letters, digits and single underscores |
| `contributor` | yes | your handle: 2 to 39 letters, digits, `-` or `_`. Never a name or an e-mail (an `@` is refused) |
| `kind` | yes | `blanks` (excitation scatter only), `real_lines` (spectra with a stated line), `series` (a Qz, time or dose series with a stated line), `standard` (a reference standard), `detector_response` (a line measured for the detector's shape) |
| `detector` | yes | `type` (required); `model`, `channels` (the number of channels), `elements` (detector elements, 1 to 64), `note` |
| `beam` | yes | `energy_keV` (1 to 100 keV); `note` |
| `readout` | yes | `mode` (e.g. "one element", "sum of four elements"); `live_time_s`, `real_time_s`, `note` |
| `calibration` | yes | `offset_keV` (−2 to 2) and `gain_keV_per_channel` (0.0001 to 0.1); `quadratic_keV`, `method`, `note` |
| `files` | yes | one entry per file, below |
| `terms` | yes | `licence` (your terms, in words) and `access` (`private`, `collaborators` or `public`); `note` |
| `publish_derived` | yes | `true` if numbers derived from the data (scores, rates, verdicts) may be published, else `false` |
| `title`, `elements`, `experiment`, `note` | no | a title; the element symbols present (`["Br", "Zn"]`); the experiment type; a note |

Each file entry has:

| field | required | what it holds |
|---|---|---|
| `path` | yes | the path relative to your data folder, with forward slashes, e.g. `br_curve/point_01_mca` |
| `sha256` | yes | the file's SHA-256, 64 hexadecimal characters |
| `format` | yes | `mca` (a SPEC MCA file, as the reader reads it) or `csv` (`#` comment lines, a header, then `energy_keV,counts` rows) |
| `truth` | no | what is known exactly: `line` (e.g. `"Br Ka"`), `energy_keV`, `amount`, `unit`, `uncertainty`, `source`, `note` |
| `reference` | no | the same fields, for a reference value (e.g. a certificate) |
| `note` | no | a note |

The kinds `real_lines`, `series` and `detector_response` state each file's line; a `standard` gives each file's
certified amount (`reference.amount`); a blank states no line. Counts are raw whole counts, not normalised.

To get a file's SHA-256:

    python -c "import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], 'rb').read()).hexdigest())" FILE

or `certutil -hashfile FILE SHA256` on Windows, `sha256sum FILE` on Linux and `shasum -a 256 FILE` on macOS.

## 2. Run the check

From the repository root, with your data folder as the second argument:

    python -m fitbench.contrib my_manifest.json DATA_FOLDER

It prints each problem in plain words and ends with "the contribution is good" when there are none. From Python:
`fitbench.contrib.check(manifest, data_root)` returns the list of problems (empty: good). The check only reads:
it writes no file, cache or log. Its problems name the field, never the offending value.

The check refuses:
- a manifest that is not JSON, a missing or unknown field, a wrong `schema_version`;
- a contributor that is not a handle (an `@`, spaces, a name);
- an unknown kind or format (detector images are not taken), a hash that is not 64 hexadecimal characters,
  a missing line or amount where the kind needs one;
- a file path that is absolute, has a drive letter, is a UNC or network path, holds a backslash, `..`, `~`,
  a `:`, an empty or `.` part, names the same file twice, or leads outside the data folder through a link;
- any field that looks like a path of a machine (a drive, a share, a home or system folder, `~/`,
  `%USERPROFILE%`, `$HOME`, a `Documents/…` path), or that holds the account name of the machine running the
  check (read from the environment at check time and never kept);
- a file that is missing, a folder, unreadable, not what its SHA-256 says, or not readable in its format (an
  MCA file the reader's MCA reader cannot read, a table that is not two numeric columns);
- implausible numbers: a beam energy outside 1 to 100 keV, a gain or an offset out of range, a line at or
  above the beam energy, a live time longer than the real time, negative, fractional or all-zero counts, a
  channel above 10¹² counts, a channel count outside 64 to 65536 or unlike `detector.channels`, table
  energies outside −2 to 100 keV or not increasing.

## 3. Open a pull request with only the manifest

- Put the manifest at `data/<id>/manifest.json` (the `id` of the manifest).
- Run the check once more, then commit **only the manifest**: never a spectrum, a detector image, a local path
  or anything else from your data folder. Look at `git status` before you commit.
- Open the pull request. Say where the bench can read the data (for a private contribution: the machine or
  collaborator that holds them), never as a path in the repository.

Once merged, `fitbench.contrib.register(manifest)` makes the manifest a data source of the registry (status
`contributions`, its data held by you), and the runner can run the methods on it where the data are.
