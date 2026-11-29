# Education Outcomes Explorer

An interactive [Plotly Dash](https://dash.plotly.com/) app that shows how GCSE outcomes at the end of Key Stage 4 compare across English regions and how they have changed over time, using Department for Education open data.

It's written for a non-technical reader: pick a measure and the regions to compare, and the app shows headline figures, a plain-English summary, a trend line against the England average, and a ranking of all regions in the latest year.

## Why

A small, end-to-end example of turning a raw government statistics file into a decision-ready product: ingest, validate, tidy, visualise, explain.

## Features

- Three headline measures: Average Attainment 8, and % achieving grade 5+ / 4+ in English and maths
- Regional comparison against England, over time and in the latest year
- Auto-generated commentary in plain English
- Pandemic-affected years (2019/20 to 2021/22) shaded and flagged
- Validation that stops the app if the data doesn't look right, and a summary of what was kept

## Project structure

```
app.py                 Dash layout, callback and charts
data_processing.py     Loading, cleaning, validation and summary logic
assets/style.css       Styling (loaded automatically by Dash)
data/README.md         Where to download the data
tests/                 pytest tests for the data pipeline
requirements.txt       Python dependencies
```

Data logic is kept out of `app.py` so it can be tested on its own.

## Run it locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# download the data: see data/README.md
python app.py
```

Then open http://127.0.0.1:8050.

## Tests

```bash
pytest
```

The tests use small made-up files in the DfE format, so they run without the real download. They check filtering, suppressed values (DfE codes such as `c` and `x`), required columns, plausible value ranges, duplicates and the commentary.

## Data validation

`data_processing.py` reads every column as text first, so DfE suppression codes aren't silently turned into numbers. It then:

1. checks the required columns are present
2. keeps national and regional rows only
3. keeps the `Total` row for any breakdown (sex, disadvantage, etc.)
4. prefers revised figures over provisional where both exist
5. converts measures to numbers and counts suppressed values
6. checks values are in range (Attainment 8: 0–90, percentages: 0–100) and that each area-year appears once

## Caveats

- Results for 2019/20 and 2020/21 were based on teacher-assessed grades and 2021/22 used transitional grading, so changes across those years should be read with caution.
- Regional figures are for state-funded schools.

## Possible next steps

- Add the disadvantage attainment gap using the pupil characteristics breakdowns
- Local authority drill-down with a map
- Pull data directly from the Explore Education Statistics API

## Data and licence

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Source: Department for Education, *Key stage 4 performance*.
