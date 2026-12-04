"""Explicit local backup and recovery; restoration always creates a new case."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import tempfile
import zipfile
from .validation import validate


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def operate(case, req):
    from .core import CaseError, date_range, required
    op = req["op"]
    if op == "backup":
        with case.locked():
            data = case.read()
            if any(case.check_evidence(e["id"])[0]["status"] != "ok" for e in data["evidence"] if e["mode"] == "copy"):
                raise CaseError("Repair missing or changed copied evidence before making a verified backup")
            dest = Path(required(req.get("destination"), "backup destination")).expanduser().resolve()
            if (case.folder / "attachments").resolve() in dest.parents:
                raise CaseError("Store backups outside the attachment directory")
            if dest.exists():
                raise CaseError("Backup destination exists; choose a new filename")
            dest.parent.mkdir(parents=True, exist_ok=True)
            paths = {"case.json": case.path}
            attachments = case.folder / "attachments"
            if attachments.exists():
                for p in attachments.iterdir():
                    if p.is_symlink() or not p.is_file() or p.resolve().parent != attachments.resolve() or attachments.resolve().parent != case.folder:
                        raise CaseError("Backup refuses unexpected attachment directories or external links")
                    paths["attachments/" + p.name] = p
            fd, name = tempfile.mkstemp(prefix=".missingpiece-backup-", dir=dest.parent)
            os.close(fd)
            pending = Path(name)
            try:
                hashes = {}
                with zipfile.ZipFile(pending, "w", compression=zipfile.ZIP_DEFLATED) as z:
                    for relative, path in sorted(paths.items()):
                        # Hash the same bytes being archived, without loading a large attachment into memory.
                        h = hashlib.sha256()
                        with path.open("rb") as source, z.open(relative, "w", force_zip64=True) as output:
                            while chunk := source.read(1024 * 1024):
                                h.update(chunk)
                                output.write(chunk)
                        hashes[relative] = h.hexdigest()
                    z.writestr("backup-manifest.json", json.dumps(dict(format="missingpiece-backup-1", files=hashes), sort_keys=True))
                if any(hashes.get(e["stored_path"]) != e["sha256"] for e in data["evidence"] if e["mode"] == "copy"):
                    raise CaseError("Copied evidence changed during backup; no backup published")
                # rename on Windows refuses an existing destination rather than overwriting another backup.
                pending.rename(dest)
            finally:
                pending.unlink(missing_ok=True)
            return dict(destination=str(dest), files=len(paths), sha256=digest(dest), linked_files="References only; external linked files are not included")
    destination = Path(required(req.get("destination"), "new case destination")).expanduser().resolve()
    if destination.exists():
        raise CaseError("Recovery destination must be a new folder; existing data is never replaced")
    if op == "recover_previous" and (destination == case.folder or case.folder in destination.parents):
        raise CaseError("Restore into a new folder outside the source case")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".missingpiece-restore-", dir=destination.parent) as staging:
        staged = Path(staging) / "case"
        staged.mkdir()
        if op == "recover_previous":
            # Read one immutable snapshot; no write lock or source mutation is needed.
            # This also allows recovery when a crashed writer left its lock behind.
            previous = case.folder / "case.previous.json"
            try:
                raw = previous.read_bytes()
                data = json.loads(raw)
            except (OSError, ValueError) as exc:
                raise CaseError(f"Previous revision could not be read: {exc}") from None
            validate(data, CaseError, date_range)
            (staged / "case.json").write_bytes(raw)
            for e in data["evidence"]:
                if e["mode"] == "copy":
                    source = case.attachment(e["stored_path"])
                    if not source.is_file() or digest(source) != e["sha256"]:
                        raise CaseError("Previous revision has missing or changed attachments; original case preserved")
                    target = staged / e["stored_path"]
                    target.parent.mkdir(exist_ok=True)
                    shutil.copyfile(source, target)
        else:
            source = Path(required(req.get("source"), "backup source")).expanduser().resolve()
            try:
                with zipfile.ZipFile(source) as z:
                    names = z.namelist()
                    if len(names) != len(set(names)):
                        raise CaseError("Backup contains repeated paths")
                    for name in names:
                        parts = PurePosixPath(name).parts
                        allowed = name in ("case.json", "backup-manifest.json") or (len(parts) == 2 and parts[0] == "attachments" and parts[1] not in (".", ".."))
                        if not allowed or "\\" in name or ":" in name or PurePosixPath(name).is_absolute() or str(PurePosixPath(name)) != name:
                            raise CaseError("Backup contains an unsafe or unexpected path")
                    manifest = json.loads(z.read("backup-manifest.json"))
                    if not isinstance(manifest, dict) or manifest.get("format") != "missingpiece-backup-1" or not isinstance(manifest.get("files"), dict):
                        raise CaseError("Invalid backup manifest")
                    if set(names) != set(manifest["files"]) | {"backup-manifest.json"} or "case.json" not in names:
                        raise CaseError("Backup inventory differs from its manifest")
                    for name, expected in manifest["files"].items():
                        target = staged / name
                        target.parent.mkdir(exist_ok=True)
                        with z.open(name) as stream, target.open("wb") as output:
                            shutil.copyfileobj(stream, output)
                        if digest(target) != expected:
                            raise CaseError("Backup checksum mismatch; recovery cancelled")
            except (zipfile.BadZipFile, KeyError, ValueError, RuntimeError, NotImplementedError) as exc:
                if isinstance(exc, CaseError):
                    raise
                raise CaseError(f"Invalid backup: {exc}") from None
        from .core import Case
        restored = Case(staged)
        restored.read()
        if any(restored.check_evidence(e["id"])[0]["status"] != "ok" for e in restored.read()["evidence"] if e["mode"] == "copy"):
            raise CaseError("Restored attachment failed its recorded fingerprint check")
        staged.rename(destination)
    return dict(destination=str(destination), recovered=True, original_preserved=True)
