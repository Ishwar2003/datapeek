# datapeek

[![tests](https://github.com/Ishwar2003/datapeek/actions/workflows/tests.yml/badge.svg)](https://github.com/Ishwar2003/datapeek/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

**Instant data profiling and data-quality checks for CSV files.**

Before you build a dashboard or train a model, you need to know what is actually in your data.
`datapeek` gives you that picture in one command: column types, missing values, distributions,
outliers, correlations, and a list of concrete data-quality problems to fix.

```bash
datapeek examples/sales.csv
```

```text
DATA QUALITY ISSUES (11)
  ! 3 duplicate row(s) (2.0% of the data)
  ! order_id: 150 distinct values in 153 rows; looks like an identifier (exclude it from modelling)
  ! region: inconsistent casing/spacing for the same value: 'North' / 'north'; 'South' / 'South '
  ! units: 1 potential outlier(s) outside the IQR range [-1.5, 10.5]
  ! discount_pct: 34% of values are missing
  ! currency: has a single constant value ('USD'); it carries no information
  ...
```

See the full example report in [`examples/sample_report.md`](examples/sample_report.md).

## Features

- **Automatic type detection**: numeric, categorical, free text, boolean (`yes`/`no`, `true`/`false`) and dates stored as text.
- **Summary statistics**: mean, std, quartiles, min/max, skew, date ranges, most frequent values.
- **Data-quality checks** that catch the problems that silently break analyses and ML models:

  | Check | Why it matters |
  |---|---|
  | Duplicate rows | Inflate counts and leak between train/test splits |
  | High share of missing values | Needs imputation or dropping |
  | Outliers (IQR rule) and heavy skew | Often data-entry errors; distort means and linear models |
  | Constant columns | Carry no information |
  | Identifier-like columns | Should not be used as model features |
  | Inconsistent casing / stray whitespace (`North` vs `north `) | Splits one category into several |
  | Near-duplicate numeric columns | Redundant features, multicollinearity |

- **Robust correlations**: Spearman by default, so a single extreme value cannot fake a strong relationship (switch with `--corr-method pearson`).
- **Three output formats**: terminal text, Markdown (renders on GitHub) and JSON (for pipelines).
- **CI-friendly**: `--fail-on-issues` exits with code 1 when problems are found, so it can act as a data-quality gate.
- **Lightweight**: the only dependency is pandas.

## Installation

```bash
git clone https://github.com/Ishwar2003/datapeek.git
cd datapeek
pip install .
```

## Usage

### Command line

```bash
datapeek data.csv                         # report in the terminal
datapeek data.csv -o report.md            # Markdown report (format inferred from extension)
datapeek data.csv -o report.json          # JSON report
datapeek data.csv --sep ";" --top 10      # semicolon-separated file, show 10 top values
cat data.csv | datapeek -                 # read from stdin
datapeek data.csv --fail-on-issues        # exit code 1 if any issue is found
```

Run `datapeek --help` for all options.

### Python

```python
import pandas as pd
from datapeek import profile, to_markdown

df = pd.read_csv("examples/sales.csv")
p = profile(df)

print(p.rows, p.columns, p.completeness_pct)   # 153 11 95.78
print(p.column("discount_pct").missing_pct)    # 33.99
for issue in p.issues:
    print(issue)

open("report.md", "w").write(to_markdown(p))
```

`profile()` returns a `DatasetProfile` dataclass; use `p.to_dict()` to get plain Python data.

## How it works

| Step | Method |
|---|---|
| Type inference | pandas dtypes, then pattern checks on text columns for booleans and dates; text columns become *categorical* when values repeat |
| Outliers | Tukey's fences: values below Q1 − 1.5·IQR or above Q3 + 1.5·IQR |
| Skew | Sample skewness; flagged when \|skew\| ≥ 2 |
| Correlations | Pairwise Spearman (or Pearson) between numeric columns, identifiers excluded |
| Spelling variants | Category values grouped after trimming and lower-casing |

All thresholds live at the top of [`datapeek/core.py`](datapeek/core.py) and are easy to adjust.

**Why Spearman by default?** In the example data, one order has `units = 250` (a typo for 2 or 5).
With Pearson, that single row makes `units` and `revenue` look almost perfectly correlated (r = 0.99).
Spearman works on ranks, is not fooled by it, and instead surfaces the real relationship
between `unit_price` and `revenue` (ρ = 0.84).

## Project structure

```text
datapeek/
├── datapeek/
│   ├── core.py       # profiling and data-quality checks
│   ├── report.py     # text, Markdown and JSON renderers
│   └── cli.py        # command-line interface
├── tests/            # pytest suite
└── examples/
    ├── sales.csv           # synthetic sales data with deliberate problems
    └── sample_report.md    # report generated from it
```

## Development

```bash
pip install -e ".[dev]"
pytest
```

Tests run automatically on Python 3.10 to 3.13 with GitHub Actions.

## Roadmap

- [ ] HTML report with histograms
- [ ] Excel and Parquet input
- [ ] Compare two datasets (data drift between versions)
- [ ] Configurable checks via a `datapeek.toml` file

## License

[MIT](LICENSE)
