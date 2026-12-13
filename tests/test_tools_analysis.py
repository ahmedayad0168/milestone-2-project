"""Unit tests for the file and data tools in src/tools/analysis.py.

The path guard is part of the test: the analyst agent is reachable from a public
chat endpoint, so it must refuse files outside the allowed roots.
"""

import json

import pandas as pd
import pytest

from src.config import get_settings
from src.tools import analysis


@pytest.fixture
def files(tmp_path, monkeypatch):
    """A temporary folder allowed for this test only."""
    root = tmp_path / "data"
    root.mkdir()
    monkeypatch.setenv("EXTRA_ALLOWED_ROOTS", json.dumps([str(root)]))
    get_settings.cache_clear()

    (root / "notes.md").write_text("# Notes\n\nStock is low.\n", encoding="utf-8")
    (root / "payload.json").write_text(json.dumps({"a": 1}), encoding="utf-8")
    pd.DataFrame({"region": ["a", "b", "a"], "sales": [10, 20, 30]}).to_csv(
        root / "sales.csv", index=False
    )
    pd.DataFrame({"region": ["a", "b"], "sales": [5, 7]}).to_excel(
        root / "sales.xlsx", index=False
    )
    yield root
    get_settings.cache_clear()


def test_reads_a_markdown_file(files):
    text = analysis.read_document_file.invoke({"file_path": str(files / "notes.md")})
    assert "Stock is low" in text


def test_reads_json_pretty_printed(files):
    text = analysis.read_document_file.invoke({"file_path": str(files / "payload.json")})
    assert '"a": 1' in text


def test_reads_a_csv_summary(files):
    text = analysis.read_document_file.invoke({"file_path": str(files / "sales.csv")})
    assert "3 rows x 2 cols" in text
    assert "sales" in text


def test_reads_an_xlsx_summary(files):
    text = analysis.read_document_file.invoke({"file_path": str(files / "sales.xlsx")})
    assert "Sheet1" in text


def test_truncates_long_files(files):
    (files / "long.txt").write_text("x" * 5_000, encoding="utf-8")
    text = analysis.read_document_file.invoke(
        {"file_path": str(files / "long.txt"), "max_chars": 100}
    )
    assert "[truncated" in text


def test_missing_file_is_reported(files):
    assert "File not found" in analysis.read_document_file.invoke(
        {"file_path": str(files / "nope.md")}
    )


def test_unsupported_extension_is_reported(files):
    (files / "blob.bin").write_bytes(b"\x00\x01")
    assert "Unsupported file format" in analysis.read_document_file.invoke(
        {"file_path": str(files / "blob.bin")}
    )


def test_refuses_a_path_outside_the_allowed_roots(files):
    """Regression: any readable file on the host used to be open to the agent."""
    text = analysis.read_document_file.invoke({"file_path": "/etc/hostname"})
    assert text.startswith("Refused")


def test_refuses_relative_traversal_out_of_the_project(files):
    text = analysis.read_document_file.invoke({"file_path": "../../../../etc/hostname"})
    assert text.startswith("Refused")


def test_refuses_listing_outside_the_allowed_roots(files):
    assert analysis.list_files.invoke({"directory": "/etc"}).startswith("Refused")


def test_lists_files_inside_an_allowed_root(files):
    text = analysis.list_files.invoke({"directory": str(files)})
    assert "sales.csv" in text
    assert "notes.md" in text


def test_analyze_tabular_data_groups_and_sums(files):
    text = analysis.analyze_tabular_data.invoke(
        {"file_path": str(files / "sales.csv"), "group_by_column": "region", "value_column": "sales"}
    )
    assert "Grouped 'sales' by 'region'" in text
    assert "40" in text  # region a = 10 + 30


def test_analyze_tabular_data_reports_unknown_columns(files):
    text = analysis.analyze_tabular_data.invoke(
        {"file_path": str(files / "sales.csv"), "group_by_column": "nope", "value_column": "sales"}
    )
    assert "Column not found" in text


def test_analyze_numeric_series_reports_trend_and_outliers():
    text = analysis.analyze_numeric_series.invoke(
        {"values": [10, 12, 11, 13, 90], "labels": ["w1", "w2", "w3", "w4", "w5"]}
    )
    assert "Overall Trend: upward" in text
    assert "w5" in text  # the outlier is labelled


def test_analyze_numeric_series_handles_a_single_value():
    text = analysis.analyze_numeric_series.invoke({"values": [5]})
    assert "Std Dev: 0.00" in text


def test_analyze_numeric_series_rejects_empty_input():
    assert "Error" in analysis.analyze_numeric_series.invoke({"values": []})
