from __future__ import annotations

import argparse
import json
from pathlib import Path

from .fingerprint import fingerprint_app


def main() -> None:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)

    fingerprint = subparsers.add_parser("fingerprint")
    fingerprint.add_argument("app", type=Path)
    fingerprint.add_argument("--output", type=Path)

    literals = subparsers.add_parser("find-literals")
    literals.add_argument("binary", type=Path)
    literals.add_argument("--needle", action="append", required=True)
    literals.add_argument("--arch", choices=("arm64", "x86_64"), default="arm64")
    literals.add_argument("--all-sections", action="store_true")
    literals.add_argument("--output", type=Path)

    isolate = subparsers.add_parser("isolate")
    isolate.add_argument("app", type=Path)
    isolate.add_argument("--output", type=Path)

    sandbox = subparsers.add_parser("sandbox-profile")
    sandbox.add_argument("blocked_container", type=Path)
    sandbox.add_argument("--output", type=Path)

    args = parser.parse_args()
    if args.command == "fingerprint":
        result = fingerprint_app(args.app)
    elif args.command == "find-literals":
        from .macho import find_cstrings, find_literals

        finder = find_literals if args.all_sections else find_cstrings
        result = finder(args.binary, args.needle, architecture=args.arch)
    elif args.command == "isolate":
        from .isolate import isolate_app

        result = isolate_app(args.app)
    else:
        from .isolate import sandbox_profile

        rendered = sandbox_profile(args.blocked_container)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered, encoding="utf-8")
        else:
            print(rendered, end="")
        return
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
