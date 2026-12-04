"""Build and verify a portable Windows x64 GUI/CLI package with Python included."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from release import ROOT, DIST, git, version
from check_windows_ui import private_run


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build():
    if os.name != "nt" or struct.calcsize('P') != 8:
        raise ValueError("Build requires 64-bit Windows Python")
    if git("status", "--porcelain").strip():
        raise ValueError("Build from a clean committed checkout")
    if os.environ.get("RELEASE_TAG", f"v{version()}") not in ("", f"v{version()}"):
        raise ValueError("Tag/version mismatch")
    archive = DIST / f"MissingPiece-{version()}-windows-x64.zip"
    if archive.exists():
        raise ValueError("Archive exists; preserve it and use a clean build location")
    build_env = dict(os.environ, PYINSTALLER_CONFIG_DIR=str(ROOT / "build" / "pyinstaller-cache"))
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--distpath", "build/frozen", "--workpath", "build/pyinstaller", "packaging/MissingPiece.spec"], cwd=ROOT, env=build_env, check=True)
    bundle = ROOT / "build/frozen/MissingPiece"
    for name in ("README.md", "LICENSE", "CHANGELOG.md"):
        shutil.copyfile(ROOT / name, bundle / name)
    notices = bundle / "ThirdParty"
    notices.mkdir(exist_ok=True)
    base = Path(sys.base_prefix)
    shutil.copyfile(base / "LICENSE.txt", notices / "Python-LICENSE.txt")
    for path in (base / "tcl").rglob("license.terms"):
        shutil.copyfile(path, notices / ("-".join(path.relative_to(base / "tcl").parts)))
    for archive_path in (base / "tcl").glob("*.zip"):
        with zipfile.ZipFile(archive_path) as z:
            for name in z.namelist():
                if PurePosixPath(name).name == "license.terms":
                    (notices / f"{archive_path.stem}-license.terms").write_bytes(z.read(name))
    dist = importlib.metadata.distribution("pyinstaller")
    for file in dist.files:
        if "COPYING" in str(file) or ("licenses" in str(file) and str(file).endswith(".txt")):
            shutil.copyfile(dist.locate_file(file), notices / ("PyInstaller-" + Path(file).name))
    manifest = dict(version=version(), commit=git("rev-parse", "HEAD").decode().strip(), platform="Windows", architecture="x64", python=sys.version.split()[0], pyinstaller=importlib.metadata.version("pyinstaller"), runtime_bundled=True,
                    files={p.relative_to(bundle).as_posix(): digest(p) for p in sorted(bundle.rglob("*")) if p.is_file()})
    (bundle / "release-manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    DIST.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted(bundle.rglob("*")):
            if path.is_file():
                z.write(path, f"MissingPiece-{version()}/" + path.relative_to(bundle).as_posix())
    with (DIST / "SHA256SUMS.txt").open("a", encoding="ascii") as stream:
        stream.write(f"{digest(archive)}  {archive.name}\n")
    print(json.dumps(dict(archive=archive.name, sha256=digest(archive), commit=manifest["commit"])))


def verify(archive):
    archive = Path(archive).resolve()
    with tempfile.TemporaryDirectory(prefix="bundle-check-", dir=archive.parent) as temp:
        target = Path(temp)
        with zipfile.ZipFile(archive) as z:
            names = z.namelist()
            if len(names) != len(set(names)):
                raise ValueError("Repeated archive paths")
            for name in names:
                p = PurePosixPath(name)
                if p.is_absolute() or ".." in p.parts or "\\" in name or ":" in name or str(p) != name:
                    raise ValueError("Unsafe package path")
            prefix = f"MissingPiece-{version()}/"
            manifest = json.loads(z.read(prefix + "release-manifest.json"))
            if manifest["architecture"] != "x64" or manifest["version"] != version() or manifest["commit"] != git("rev-parse", "HEAD").decode().strip():
                raise ValueError("Package source/version/architecture mismatch")
            if set(names) != {prefix + p for p in manifest["files"]} | {prefix + "release-manifest.json"}:
                raise ValueError("Package inventory mismatch")
            z.extractall(target)
        folder = target / prefix.rstrip("/")
        for name, expected in manifest["files"].items():
            if digest(folder / name) != expected:
                raise ValueError(f"Package hash mismatch: {name}")
        for name in ("MissingPiece.exe", "MissingPiece-CLI.exe"):
            data = (folder / name).read_bytes()
            offset = struct.unpack_from("<I", data, 60)[0]
            if data[:2] != b"MZ" or data[offset:offset + 4] != b"PE\0\0" or struct.unpack_from("<H", data, offset + 4)[0] != 0x8664:
                raise ValueError("Executable is not Windows x64")
        env = dict(os.environ)
        env["PATH"] = str(Path(os.environ["SystemRoot"]) / "System32")
        env.pop("PYTHONPATH", None)
        env.pop("PYTHONHOME", None)
        cli = folder / "MissingPiece-CLI.exe"
        case = target / "fixture"
        p = subprocess.run([str(cli), "demo", "--case", str(case)], cwd=target, env=env, capture_output=True, text=True, check=True, timeout=60)
        assert json.loads(p.stdout)["ok"]
        def request(req):
            p = subprocess.run([str(cli), "cli", "--case", str(case)], input=json.dumps(req), cwd=target, env=env, capture_output=True, text=True, check=True, timeout=60)
            return json.loads(p.stdout)["result"]
        assert len(request(dict(op="report"))["next_clues"]) == 3
        request(dict(op="edit_fact", id="F0002", changes={"notes": "Frozen CLI correction"}, reason="Frozen smoke test"))
        assert len(request(dict(op="history"))) == 1
        assert request(dict(op="check_evidence", id="E0001"))[0]["status"] == "ok"
        request(dict(op="backup", destination=str(target / "backup.zip")))
        request(dict(op="restore_backup", source=str(target / "backup.zip"), destination=str(target / "restored")))
        env["MISSINGPIECE_ERROR_LOG"] = str(target / "error.log")
        private_run([str(folder / "MissingPiece.exe"), "gui", "--case", str(case), "--smoke-test"], cwd=target, env=env, check=True, timeout=60)
        if (target / "error.log").exists():
            raise ValueError((target / "error.log").read_text())
        print(json.dumps(dict(verified=True, commit=manifest["commit"], architecture="x64", no_python_on_path=True, bundled_gui_private_desktop=True, sha256=digest(archive), files=len(manifest["files"]))))


if __name__ == "__main__":
    if sys.argv[1:] == ["build"]:
        build()
    elif len(sys.argv) == 3 and sys.argv[1] == "verify":
        verify(sys.argv[2])
    else:
        raise SystemExit("Usage: release_windows.py build | verify ARCHIVE")
