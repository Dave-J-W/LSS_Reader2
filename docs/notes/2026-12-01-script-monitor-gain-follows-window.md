# A script with no monitor_gain= follows the window: the Monc gain is on

- **Date, who:** 2026-12-01, questor. Asked of the owner for #308 (item 6, #294).
- **Answer:** Yes: a script that gives no `monitor_gain=` now applies the Monc gain, like the window (since #294), so scripts and the window reproduce the same files. Old scripts that relied on the gain being off need `monitor_gain=` set explicitly to keep their numbers.
- **How it is known:** the owner's answer only; the window's default is as stated in the issue, not rechecked.
- **Numbers that changed:** script outputs change when no `monitor_gain=` is given: OUTPUT_DECISIONS must be updated (it currently records "off" for scripts), and the change belongs in the release notes.
