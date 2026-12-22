# Data

| Folder | Content | On GitHub |
|---|---|---|
| `inputs/` | Small tables typed from official PDFs (USDA food plan) | Yes |
| `raw/` | Files as downloaded from each agency, about 2.3 GB | No, `python run.py download` gets them |
| `clean/` | QWI annual averages by county, industry and ethnicity | Yes |
| `clean/acs_workers.pkl` | ACS microdata, one row per worker | No, `python run.py acs` rebuilds it |

The clean QWI files have one row per county, industry, ethnicity and year (2019 to 2025).
`employment` is jobs at the start of the quarter, `stable_employment` is full-quarter
jobs and `monthly_earnings` is average monthly earnings in full-quarter jobs. All are
averages of four quarters. `qwi_sector_private.csv` covers private employers only, and
`qwi_subsector.csv` uses 3-digit industries. Industry `00` is all industries.
`qwi_yearly.csv` has all industries together for every year since 1996.
