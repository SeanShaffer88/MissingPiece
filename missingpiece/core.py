"""Deterministic, offline case operations. No network or implicit file discovery."""
from contextlib import contextmanager
from copy import deepcopy
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
from .validation import validate


class CaseError(ValueError):
    pass


def required(value, name):
    if not isinstance(value, str) or not value.strip():
        raise CaseError(f"{name} must be nonempty text")
    return value.strip()


def date_range(start, end):
    if not start and not end:
        return "", ""
    if not start or not end:
        raise CaseError("Supply both date bounds; use the same date for an exact date")
    try:
        a, b = date.fromisoformat(start), date.fromisoformat(end)
    except (ValueError, TypeError):
        raise CaseError("Dates must be YYYY-MM-DD") from None
    if a.isoformat() != start or b.isoformat() != end or a > b:
        raise CaseError("Date bounds must be ordered YYYY-MM-DD dates")
    return start, end


class Case:
    def __init__(self, folder):
        required(str(folder) if folder is not None else None, "case folder")
        self.folder = Path(folder).expanduser().resolve()
        self.path = self.folder / "case.json"

    @contextmanager
    def locked(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        lock = self.folder / ".missingpiece.lock"
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise CaseError("Case is busy. If a previous process crashed, close it before removing .missingpiece.lock") from None
        try:
            os.close(fd)
            yield
        finally:
            lock.unlink(missing_ok=True)

    def read(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise CaseError("No case here. Create or open a case folder first") from None
        except (json.JSONDecodeError, UnicodeError):
            raise CaseError("Case JSON is damaged; original file was left untouched") from None
        return validate(data, CaseError, date_range)

    def save(self, data):
        validate(data, CaseError, date_range)
        temp = self.folder / "case.json.tmp"
        previous_temp = self.folder / "case.previous.json.tmp"
        try:
            with temp.open("w", encoding="utf-8", newline="\n") as f:
                json.dump(data, f, ensure_ascii=False, sort_keys=True, indent=2)
                f.write("\n")
                f.flush()
                os.fsync(f.fileno())
            if self.path.exists():
                with self.path.open("rb") as source, previous_temp.open("wb") as backup:
                    shutil.copyfileobj(source, backup)
                    backup.flush()
                    os.fsync(backup.fileno())
                os.replace(previous_temp, self.folder / "case.previous.json")
            os.replace(temp, self.path)
        finally:
            for leftover in (temp, previous_temp):
                try:
                    leftover.unlink(missing_ok=True)
                except OSError:
                    # Cleanup failure must not turn a committed save into a rollback.
                    pass

    @staticmethod
    def next_id(data, collection, prefix):
        return f"{prefix}{max((int(x['id'][1:]) for x in data[collection]), default=0) + 1:04d}"

    @staticmethod
    def sources(data, ids):
        if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids):
            raise CaseError("sources must be a list of evidence IDs")
        known = {e["id"] for e in data["evidence"]}
        if not set(ids) <= known:
            raise CaseError("Unknown evidence source ID")
        return sorted(set(ids))

    def run(self, req):
        if not isinstance(req, dict):
            raise CaseError("Request must be a JSON object")
        op = req.get("op")
        if not isinstance(op, str):
            raise CaseError("op must name an operation")
        if op == "report":
            return self.report(self.read())
        if op == "show":
            return self.read()
        if op == "check_evidence":
            return self.check_evidence(req.get("id"))
        if op == "history":
            history = self.read().get("revisions", [])
            return [r for r in history if not req.get("id") or r["after"].get("id") == req["id"]]
        if op in ("backup", "restore_backup", "recover_previous"):
            from .recovery import operate
            return operate(self, req)
        with self.locked():
            self._created_files = []
            before = None
            if op == "create":
                if self.path.exists():
                    raise CaseError("A case already exists here; it was preserved")
                data = dict(schema=1, title=required(req.get("title"), "title"), evidence=[], facts=[], hypotheses=[], clues=[])
                result = {"title": data["title"]}
            else:
                data = self.read()
                before = deepcopy(data)
            try:
                if op != "create":
                    result = self.mutate(data, req)
                    if op.startswith(("edit_", "set_")) or op in ("repair_evidence", "preserve_evidence"):
                        previous = next(item for name in ("evidence", "facts", "hypotheses", "clues") for item in before[name] if item["id"] == result["id"])
                        self.record(data, op, req.get("reason", "Assessment changed"), previous, result)
                self.save(data)
            except Exception:
                for path in self._created_files:
                    try:
                        path.unlink(missing_ok=True)
                    except OSError:
                        pass  # An unregistered file is safer than masking the commit error.
                raise
            return result

    @staticmethod
    def record(data, op, reason, before, after):
        history = data.setdefault("revisions", [])
        history.append(dict(revision=len(history) + 1, operation=op, reason=required(reason, "reason"), before=deepcopy(before), after=deepcopy(after)))

    def attachment(self, relative):
        path = (self.folder / relative).resolve()
        attachments = (self.folder / "attachments").resolve()
        if attachments.parent != self.folder or path.parent != attachments:
            raise CaseError("Attachment resolves outside the case folder")
        return path

    def keep_copy(self, source, id_):
        directory = self.folder / "attachments"
        directory.mkdir(exist_ok=True)
        if directory.resolve().parent != self.folder:
            raise CaseError("Attachment directory resolves outside the case folder")
        fd, name = tempfile.mkstemp(prefix=".missingpiece-", dir=self.folder)
        os.close(fd)
        pending = Path(name)
        try:
            shutil.copyfile(source, pending)
            with pending.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            index = 1
            target = directory / (id_ + source.suffix)
            while target.exists():
                target = directory / f"{id_}-copy{index:04d}{source.suffix}"
                index += 1
            pending.rename(target)
            self._created_files.append(target)
            return target.relative_to(self.folder).as_posix(), digest
        finally:
            pending.unlink(missing_ok=True)

    def check_evidence(self, id_=None):
        data = self.read()
        items = [self.find(data["evidence"], id_)] if id_ else data["evidence"]
        results = []
        for item in items:
            result = dict(id=item["id"], title=item["title"], status="metadata_only", expected_sha256=item["sha256"], actual_sha256=None)
            if item["mode"] != "note":
                path = self.attachment(item["stored_path"]) if item["mode"] == "copy" else Path(item["source"])
                try:
                    with path.open("rb") as stream:
                        actual = hashlib.file_digest(stream, "sha256").hexdigest()
                    result.update(actual_sha256=actual, status="ok" if actual == item["sha256"] else "changed")
                except FileNotFoundError:
                    result["status"] = "missing"
                except OSError as exc:
                    result.update(status="unreadable", error=str(exc))
            results.append(result)
        return results

    def mutate(self, d, r):
        op = r.get("op")
        if op.startswith("edit_"):
            collection, add_op, allowed = {
                "edit_evidence": ("evidence", None, {"title", "notes", "source"}),
                "edit_fact": ("facts", "add_fact", {"field", "value", "kind", "status", "start", "end", "sources", "notes"}),
                "edit_hypothesis": ("hypotheses", "add_hypothesis", {"label", "attributes", "sources"}),
                "edit_clue": ("clues", "add_clue", {"question", "field", "explanation", "sources"})
            }.get(op, (None, None, None))
            if collection is None:
                raise CaseError("Unknown edit operation")
            required(r.get("reason"), "reason for editing")
            item = self.find(d[collection], r.get("id"))
            changes = r.get("changes")
            if not isinstance(changes, dict) or not changes or not set(changes) <= allowed:
                raise CaseError("Supply supported fields in a nonempty changes object")
            updated = {**item, **changes}
            if collection == "evidence":
                if "source" in changes and item["mode"] != "note":
                    raise CaseError("Use repair_evidence to change a file reference")
                item.update(changes)
                validate(d, CaseError, date_range)
            else:
                temp = deepcopy(d)
                candidate = self.mutate(temp, {**updated, "op": add_op})
                candidate["id"] = item["id"]
                if collection == "hypotheses":
                    candidate.update(state=item["state"], reason=item["reason"])
                item.clear()
                item.update(candidate)
            return item
        if op in ("repair_evidence", "preserve_evidence"):
            required(r.get("reason"), "reason")
            item = self.find(d["evidence"], r.get("id"))
            if item["mode"] == "note":
                raise CaseError("Metadata-only evidence has no file to repair or preserve")
            if op == "preserve_evidence" and item["mode"] != "link":
                raise CaseError("Only linked evidence needs to be preserved as a copy")
            source = Path(required(r.get("source", item["source"]), "source")).expanduser().resolve()
            with source.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if digest != item["sha256"]:
                raise CaseError("Replacement bytes differ from the recorded hash. Add them as new evidence to preserve provenance")
            if op == "preserve_evidence" or item["mode"] == "copy":
                relative, copied_digest = self.keep_copy(source, item["id"])
                if copied_digest != item["sha256"]:
                    raise CaseError("Source changed during copying; repair was not saved")
                item.update(mode="copy", stored_path=relative)
            item["source"] = str(source)
            return item
        if op == "add_evidence":
            title = required(r.get("title"), "title")
            mode = r.get("mode", "note")
            if mode not in ("note", "link", "copy"):
                raise CaseError("mode must be note, link, or copy")
            notes = r.get("notes", "")
            if not isinstance(notes, str):
                raise CaseError("notes must be text")
            item = dict(id=self.next_id(d, "evidence", "E"), title=title, mode=mode, notes=notes,
                        source=str(r.get("source", "")), sha256=None, stored_path=None)
            if mode != "note":
                source = Path(required(r.get("source"), "source")).expanduser().resolve()
                if not source.is_file():
                    raise CaseError("Selected source is not a file")
                # Hash the exact bytes to be stored, so a source changed during copying
                # cannot give a stored attachment the wrong fingerprint.
                pending = None
                if mode == "copy":
                    relative, digest = self.keep_copy(source, item["id"])
                    pending = self.folder / relative
                else:
                    with source.open("rb") as stream:
                        digest = hashlib.file_digest(stream, "sha256").hexdigest()
                duplicate = next((e for e in d["evidence"] if e["sha256"] == digest), None)
                if duplicate:
                    if pending:
                        pending.unlink()
                    return dict(duplicate_of=duplicate["id"], added=False, reason="Exact SHA-256 byte match; no second evidence item added")
                item.update(source=str(source), sha256=digest)
                if mode == "copy":
                    item["stored_path"] = relative
            d["evidence"].append(item)
            return item
        if op == "add_fact":
            status = r.get("status", "guess")
            if status not in ("confirmed", "guess"):
                raise CaseError("status must be confirmed or guess")
            sources = self.sources(d, r.get("sources", []))
            if status == "confirmed" and not sources:
                raise CaseError("A confirmed fact needs at least one evidence source")
            start, end = date_range(r.get("start", ""), r.get("end", ""))
            item = dict(id=self.next_id(d, "facts", "F"), field=required(r.get("field"), "field"),
                        value=required(r.get("value"), "value"), status=status, start=start, end=end,
                        sources=sources, notes=str(r.get("notes", "")))
            item["kind"] = r.get("kind", "date" if item["field"].casefold() == "date" else "text")
            if item["kind"] not in ("date", "text"):
                raise CaseError("kind must be date or text")
            d["facts"].append(item)
            return item
        if op == "set_fact_status":
            item = self.find(d["facts"], r.get("id"))
            status = r.get("status")
            if status not in ("confirmed", "guess") or (status == "confirmed" and not item["sources"]):
                raise CaseError("Choose confirmed or guess; confirmed requires a source")
            item["status"] = status
            return item
        if op == "add_hypothesis":
            attrs = r.get("attributes")
            if not isinstance(attrs, dict) or not attrs:
                raise CaseError("attributes must be a nonempty object of field/value text")
            attrs = {required(k, "attribute field"): required(v, "attribute value") for k, v in attrs.items()}
            item = dict(id=self.next_id(d, "hypotheses", "H"), label=required(r.get("label"), "label"),
                        attributes=attrs, state="plausible", reason="", sources=self.sources(d, r.get("sources", [])))
            d["hypotheses"].append(item)
            return item
        if op == "set_hypothesis_state":
            item = self.find(d["hypotheses"], r.get("id"))
            if r.get("state") not in ("plausible", "ruled_out"):
                raise CaseError("state must be plausible or ruled_out")
            item.update(state=r["state"], reason=required(r.get("reason"), "reason"))
            return item
        if op == "add_clue":
            sources = self.sources(d, r.get("sources", []))
            if not sources:
                raise CaseError("A suggested clue needs an evidence source explaining why it is useful")
            item = dict(id=self.next_id(d, "clues", "C"), question=required(r.get("question"), "question"),
                        field=required(r.get("field"), "field"), explanation=required(r.get("explanation"), "explanation"), sources=sources)
            d["clues"].append(item)
            return item
        raise CaseError(f"Unknown operation: {op}")

    @staticmethod
    def find(items, id_):
        for item in items:
            if item["id"] == id_:
                return item
        raise CaseError("Unknown item ID")

    @staticmethod
    def report(d):
        conflicts = []
        for i, a in enumerate(d["facts"]):
            for b in d["facts"][i + 1:]:
                if a["field"].casefold() != b["field"].casefold():
                    continue
                disjoint = a["start"] and b["start"] and (a["end"] < b["start"] or b["end"] < a["start"])
                # Date intervals describe uncertainty; overlapping intervals alone are not a contradiction.
                both_dates = all(f.get("kind", "date" if f["field"].casefold() == "date" else "text") == "date" for f in (a, b))
                different = a["value"].casefold() != b["value"].casefold() and not (both_dates and a["start"] and b["start"])
                if (both_dates and disjoint) or different:
                    conflicts.append(dict(facts=[a["id"], b["id"]], field=a["field"], reason="Disjoint date ranges" if both_dates and disjoint else "Different claims for the same field"))
        candidates = [h for h in d["hypotheses"] if h["state"] == "plausible"]
        ranked = []
        for clue in d["clues"]:
            groups = {}
            missing = []
            for h in candidates:
                value = h["attributes"].get(clue["field"])
                if value is None:
                    missing.append(h["id"])
                else:
                    groups.setdefault(value, []).append(h["id"])
            n = len(candidates)
            score = round(n - sum(len(g) ** 2 for g in groups.values()) / n, 6) if n and not missing else None
            ranked.append(dict(**clue, expected_eliminated=score,
                               guaranteed_eliminated=n - max(map(len, groups.values())) if n and not missing else None,
                               remaining=n, outcomes=groups, missing_attributes=missing,
                               source_details=[dict(id=e["id"], title=e["title"], notes=e["notes"], source=e["source"]) for e in d["evidence"] if e["id"] in clue["sources"]]))
        ranked.sort(key=lambda c: (c["expected_eliminated"] is None, -(c["expected_eliminated"] or 0), c["id"]))
        return dict(title=d["title"], evidence=d["evidence"], confirmed=[f for f in d["facts"] if f["status"] == "confirmed"],
                    guesses=[f for f in d["facts"] if f["status"] == "guess"],
                    timeline=sorted(d["facts"], key=lambda f: (not bool(f["start"]), f["start"], f["id"])),
                    contradictions=conflicts, hypotheses=d["hypotheses"], next_clues=ranked,
                    ranking_assumption="Equal weight for each plausible possibility; perfect, reliable answer. Expected eliminated = N - sum(group size squared)/N. Missing attributes block scoring. Scores are planning estimates, not probabilities of truth. Facts never automatically rule out a possibility.")
