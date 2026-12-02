"""Render a DatasetProfile as plain text, Markdown or JSON."""

from __future__ import annotations

import json
import math
from typing import Any

from .core import ColumnProfile, DatasetProfile


def to_json(p: DatasetProfile, indent: int = 2) -> str:
    """Machine-readable report."""
    return json.dumps(p.to_dict(), indent=indent, ensure_ascii=False)


def to_text(p: DatasetProfile) -> str:
    """Compact report for the terminal."""
    out: list[str] = []
    title = f"datapeek report: {p.source}" if p.source else "datapeek report"
    out += [title, "=" * len(title), _overview_line(p), ""]

    out.append("COLUMNS")
    out += _table(
        ["column", "kind", "missing", "unique", "summary"],
        [_column_row(c) for c in p.column_profiles],
        indent="  ",
    )
    out.append("")

    numeric = [c for c in p.column_profiles if c.kind == "numeric"]
    if numeric:
        out.append("NUMERIC COLUMNS")
        out += _table(
            ["column", "mean", "std", "min", "median", "max", "outliers"],
            [_numeric_row(c) for c in numeric],
            indent="  ",
        )
        out.append("")

    if p.correlations:
        out.append(f"STRONGEST CORRELATIONS ({p.corr_method})")
        out += [f"  {a} ~ {b}: {r:+.2f}" for a, b, r in p.correlations]
        out.append("")

    issues = p.issues
    out.append(f"DATA QUALITY ISSUES ({len(issues)})")
    out += [f"  ! {issue}" for issue in issues] or ["  none found"]
    return "\n".join(out) + "\n"


def to_markdown(p: DatasetProfile) -> str:
    """Report that renders nicely on GitHub or in any Markdown viewer."""
    out: list[str] = []
    out.append(f"# Data profile: `{p.source}`" if p.source else "# Data profile")
    out += ["", _overview_line(p).replace("  |  ", " · "), ""]

    out += ["## Columns", ""]
    out += _md_table(
        ["Column", "Kind", "Missing", "Unique", "Summary"],
        [[f"`{r[0]}`", *r[1:]] for r in (_column_row(c) for c in p.column_profiles)],
    )
    out.append("")

    numeric = [c for c in p.column_profiles if c.kind == "numeric"]
    if numeric:
        out += ["## Numeric columns", ""]
        out += _md_table(
            ["Column", "Mean", "Std", "Min", "Median", "Max", "Outliers"],
            [[f"`{r[0]}`", *r[1:]] for r in (_numeric_row(c) for c in numeric)],
        )
        out.append("")

    categorical = [c for c in p.column_profiles if c.top_values and c.kind != "text"]
    if categorical:
        out += ["## Most frequent values", ""]
        for c in categorical:
            values = ", ".join(f"{v} ({n})" for v, n in c.top_values)
            out.append(f"- **{c.name}**: {values}")
        out.append("")

    if p.correlations:
        out += ["## Strongest correlations", ""]
        out += _md_table(
            ["Column A", "Column B", p.corr_method.capitalize()],
            [[f"`{a}`", f"`{b}`", f"{r:+.2f}"] for a, b, r in p.correlations],
        )
        out.append("")

    issues = p.issues
    out += [f"## Data quality issues ({len(issues)})", ""]
    out += [f"- {issue}" for issue in issues] or ["No issues found."]
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _overview_line(p: DatasetProfile) -> str:
    return "  |  ".join(
        [
            f"Rows: {p.rows:,}",
            f"Columns: {p.columns}",
            f"Duplicate rows: {p.duplicate_rows}",
            f"Completeness: {p.completeness_pct:.1f}%",
            f"Memory: {p.memory_mb:.2f} MB",
        ]
    )


def _column_row(c: ColumnProfile) -> list[str]:
    missing = f"{c.missing} ({c.missing_pct:.0f}%)"
    return [c.name, c.kind, missing, f"{c.unique:,}", _summary(c)]


def _numeric_row(c: ColumnProfile) -> list[str]:
    s = c.stats
    return [
        c.name,
        _fmt(s["mean"]),
        _fmt(s["std"]),
        _fmt(s["min"]),
        _fmt(s["median"]),
        _fmt(s["max"]),
        str(s["outliers"]),
    ]


def _summary(c: ColumnProfile) -> str:
    s = c.stats
    if c.kind == "numeric":
        return f"mean {_fmt(s['mean'])}, range {_fmt(s['min'])} to {_fmt(s['max'])}"
    if c.kind == "datetime" and s:
        return f"{s['min'][:10]} to {s['max'][:10]} ({s['span_days']} days)"
    if c.kind == "text":
        return f"avg length {s['avg_length']}, e.g. {_shorten(c.top_values[0][0])}"
    if c.top_values:
        value, n = c.top_values[0]
        share = 100 * n / c.count if c.count else 0
        return f"top: {_shorten(value)} ({share:.0f}%)"
    return "-"


def _fmt(x: Any) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "-"
    x = float(x)
    if x.is_integer() and abs(x) < 1e15:
        return f"{int(x):,}"
    if abs(x) >= 1000:
        return f"{x:,.1f}"
    if abs(x) >= 1:
        return f"{x:.2f}"
    return f"{x:.3g}"


def _shorten(text: str, limit: int = 24) -> str:
    text = text.strip()
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _table(headers: list[str], rows: list[list[str]], indent: str = "") -> list[str]:
    widths = [max(len(str(v)) for v in col) for col in zip(headers, *rows)]

    def line(values: list[str]) -> str:
        return indent + "  ".join(str(v).ljust(w) for v, w in zip(values, widths)).rstrip()

    return [line(headers), indent + "  ".join("-" * w for w in widths), *map(line, rows)]


def _md_table(headers: list[str], rows: list[list[str]]) -> list[str]:
    def escape(v: str) -> str:
        return str(v).replace("|", "\\|")

    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(escape(v) for v in row) + " |" for row in rows]
    return lines
