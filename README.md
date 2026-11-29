# Data

The app reads one file: `data/ks4_performance.csv`. It isn't stored in the repository (see `.gitignore`), so download it yourself:

1. Go to [Key stage 4 performance](https://explore-education-statistics.service.gov.uk/find-statistics/key-stage-4-performance) on Explore Education Statistics.
2. Open **Explore data** / **Download all data**, and choose the file covering **National and Regional** levels across several years (in the 2024/25 release, the *all state-funded pupils characteristics and geography breakdowns* file covers 2009/10 to 2024/25).
3. Unzip if needed, rename the CSV to `ks4_performance.csv`, and save it in this folder.

## What the pipeline expects

- Columns `time_period`, `geographic_level` and `region_name` (standard across DfE files)
- At least one of `avg_att8`, `pt_l2basics_95`, `pt_l2basics_94`

## If validation fails

`data_processing.py` stops with a `DataValidationError` rather than drawing a misleading chart. The most likely message is **duplicate area-year rows**. That means the file has a breakdown column (e.g. school type) with no `Total` value. Check the distinct values of each text column in the file and add a filter for the right one in `filter_to_totals()`.

Data is published under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
