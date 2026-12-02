"""Core profiling logic: turn a DataFrame into a structured profile."""

from __future__ import annotations

import math
import re
import warnings
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

# Thresholds used by the data-quality checks.
HIGH_MISSING_PCT = 30.0  # warn when at least this % of a column is missing
SKEW_LIMIT = 2.0  # warn when |skewness| is at least this
REDUNDANT_CORR = 0.95  # warn when two numeric columns are almost identical
CATEGORICAL_MAX_UNIQUE = 50  # string columns with few distinct values are categorical
CATEGORICAL_MAX_RATIO = 0.05  # ...as are ones whose values repeat a lot (distinct/total)
ID_MIN_ROWS = 20  # only flag "identifier" columns on non-trivial datasets
ID_MIN_UNIQUE_RATIO = 0.95  # text columns this unique look like identifiers

_DATE_LIKE = re.compile(r"^\s*\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}([ T]\d{1,2}:\d{2}(:\d{2})?)?\s*$")
_BOOL_SETS = ({"true", "false"}, {"yes", "no"}, {"y", "n"})


@dataclass
class ColumnProfile:
    """Everything datapeek learned about a single column."""

    name: str
    kind: str  # numeric | categorical | text | datetime | boolean | empty
    dtype: str
    count: int  # non-missing values
    missing: int
    missing_pct: float
    unique: int
    stats: dict[str, Any] = field(default_factory=dict)
    top_values: list[tuple[str, int]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class DatasetProfile:
    """Profile of a whole dataset: shape, per-column details and issues."""

    rows: int
    columns: int
    duplicate_rows: int
    completeness_pct: float
    memory_mb: float
    column_profiles: list[ColumnProfile]
    correlations: list[tuple[str, str, float]]
    warnings: list[str]
    corr_method: str = "spearman"
    source: str | None = None

    def column(self, name: str) -> ColumnProfile:
        """Return the profile of the column called ``name``."""
        for col in self.column_profiles:
            if col.name == name:
                return col
        raise KeyError(name)

    @property
    def issues(self) -> list[str]:
        """All data-quality issues, dataset-level first, as readable strings."""
        found = list(self.warnings)
        for col in self.column_profiles:
            found.extend(f"{col.name}: {w}" for w in col.warnings)
        return found

    def to_dict(self) -> dict[str, Any]:
        """Plain-Python representation, safe to serialise as JSON."""
        data = asdict(self)
        data["issues"] = self.issues
        return data


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def profile(
    df: pd.DataFrame,
    *,
    top_n: int = 5,
    corr_threshold: float = 0.5,
    corr_method: str = "spearman",
    source: str | None = None,
) -> DatasetProfile:
    """Profile a DataFrame and run data-quality checks on it.

    Args:
        df: the data to profile.
        top_n: how many of the most frequent values to keep per column.
        corr_threshold: minimum absolute correlation for a pair to be reported.
        corr_method: "spearman" (rank-based, robust to outliers; default) or "pearson".
        source: optional label (e.g. file name) stored on the result.
    """
    if corr_method not in {"spearman", "pearson"}:
        raise ValueError("corr_method must be 'spearman' or 'pearson'")
    rows, n_cols = df.shape
    column_profiles = [_profile_column(df[c], str(c), rows, top_n) for c in df.columns]

    duplicate_rows = int(df.duplicated().sum()) if rows else 0
    total_cells = rows * n_cols
    missing_cells = int(df.isna().sum().sum())
    completeness = 100.0 * (1 - missing_cells / total_cells) if total_cells else 100.0

    correlations = _correlations(df, column_profiles, corr_threshold, corr_method)

    dataset_warnings: list[str] = []
    if duplicate_rows:
        dataset_warnings.append(
            f"{duplicate_rows} duplicate row(s) ({100 * duplicate_rows / rows:.1f}% of the data)"
        )
    for a, b, r in correlations:
        if abs(r) >= REDUNDANT_CORR:
            dataset_warnings.append(
                f"'{a}' and '{b}' are almost perfectly correlated ({corr_method} = {r:.2f}); "
                "one of them may be redundant"
            )

    return DatasetProfile(
        rows=rows,
        columns=n_cols,
        duplicate_rows=duplicate_rows,
        completeness_pct=round(completeness, 2),
        memory_mb=round(float(df.memory_usage(deep=True).sum()) / 1e6, 3),
        column_profiles=column_profiles,
        correlations=correlations,
        warnings=dataset_warnings,
        corr_method=corr_method,
        source=source,
    )


def profile_csv(
    path: str | Path,
    *,
    sep: str = ",",
    encoding: str | None = None,
    top_n: int = 5,
    corr_threshold: float = 0.5,
    corr_method: str = "spearman",
) -> DatasetProfile:
    """Read a CSV file and profile it. See :func:`profile` for the options."""
    df = pd.read_csv(path, sep=sep, encoding=encoding)
    return profile(
        df,
        top_n=top_n,
        corr_threshold=corr_threshold,
        corr_method=corr_method,
        source=str(path),
    )


# --------------------------------------------------------------------------- #
# Column-level helpers
# --------------------------------------------------------------------------- #
def _profile_column(s: pd.Series, name: str, rows: int, top_n: int) -> ColumnProfile:
    non_null = s.dropna()
    count = int(non_null.size)
    missing = rows - count
    unique = int(non_null.nunique())
    kind = _infer_kind(s)

    col = ColumnProfile(
        name=name,
        kind=kind,
        dtype=str(s.dtype),
        count=count,
        missing=missing,
        missing_pct=round(100.0 * missing / rows, 2) if rows else 0.0,
        unique=unique,
    )

    if kind == "empty":
        col.warnings.append("column is completely empty")
        return col

    if kind == "numeric":
        col.stats = _numeric_stats(non_null)
    elif kind == "datetime":
        col.stats = _datetime_stats(non_null)
    elif kind == "text":
        lengths = non_null.astype(str).str.len()
        col.stats = {
            "avg_length": round(float(lengths.mean()), 1),
            "min_length": int(lengths.min()),
            "max_length": int(lengths.max()),
        }

    if kind in {"categorical", "boolean", "text"}:
        counts = non_null.astype(str).value_counts().head(top_n)
        col.top_values = [(str(v), int(c)) for v, c in counts.items()]

    col.warnings.extend(_column_warnings(s, non_null, col, rows))
    return col


def _infer_kind(s: pd.Series) -> str:
    non_null = s.dropna()
    if non_null.empty:
        return "empty"
    if pd.api.types.is_bool_dtype(s):
        return "boolean"
    if pd.api.types.is_datetime64_any_dtype(s):
        return "datetime"
    if pd.api.types.is_numeric_dtype(s):
        return "numeric"

    as_str = non_null.astype(str).str.strip()
    lowered = set(as_str.str.lower().unique())
    if any(lowered <= options for options in _BOOL_SETS):
        return "boolean"
    if _looks_like_dates(as_str):
        return "datetime"

    unique = non_null.nunique()
    ratio = unique / len(non_null)
    if ratio <= CATEGORICAL_MAX_RATIO or (
        unique <= CATEGORICAL_MAX_UNIQUE and ratio < ID_MIN_UNIQUE_RATIO
    ):
        return "categorical"
    return "text"


def _looks_like_dates(values: pd.Series, min_share: float = 0.9) -> bool:
    sample = values.head(500)
    if not sample.str.match(_DATE_LIKE).mean() >= min_share:
        return False
    return _to_datetime(sample).notna().mean() >= min_share


def _to_datetime(values: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(values):
        return values
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pd.to_datetime(values.astype(str), errors="coerce", format="mixed")


def _numeric_stats(values: pd.Series) -> dict[str, Any]:
    x = values.astype(float)
    q1, median, q3 = (float(v) for v in x.quantile([0.25, 0.5, 0.75]))
    iqr = q3 - q1
    low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    outliers = int(((x < low) | (x > high)).sum()) if iqr > 0 else 0
    skew = float(x.skew()) if len(x) > 2 else 0.0
    std = float(x.std()) if len(x) > 1 else 0.0
    return {
        "mean": _clean(x.mean()),
        "std": _clean(std),
        "min": _clean(x.min()),
        "p25": _clean(q1),
        "median": _clean(median),
        "p75": _clean(q3),
        "max": _clean(x.max()),
        "zeros": int((x == 0).sum()),
        "negatives": int((x < 0).sum()),
        "skew": _clean(skew),
        "outliers": outliers,
        "outlier_bounds": [_clean(low), _clean(high)],
    }


def _datetime_stats(values: pd.Series) -> dict[str, Any]:
    dates = _to_datetime(values).dropna()
    if dates.empty:
        return {}
    start, end = dates.min(), dates.max()
    return {
        "min": start.isoformat(),
        "max": end.isoformat(),
        "span_days": int((end - start).days),
        "unparseable": int(values.size - dates.size),
    }


def _column_warnings(s: pd.Series, non_null: pd.Series, col: ColumnProfile, rows: int) -> list[str]:
    found: list[str] = []

    if col.missing_pct >= HIGH_MISSING_PCT:
        found.append(f"{col.missing_pct:.0f}% of values are missing")

    if col.unique == 1 and rows > 1:
        found.append(
            f"has a single constant value ({non_null.iloc[0]!r}); it carries no information"
        )

    if _is_identifier(s, col, rows):
        found.append(
            f"{col.unique:,} distinct values in {col.count:,} rows; looks like an identifier "
            "(exclude it from modelling)"
        )

    if col.kind == "numeric":
        n_out = col.stats["outliers"]
        if n_out:
            low, high = col.stats["outlier_bounds"]
            found.append(
                f"{n_out} potential outlier(s) outside the IQR range [{low:.4g}, {high:.4g}]"
            )
        skew = col.stats["skew"] or 0.0
        if abs(skew) >= SKEW_LIMIT:
            found.append(f"highly skewed distribution (skew = {skew:.2f})")

    if col.kind == "datetime" and col.stats.get("unparseable"):
        found.append(f"{col.stats['unparseable']} value(s) could not be read as dates")

    if col.kind in {"categorical", "text", "boolean"}:
        as_str = non_null.astype(str)
        padded = int((as_str != as_str.str.strip()).sum())
        if padded:
            found.append(f"{padded} value(s) have leading/trailing whitespace")

    if col.kind in {"categorical", "boolean"}:
        variants = _spelling_variants(non_null)
        if variants:
            shown = "; ".join(" / ".join(repr(v) for v in group) for group in variants[:3])
            found.append(f"inconsistent casing/spacing for the same value: {shown}")

    return found


def _is_identifier(s: pd.Series, col: ColumnProfile, rows: int) -> bool:
    if rows < ID_MIN_ROWS or col.missing:
        return False
    if col.kind in {"text", "categorical"}:
        return col.unique / col.count >= ID_MIN_UNIQUE_RATIO
    if col.kind == "numeric" and pd.api.types.is_integer_dtype(s) and col.unique == col.count:
        return s.is_monotonic_increasing or str(col.name).lower().endswith("id")
    return False


def _spelling_variants(values: pd.Series) -> list[list[str]]:
    """Groups of distinct raw values that are equal after strip + lowercase."""
    raw = pd.Series(values.astype(str).unique())
    keys = raw.str.strip().str.lower()
    groups = raw.groupby(keys).agg(list)
    return [sorted(g) for g in groups if len(g) > 1]


def _correlations(
    df: pd.DataFrame, column_profiles: list[ColumnProfile], threshold: float, method: str
) -> list[tuple[str, str, float]]:
    numeric = {
        c.name: df[original]
        for original, c in zip(df.columns, column_profiles)
        if c.kind == "numeric" and c.unique > 1 and not _is_identifier(df[original], c, len(df))
    }
    if len(numeric) < 2:
        return []
    matrix = pd.DataFrame(numeric).astype(float).corr(method=method)
    names = list(numeric)
    pairs = []
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            r = matrix.loc[a, b]
            if pd.notna(r) and abs(r) >= threshold:
                pairs.append((a, b, round(float(r), 3)))
    return sorted(pairs, key=lambda p: -abs(p[2]))


def _clean(value: Any) -> float | None:
    """Convert numpy scalars to rounded Python floats (None for NaN/inf)."""
    value = float(value)
    if math.isnan(value) or math.isinf(value):
        return None
    return round(value, 4)
