"""Command-line interface: `datapeek data.csv`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from . import __version__
from .core import profile
from .report import to_json, to_markdown, to_text

RENDERERS = {"text": to_text, "markdown": to_markdown, "json": to_json}
EXTENSIONS = {".md": "markdown", ".markdown": "markdown", ".json": "json"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="datapeek",
        description="Instantly profile a CSV file and flag data-quality issues.",
    )
    parser.add_argument("path", help="CSV file to profile (use '-' to read from stdin)")
    parser.add_argument(
        "-f",
        "--format",
        choices=sorted(RENDERERS),
        help="report format (default: text, or inferred from --output's extension)",
    )
    parser.add_argument("-o", "--output", help="write the report to this file instead of stdout")
    parser.add_argument("--sep", default=",", help="column separator (default: ',')")
    parser.add_argument("--encoding", default=None, help="file encoding (default: utf-8)")
    parser.add_argument(
        "--top", type=int, default=5, metavar="N", help="most frequent values to keep per column"
    )
    parser.add_argument(
        "--corr",
        type=float,
        default=0.5,
        metavar="R",
        help="report correlations with |r| >= R (default: 0.5)",
    )
    parser.add_argument(
        "--corr-method",
        choices=["spearman", "pearson"],
        default="spearman",
        help="correlation method (default: spearman, which is robust to outliers)",
    )
    parser.add_argument(
        "--fail-on-issues",
        action="store_true",
        help="exit with code 1 when any data-quality issue is found (handy in CI pipelines)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    source = sys.stdin if args.path == "-" else args.path
    try:
        df = pd.read_csv(source, sep=args.sep, encoding=args.encoding)
    except FileNotFoundError:
        print(f"datapeek: error: file not found: {args.path}", file=sys.stderr)
        return 2
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as exc:
        print(f"datapeek: error: could not read {args.path}: {exc}", file=sys.stderr)
        return 2

    result = profile(
        df,
        top_n=args.top,
        corr_threshold=args.corr,
        corr_method=args.corr_method,
        source="stdin" if args.path == "-" else Path(args.path).name,
    )

    fmt = args.format
    if fmt is None:
        suffix = Path(args.output).suffix.lower() if args.output else ""
        fmt = EXTENSIONS.get(suffix, "text")
    report = RENDERERS[fmt](result)

    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        print(f"Report written to {args.output} ({len(result.issues)} issue(s) found)")
    else:
        sys.stdout.write(report if report.endswith("\n") else report + "\n")

    return 1 if args.fail_on_issues and result.issues else 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
