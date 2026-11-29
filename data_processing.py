"""
Data preparation and validation for the Education Outcomes Explorer.

Takes the Department for Education's Key Stage 4 performance CSV (as
downloaded from Explore Education Statistics) and turns it into a small,
tidy table: one row per area per academic year, with the headline
measures as numeric columns.

Every step either cleans the data or checks an assumption, and fails
loudly (DataValidationError) rather than letting bad data reach a chart.
"""

from pathlib import Path

import pandas as pd

# Headline measures the app can display, mapped to plain-English labels.
MEASURES = {
    "avg_att8": "Average Attainment 8 score",
    "pt_l2basics_95": "% achieving grade 5+ in English and maths",
    "pt_l2basics_94": "% achieving grade 4+ in English and maths",
}

# Plausible ranges used to sense-check values after cleaning.
# Attainment 8 is scored out of 90; the others are percentages.
VALID_RANGES = {
    "avg_att8": (0, 90),
    "pt_l2basics_95": (0, 100),
    "pt_l2basics_94": (0, 100),
}

REQUIRED_COLUMNS = {"time_period", "geographic_level", "region_name"}
GEOGRAPHIC_LEVELS = {"National", "Regional"}

# Codes DfE uses in place of numbers (suppressed, not available, etc.).
SUPPRESSION_CODES = {"c", "x", "z", "u", "low", ":", "..", "~", ""}

# Columns that describe *where and when*, not breakdowns of the data.
CORE_COLUMNS = REQUIRED_COLUMNS | {
    "time_identifier", "country_code", "country_name", "region_code", "version",
}

# When a file holds several versions of the same figures, prefer the latest.
VERSION_PRIORITY = {"revised": 0, "final": 1, "provisional": 2}

# Years where results were awarded differently, so comparisons need care.
DISRUPTED_YEARS = {"2019/20", "2020/21", "2021/22"}


class DataValidationError(ValueError):
    """Raised when the input data fails a validation check."""


def load_raw(path):
    """Read the CSV as text so suppression codes aren't silently lost."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Data file not found: {path}. See data/README.md for how to download it."
        )
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def validate_columns(df):
    """Check the file has the columns we rely on."""
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise DataValidationError(f"Missing required columns: {sorted(missing)}")
    if not set(MEASURES) & set(df.columns):
        raise DataValidationError(
            f"None of the expected measures {sorted(MEASURES)} are in the file."
        )


def filter_to_totals(df):
    """
    Keep only the 'Total' row for every breakdown column.

    DfE files often split results by sex, disadvantage, school type, etc.
    Any text column outside the core and measure columns that contains a
    'Total' value is treated as a breakdown and filtered to that value.
    """
    measure_cols = set(MEASURES) | {c for c in df.columns if c.startswith(("t_", "pt_", "avg_"))}
    for col in df.columns:
        if col in CORE_COLUMNS or col in measure_cols:
            continue
        is_total = df[col].str.strip().str.lower() == "total"
        if is_total.any():
            df = df[is_total]
    return df


def keep_latest_version(df):
    """If the file contains provisional and revised figures, keep the revised ones."""
    if "version" not in df.columns:
        return df
    rank = df["version"].str.lower().map(VERSION_PRIORITY).fillna(len(VERSION_PRIORITY))
    df = df.assign(_rank=rank).sort_values("_rank")
    df = df.drop_duplicates(subset=["time_period", "geographic_level", "region_name"])
    return df.drop(columns="_rank")


def format_time_period(value):
    """Convert DfE's '202324' format into '2023/24'."""
    value = str(value).strip()
    if len(value) != 6 or not value.isdigit():
        raise DataValidationError(f"Unexpected time_period value: {value!r}")
    return f"{value[:4]}/{value[4:]}"


def clean_measures(df):
    """Turn measure columns into numbers, counting suppressed values."""
    suppressed = {}
    for col in MEASURES:
        if col not in df.columns:
            continue
        text = df[col].str.strip()
        suppressed[col] = int(text.str.lower().isin(SUPPRESSION_CODES).sum())
        df[col] = pd.to_numeric(text.where(~text.str.lower().isin(SUPPRESSION_CODES)), errors="coerce")
    return df, suppressed


def validate_values(df):
    """Sense-check that values fall in plausible ranges and rows are unique."""
    for col, (low, high) in VALID_RANGES.items():
        if col not in df.columns:
            continue
        bad = df[(df[col] < low) | (df[col] > high)]
        if not bad.empty:
            raise DataValidationError(
                f"{len(bad)} value(s) in {col} outside the range {low}-{high}."
            )
    dupes = df.duplicated(subset=["year", "area"])
    if dupes.any():
        raise DataValidationError(
            f"{int(dupes.sum())} duplicate area-year row(s): check the breakdown filtering."
        )


def prepare_data(path):
    """
    Full pipeline: load, validate, filter, clean.

    Returns (tidy_dataframe, report) where report summarises what happened,
    so the app can be transparent about the data it is showing.
    """
    raw = load_raw(path)
    validate_columns(raw)

    df = raw[raw["geographic_level"].isin(GEOGRAPHIC_LEVELS)]
    df = filter_to_totals(df)
    df = keep_latest_version(df)

    df = df.copy()
    df["year"] = df["time_period"].map(format_time_period)
    df["year_start"] = df["year"].str[:4].astype(int)
    # National rows have no region name, so label them England.
    df["area"] = df["region_name"].where(df["geographic_level"] == "Regional", "England")
    df.loc[df["area"].str.strip() == "", "area"] = "England"

    df, suppressed = clean_measures(df)
    measures = [m for m in MEASURES if m in df.columns]
    tidy = (
        df[["year", "year_start", "area", "geographic_level", *measures]]
        .sort_values(["year_start", "area"])
        .reset_index(drop=True)
    )
    validate_values(tidy)

    report = {
        "rows_in": len(raw),
        "rows_out": len(tidy),
        "years": f"{tidy['year'].iloc[0]} to {tidy['year'].iloc[-1]}" if len(tidy) else "none",
        "areas": tidy["area"].nunique(),
        "suppressed": suppressed,
    }
    return tidy, report


def summarise(df, area, measure):
    """
    Headline figures for one area and measure: latest value, change over
    the period shown, and gap to England. Used for KPI cards and commentary.
    """
    series = df[df["area"] == area].dropna(subset=[measure]).sort_values("year_start")
    england = df[df["area"] == "England"].dropna(subset=[measure]).set_index("year")[measure]
    if series.empty:
        return None
    latest, first = series.iloc[-1], series.iloc[0]
    return {
        "area": area,
        "latest_year": latest["year"],
        "latest_value": latest[measure],
        "first_year": first["year"],
        "change": latest[measure] - first[measure],
        "england_value": england.get(latest["year"]),
        "gap_to_england": (
            latest[measure] - england[latest["year"]] if latest["year"] in england else None
        ),
    }


def build_commentary(summary, measure):
    """Plain-English narrative for a non-analytical reader."""
    if summary is None:
        return "No data available for this selection."
    unit = "" if measure == "avg_att8" else "%"
    points = " points" if measure == "avg_att8" else " percentage points"

    value = f"{summary['latest_value']:.1f}{unit}"
    if measure == "avg_att8":
        headline = f"an average Attainment 8 score of {value}"
    else:
        grade = "5" if measure.endswith("95") else "4"
        headline = f"{value} of pupils achieving grade {grade} or above in English and maths"
    text = f"In {summary['latest_year']}, {summary['area']} recorded {headline}."
    gap = summary["gap_to_england"]
    if summary["area"] != "England" and gap is not None:
        direction = "above" if gap > 0 else "below" if gap < 0 else "level with"
        size = f"{abs(gap):.1f}{points} " if gap != 0 else ""
        text += f" That is {size}{direction} the England average of {summary['england_value']:.1f}{unit}."
    change = summary["change"]
    direction = "up" if change > 0 else "down" if change < 0 else "unchanged"
    text += (
        f" Since {summary['first_year']} it is {direction}"
        f"{f' {abs(change):.1f}{points}' if change != 0 else ''}."
    )
    return text
