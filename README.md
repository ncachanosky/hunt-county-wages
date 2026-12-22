# Hunt-county-wages

Hunt Institute wage report: Hispanic and non-Hispanic earnings compared with the
local living wage, by industry, in 14 Texas counties.

## Run it

```
pip install -r requirements.txt
python run.py            # download, clean, build tables
python run.py tables     # rebuild the tables only
python -m pytest
```

The first run downloads about 1.7 GB into `data/raw`. Later runs reuse the files;
delete one to get its latest release. Counties, industries and years are set in
`src/config.py`.

## Living wages

MIT does not allow bulk copying of its Living Wage Calculator and asks for a
license to use more than 10 locations. The values are therefore **not in this
repository**. Copy `inputs/living_wage_template.csv` to `inputs/living_wage.csv` and
fill in one row per county and family type. Git ignores that file and
`output/restricted/`, which holds every table that uses it. Without the file, the
living wage tables cover El Paso only.

## Tables

| File | Content | Source |
|---|---|---|
| `output/tables/1_earnings_by_ethnicity` | Jobs, growth since 2019, earnings, price-adjusted earnings | QWI, BEA |
| `output/tables/2_subsectors` | The same industries at 3-digit NAICS | QWI |
| `output/tables/3_gap_decomposition` | Earnings gap split into industry mix and pay within industry | QWI |
| `output/tables/4_acs_wages_households` | Median hourly wage and household size | ACS |
| `output/tables/5_family_types` | Workers by MIT family type | ACS |
| `output/tables/6_qwi_vs_qcew` | Check of private QWI jobs against QCEW, and jobs without a county | QWI, BLS |
| `output/restricted/7_earnings_vs_living_wage` | Average earnings as % of the living wage | QWI, MIT |
| `output/restricted/8_share_below_living_wage` | Share of workers paid below the living wage | ACS, MIT |

Family types read `1A1W2C`: one adult, one working adult, two children.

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
- **Monthly living wage** is the hourly value times 2,080 / 12 (173.3 hours), MIT's
  full-time definition.
- **ACS hourly wage** is annual wages / (weeks x usual hours), 2020–2024 pooled, in
  December 2025 dollars to match MIT. Employees only, counted where they live.
- **Margins of error** are 90%, from the 80 ACS replicate weights.
  `use_with_caution` marks shares with under 100 workers or a margin above 10 points.
- **Family types** count everyone in the household: adults are 18 or older, and a
  working adult has positive earnings. Households with three or more adults are
  `other` because MIT has no matching type.
- **Price parities** are for metro areas, so counties in one metro share a value.
- **The gap decomposition** is accounting. It covers all sectors and does not control
  for education, age, occupation or hours.
