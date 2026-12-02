import io
import json

import pandas as pd
import pytest

from datapeek import __version__
from datapeek.cli import main


@pytest.fixture
def csv_file(tmp_path):
    path = tmp_path / "data.csv"
    pd.DataFrame(
        {
            "id": range(1, 31),
            "group": ["a", "b", "c"] * 10,
            "value": [float(i) for i in range(30)],
        }
    ).to_csv(path, index=False)
    return path


@pytest.fixture
def clean_csv(tmp_path):
    path = tmp_path / "clean.csv"
    path.write_text("x,label\n1,a\n2,b\n3,a\n4,b\n")
    return path


def test_text_report_to_stdout(csv_file, capsys):
    assert main([str(csv_file)]) == 0
    out = capsys.readouterr().out
    assert "datapeek report: data.csv" in out
    assert "Rows: 30" in out


def test_json_format(csv_file, capsys):
    assert main([str(csv_file), "--format", "json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["columns"] == 3


def test_output_format_inferred_from_extension(csv_file, tmp_path):
    md = tmp_path / "report.md"
    assert main([str(csv_file), "-o", str(md)]) == 0
    assert md.read_text().startswith("# Data profile: `data.csv`")

    js = tmp_path / "report.json"
    assert main([str(csv_file), "-o", str(js)]) == 0
    assert json.loads(js.read_text())["rows"] == 30


def test_fail_on_issues(csv_file, clean_csv):
    assert main([str(csv_file), "--fail-on-issues"]) == 1  # 'id' looks like an identifier
    assert main([str(clean_csv), "--fail-on-issues"]) == 0


def test_custom_separator(tmp_path, capsys):
    path = tmp_path / "semi.csv"
    path.write_text("a;b\n1;x\n2;y\n")
    assert main([str(path), "--sep", ";", "-f", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["columns"] == 2


def test_reads_stdin(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("a,b\n1,2\n3,4\n"))
    assert main(["-", "-f", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["source"] == "stdin"


def test_missing_file(capsys):
    assert main(["does-not-exist.csv"]) == 2
    assert "file not found" in capsys.readouterr().err


def test_empty_file(tmp_path, capsys):
    path = tmp_path / "empty.csv"
    path.write_text("")
    assert main([str(path)]) == 2
    assert "could not read" in capsys.readouterr().err


def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    assert __version__ in capsys.readouterr().out
