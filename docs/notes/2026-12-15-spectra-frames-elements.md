# A few MCA spectra, single reflectivity frames and element names may be public; whole scans may not

- **Date, who:** 2026-12-15, the owner, recorded by main man.
- **The owner:** "I don't mind if a couple mca spectra leak out publicly, they aren't informative on their own for
  our sample systems. The situation to really avoid is the entire scan (series of spectra) leaking out. GID
  remains the only data type where a single pilatus frame should not be posted publicly without my consent."
- **By menu, the same day:**
  - element names: "do not pair the element name with a date/run/group, but otherwise okay";
  - which single Pilatus frames are free: "Reflectivity only". GIXOS and GISAXS frames, like GID frames, still
    need the owner's consent.
- **What changes in `docs/PRIVACY.md`:**
  - **Yes:** a few MCA spectra of a private run, and a single (or a few) reflectivity frame, of any year. A
    published spectrum or frame carries no file name, scan number, date, PI or group, in its file or its header.
  - **Yes:** naming an element, as long as nothing beside it identifies a run. That rules out a date or month, a
    run cycle, a run's hash or index, a run's energy, a scan, a file and a group.
  - **No:** a whole scan, meaning its series of spectra or frames.
  - **Ask the owner:** any GID, GIXOS or GISAXS frame.
- **What does not change:** the other identifiers stay private (names, file names, scan numbers, dates). Peak
  locations stay differences only. Studies on private data still go to LSS_Reader2-private first. The hooks
  still refuse raw MCA and frame files outside the public sample folders, so a spectrum or frame comes in on
  purpose, by a pull request, as a figure, a scrubbed table or a file in a public sample folder.
- **Today's audit** (`docs/privacy_audit.md`, 2026-12-14) removed a test comment that paired an element with a
  private run's energy. That pairing stays forbidden under this ruling.
- **How it is known:** the owner's words and menu answers.
