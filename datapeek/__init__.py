"""datapeek: instant data profiling and data-quality checks for CSV files."""

from .core import ColumnProfile, DatasetProfile, profile, profile_csv
from .report import to_json, to_markdown, to_text

__version__ = "0.1.0"

__all__ = [
    "ColumnProfile",
    "DatasetProfile",
    "profile",
    "profile_csv",
    "to_json",
    "to_markdown",
    "to_text",
]
