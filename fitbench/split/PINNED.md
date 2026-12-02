# reader_core: the reader's modules, a pinned copy

The bench uses the reader's own fits as one of its engines, so it carries a copy of the reader's modules here.
**LSS_Reader2 is their master.** Do not edit these files in this repository:
- change them in LSS_Reader2;
- then run `python scripts/sync_reader_core.py <an LSS_Reader2 checkout> [--rev <commit>]`, which copies the
  files as they are at that commit and rewrites this page.

`tests/test_reader_core_pin.py` fails when a file here differs from its blob below, or when a file is here that
is not listed. The dependency runs one way: the reader uses only the rule table the bench makes
(`reader_core/data/fit_rules.json`, shipped by the reader as `lss_core/data/fit_rules.json`), never the bench's
code. A rerun of `python -m fitbench rules` that changes the table here therefore fails the pin until the new
table is committed in LSS_Reader2 and synced back.

LSS_Reader2 commit: `{commit}`

Synced: {date}

| file here | file in LSS_Reader2 | git blob |
|---|---|---|
{rows}
