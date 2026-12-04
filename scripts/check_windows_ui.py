"""Render fictional UI on a private Windows desktop, never the shared desktop.

Optional developer tool: Pillow is needed only for screenshot encoding.
"""
import argparse
import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[1]


def capture(root, filename):
    from PIL import Image
    u, g = C.WinDLL("user32", use_last_error=True), C.WinDLL("gdi32", use_last_error=True)
    u.GetParent.argtypes, u.GetParent.restype = [W.HWND], W.HWND
    u.GetWindowDC.argtypes, u.GetWindowDC.restype = [W.HWND], W.HDC
    g.CreateCompatibleDC.argtypes, g.CreateCompatibleDC.restype = [W.HDC], W.HDC
    g.CreateCompatibleBitmap.argtypes, g.CreateCompatibleBitmap.restype = [W.HDC, C.c_int, C.c_int], W.HBITMAP
    g.SelectObject.argtypes, g.SelectObject.restype = [W.HDC, W.HGDIOBJ], W.HGDIOBJ
    g.GetDIBits.argtypes = [W.HDC, W.HBITMAP, W.UINT, W.UINT, C.c_void_p, C.c_void_p, W.UINT]
    g.DeleteObject.argtypes = [W.HGDIOBJ]
    g.DeleteDC.argtypes = [W.HDC]
    u.ReleaseDC.argtypes = [W.HWND, W.HDC]
    u.PrintWindow.argtypes = [W.HWND, W.HDC, W.UINT]
    hwnd = u.GetParent(root.winfo_id())
    rect = W.RECT()
    u.GetWindowRect(hwnd, C.byref(rect))
    width, height = rect.right - rect.left, rect.bottom - rect.top
    dc = u.GetWindowDC(hwnd)
    mem = g.CreateCompatibleDC(dc)
    bmp = g.CreateCompatibleBitmap(dc, width, height)
    old = g.SelectObject(mem, bmp)
    try:
        if not u.PrintWindow(hwnd, mem, 0):
            raise OSError("PrintWindow failed on private desktop")
        header = C.create_string_buffer(40)
        import struct
        header.raw = struct.pack("<IiiHHIIiiII", 40, width, -height, 1, 32, 0, width * height * 4, 0, 0, 0, 0)
        pixels = C.create_string_buffer(width * height * 4)
        if not g.GetDIBits(mem, bmp, 0, height, pixels, header, 0):
            raise OSError("Private desktop capture failed")
        img = Image.frombytes("RGB", (width, height), pixels.raw, "raw", "BGRX")
        if len(img.getcolors(width * height) or []) < 10:
            raise OSError("Private desktop capture was blank")
        img.save(filename)
    finally:
        g.SelectObject(mem, old)
        g.DeleteObject(bmp)
        g.DeleteDC(mem)
        u.ReleaseDC(hwnd, dc)


def worker(output):
    sys.path.insert(0, str(ROOT))
    import tkinter as tk
    from tkinter import ttk
    from missingpiece.demo import create_demo
    from missingpiece.gui import App
    output.mkdir(parents=True, exist_ok=True)
    evidence = []
    with tempfile.TemporaryDirectory(prefix="missingpiece-ui-", dir=output) as temp:
        folder = Path(temp) / "fictional-case"
        create_demo(folder)
        for scaling in (1.333333, 2.0):
            root = tk.Tk()
            root.withdraw()
            root.tk.call("tk", "scaling", scaling)
            app = App(root, folder)
            root.geometry("1140x780+20+20")
            root.deiconify()
            root.update()
            app.tabs.select(app.pages["Evidence"])
            app.trees["Evidence"].selection_set("E0001")
            app.details("Evidence")
            root.update()
            capture(root, output / f"evidence-{scaling:.2f}.png")
            root.geometry("820x680+20+20")
            root.update()
            assert app.detail.winfo_height() > 30
            assert app.status.winfo_ismapped()
            assert app.detail_scroll.winfo_ismapped()
            capture(root, output / f"compact-{scaling:.2f}.png")
            form = app.add_hypothesis(hidden=True)
            form.deiconify()
            form.update()
            capture(form, output / f"predictions-{scaling:.2f}.png")
            # Exercise keyboard traversal and widget Space selection privately.
            picker = form.variables["sources"]
            picker.list.focus_force()
            picker.list.activate(0)
            picker.list.event_generate("<space>")
            form.update()
            assert picker.get() == ["E0001"]
            form.event_generate("<Tab>")
            form.update()
            assert form.focus_get() is not None
            evidence.append(dict(scaling=scaling, mapped=bool(root.winfo_ismapped()), details_visible=True, compact_window=[820,680], keyboard_evidence_selection=True, keyboard_traversal=True, desktop=os.environ["MISSINGPIECE_PRIVATE_DESKTOP"]))
            form.destroy()
            root.destroy()
    (output / "ui-verification.json").write_text(json.dumps(evidence, indent=2))
    print(json.dumps(evidence))


def private_run(command, **kwargs):
    if os.name != "nt":
        raise RuntimeError("Windows only")
    user = C.WinDLL("user32", use_last_error=True)
    user.CreateDesktopW.argtypes = [W.LPCWSTR, W.LPCWSTR, C.c_void_p, W.DWORD, W.DWORD, C.c_void_p]
    user.CreateDesktopW.restype = W.HANDLE
    user.CloseDesktop.argtypes = [W.HANDLE]
    name = "MissingPieceTest_" + uuid.uuid4().hex
    desktop = user.CreateDesktopW(name, None, None, 0, 0x10000000, None)
    if not desktop:
        raise C.WinError(C.get_last_error())
    try:
        startup = subprocess.STARTUPINFO()
        startup.lpDesktop = "winsta0\\" + name
        env = dict(kwargs.pop("env", os.environ), MISSINGPIECE_PRIVATE_DESKTOP=name)
        return subprocess.run(command, env=env, startupinfo=startup, **kwargs)
    finally:
        user.CloseDesktop(desktop)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--output", default=str(ROOT / "dist" / "ui-check"))
    args = parser.parse_args()
    if args.worker:
        if not os.environ.get("MISSINGPIECE_PRIVATE_DESKTOP"):
            raise RuntimeError("Worker requires a private desktop")
        return worker(Path(args.output))
    private_run([sys.executable, str(Path(__file__).resolve()), "--worker", "--output", str(Path(args.output).resolve())], cwd=ROOT, check=True, timeout=60)


if __name__ == "__main__":
    main()
