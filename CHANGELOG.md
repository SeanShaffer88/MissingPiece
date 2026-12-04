# Changelog

## 0.2.0 — December 4, 2026

- Fixed missed contradictions between dated text claims. Date-window claims now have an explicit type, while v0.1 date fields remain compatible.
- Added evidence integrity checks, same-byte file repair, and keeping linked evidence as a copy without changing its ID.
- Added editing for evidence metadata, claims, possibilities and clues, with required correction reasons and ordered before/after history.
- Added verified local backup ZIPs and restoration into new folders. Previous-save recovery works with corrupt current JSON or a crash lock, preserving the source case.
- Validated each record, reference and stored path on reads and writes. Failed commits roll back newly created attachments; previous JSON saves are replaced atomically too.
- Replaced typed evidence IDs with title selection, and prediction syntax with field/answer rows. Added inline form errors, scrolling forms, wrapping toolbars and a resizable details pane.
- Verified rendered layouts and keyboard selection on a private desktop at normal and larger text scaling. The render check caught and fixed a clipped details pane.
- Added portable Windows x64 GUI and CLI executables with bundled Python/Tk, third-party notices, manifest hashes and tests with Python removed from PATH. Source releases remain available. Executables are unsigned.
- Expanded checks for corrections, malformed records, same-byte repair, backup tampering, disk-full/replace failures, abrupt process interruption, and GUI recovery.

## 0.1.0 — December 3, 2026

- Added a Windows release workflow with a Python 3.11/3.14 test matrix, source ZIPs, per-file manifests, SHA-256 checksums, tests from extracted packages, and download verification before publication.

- Added a runnable native Windows app and a deterministic JSON command line interface, using the Python already installed.
- Added local case folders, copied attachments, file references, and notes that do not read or store the referenced evidence.
- Added exact byte duplicate detection so the same evidence is not counted twice.
- Added sourced claims with confirmed or guess assessments, exact dates or uncertain date ranges, an ordered timeline, and conflicting-claim review.
- Added explicit plausible possibilities and reversible manual exclusion with a reason.
- Added next-clue ranking with visible assumptions, expected elimination, conditional minimum elimination, answer groups, explanations, and source details.
- Added an entirely fictional school-dance example and automated checks through the shipped entry points, including GUI forms tested without showing windows.
- Added case locking, atomic case saves, and a previous-file recovery copy. Existing cases are preserved on Create and Demo.
- Prepared the public repository with setup instructions, the existing MIT license, and a Windows launcher that supports the Python launcher, PATH, or a local interpreter override. Generated cases and machine-specific configuration stay out of Git.
