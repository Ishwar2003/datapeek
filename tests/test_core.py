import json

import numpy as np
import pandas as pd
import pytest

from datapeek import profile, profile_csv, to_json, to_markdown, to_text


@pytest.fixture
def messy() -> pd.DataFrame:
    rng = np.random.default_rng(0)
    n = 40
    units = rng.integers(1, 10, n).astype(float)
    units[5] = 500  # obvious outlier
    return pd.DataFrame(
        {
            "customer_id": [f"C{i:03d}" for i in range(n)],
            "signup": pd.date_range("2024-01-01", periods=n, freq="D").strftime("%Y-%m-%d"),
            "city": ["Pune", "pune", "Delhi ", "Delhi"] * (n // 4),
            "units": units,
            "units_copy": units * 2,
            "score": [np.nan] * 20 + list(rng.normal(50, 5, 20)),
            "country": ["IN"] * n,
            "active": ["yes", "no"] * (n // 2),
        }
    )


def test_shape_and_kinds(messy):
    p = profile(messy)
    assert (p.rows, p.columns) == (40, 8)
    kinds = {c.name: c.kind for c in p.column_profiles}
    assert kinds == {
        "customer_id": "text",
        "signup": "datetime",
        "city": "categorical",
        "units": "numeric",
        "units_copy": "numeric",
        "score": "numeric",
        "country": "categorical",
        "active": "boolean",
    }


def test_missing_values_and_completeness(messy):
    p = profile(messy)
    score = p.column("score")
    assert score.missing == 20
    assert score.missing_pct == 50.0
    assert any("50% of values are missing" in w for w in score.warnings)
    assert p.completeness_pct == pytest.approx(100 * (1 - 20 / (40 * 8)), abs=0.01)


def test_outliers_and_skew(messy):
    units = profile(messy).column("units")
    assert units.stats["outliers"] == 1
    assert units.stats["max"] == 500
    assert any("outlier" in w for w in units.warnings)
    assert any("skewed" in w for w in units.warnings)


def test_identifier_and_constant_columns(messy):
    p = profile(messy)
    assert any("identifier" in w for w in p.column("customer_id").warnings)
    assert any("constant" in w for w in p.column("country").warnings)


def test_casing_and_whitespace(messy):
    city = profile(messy).column("city")
    joined = " ".join(city.warnings)
    assert "whitespace" in joined
    assert "'Pune' / 'pune'" in joined
    assert "'Delhi' / 'Delhi '" in joined


def test_datetime_stats(messy):
    signup = profile(messy).column("signup")
    assert signup.stats["min"].startswith("2024-01-01")
    assert signup.stats["span_days"] == 39


def test_duplicates_detected():
    df = pd.DataFrame({"a": [1, 1, 2, 3], "b": ["x", "x", "y", "z"]})
    p = profile(df)
    assert p.duplicate_rows == 1
    assert any("duplicate" in w for w in p.warnings)


def test_redundant_correlation(messy):
    p = profile(messy)
    assert ("units", "units_copy", 1.0) in p.correlations
    assert any("redundant" in w for w in p.warnings)


def test_spearman_is_robust_to_outliers():
    rng = np.random.default_rng(1)
    x = rng.normal(size=60)
    y = rng.normal(size=60)
    x[0], y[0] = 100, 100  # a single extreme point fakes a strong Pearson r
    df = pd.DataFrame({"x": x, "y": y})
    assert profile(df, corr_method="pearson").correlations
    assert not profile(df, corr_method="spearman").correlations


def test_invalid_corr_method():
    with pytest.raises(ValueError):
        profile(pd.DataFrame({"a": [1, 2]}), corr_method="kendall")


def test_empty_column_and_empty_frame():
    p = profile(pd.DataFrame({"a": [1, 2, 3], "b": [None, None, None]}))
    assert p.column("b").kind == "empty"
    assert p.column("b").warnings == ["column is completely empty"]

    empty = profile(pd.DataFrame())
    assert (empty.rows, empty.columns, empty.issues) == (0, 0, [])


def test_clean_data_has_no_issues():
    df = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0], "label": ["a", "b", "a", "b"]})
    assert profile(df).issues == []


def test_non_string_column_names():
    df = pd.DataFrame([[1, 2.5], [2, 3.5], [3, 1.0]])
    p = profile(df)
    assert [c.name for c in p.column_profiles] == ["0", "1"]


def test_renderers_and_csv(tmp_path, messy):
    path = tmp_path / "messy.csv"
    messy.to_csv(path, index=False)
    p = profile_csv(path)
    assert p.source == str(path)

    text = to_text(p)
    assert "DATA QUALITY ISSUES" in text and "customer_id" in text

    md = to_markdown(p)
    assert md.startswith("# Data profile")
    assert "| `units` |" in md

    data = json.loads(to_json(p))
    assert data["rows"] == 40
    assert len(data["issues"]) == len(p.issues)
