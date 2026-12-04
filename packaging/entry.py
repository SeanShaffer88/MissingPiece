"""Frozen GUI and console entry points share the source CLI parser."""
import sys
from pathlib import Path
from missingpiece.__main__ import main


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        import traceback
        error = traceback.format_exc()
        if sys.stderr is not None:
            print(error, file=sys.stderr)
        else:
            import os
            log = Path(os.environ.get("MISSINGPIECE_ERROR_LOG", str(Path(sys.executable).parent / "MissingPiece-error.log")))
            try:
                log.write_text(error, encoding="utf-8")
            except OSError:
                pass
            if "--smoke-test" not in sys.argv:
                from tkinter import messagebox
                messagebox.showerror("Missing Piece could not start", "An error occurred. Check MissingPiece-error.log beside the executable.")
        raise SystemExit(1)
