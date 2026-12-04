# Verification

## v0.2.0 — December 4, 2026

The expanded local suite passes **34 tests**, covering CLI and native form callbacks. New checks cover overlapping dated venue contradictions, explicit date types, editing all record kinds, full before/after snapshots, required correction reasons, integrity states, same-byte repair, preserving links as copies, backup/restore equality, malicious paths and checksums, invalid record preservation, injected disk-full/write/replace failures, and an abruptly terminated writer. Crash recovery succeeds into a new folder while preserving the corrupt or locked source case.

`scripts/check_windows_ui.py` created a private Windows desktop and rendered fictional cases at Tk scaling 1.333333 and 2.0 (100% and 150% text scaling), at 1140x780 and 820x680. Screenshots exposed and verified the fix for a details pane squeezed offscreen. Keyboard Space selection and Tab traversal were exercised on the private desktop. This did not switch the active desktop, send shared keyboard/mouse input, or operate other applications. Optional Pillow was already installed and is used only for developer screenshot encoding.

The updated release workflow tests Python 3.11 and 3.14, checks all files in extracted source packages, and builds portable x64 executables from pinned project build tools. `scripts/release_windows.py verify` checks the PE architecture and manifest, runs the actual bundled CLI through demo, report, correction/history, integrity and backup/recovery, and runs the actual windowed executable's hidden form check on a private desktop. The subprocess PATH excludes Python and its Python environment variables are removed. Release publication downloads assets and compares their exact bytes before making the draft public.

Remaining limits: manual mouse interaction, screen-reader interoperability, every DPI/Windows configuration, real hardware power-loss behavior, code signing and installer lifecycle were not verified. The program has no installer, encryption, automatic collection or outreach. Revision history is local and editable by someone who can edit case files; it is not a forensic authentication mechanism. Bundles include Python/Tcl/Tk/PyInstaller notices and are unsigned. No real private case files were used.

Reproduce checks with `python -m unittest discover -s tests -v`; see README for source/binary verification commands. Render artifacts, build environments, local case fixtures and logs remain under ignored project paths.

## Historical v0.1 delivery — December 3, 2026

Project: [SeanShaffer88/MissingPiece](https://github.com/SeanShaffer88/MissingPiece).

No existing MissingPiece folder was present. All implementation, fixtures, documentation and logs were created inside this project. Python 3.15.2 and Tk 9.0 were already installed. No dependency installs, global configuration changes, desktop input, network requests, uploads, outreach, or reads of private case files were used.

## Passed

The publication build passed **15 tests in 3.301 seconds**, exit 0, on Python 3.15.2 / Tk 9.0 on Windows. This includes a portable-launcher regression check. Run `python -m unittest discover -s tests -v` to reproduce checks; local test logs are excluded from Git.

- Real JSON CLI subprocesses cover create/read/report, copied and linked evidence, notes without source reads, exact duplicates, persisted hashes, confirmed/guess changes, explicit reversible exclusions, invalid dates, invalid sources, damaged JSON, existing-case preservation and a busy case lock.
- Repeated CLI reports are byte-identical for unchanged data.
- The fictional school-dance fixture demonstrates overlapping dates without a conflict, disjoint dates with a conflict, venue disagreements, three plausible possibilities, and source-backed next clues.
- Expected elimination is 1.333333 for the demo's 2/1 date and venue splits, with conditional minimum elimination 1. The month clue eliminates zero. Missing predictions block scoring; zero and one remaining possibility are handled.
- Hidden native GUI tests construct all six tabs, submit the actual evidence/claim/possibility/clue forms, save records, and render row details. The root remains unmapped.
- The exact shipped `Start Missing Piece.cmd` is invoked in a separate subprocess with a disposable case and `--smoke-test`; it displays no windows and returns exit 0. This caught and fixed the batch-file Python PATH issue. The launcher supports `py -3`, PATH, or an optional project-local interpreter path, and preserves the exit status. A separate check exercises startup without the local override using an isolated process PATH.
- The generated example's copied attachment was independently hashed against its saved SHA-256. It contains 3 evidence items, 5 claims, 3 flagged pairs, and 3 ranked clues. The duplicate ticket is stored once. Generate a fresh copy with the demo command; generated case JSON, local source paths and reports are excluded from Git.

## Not verified / limits

- No foreground or visible-window inspection, mouse/keyboard interaction, high-DPI layout, screen-reader audit, or manual double-click was performed, to respect the shared-desktop constraint. The same launcher and actual form callbacks were exercised offscreen.
- There is no standalone executable or installer. Other machines need Python 3.11+ with Tk. Python 3.15.2 / Tk 9.0 on Windows was tested; the full Python-version matrix was not verified. The interpreter override is optional and ignored by Git.
- Storage is plain local files, not encrypted. Local folder choice matters if another app syncs that folder. Original paths remain in provenance. No network functionality exists in the app.
- No automated investigation, OCR, semantic interpretation, source verification, fuzzy duplicates, automatic monitoring of linked files, or automatic hypothesis elimination is implemented. Next clues and predictions are entered by the user. Elimination estimates assume equal weights and a reliable answer to a represented question.
- Atomic saves and case locking were checked through normal entry points; power loss and disk-full failure injection were not performed. A single previous JSON revision is retained, not a full undo history.

No remaining delivery blockers.
