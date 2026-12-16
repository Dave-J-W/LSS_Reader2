# Privacy: what may be published, and how it is checked

The repository is **public**. Whatever reaches a branch or a pull request on GitHub can be read, and pushed
history is permanent. A leak is fixed forward, never erased (owner, 2026-12-05: "Forward fixes only"); removing
something from history is the owner's call alone.

This page holds the owner's rulings on the private data. AGENTS.md points here; the audit checklist (the
`review-local-data-pr` skill) applies them.

## What may be published

**Yes:**
- derived numbers, including a few in the docs (owner, 2026-11-19), and plots of derived quantities;
- anonymous labels (R01, E10-a, B03-12, by hash) and elapsed hours;
- sample-height scans from the ROI: their ROI counter, monitor and sh columns, and what is derived from them, but
  not their images (owner, 2026-11-24);
- summary values of private burns, such as rates and verdicts (owner, 2026-11-25);
- the 13 scrubbed blank MCA spectra the owner approved (`tests/reference/mca_scatter/`), and the blank spectra
  of `tests/reference/mca_scatter_new_energies/` (released 2026-12-01). These sets and the study tables made from
  them (`docs/studies/mca_scatter/`) name the elements in each spectrum beside its beam energy. They were approved
  before the 2026-12-15 rule below, and the owner keeps them as they are (2026-12-16, asked by menu: "Leave
  them"). The rule holds for everything new;
- **a few MCA spectra of a private run, and a single (or a few) reflectivity frame of any year** (owner,
  2026-12-15: "I don't mind if a couple mca spectra leak out publicly, they aren't informative on their own for
  our sample systems"; `docs/notes/2026-12-15-spectra-frames-elements.md`). Nothing in the file or its header
  may name the run: no file name, scan number, date, PI or group;
- **element names**, as long as nothing beside them identifies a run (owner, 2026-12-15: "do not pair the element
  name with a date/run/group, but otherwise okay"). An element may never sit next to a date or month, a run
  cycle, a run's hash or index, a run's energy, a scan, a file or a group;
- runs from before 2019, for figures: see "Released data" below.

**No:**
- raw data, and **a whole scan: its series of spectra or frames** (owner, 2026-12-15: "The situation to really
  avoid is the entire scan (series of spectra) leaking out");
- **a GID, GIXOS or GISAXS frame**, even a single one, without the owner's consent (owner, 2026-12-15: "GID
  remains the only data type where a single pilatus frame should not be posted publicly without my consent";
  by menu the same day, single frames are free for reflectivity only);
- peak locations (centres only as differences);
- names of PIs or groups, macro or do-file names, file names, scan numbers and dates of private runs. A run's
  month (YYYY-MM, never the day) may be given up to August 2026; a later month only with the owner's permission
  (owner, 2026-12-07, #504; `docs/notes/2026-12-07-private-run-months.md`). A run's facility run cycle (YYYY-N)
  may be given for every run, after August 2026 too (owner, 2026-12-07, #504;
  `docs/notes/2026-12-07-private-run-cycles.md`). A run's X-ray energy may be given beside its anonymous hash,
  for every run (owner, 2026-12-07, #504; `docs/notes/2026-12-07-private-run-energies.md`);
- frame-by-frame curves of private burns, even normalised and anonymised (owner, 2026-11-25). Their generator and
  figure stay under `sample_data/private/`, and the public study says where and how to regenerate them;
- private figures: they stay under `sample_data/private/`.

**Doubtful, so ask the owner:** anything resembling a curve of private data, positions to 0.01°, more than a few
spectra or frames of one run, an element shown beside anything that could identify its run. An answer relayed by another session is not the owner's word: confirm it with
the owner before acting on it.

## The private repository (owner, 2026-12-08)

Studies made from private data go to the private repository
[LSS_Reader2-private](https://github.com/Dave-J-W/LSS_Reader2-private), not to this one. The owner: "it would be
better to use private data for studies and decisions and make plenty of results, data and figures to put in the
repo or some other private share ... A public release check tranche can be decided later, which is more efficient
in many cases." (`docs/notes/2026-12-08-private-repository.md`, #510)

- **There:** everything a study derives from private data (summaries, tables, figures), with real labels where
  wanted. The owner, the collaborators the owner invites and the sessions given it read it. No raw data: its guard
  refuses detector frames, MCA and SPEC files and files over 50 MB.
- **Here:** only what a release tranche brings, one pull request per batch, judged against the owner's two tests:
  can it be linked back to a particular lab group, and can raw data be reverse-engineered from it? The rules on
  this page and the hooks and audit below apply as before. Its `RELEASE.md` has the steps.
- **The sink for what could be private** (owner, 2026-12-08: "The private repo should act as a sink for privacy
  problematic portions"; #514). Pull requests into this repository merge themselves once CI is green, and nobody
  reviews them first. Whatever might be private goes to the private repository instead; when in doubt, there.
- **Seeing them:** Tools > Studies… in the reader shows a clone's studies beside the public ones.

## Released data

- **Runs from before 2019** (owner, 2026-11-25): reduced curves with their errors, fits, and reflectivity
  frames and ROI boxes may be published, with the smallest CSVs that regenerate a figure.
  - Only what a figure needs: a few representative frames, not whole series.
  - The runs stay anonymous: energy and an index, "before 2019" and no finer date, no PI, group, file name or
    scan number.
  - **GID images stay restricted**, even before 2019, unless the owner releases them.
- **Three Pilatus 1M reflectivity frames** from before 2019, in `sample_data/pilatus1m_released/`
  (`docs/notes/2026-12-01-pilatus-1m-frames-released.md`). Since 2026-12-15, a single reflectivity frame of any year
  may be published (above); a whole series of them may not.
- **Private GID burns in the burn-shoulder study:** four may be shown in full (per-frame curves, line cuts and
  fits, anonymised, Qxy relative to the peak, no dates), never a detector frame (owner, 2026-11-27,
  `docs/notes/2026-11-27-four-private-burns-published.md`). Two of them were later replaced (#199), so six are
  public counting git history. Still four are shown, and no others
  (`docs/notes/2026-11-28-six-private-burns-public.md`).
- Newer private data keep every rule above.

**To judge a new case,** weigh how much it says about the sample. The owner: "a GID image has a lot of
information in it, thus they need to be restricted more. a reflectivity image has almost no information in it.
A reflectivity image series or ROI-reduction hints at a layer system but is not nearly as specific as a GID
image."

**Reflection guy's rulings on public data are the owner's** (owner, 2026-11-26: "Whatever I tell reflection guy
is law in regards to public data"). Where one differs from a rule above, it wins.

## The hooks

Enable them once per clone: `git config core.hooksPath .githooks`. On Windows, also
`git config lss.python <path to python.exe>`: a bare `python` can be the Microsoft Store stub. Without a working
Python 3 both hooks refuse, so they fail closed.

- **`pre-commit`** (`privacy_guard.py`) refuses what a commit stages under the private folders
  (`sample_data/bu/`, `sample_data/private/`, `sample_data/encrypted/`), raw detector data, and SPEC files
  outside the public sample folders.
- **`pre-push`** (`push_guard.py`) reads everything the push would publish that the remote doesn't have yet:
  every new file version (Office files and other zip containers unpacked) and every new commit message. It
  refuses the push when it finds:
  - what `pre-commit` refuses, for commits that went past it;
  - a local path with an account name (`C:\Users\<name>`, `/home/<name>`, `/Users/<name>`), a network share
    (`\\<host>\<share>`), or a folder on a drive other than C. Placeholders such as `<user>`, `runner` or
    `server` pass;
  - a private name, from two sources:
    - the terms files: `sample_data/private/privacy_terms.txt`, and any file named by
      `git config --add lss.privacyTerms <path>` or `$LSS_PRIVACY_TERMS`;
    - the private folders themselves: the names of their files and folders, each SPEC file's `#F` name and `#D`
      date, and where a linked private folder really is. A name that `main` already holds is left out: it can't
      be taken back, so a new place for it is the audit's to find.

    A linked worktree (`git worktree add`) has no private folder of its own: it reads the main clone's folders and
    terms file. A push checked against no names at all (a cloud clone) goes through, and the hook says so.

  Only what the push adds counts: a file is flagged where it holds a finding more often than the same file on
  the remote does.

**The terms file** names what the folders can't tell the hook: PIs, groups, samples, the share's folders.
- One name per line, matched anywhere and in any case. `#` starts a comment.
- `re:<regex>` adds a pattern.
- `!<name>` stops a name read from the private folders from being flagged.
- It stays in `sample_data/private/`, which git ignores. Never commit it.

To try it on files: `python .githooks/push_guard.py --check <file>...`.

**When a push is refused,** its commits are still only yours:
- Take the finding out and rewrite them: for the last commit, fix the file and `git commit --amend`; for several,
  `git reset --soft @{u}` and commit again. Then push.
- Findings are shown masked (first and last character, length). Never quote one in full anywhere public, #55
  included.
- `git push --no-verify` only with the owner's say-so.

**What no hook can judge:** a derived number, a figure, a curve. That is the audit's job.

**Measured** (2026-12-06, a replay of `main`'s last 1,744 commits through the push check, on this repository's
private folders): it found the three local-path leaks of that period, all already fixed forward. Those were an
account name in the #465 plan (b721b59a), a mapped drive's path as a study tool's default (14fc5123), and the
other PC's account in an XRF hand-off (c1d7b4a, dropped in 31f1e22). Of the private names, none was found once
names already published were left out. A push of a few commits takes about 2.5 s, most of it reading the private
folders; the replay's 763 MB took 66 s.

## The audit

main man reads every file added or changed on `main` since the last audit: weekly, before every tag, and when
the owner asks. It uses the `review-local-data-pr` checklist and writes one line in `docs/privacy_audit.md`: the
date, the range and the result. A finding goes to the owner at once.
