# Private data: where studies on it could live, and where encryption helps

- **Date, who:** 2026-12-08, reader supervisor (cloud), asked by the owner: "the private data issue is a huge
  thorn in our side. I need to see studies on private data but don't want to sidestep copyright by including
  raw private data in the repo. Most studies make data and figures that are acceptable to share, only a few
  don't; depends on whether or not the data can be linked back to a particular lab group or reverse-engineered.
  I have used encryption before and perhaps that would help in some cases; i don't know how to make that easy
  for me and my collaborators. Because it would be better to use private data for studies and decisions and
  make plenty of results, data and figures to put in the repo or some other private share (another private
  repo? encrypted?). A public release check tranche can be decided later, which is more efficient in many
  cases."
- **Answer:** a proposal, below. Nothing is set up or changed; the owner decides.
- **How it is known:** reading only (`docs/PRIVACY.md`, the transfer branch `claude/local-data-mca-encrypted`,
  the privacy skills and hooks), with counts from `git log` and #55 on 2026-12-08.

## Why it hurts now

The public repository is the only shared place, so every output has to be judged publishable before it is
committed. That means anonymous labels and private keys per study (`private-data-handoff`), the owner's look
before a push (#457, 2026-12-08), the pre-push guard, and main man's audit of every added file. Since
2026-11-27 privacy has taken 21 commits, 28 notes and 27 of #55's 271 comments. Eight studies keep figures only
on the owner's PC, where collaborators can't see them.

## Proposal: three places, and publication in tranches

| Place | Holds | Who reads it |
|---|---|---|
| The owner's PC, or the institution's storage | Raw private data, as now | The owner and the PC sessions; collaborators through the institution's share |
| A **private** GitHub repository beside LSS_Reader2 | Everything studies make from private data: tables, figures, notes, with real labels where wanted | The owner, invited collaborators, the sessions given it |
| The public repository | Code, tests, public data, and the released tranches | Everyone |

- Study scripts write to the private repository's clone (`--out`), and their outputs are committed there with
  no per-push review.
- Each study folder states its release status on one manifest line: `private`, `candidate`, `released <sha>`,
  or `never` with the reason.
- **A release tranche** is one pull request into the public repository that copies the `candidate` items,
  judged once against the owner's two tests: can it be linked to a lab group, and can raw data be
  reverse-engineered from it? The push guard stays as the backstop, and the audit covers the tranche.
- Raw data go into neither repository. In the private one, the `pre-commit` check's detector-data and SPEC
  rules keep them out.
- Cloud sessions given the private repository can read derived private results. Today they can't without the
  encrypted branch.
- Data from other groups can keep anonymous labels even in the private repository if the collaborators go
  beyond the beamline's staff.

## Where encryption helps

- **For the few outputs only named people may read, and for raw data sent over a channel you don't control.**
  `age` (<https://github.com/FiloSottile/age>) is one small program for Windows, macOS and Linux. It encrypts
  to several people at once and takes SSH public keys as recipients. GitHub publishes every account's keys at
  `https://github.com/<user>.keys`, so encrypting for collaborators needs no new keys and no shared
  passphrase: `age -R recipients.txt -o bundle.tar.age bundle.tar`, and each of them decrypts with their own
  SSH key (`age -d -i <their key> bundle.tar.age`).
- **Not as the routine path on the public repository.** Ciphertext there can be downloaded by anyone, forever,
  and rests on a single passphrase. That describes the transfer branch of 2026-11-25: OpenSSL AES-256-CBC with
  PBKDF2, 141 MB, the key in a cloud environment's settings. Once a private repository exists, that bundle can
  move into it and the public branch can go (the owner's call; forks and caches may keep the objects).
