# Two executables share one bundled Python/Tk runtime. No installer or global writes.
from pathlib import Path
root = str(Path(SPECPATH).parent)
a = Analysis([str(Path(root) / 'packaging' / 'entry.py')], pathex=[root],
             binaries=[], datas=[], hiddenimports=[],
             excludes=['ssl', '_ssl', '_hashlib'], noarchive=False)
pyz = PYZ(a.pure)
gui = EXE(pyz, a.scripts, [], exclude_binaries=True, name='MissingPiece',
          console=False, debug=False, strip=False, upx=False)
cli = EXE(pyz, a.scripts, [], exclude_binaries=True, name='MissingPiece-CLI',
          console=True, debug=False, strip=False, upx=False)
collection = COLLECT(gui, cli, a.binaries, a.datas, strip=False, upx=False, name='MissingPiece')
