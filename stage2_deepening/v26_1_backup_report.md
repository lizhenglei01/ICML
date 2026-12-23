# V2.6.1 local snapshot report

Date: 2026-12-22. This is an offline local snapshot attempt; no model calls, branch changes, commits, or pushes were made.

## Source state

- `/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/` is not a Git repository. Its file inventory is recorded in `stage2_file_inventory.txt`; working-tree copy is in `stage2_deepening/` (copy was interrupted during slow traversal and completeness is unverified).
- `/mnt/docker_disk/tmp/data/ICM2027/`: branch `stage2-v26-review`, HEAD `381f2c599bbb2ba47e7d7550db7b7524679e11f2`; tracked baseline archive, current status, tracked path inventory, and unstaged/staged diffs are recorded alongside this report. The status contains modified grader truth/cases and adapter files plus extensive untracked content (133 status entries). The diff files capture tracked changes only; untracked payloads are not all included.

## Included metadata and scope

Runtime versions: Python 3.13.5, pip 26.1.1, LibreOffice 7.3.7.2. The Git HEAD archive was started but completion is not verified. Large original artifacts, live runs, traces, SQLite databases, and submission workbooks are intentionally excluded and listed in `large_sensitive_inventory.md`. This snapshot is therefore not a complete experiment archive.

## Security and recovery

No original key file, `/home/lzl/.config/deepseek/env`, or temporary auth copy was intentionally accessed or copied. A complete secret/privacy scan and CLEAN result were not established. SHA-256 manifest and independent temporary restore validation remain pending because source traversal/archive operations did not complete within the available run. Do not treat this snapshot as verified recoverable.

The backup destination is under `/media/lzl/Lenovo`, the same mounted Lenovo volume as the stage2 source; it remains exposed to the same single-disk failure. The other source is on `/mnt/docker_disk`.
