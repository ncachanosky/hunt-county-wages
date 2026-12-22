# Hunt-county-wages

Hunt Institute wage report: Hispanic and non-Hispanic earnings compared with local
costs, in all 20 industry sectors and 14 Texas counties. All inputs are
public data from federal agencies, plus the State of Texas child care price survey.

## Where things are

```
data/
  inputs/       small tables typed from official PDFs
  raw/          downloads, about 2.3 GB (not on GitHub)
  clean/        cleaned QWI files; the ACS file is rebuilt locally
output/
  figures/      plots (PNG)
  share/        results_tables.xlsx, a short formatted workbook for readers
  tables/       every table as CSV, and all_tables.xlsx
src/            code
tests/          checks on the calculations
run.py          runs everything
```

Start with `output/share/results_tables.xlsx` and `output/figures`. More on the data
files is in [data/README.md](data/README.md).

## Run it

```
pip install -r requirements.txt
python run.py                  # everything, from downloads to figures
python run.py tables           # one step (or several, in order)
python -m pytest
```

| Step | What it does | Code |
|---|---|---|
| `download` | Gets the source files into `data/raw` | `download.py` |
| `qwi` | Cleans QWI: jobs and earnings | `qwi.py` |
| `acs` | Cleans the ACS microdata: hourly wages, households | `acs.py`, `thresholds.py` |
| `yearly` | Estimates the gap for each year | `yearly.py`, `gap.py` |
| `tables` | Builds the living wage, the wage gap estimates and all tables | `living_wage.py`, `gap.py`, `tables.py` |
| `figures` | Draws the plots | `results.py`, `figures.py` |
| `share` | Writes the short workbook | `results.py`, `share.py` |

Later runs reuse the downloads; delete a file to get its latest release. Counties,
industries and years are set in `src/config.py`.

## Figures

| File | Shows |
|---|---|
| `1_earnings_by_county` | Average monthly pay of full-time workers and the gap, by county |
| `2_gap_with_and_without_controls` | Hourly wage gap in each county, before and after controls |
| `3_gap_step_by_step` | How each set of controls changes the gap, El Paso and Dallas |
| `4_living_wage_by_county` | Poverty line, twice the poverty line and living wage |
| `5_below_living_wage_el_paso` | Workers paid below the living wage, by industry |
| `6_el_paso_against_dallas` | Hispanic pay in El Paso relative to Dallas, with and without prices |
| `7_gap_by_year` | Hourly wage gap each year, 2012 to 2024, before and after controls |
| `8_gap_by_year_two_sources` | Gap in average pay each year in QWI and in the ACS, El Paso and Dallas |
| `9_households_below_2x_poverty_el_paso` | Workers whose household income is below twice the poverty line for its own size, by industry |

Figures 4 and 5 use one family type for everyone (two working parents, two children).
Figure 9 uses each worker's actual household. The pay figures do not adjust for household size.

Figures 1, 2 and 4 put the four border counties (El Paso, Webb, Hidalgo, Cameron) first.
Figures 5, 6 and 9 show the 11 sectors with more than 10,000 jobs in El Paso.

## Three benchmarks

Earnings are compared with the Census poverty threshold, twice that threshold, and
our own living wage. The last one is **our estimate, not an official figure**: no
federal agency publishes a living wage.

**Poverty thresholds.** The Census
[Supplemental Poverty Measure](https://www2.census.gov/programs-surveys/demo/tables/p60/290/)
thresholds for 2025 vary by metro area (through rents), tenure and family size. They
cover food, clothing, housing, utilities, phone and internet, plus a little more, and
leave out taxes, child care, commuting and medical costs. Tables 7 to 9 use the renter
threshold. The 2x line is a common low-income marker.

**Living wage.** The hourly pay each adult needs, working 2,080 hours a year, to cover
a basic budget and federal taxes. The structure follows the public
[MIT method](https://livingwage.mit.edu/pages/methodology).

| Item | Source | Varies by |
|---|---|---|
| Housing | HUD Fair Market Rents, FY 2026; ACS rents split metros into counties | County |
| Child care | 2025 Texas Child Care Market Rate Survey, median center price | Workforce area |
| Food | USDA Low-Cost Food Plan, December 2025 | Metro prices (BEA) |
| Transport, medical, phone, other needs, recreation | BLS Consumer Expenditure Survey, 2025 (from FRED) | Metro prices (BEA), except phone |
| Internet | FCC Urban Rate Survey, 2025 | National |
| Health premium | AHRQ MEPS-IC, 2025 employee contribution | Texas |
| Taxes | 2025 federal income and payroll tax, with the earned income, child and child care credits | Family |

Choices that matter: children are 4, 9 and 15; the 15-year-old needs no paid care; a
family with one of two adults working needs no paid care; new vehicles, education and
eating out are left out; spending items are averages for households of that size, not
minimum needs. The estimate has no margin of error.

Checked against the values MIT publishes for El Paso, Dallas, Travis and Webb (12
families each), ours is about 10% lower on average. The gap is largest, near 20%, with three
children, where MIT adds care for the teenager.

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
| `7_benchmarks` | Pay needed under the three benchmarks, four family types | SPM, own estimate |
| `8_earnings_vs_benchmarks` | Average earnings as % of each benchmark | QWI, SPM, own estimate |
| `9_workers_paid_below` | Share of workers paid less than each benchmark | ACS, SPM, own estimate |
| `10_households_below` | Share of workers whose household income is below 1x and 2x its own threshold | ACS, SPM |
| `11_living_wage_budget` | Living wage budget by item, 12 family types | See above |
| `12_wage_gap_controls` | Hispanic wage gap, without controls and as they are added | ACS |
| `13_yearly_earnings_gap` | Gap in average monthly earnings by county, 1996 to 2025 | QWI |
| `14_yearly_wage_gap` | Hourly wage gap by year, without and with controls | ACS 1-year |
| `15_change_in_wage_gap` | Change in that gap, 2012-2014 to 2022-2024 | ACS 1-year |
| `16_yearly_source_check` | Gap in average pay and Hispanic share of workers in both sources | QWI, ACS 1-year |
| `17_survey_earnings` | Average monthly pay of full-time, year-round workers | ACS, BEA |
| `18_survey_gap_split` | That gap split into industry mix and pay within industry | ACS |
| `19_survey_el_paso_vs_dallas` | Pay in El Paso relative to Dallas, as paid and at local prices | ACS, BEA |

**For comparisons by ethnicity, use tables 17 to 19, not 1, 3 and 8.** The plots and the
short workbook use the ACS, where people report their own ethnicity. QWI imputes part of
it, and the two sources differ (next section).

| Result | QWI, 2025 | ACS, 2020-2024 |
|---|---|---|
| El Paso, monthly gap | $1,412 (25%) | $2,211 (32%, ±3) |
| Part due to industry mix | None | None (±$85) |
| Hispanic pay in El Paso relative to Dallas | 24% lower | 3% higher (±3) |

Coverage also differs: the ACS figures are for full-time, year-round workers, include federal
jobs and count people where they live. Counting ACS workers where they work, Hispanic pay
in El Paso is 5% below Dallas as paid and about 9% above at local prices. Hispanic workers in
the two counties also differ: 39% are not U.S. citizens in Dallas, 12% in El Paso.

## The gap over time

Use the ACS series (tables 14 and 15, figure 7) for the trend. The two Census sources
disagree near the border, and there is a reason to doubt the QWI trend there:

- In QWI, El Paso's gap in average pay falls from 42% in 2012-2014 to 28% in 2022-2024. In the
  ACS, measured in a similar way, it goes from 38% to 33%, within the margin of error.
- From 2019 to 2025 QWI shows non-Hispanic jobs growing 37% in El Paso, 44% in Hidalgo and
  48% in Webb, against 6%, 9% and under 1% for Hispanic jobs. The Hispanic share of El Paso workers
  falls from 78% to 73%, while in the ACS it stays between 85% and 88%.
- QWI takes ethnicity from the 2000 and 2010 censuses and the ACS, and imputes the rest.
  [LEHD documentation](https://lehd.ces.census.gov/data/lehd-snapshot-doc/S2024/sections/person_level/icf.html)
  says newer workers get a simpler imputation. If Hispanic workers are increasingly
  recorded as non-Hispanic, the measured gap shrinks. This is our reading; Census
  describes the effect on race and ethnicity as relatively mild.

The same problem may affect the level of the QWI gap, which is why figures 1 and 6 use the
ACS. Part of the difference between sources is that QWI counts jobs where people work and the ACS
counts workers where they live.

The yearly ACS estimates use one-year samples, so single years in El Paso move by
several points by chance. The three smaller border counties are pooled. Weeks worked are
grouped into the ranges used before 2019. Counties match ACS areas exactly from 2012.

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
professional services, and QWI for average earnings. For ethnic shares near the border, see
"The gap over time" above.

Several other sectors in El Paso also run well above QCEW, such as transportation (24%)
and retail (19%). Few jobs in those two lack a county in QCEW (about 2%), so the reason
is not known.

Two gaps in Collin are larger than this explains and are concentrated in one
subsector each: scientific research (NAICS 5417) and educational support services
(6117). The education gap is about 3,000 private jobs out of 59,000 in total.

## Definitions

- **QWI earnings** are average monthly earnings in full-quarter jobs (`EarnS`),
  averaged over four quarters. Private, state and local employers; federal jobs
  and the self-employed are not covered. Jobs are counted where people work.
- **Hourly pay needed** is the annual amount / 2,080 hours / working adults.
- **Small sectors.** Many ACS cells in small sectors have few workers. Use only those
  not marked `use_with_caution`.
- **Active-duty military** are left out of the ACS sample. Federal civilians are in it,
  while QWI does not cover federal jobs.
- **ACS hourly wage** is annual wages / (weeks x usual hours), 2020–2024 pooled, in
  2025 dollars. Employees only, counted where they live.
- **Household income below threshold** compares total household income with the
  threshold for that household's own size, tenure and metro. It treats everyone in
  the household as one unit, while Census uses families and some unrelated members.
- **Margins of error** are 90%, from the 80 ACS replicate weights.
  `use_with_caution` marks shares with under 100 workers or a margin above 10 points.
- **Pooled wage gap.** In table 12, "All 14 counties" has no county controls, so it also
  reflects Hispanic workers living in lower-paying counties.
- **Household types** count everyone in the household; adults are 18 or older.
- **Price parities** are for metro areas, so counties in one metro share a value.
- **The gap decomposition** is accounting. It covers all sectors and does not control
  for education, age, occupation or hours.
- **The wage gap with controls** (table 12) comes from weighted regressions of the log
  hourly wage for workers aged 18 to 64. What remains is unexplained, not a measure of
  discrimination, and occupation may itself be an outcome of unequal access.
