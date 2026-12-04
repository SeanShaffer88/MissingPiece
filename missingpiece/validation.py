"""Strict case validation shared by normal reads, writes, and recovery."""
import re
from pathlib import PurePosixPath


def validate(data, error, dates):
    def fail(message):
        raise error(f"Invalid case: {message}; original files were left untouched")

    def text(item, key, nonempty=False):
        value = item.get(key)
        if not isinstance(value, str) or (nonempty and not value.strip()):
            fail(f"{key} must be {'nonempty ' if nonempty else ''}text")
        return value

    if not isinstance(data, dict) or type(data.get("schema")) is not int or data["schema"] != 1:
        fail("unsupported schema")
    text(data, "title", True)
    prefixes = dict(evidence="E", facts="F", hypotheses="H", clues="C")
    for collection, prefix in prefixes.items():
        items = data.get(collection)
        if not isinstance(items, list):
            fail(f"{collection} must be a list")
        seen = set()
        for item in items:
            if not isinstance(item, dict):
                fail(f"{collection} record must be an object")
            id_ = text(item, "id", True)
            if not re.fullmatch(prefix + r"[0-9]{4,}", id_) or id_ in seen:
                fail(f"invalid or repeated {collection} ID")
            seen.add(id_)
    evidence_ids = {e["id"] for e in data["evidence"]}
    for e in data["evidence"]:
        text(e, "title", True)
        text(e, "source")
        text(e, "notes")
        if e.get("mode") not in ("note", "copy", "link"):
            fail("unknown evidence storage mode")
        if e["mode"] == "note":
            if e.get("sha256") is not None or e.get("stored_path") is not None:
                fail("notes cannot have file hashes or stored paths")
        else:
            text(e, "source", True)
            if not isinstance(e.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", e["sha256"]):
                fail("file evidence needs a SHA-256 fingerprint")
            if e["mode"] == "copy":
                path = e.get("stored_path")
                if not isinstance(path, str) or "\\" in path or ":" in path:
                    fail("unsafe attachment path")
                parts = PurePosixPath(path).parts
                if len(parts) != 2 or parts[0] != "attachments" or parts[1] in (".", "..") or str(PurePosixPath(path)) != path:
                    fail("attachment path must be a file inside attachments")
            elif e.get("stored_path") is not None:
                fail("linked evidence cannot have a stored path")
    for collection in ("facts", "hypotheses", "clues"):
        for item in data[collection]:
            ids = item.get("sources")
            if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids) or not set(ids) <= evidence_ids:
                fail("unknown or malformed evidence references")
            if collection == "facts":
                text(item, "field", True)
                text(item, "value", True)
                text(item, "notes")
                dates(text(item, "start"), text(item, "end"))
                if item.get("status") not in ("confirmed", "guess") or (item["status"] == "confirmed" and not ids):
                    fail("confirmed claims require evidence; assessment must be confirmed or guess")
                if item.get("kind", "date" if item["field"].casefold() == "date" else "text") not in ("date", "text"):
                    fail("claim kind must be date or text")
            elif collection == "hypotheses":
                text(item, "label", True)
                text(item, "reason")
                attrs = item.get("attributes")
                if not isinstance(attrs, dict) or not attrs or not all(isinstance(k, str) and k.strip() and isinstance(v, str) and v.strip() for k, v in attrs.items()):
                    fail("possibility predictions must be nonempty field/value text")
                if item.get("state") not in ("plausible", "ruled_out"):
                    fail("invalid possibility state")
            else:
                for key in ("question", "field", "explanation"):
                    text(item, key, True)
                if not ids:
                    fail("clues need evidence references")
    revisions = data.get("revisions", [])
    if not isinstance(revisions, list):
        fail("revision history must be a list")
    for index, revision in enumerate(revisions, 1):
        if not isinstance(revision, dict) or revision.get("revision") != index:
            fail("revision numbers must be ordered")
        for key in ("operation", "reason"):
            text(revision, key, True)
        for key in ("before", "after"):
            if not isinstance(revision.get(key), dict):
                fail("revision snapshots must be objects")
    return data
