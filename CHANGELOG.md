# Changelog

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
