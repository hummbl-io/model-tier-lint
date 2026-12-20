"""model-tier-lint CLI.

python -m model_tier_lint lint catalog.json
"""

import argparse
import sys

from .lint import lint_file


def cmd_lint(args) -> int:
    ok, errors = lint_file(args.catalog)
    for error in errors:
        print(error)
    # Keep the summary on one line even for paths with control characters.
    path = args.catalog if args.catalog.isprintable() else ascii(args.catalog)
    print(f"{'VALID' if ok else 'INVALID'}: {path}")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="model-tier-lint", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    lint_parser = sub.add_parser("lint", help="lint a tier catalog")
    lint_parser.add_argument("catalog", help="Path to a UTF-8 JSON array")
    lint_parser.set_defaults(fn=cmd_lint)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
