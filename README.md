# US psychiatric hospital beds

An open database and website on US freestanding psychiatric hospitals: how many there are, how many beds they report, how big they are by ownership compared with general hospitals, where they are, how they fare financially, and how many would qualify for Medicaid under different versions of the Institutions for Mental Diseases (IMD) exclusion.

It extends Carolyn D. Gorman, *US Psychiatric Hospitals Under Medicaid's Institutions for Mental Diseases (IMD) Exclusion* (Manhattan Institute, 2025).

The website lives in `docs/` and is served with GitHub Pages.

## Data

Source: CMS Healthcare Cost Report Information System (HCRIS), hospital form CMS-2552-10, fiscal-year files from `downloads.cms.gov/FILES/HCRIS/`. State populations are US Census Bureau Vintage 2024 estimates (`data/reference/`).

Downloads produced by the pipeline (in `docs/data/`):

- `psychiatric_hospital_year.csv`: one row per psychiatric hospital and year, 2012 to 2024
- `all_hospital_year.csv`: the same for psychiatric and short-term general acute care hospitals
- `site.json`: every figure shown on the website
- `state-paths.json`: state outlines for the map, made once by `code/make_state_paths.mjs` from us-atlas (Census boundaries)

## Definitions

- **Year**: calendar year in which the hospital's cost reporting period began.
- **Psychiatric hospital**: CMS Certification Number (CCN) ending 4000 to 4499. **General acute care hospital**: CCN ending 0001 to 0879.
- **Included**: reports with beds above zero and at least one patient day. If a hospital filed more than one report beginning in a year, the longest period is kept.
- **Beds**: Worksheet S-3 Part I, line 14, column 2 (hospital total, excluding subprovider units). **Psychiatric unit beds** in general hospitals: line 16, column 2.
- **Ownership**: CMS provider control type, grouped into for-profit, nonprofit and government (state or local).
- **Net margin**: net income (G-3 line 29) over net patient revenue (G-3 line 3). Shown for private hospitals only, because public hospitals' state funding is generally not booked as patient revenue.

## Known limits

- Beds are what hospitals report as available, not a verified count of staffed beds. `records-requests/` holds the plan to collect operating bed counts from states.
- Hospitals without Medicare certification file no cost report and are missing (for example, Montana State Hospital after 2022).
- Cost reports are unaudited. Implausible values are flagged in `quality_flags`, not removed.
- The 2025 report kept only hospitals with Medicare inpatient program days. This database keeps any hospital with patient days, which adds 15 hospitals (mostly state hospitals) in 2022.

## Reproduce

```bash
pip install -r requirements.txt
bash code/run_all.sh
```

Scripts in `code/`, run in order: `download_hcris.py` (about 2 GB from CMS), `extract_hcris.py`, `build_panel.py`, `build_site_data.py`. Paths are set in `code/config.py`; set `LATEST_YEAR` there when CMS releases a newer year.
