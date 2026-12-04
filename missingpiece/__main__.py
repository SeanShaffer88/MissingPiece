import argparse
import json
import sys
from .core import Case, CaseError


def main():
    parser = argparse.ArgumentParser(description="Missing Piece — local evidence notebook")
    sub = parser.add_subparsers(dest="command")
    cli = sub.add_parser("cli", help="One JSON request on stdin; one JSON response on stdout")
    cli.add_argument("--case", required=True)
    demo = sub.add_parser("demo", help="Create an entirely fictional case in a new folder")
    demo.add_argument("--case", required=True)
    gui = sub.add_parser("gui", help="Open the Windows app")
    gui.add_argument("--case")
    gui.add_argument("--smoke-test", action="store_true", help="Build and exercise the UI hidden, then exit")
    args = parser.parse_args()
    if args.command in ("cli", "demo"):
        try:
            if args.command == "demo":
                from .demo import create_demo
                result = create_demo(args.case)
            else:
                result = Case(args.case).run(json.load(sys.stdin))
            print(json.dumps(dict(ok=True, result=result), ensure_ascii=True, sort_keys=True))
            return 0
        except (CaseError, OSError, ValueError, TypeError, KeyError) as exc:
            print(json.dumps(dict(ok=False, error=str(exc)), ensure_ascii=True, sort_keys=True))
            return 1
    from .gui import launch
    return launch(getattr(args, "case", None), getattr(args, "smoke_test", False))


if __name__ == "__main__":
    sys.exit(main())
