# Hunt-county-wages

Hunt Institute wage report: Hispanic and non-Hispanic earnings compared with local
costs, by industry, in 14 Texas counties. All data come from federal statistical
agencies: Census, BLS and BEA.

## Run it

```
pip install -r requirements.txt
python run.py            # download, clean, build tables
python run.py tables     # rebuild the tables only
python -m pytest
```

The first run downloads about 1.8 GB into `data/raw`. Later runs reuse the files;
delete one to get its latest release. Counties, industries and years are set in
`src/config.py`.

## The local cost threshold

There is no official living wage. The study uses the Census Bureau's
[Supplemental Poverty Measure](https://www2.census.gov/programs-surveys/demo/tables/p60/290/)
(SPM) thresholds for 2025, which vary by metro area (through rents), housing tenure
and family size. Read them with three points in mind:

- They cover food, clothing, housing, utilities, phone and internet, plus a little
  more. They leave out taxes, child care, commuting and medical costs. Census
  subtracts those from income instead; this study compares income and wages **before**
  those costs, so the shares below the threshold are understated.
- A poverty threshold is a much lower bar than a living wage. Every result is shown
  at 1x and 2x the threshold. The 2x line is a common low-income marker, not an
  official living wage.
- Counties in one metro area share a threshold.

## Tables

All are in `output/tables`, as CSV files and together in `all_tables.xlsx`.

| File | Content | Source |
|---|---|---|
| `1_earnings_by_ethnicity` | Jobs, growth since 2019, earnings, price-adjusted earnings | QWI, BEA |
| `2_subsectors` | The same industries at 3-digit NAICS | QWI |
| `3_gap_decomposition` | Earnings gap split into industry mix and pay within industry | QWI |
| `4_acs_wages_households` | Median hourly wage and household size | ACS |
| `5_household_types` | Workers by household type | ACS |
| `6_qwi_vs_qcew` | Check of private QWI jobs against QCEW, and jobs without a county | QWI, QCEW |
| `7_thresholds` | Threshold and hourly pay needed, by family | SPM |
| `8_earnings_vs_threshold` | Average earnings as % of the threshold | QWI, SPM |
| `9_workers_paid_below` | Share of workers with an hourly wage below what a family needs | ACS, SPM |
| `10_households_below` | Share of workers whose household income is below its own threshold | ACS, SPM |

## Why QWI job counts exceed QCEW

Table 6 shows QWI above QCEW in most counties, most of all in professional services
(22% in El Paso, 24% in Collin). In 2025 the two sources agree for Texas as a whole
(within 1% overall and in professional services). They differ in where they put jobs:

- QCEW keeps jobs that employers did not tie to a county in a separate "unknown"
  area: 580,000 private Texas jobs, including 11% of those in professional services.
- QWI has no such area. LEHD documentation says a missing county is imputed. The sum
  of county counts exceeds QCEW by about 555,000 private jobs, close to that total.

This is an inference from the totals; the files do not identify imputed jobs. Average
pay in professional services is close in both sources in most counties (El Paso +7%,
Collin -1%), but not in Cameron (-19%). Use QCEW for the number of jobs in
professional services, and QWI for ethnic shares and earnings.

Two gaps in Collin are larger than this explains and are concentrated in one
subsector each: scientific research (NAICS 5417) and educational support services
(6117). The education gap is about 3,000 private jobs out of 59,000 in total.

## Definitions

- **QWI earnings** are average monthly earnings in full-quarter jobs (`EarnS`),
  averaged over four quarters. Private, state and local employers; federal jobs
  and the self-employed are not covered. Jobs are counted where people work.
- **Hourly pay needed** is the annual threshold / 2,080 hours / working adults. Tables
  7 to 9 use the renter threshold.
- **ACS hourly wage** is annual wages / (weeks x usual hours), 2020–2024 pooled, in
  2025 dollars. Employees only, counted where they live.
- **Household income below threshold** compares total household income with the
  threshold for that household's own size, tenure and metro. It treats everyone in
  the household as one unit, while Census uses families and some unrelated members.
- **Margins of error** are 90%, from the 80 ACS replicate weights.
  `use_with_caution` marks shares with under 100 workers or a margin above 10 points.
- **Household types** count everyone in the household; adults are 18 or older.
- **Price parities** are for metro areas, so counties in one metro share a value.
- **The gap decomposition** is accounting. It covers all sectors and does not control
  for education, age, occupation or hours.
