# Data profile: `sales.csv`

Rows: 153 · Columns: 11 · Duplicate rows: 3 · Completeness: 95.8% · Memory: 0.06 MB

## Columns

| Column | Kind | Missing | Unique | Summary |
|---|---|---|---|---|
| `order_id` | text | 0 (0%) | 150 | avg length 8.0, e.g. ORD-1021 |
| `order_date` | datetime | 0 (0%) | 118 | 2025-01-02 to 2025-06-29 (178 days) |
| `region` | categorical | 0 (0%) | 6 | top: North (28%) |
| `product` | categorical | 0 (0%) | 5 | top: Keyboard (30%) |
| `units` | numeric | 0 (0%) | 9 | mean 6.32, range 1 to 250 |
| `unit_price` | numeric | 0 (0%) | 144 | mean 193.47, range 23.80 to 942.61 |
| `revenue` | numeric | 0 (0%) | 149 | mean 2,315.9, range 24.05 to 229,595 |
| `discount_pct` | numeric | 52 (34%) | 4 | mean 7.18, range 0 to 15 |
| `rating` | numeric | 19 (12%) | 5 | mean 2.92, range 1 to 5 |
| `currency` | categorical | 0 (0%) | 1 | top: USD (100%) |
| `returned` | boolean | 0 (0%) | 2 | top: no (92%) |

## Numeric columns

| Column | Mean | Std | Min | Median | Max | Outliers |
|---|---|---|---|---|---|---|
| `units` | 6.32 | 19.95 | 1 | 5 | 250 | 1 |
| `unit_price` | 193.47 | 290.41 | 23.80 | 50.83 | 942.61 | 21 |
| `revenue` | 2,315.9 | 18,541.1 | 24.05 | 286.98 | 229,595 | 15 |
| `discount_pct` | 7.18 | 5.63 | 0 | 5 | 15 | 0 |
| `rating` | 2.92 | 1.48 | 1 | 3 | 5 | 0 |

## Most frequent values

- **region**: North (43), South (41), East (35), West (29), north (3)
- **product**: Keyboard (46), Mouse (39), Monitor (27), Laptop (21), Headset (20)
- **currency**: USD (153)
- **returned**: no (141), yes (12)

## Strongest correlations

| Column A | Column B | Spearman |
|---|---|---|
| `unit_price` | `revenue` | +0.84 |

## Data quality issues (11)

- 3 duplicate row(s) (2.0% of the data)
- order_id: 150 distinct values in 153 rows; looks like an identifier (exclude it from modelling)
- region: 2 value(s) have leading/trailing whitespace
- region: inconsistent casing/spacing for the same value: 'North' / 'north'; 'South' / 'South '
- units: 1 potential outlier(s) outside the IQR range [-1.5, 10.5]
- units: highly skewed distribution (skew = 12.15)
- unit_price: 21 potential outlier(s) outside the IQR range [-258.7, 501.2]
- revenue: 15 potential outlier(s) outside the IQR range [-1200, 2393]
- revenue: highly skewed distribution (skew = 12.28)
- discount_pct: 34% of values are missing
- currency: has a single constant value ('USD'); it carries no information
