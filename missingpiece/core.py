"""Deterministic, offline case operations. No network or implicit file discovery."""
from contextlib import contextmanager
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import shutil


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
        if not isinstance(data, dict) or data.get("schema") != 1 or any(not isinstance(data.get(k), list) for k in ("evidence", "facts", "hypotheses", "clues")):
            raise CaseError("Unsupported case format; original file was left untouched")
        return data

    def save(self, data):
        temp = self.folder / "case.json.tmp"
        with temp.open("w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, ensure_ascii=False, sort_keys=True, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        if self.path.exists():
            shutil.copyfile(self.path, self.folder / "case.previous.json")
        os.replace(temp, self.path)

    @staticmethod
    def next_id(data, collection, prefix):
        return f"{prefix}{len(data[collection]) + 1:04d}"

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
        if op == "report":
            return self.report(self.read())
        if op == "show":
            return self.read()
        with self.locked():
            if op == "create":
                if self.path.exists():
                    raise CaseError("A case already exists here; it was preserved")
                data = dict(schema=1, title=required(req.get("title"), "title"), evidence=[], facts=[], hypotheses=[], clues=[])
                result = {"title": data["title"]}
            else:
                data = self.read()
                result = self.mutate(data, req)
            self.save(data)
            return result

    def mutate(self, d, r):
        op = r.get("op")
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
                pending = self.folder / ".attachment.tmp"
                try:
                    if mode == "copy":
                        shutil.copyfile(source, pending)
                    digest_path = pending if mode == "copy" else source
                    with digest_path.open("rb") as stream:
                        digest = hashlib.file_digest(stream, "sha256").hexdigest()
                    duplicate = next((e for e in d["evidence"] if e["sha256"] == digest), None)
                    if duplicate:
                        return dict(duplicate_of=duplicate["id"], added=False, reason="Exact SHA-256 byte match; no second evidence item added")
                    item.update(source=str(source), sha256=digest)
                    if mode == "copy":
                        attachments = self.folder / "attachments"
                        attachments.mkdir(exist_ok=True)
                        target = attachments / (item["id"] + source.suffix)
                        if target.exists():
                            raise CaseError("Attachment target already exists; preserved for review")
                        pending.rename(target)
                        item["stored_path"] = target.relative_to(self.folder).as_posix()
                finally:
                    pending.unlink(missing_ok=True)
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
                different = a["value"].casefold() != b["value"].casefold() and not (a["start"] and b["start"])
                if disjoint or different:
                    conflicts.append(dict(facts=[a["id"], b["id"]], field=a["field"], reason="Disjoint date ranges" if disjoint else "Different claims for the same field"))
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
