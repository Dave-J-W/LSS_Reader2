# XModFit's covariance loader and LSS reference, vendored for the contract tests (#377)

Copied unchanged from [coolguykerr/XModFit](https://github.com/coolguykerr/XModFit), branch `develop`, commit
`ecf7fb14f13001927cab8732ae23e118131f2aa6` (2026-12-02), under its MIT licence (`LICENSE` here, the same
copyright holders as this repository's).

| File | Its path in XModFit | What the tests use it for |
|---|---|---|
| `lss_reference.py` | `tests/lss_reference.py` | the oracle of hand-off 19's test 5: `reduce()` re-implements the corrected chain from the contract's text |
| `covariance_core.py` | `covariance_core.py` | test 6: `load_covariance` and `match_problems`, XModFit's loader of the sidecar |
| `joint_covariance.py` | `joint_covariance.py` | imported by `covariance_core` (`cholesky_with_jitter`) |

SHA-256 at the copy: `lss_reference.py` 9b5a77ff…3a, `covariance_core.py` a1c8c8ca…90, `joint_covariance.py`
9aaf959d…78. To update: fetch the same paths at a newer commit, put the commit here, and run
`pytest tests/test_xmodfit_contract.py`. Don't edit the copies: a change belongs upstream.
