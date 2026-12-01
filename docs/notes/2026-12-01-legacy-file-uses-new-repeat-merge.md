# _ref_legacy.txt uses the new ΣN/ΣM merge of repeats

- **Date, who:** 2026-12-01, questor. Asked of the owner for #308 item 4 (#142 B2, main man's MQ-2).
- **Answer:** **No**: the contract export's `_ref_legacy.txt` is **not** written with the old mean of repeats. It uses the new merge by counts and monitors (ΣN/ΣM, F81), the same as every other export. So for scans with repeats it no longer equals a legacy file made before F81; the release notes should say so.
- **How it is known:** the owner's answer only.
- **Numbers that changed:** `_ref_legacy.txt` differs from older files where repeats were merged (before: equal-weight mean; now: pooled counts over pooled monitors).
