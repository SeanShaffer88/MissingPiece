# Missing Piece

Keep a timeline of evidence, separate facts from guesses, and decide what to check next.

**On this page:** [Start here](#start-here) · [Screenshots](#screenshots) · [Guide](#help-and-reference) · [Changelog](CHANGELOG.md)

## Start here

Choose the Windows x64 app ZIP for everyday use, or the source ZIP if you want to develop it.

[Downloads](https://github.com/SeanShaffer88/MissingPiece/releases)

## Screenshots

![Missing Piece with its Overview, Timeline, and Evidence tabs](docs/screenshots/missing-piece-0.2.0-start.png)

Captured from Missing Piece 0.2.0 on Windows. No personal case is open.

## Help and reference

<details>
<summary>Usage and troubleshooting</summary>

A local Windows notebook for reconstructing an old event from evidence you choose to add. Keep a sourced timeline, distinguish confirmed claims from guesses, review contradictions, and decide which clue would narrow your possibilities most.

Missing Piece runs offline with no accounts, uploads, automatic investigation, or outreach. Version 0.2 uses Python's standard library and native Tk widgets, with the same core workflows available through a deterministic JSON CLI.

Download the **windows-x64.zip** from the [latest release](https://github.com/SeanShaffer88/MissingPiece/releases/latest), extract the whole folder, and open **MissingPiece.exe**. This portable package bundles Python and Tk; no Python installation or global settings changes are needed. Keep the `_internal` folder beside both executables. **MissingPiece-CLI.exe** provides the same JSON CLI, e.g. `MissingPiece-CLI.exe cli --case PATH`. The executables are unsigned. The source ZIP remains available for users who prefer their own Python.

## Get started on Windows

For running from source: **Python 3.11 or newer with Tcl/Tk**, included in the standard Windows Python installer. The source app has no pip dependencies. The portable x64 package bundles its runtime; an installer is not required.

Clone this repository or download and extract its ZIP:

For versioned packages with SHA-256 checksums, use the [latest release](https://github.com/SeanShaffer88/MissingPiece/releases/latest). The `windows-source.zip` requires Python/Tk; `windows-x64.zip` includes it.

```powershell
git clone https://github.com/SeanShaffer88/MissingPiece.git
cd MissingPiece
py -3 -m missingpiece gui
```

To try the invented example without adding any personal evidence:

```powershell
py -3 -m missingpiece demo --case '.\cases\fictional-dance'
py -3 -m missingpiece gui --case '.\cases\fictional-dance'
```

The demo command needs a new case folder; it refuses to overwrite an existing case. The sample ticket is fictional, and no personal case files are included in this repository.

## Start

Double-click **Start Missing Piece.cmd** in this folder. Choose **Fictional demo** and a new folder to explore the invented school-dance case, or **New case** to create an empty case. **Open case** selects a folder containing `case.json`.

The launcher tries the Windows `py -3` launcher, then `python`. If neither is available through PATH, create `python-path.txt` beside the launcher containing the full path to your Python executable on one line, without quotes. This local override is ignored by Git. No global PATH or settings are changed.

From PowerShell in this project:

```powershell
python -m missingpiece gui
python -m missingpiece gui --case '.\cases\fictional-dance'
```

Use a new folder for each case. Existing cases are never replaced by Create or Demo. All buttons write immediately to that case folder. Refresh reads changes made through the CLI. A previous JSON revision is kept as `case.previous.json`; it is a recovery aid, not a complete history. Close other writers before restoring that file manually.

## Use it

1. Add evidence. **copy** stores the file in `attachments`; **link** records its absolute path and fingerprints it without storing a copy; **note** stores only your title, reference and notes, without reading the referenced file. File selection never searches a folder. The fingerprint is SHA-256 of the selected bytes, not a judgment about content. Identical bytes return the existing evidence ID; similar images and edited files are not deduplicated. A linked file can later move or change; the saved fingerprint is a snapshot, and this version does not monitor files or recheck them automatically.
2. Add claims under Facts & guesses or Timeline. Select supporting evidence by title. **Confirmed** means your assessment, with at least one cited evidence item; the app does not establish truth. Choose `date` as the claim type for a date-window claim, or `text` for a venue or other statement. Date bounds describe uncertainty for date claims and optional context for text claims. Use equal bounds for an exact date, or leave both empty. Notes can explain the difference between a scheduled date and what actually happened.
3. Review conflicting claims on Overview. Different text values in the same field are flagged even if their dates overlap. Date-type claims with disjoint date intervals are flagged; overlapping date intervals are compatible. Existing v0.1 claims named `date` are treated as date-type claims; other legacy fields are text. Use consistent field names for the same question and separate names for distinct events. The detector cannot infer source reliability or different contexts from prose.
4. Add plausible possibilities. Enter each prediction in a separate field/answer row, such as field `venue`, answer `School gym`. Use consistent, exact field names and values; no natural-language inference or fuzzy matching is applied. Sources are optional for possibilities, so an unsupported possibility remains visibly a hypothesis. Rule one out only after recording your own reason; you can make it plausible again.
5. Add a next clue: a question, the prediction field it would answer, why it helps, and the evidence IDs pointing to it. Select its row to read its explanation, sources, and the groups of possibilities for each answer. The app ranks clues you entered; it does not invent facts, find people, or collect evidence.

## Corrections, integrity, and recovery

**Edit selected** corrects evidence notes, claims, possibilities and clues. Every correction requires a reason and stores the full before/after values in **Revision history**. Assessment and possibility-state changes are recorded too. The history is ordered and deterministic; it is not a signed or tamper-proof audit log. v0.1 files open without a migration step; changes made before v0.2 cannot be reconstructed.

In Evidence, **Check files** explicitly reads only the chosen case's registered file evidence and compares its bytes with the saved SHA-256. Notes are not read. Results distinguish unchanged, changed, missing and unreadable files. **Repair file** selects a moved or replacement file with the exact original bytes. Different bytes are rejected; add a changed document as new evidence. **Keep a copy** turns a linked file into a local attachment without changing its evidence ID. Old attachment copies are retained for provenance and recovery.

**Back up case** creates a new local ZIP with case data, revision history, attachment files and a SHA-256 inventory. External linked files are represented by their references, without reading or bundling them. Repair changed or missing copied evidence before making a verified backup. **Restore backup** validates all paths, hashes, records and attachment fingerprints, then creates a new case folder. Existing folders are never overwritten. **Recover previous save** validates the previous JSON snapshot and copies its referenced attachments into a new folder; the original case and any stale crash lock are preserved. This works even if the current JSON is damaged.

Save failures preserve the existing case JSON and roll back newly copied attachments. A hard process interruption can leave a lock and an unregistered attachment or temporary file; recovery works without unlocking or changing the source. Backups and copies remain unencrypted local files. History retains prior values and original paths, so review the entire backup before sharing it.

## Ranking

All currently plausible possibilities receive equal weight. For N possibilities divided into answer groups of sizes g, expected eliminated is `N - sum(g*g)/N`. The guaranteed elimination is `N - largest group`. Both assume a reliable, unambiguous answer matching a represented value. They are planning estimates conditional on your list being useful, not calibrated probabilities or guarantees about reality. Missing predictions block a clue's score. No possibilities means no score; one possibility means zero elimination. Ties are ordered by clue ID. Facts do not silently eliminate possibilities.

The fictional demo has three possibilities. Date and venue each split them 2/1: expected elimination 1.333333, conditional minimum 1. Month splits them 3/0: zero. Its ticket date overlaps the broad memory window, but conflicts with a later remembered date. The exact ticket is submitted twice and stored once. Every person, institution, document and event in this fixture is invented.

## JSON CLI

Run one request per invocation. JSON goes on stdin; stdout contains one JSON object with `ok` and either `result` or `error`. Success exits 0; an operation error exits 1. Results have sorted object keys and no timestamps or random IDs, so repeating a read request produces identical output for unchanged case data. IDs increase within each collection. The CLI does not launch a GUI.

```powershell
'{"op":"create","title":"My event"}' | python -m missingpiece cli --case '.\cases\my-event'
'{"op":"add_evidence","title":"Album index","mode":"note","source":"Paper album","notes":"Date may be written on the back"}' | python -m missingpiece cli --case '.\cases\my-event'
'{"op":"add_fact","field":"date","value":"Remembered window","start":"2001-10-10","end":"2001-10-14","status":"guess","sources":["E0001"]}' | python -m missingpiece cli --case '.\cases\my-event'
'{"op":"add_hypothesis","label":"Friday dance","attributes":{"date":"2001-10-12","venue":"Gym"},"sources":["E0001"]}' | python -m missingpiece cli --case '.\cases\my-event'
'{"op":"add_clue","question":"What date is on the photo?","field":"date","explanation":"The index points to a dated photo","sources":["E0001"]}' | python -m missingpiece cli --case '.\cases\my-event'
'{"op":"report"}' | python -m missingpiece cli --case '.\cases\my-event'
```

Operations:

| Operation | Fields |
| --- | --- |
| `create` | `title` |
| `add_evidence` | `title`, `mode` (`note`, `link`, `copy`), optional `source`, `notes`; file modes require a source file |
| `add_fact` | `field`, `value`, optional `status` (`guess` by default), `start`, `end`, `sources` array, `notes` |
| `set_fact_status` | `id`, `status`; confirmed requires an existing source |
| `add_hypothesis` | `label`, `attributes` object of text values, optional `sources` array |
| `set_hypothesis_state` | `id`, `state` (`plausible`, `ruled_out`), `reason` |
| `add_clue` | `question`, `field`, `explanation`, nonempty `sources` array |
| `show` | Raw case document |
| `report` | Timeline, confirmed claims, guesses, contradictions, evidence, possibilities, ranked clues and source details |
| `edit_evidence`, `edit_fact`, `edit_hypothesis`, `edit_clue` | `id`, `changes` object, required `reason`; file paths use repair, not edit |
| `history` | Optional `id` to filter ordered before/after snapshots |
| `check_evidence` | Optional evidence `id`; omitted checks registered file evidence in this case |
| `repair_evidence` | `id`, `source` path with the same fingerprint, `reason` |
| `preserve_evidence` | Linked evidence `id`, `reason`; optional same-byte `source` |
| `backup` | `destination`: a new ZIP filename |
| `restore_backup` | `source`: backup ZIP, `destination`: a new case folder |
| `recover_previous` | `destination`: a new case folder outside the source case |

`add_fact` and `edit_fact` accept `kind` (`text` or `date`). Editing supports the original add-operation fields, except immutable IDs, file hashes and storage fields. For evidence, only title, notes and metadata-only source references can be edited. Example: `{"op":"edit_fact","id":"F0002","changes":{"value":"Corrected memory"},"reason":"Reviewed the original ticket"}`. CLI assessment changes accept an optional reason for backward compatibility; GUI assessment changes require one.

Create a fictional case using `python -m missingpiece demo --case '.\cases\new-fictional-demo'`. Demo creation refuses existing cases before writing fixtures.

## Storage and limits

Case data is ordinary local JSON and attachments, not encrypted. Choose a local folder outside cloud sync if you do not want another program syncing it. Missing Piece itself has no network code. Copy the whole case folder to back it up; linked sources stay external, while copied attachments travel with the folder. Original source paths are retained as provenance, so review them before sharing a case folder.

Writes use a case-folder lock and atomic JSON replacement. A crashed process may leave `.missingpiece.lock`; restore to a new folder or remove the lock only after verifying no writer is running. Attachments are copied and hashed before being registered. There is no delete, attachment preview, OCR, automatic extraction, arbitrary case-format import, installer, or encryption. Correction history is stored inside the case; the previous save is a separate recovery aid.

## Release workflow

`.github/workflows/release.yml` tests Windows on Python 3.11 and 3.14 for pushes to main, pull requests, tags, and manual runs. It tests an extracted source ZIP, builds a portable x64 GUI/CLI using the pinned tools in `requirements-build.txt`, checks executable architecture and hashes, and exercises the bundled app with Python removed from its process PATH. The bundled GUI smoke check runs on a private desktop. Every run retains both ZIPs and SHA-256 checksums as Actions artifacts. Only a pushed version tag publishes a GitHub release; manual runs validate without publishing.

For maintainers: update `missingpiece/__init__.py`, the changelog and `docs/releases/vX.Y.Z.md`; commit and push main; wait for checks; then push an annotated `vX.Y.Z` tag at that commit. A tag/version mismatch fails. The workflow creates a draft with assets, downloads and compares them, and only then publishes it. Existing releases are never overwritten by a rerun; inspect and reconcile a failed draft before taking further action.

To build source from a clean commit: `python scripts/release.py build`, then `python scripts/release.py verify dist/MissingPiece-0.2.0-windows-source.zip`. For executables use an isolated Windows x64 Python 3.14 environment, install `requirements-build.txt`, then run `python scripts/release_windows.py build` and `python scripts/release_windows.py verify dist/MissingPiece-0.2.0-windows-x64.zip`. `dist`, `build` and `.build-env` are ignored. Use a fresh disposable checkout for repeat builds. Packaging excludes cases and local interpreter overrides.

Optional developer UI render check: `python scripts/check_windows_ui.py` uses installed Pillow to encode screenshots and renders fictional cases on a separate Windows desktop, without switching to it or touching shared foreground windows. This checks 100%/150% text scaling, compact layout and keyboard selection/traversal. Pillow is not required or bundled by the app. Screen-reader behavior still needs human verification.

</details>

<details>
<summary>Build, tests and automation</summary>

## Verification

```powershell
python -m unittest discover -s tests -v
```

Tests use disposable fixtures inside this project's `tests` directory, exercise real CLI subprocesses, and construct the native GUI with the root withdrawn. The GUI check submits all four add forms, saves and reloads data, and renders each tab and row details without mapping a window or using desktop input. Run it separately only against a disposable case: `python -m missingpiece gui --case PATH --smoke-test` **adds test records**.

See `VERIFICATION.md` for this delivery's results and limits.

## Development and license

`missingpiece/core.py` contains persistence, validation, contradiction checks, and ranking. `missingpiece/gui.py` provides the native interface; `missingpiece/__main__.py` exposes the GUI and JSON CLI. `missingpiece/demo.py` creates the fictional example through public case operations. Tests live in `tests/test_entrypoints.py`.

See the [plain-English changelog](CHANGELOG.md). Licensed under the [MIT License](LICENSE).

</details>
