"""
Tests for data_processing.py. Run with:  pytest

Each test builds a tiny CSV in the DfE format, so the tests don't depend
on the real download and run in under a second.
"""

import pandas as pd
import pytest

from data_processing import (
    DataValidationError,
    build_commentary,
    format_time_period,
    prepare_data,
    summarise,
)

COLUMNS = ["time_period", "time_identifier", "geographic_level", "country_name",
           "region_name", "sex", "avg_att8", "pt_l2basics_95"]


def write_csv(tmp_path, rows, columns=COLUMNS):
    path = tmp_path / "ks4.csv"
    pd.DataFrame(rows, columns=columns).to_csv(path, index=False)
    return path


@pytest.fixture
def sample_rows():
    return [
        ["202223", "Academic year", "National", "England", "", "Total", "46.2", "45.3"],
        ["202223", "Academic year", "Regional", "England", "North West", "Total", "45.0", "43.0"],
        ["202223", "Academic year", "Regional", "England", "North West", "Boys", "42.0", "40.0"],
        ["202324", "Academic year", "National", "England", "", "Total", "45.9", "45.9"],
        ["202324", "Academic year", "Regional", "England", "North West", "Total", "44.8", "c"],
        ["202324", "Academic year", "Local authority", "England", "North West", "Total", "40.0", "30.0"],
    ]


def test_format_time_period():
    assert format_time_period("202324") == "2023/24"


def test_format_time_period_rejects_bad_values():
    with pytest.raises(DataValidationError):
        format_time_period("2023")


def test_keeps_only_totals_and_national_regional_rows(tmp_path, sample_rows):
    df, report = prepare_data(write_csv(tmp_path, sample_rows))
    assert len(df) == 4  # boys row and local authority row removed
    assert set(df["area"]) == {"England", "North West"}
    assert report["rows_in"] == 6


def test_suppressed_values_become_missing_and_are_counted(tmp_path, sample_rows):
    df, report = prepare_data(write_csv(tmp_path, sample_rows))
    row = df[(df["area"] == "North West") & (df["year"] == "2023/24")]
    assert row["pt_l2basics_95"].isna().all()
    assert report["suppressed"]["pt_l2basics_95"] == 1


def test_missing_required_column_raises(tmp_path, sample_rows):
    rows = [r[:4] + r[5:] for r in sample_rows]
    columns = [c for c in COLUMNS if c != "region_name"]
    with pytest.raises(DataValidationError, match="region_name"):
        prepare_data(write_csv(tmp_path, rows, columns))


def test_out_of_range_value_raises(tmp_path, sample_rows):
    sample_rows[1][7] = "120"  # a percentage above 100
    with pytest.raises(DataValidationError, match="outside the range"):
        prepare_data(write_csv(tmp_path, sample_rows))


def test_duplicate_area_year_raises(tmp_path, sample_rows):
    sample_rows.append(sample_rows[1].copy())
    with pytest.raises(DataValidationError, match="Several rows per area"):
        prepare_data(write_csv(tmp_path, sample_rows))


def test_missing_file_gives_helpful_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="data/README.md"):
        prepare_data(tmp_path / "does_not_exist.csv")


def test_summary_and_commentary(tmp_path, sample_rows):
    df, _ = prepare_data(write_csv(tmp_path, sample_rows))
    summary = summarise(df, "North West", "avg_att8")
    assert summary["latest_year"] == "2023/24"
    assert summary["gap_to_england"] == pytest.approx(-1.1)
    text = build_commentary(summary, "avg_att8")
    assert "1.1 points below the England average" in text


def test_new_2025_26_column_names_are_recognised(tmp_path):
    columns = ["time_period", "geographic_level", "country_name", "region_name",
               "breakdown_topic", "sex", "attainment8_average", "engmath_95_percent"]
    rows = [
        ["202526", "National", "England", "", "Total", "Total", "45.9", "45.3"],
        ["202526", "National", "England", "", "Sex", "Boys", "43.0", "42.0"],
        ["202526", "Regional", "England", "London", "Total", "Total", "50.1", "52.0"],
    ]
    df, report = prepare_data(write_csv(tmp_path, rows, columns))
    assert list(df["area"]) == ["England", "London"]
    assert df.loc[df["area"] == "London", "pt_l2basics_95"].iloc[0] == 52.0
    assert report["breakdowns_filtered"] == ["breakdown_topic", "sex"]


def test_breakdown_without_total_is_reported(tmp_path):
    columns = ["time_period", "geographic_level", "country_name", "region_name",
               "establishment_type_group", "attainment8_average"]
    rows = [
        ["202526", "National", "England", "", "Academies", "46.0"],
        ["202526", "National", "England", "", "Local authority maintained", "45.0"],
    ]
    with pytest.raises(DataValidationError, match="establishment_type_group"):
        prepare_data(write_csv(tmp_path, rows, columns))
