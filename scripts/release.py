"""Build, validate, and publish a source-only Windows release. No dependencies."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def version():
    text = git("show", "HEAD:missingpiece/__init__.py").decode("utf-8")
    return re.search(r'__version__ = "([0-9]+\.[0-9]+\.[0-9]+)"', text).group(1)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def files():
    tracked = git("ls-tree", "-r", "--name-only", "HEAD").decode().splitlines()
    names = {"README.md", "LICENSE", "CHANGELOG.md", "VERIFICATION.md", "Start Missing Piece.cmd", "requirements-build.txt"}
    names.update(p for p in tracked if (p.startswith("missingpiece/") or p.startswith("tests/")) and p.endswith(".py"))
    names.update(p for p in tracked if p.startswith("scripts/") and p.endswith(".py"))
    names.update(p for p in tracked if p.startswith("docs/releases/") and p.endswith(".md"))
    names.update(p for p in tracked if p.startswith("packaging/") and p.endswith((".py", ".spec")))
    return {p: git("show", f"HEAD:{p}") for p in sorted(names)}


def build():
    if git("status", "--porcelain", "--untracked-files=normal").strip():
        raise ValueError("Commit or preserve uncommitted inputs before building a release")
    v = version()
    tag = os.environ.get("RELEASE_TAG", "")
    if tag and tag != f"v{v}":
        raise ValueError("Tag must exactly match the app version")
    payload = files()
    manifest = dict(version=v, commit=git("rev-parse", "HEAD").decode().strip(),
                    platform="Windows", architecture="architecture-independent Python source",
                    requires="Python >=3.11 with Tcl/Tk; Python is not bundled",
                    files={p: sha(data) for p, data in payload.items()})
    payload["release-manifest.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    DIST.mkdir(exist_ok=True)
    archive = DIST / f"MissingPiece-{v}-windows-source.zip"
    if archive.exists():
        raise ValueError("Build destination already exists; use a clean disposable checkout")
    prefix = f"MissingPiece-{v}/"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, data in sorted(payload.items()):
            info = zipfile.ZipInfo(prefix + name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)
    checksum = sha(archive.read_bytes())
    (DIST / "SHA256SUMS.txt").write_text(f"{checksum}  {archive.name}\n", encoding="ascii")
    print(json.dumps(dict(archive=archive.name, sha256=checksum, **{k: v for k, v in manifest.items() if k != "files"}), sort_keys=True))


def verify(archive):
    archive = Path(archive).resolve()
    with tempfile.TemporaryDirectory(prefix="verify-", dir=archive.parent) as temp:
        with zipfile.ZipFile(archive) as z:
            names = z.namelist()
            if len(names) != len(set(names)):
                raise ValueError("Duplicate ZIP paths")
            for name in names:
                path = PurePosixPath(name)
                if path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name:
                    raise ValueError("Unsafe ZIP path")
            prefixes = {PurePosixPath(name).parts[0] for name in names}
            if len(prefixes) != 1:
                raise ValueError("ZIP must have one top-level folder")
            prefix = next(iter(prefixes)) + "/"
            manifest = json.loads(z.read(prefix + "release-manifest.json"))
            if prefix != f"MissingPiece-{manifest['version']}/":
                raise ValueError("Package version mismatch")
            expected = {prefix + name for name in manifest["files"]} | {prefix + "release-manifest.json"}
            if set(names) != expected:
                raise ValueError("Inventory mismatch")
            for name, digest in manifest["files"].items():
                if sha(z.read(prefix + name)) != digest:
                    raise ValueError(f"Hash mismatch: {name}")
            required = {"LICENSE", "README.md", "Start Missing Piece.cmd", "missingpiece/__main__.py", "tests/test_entrypoints.py"}
            if not required <= manifest["files"].keys():
                raise ValueError("Required package files missing")
            if manifest["platform"] != "Windows" or manifest["architecture"] != "architecture-independent Python source":
                raise ValueError("Unexpected platform or architecture")
            z.extractall(temp)
        extracted = Path(temp) / prefix.rstrip("/")
        subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=extracted, check=True)
        print(json.dumps(dict(verified=True, commit=manifest["commit"], version=manifest["version"], sha256=sha(archive.read_bytes()), files=len(manifest["files"])), sort_keys=True))


def publish():
    tag = os.environ.get("RELEASE_TAG", "")
    if tag != f"v{version()}":
        raise ValueError("Refusing to publish a tag that differs from the version")
    # Existing releases are never overwritten, including on a rerun.
    probe = subprocess.run(["gh", "release", "view", tag], capture_output=True, text=True)
    if probe.returncode == 0:
        raise ValueError("Release already exists; inspect it rather than overwrite assets")
    assets = [str(DIST / f"MissingPiece-{version()}-windows-source.zip"), str(DIST / "SHA256SUMS.txt")]
    windows = DIST / f"MissingPiece-{version()}-windows-x64.zip"
    if windows.exists():
        assets.append(str(windows))
    notes = ROOT / "docs" / "releases" / f"{tag}.md"
    # Draft first: a failed upload leaves a reviewable draft, never a partial public release.
    subprocess.run(["gh", "release", "create", tag, *assets, "--verify-tag", "--draft", "--title", f"Missing Piece {tag}", "--notes-file", str(notes)], check=True)
    with tempfile.TemporaryDirectory(prefix="remote-", dir=DIST) as downloaded:
        subprocess.run(["gh", "release", "download", tag, "--dir", downloaded], check=True)
        for asset in assets:
            path = Path(asset)
            if path.read_bytes() != (Path(downloaded) / path.name).read_bytes():
                raise ValueError("Remote bytes differ; release remains a draft")
    subprocess.run(["gh", "release", "edit", tag, "--draft=false", "--latest"], check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["build", "verify", "publish"])
    parser.add_argument("archive", nargs="?")
    args = parser.parse_args()
    if args.operation == "verify":
        if not args.archive:
            parser.error("verify requires an archive")
        verify(args.archive)
    elif args.operation == "build":
        build()
    else:
        publish()


if __name__ == "__main__":
    main()
