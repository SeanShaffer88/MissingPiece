# Missing Piece

A local Windows notebook for reconstructing an old event from evidence you choose to add. Keep a sourced timeline, distinguish confirmed claims from guesses, review contradictions, and decide which clue would narrow your possibilities most.

Missing Piece runs offline with no accounts, uploads, automatic investigation, or outreach. Version 0.1 uses Python's standard library and native Tk widgets, with the same core workflows available through a deterministic JSON CLI.

## Get started on Windows

Requirements: **Python 3.11 or newer with Tcl/Tk**, included in the standard Windows Python installer. There are no pip dependencies and no standalone executable or installer yet.

Clone this repository or download and extract its ZIP:

For a versioned package with SHA-256 checksums, use the [latest release](https://github.com/SeanShaffer88/MissingPiece/releases/latest). Release packages contain Python source and still require Python/Tk.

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
2. Add claims under Facts & guesses or Timeline. Use evidence IDs such as `E0001`, separated by commas. **Confirmed** means your assessment, with at least one cited evidence item; the app does not establish truth. Date bounds describe your uncertainty. Use equal bounds for an exact date, or leave both empty for undated claims. Notes can explain the difference between a scheduled date and what actually happened.
3. Review conflicting claims on Overview. Different text values in the same field or disjoint date intervals are flagged. Overlapping date intervals are compatible. The detector compares fields, not the meaning of prose: use consistent field names for the same question and separate names for distinct events. It cannot infer whether a source is reliable or whether two statements refer to different contexts.
4. Add plausible possibilities. Enter their predictions as `date=2001-10-12; venue=School gym`. Use consistent, exact field names and values; no natural-language inference or fuzzy matching is applied. Sources are optional for possibilities, so an unsupported possibility remains visibly a hypothesis. Rule one out only after recording your own reason; you can make it plausible again.
5. Add a next clue: a question, the prediction field it would answer, why it helps, and the evidence IDs pointing to it. Select its row to read its explanation, sources, and the groups of possibilities for each answer. The app ranks clues you entered; it does not invent facts, find people, or collect evidence.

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

Create a fictional case using `python -m missingpiece demo --case '.\cases\new-fictional-demo'`. Demo creation refuses existing cases before writing fixtures.

## Storage and limits

Case data is ordinary local JSON and attachments, not encrypted. Choose a local folder outside cloud sync if you do not want another program syncing it. Missing Piece itself has no network code. Copy the whole case folder to back it up; linked sources stay external, while copied attachments travel with the folder. Original source paths are retained as provenance, so review them before sharing a case folder.

Writes use a case-folder lock and atomic JSON replacement. A crashed process may leave `.missingpiece.lock`; remove it only after verifying no writer is running. Attachments are copied and hashed before being registered. A disk failure could leave an unregistered attachment; the app preserves an existing attachment target rather than overwriting it. The previous JSON revision may still reference data you changed. There is no delete, full revision history, attachment preview, OCR, automatic extraction, import of arbitrary case formats, executable installer, or encryption in this first version. Incorrect claims can be demoted to guesses and explained with a new sourced claim.

## Verification

```powershell
python -m unittest discover -s tests -v
```

Tests use disposable fixtures inside this project's `tests` directory, exercise real CLI subprocesses, and construct the native GUI with the root withdrawn. The GUI check submits all four add forms, saves and reloads data, and renders each tab and row details without mapping a window or using desktop input. Run it separately only against a disposable case: `python -m missingpiece gui --case PATH --smoke-test` **adds test records**.

See `VERIFICATION.md` for this delivery's results and limits.

## Development and license

`missingpiece/core.py` contains persistence, validation, contradiction checks, and ranking. `missingpiece/gui.py` provides the native interface; `missingpiece/__main__.py` exposes the GUI and JSON CLI. `missingpiece/demo.py` creates the fictional example through public case operations. Tests live in `tests/test_entrypoints.py`.

See the [plain-English changelog](CHANGELOG.md). Licensed under the [MIT License](LICENSE).

## Release workflow

`.github/workflows/release.yml` tests Windows on Python 3.11 and 3.14 for pushes to main, pull requests, tags, and manual runs. After tests pass it builds a source ZIP, checks its manifest and hashes, then runs the tests from the extracted archive. Every run retains the ZIP and SHA-256 checksum as an Actions artifact. Only a pushed version tag publishes a GitHub release; manual runs validate without publishing.

For maintainers: update `missingpiece/__init__.py`, the changelog and `docs/releases/vX.Y.Z.md`; commit and push main; wait for checks; then push an annotated `vX.Y.Z` tag at that commit. A tag/version mismatch fails. The workflow creates a draft with assets, downloads and compares them, and only then publishes it. Existing releases are never overwritten by a rerun; inspect and reconcile a failed draft before taking further action.

To build locally from a clean commit: `python scripts/release.py build`. Verify the resulting ZIP with `python scripts/release.py verify dist/MissingPiece-0.1.0-windows-source.zip` (use the current version's filename). `dist` is ignored; use a fresh disposable checkout for a repeat build. Packaging uses an explicit source/docs/test inventory and excludes case folders and local interpreter overrides.
