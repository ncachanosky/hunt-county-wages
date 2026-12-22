"""Study definitions. Change the scope here, not in the other modules."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"
INPUTS = ROOT / "data" / "inputs"
TABLES = ROOT / "output" / "tables"
FIGURES = ROOT / "output" / "figures"
SHARE = ROOT / "output" / "share"

# Texas counties above 500,000 people plus the main border counties.
# Value: (name, CBSA code of its metro area, for price parities and thresholds)
COUNTIES = {
    "48141": ("El Paso", "21340"),
    "48201": ("Harris", "26420"),
    "48113": ("Dallas", "19100"),
    "48439": ("Tarrant", "19100"),
    "48029": ("Bexar", "41700"),
    "48453": ("Travis", "12420"),
    "48085": ("Collin", "19100"),
    "48121": ("Denton", "19100"),
    "48157": ("Fort Bend", "26420"),
    "48215": ("Hidalgo", "32580"),
    "48339": ("Montgomery", "26420"),
    "48491": ("Williamson", "12420"),
    "48479": ("Webb", "29700"),
    "48061": ("Cameron", "15180"),
}
# QCEW areas: Texas, and Texas jobs that employers did not assign to a county.
STATE, NO_COUNTY = "48000", "48999"
NAMES = {fips: name for fips, (name, _) in COUNTIES.items()}

# ACS samples are small in these counties, so they are also reported pooled.
POOL_NAME = "Hidalgo, Webb and Cameron (pooled)"
POOL = ["Hidalgo", "Webb", "Cameron"]
BORDER = ["El Paso"] + POOL

INDUSTRIES = {
    "11": "Agriculture, forestry, fishing and hunting",
    "21": "Mining, oil and gas",
    "22": "Utilities",
    "23": "Construction",
    "31-33": "Manufacturing",
    "42": "Wholesale trade",
    "44-45": "Retail trade",
    "48-49": "Transportation and warehousing",
    "51": "Information",
    "52": "Finance and insurance",
    "53": "Real estate and rental",
    "54": "Professional, scientific and technical services",
    "55": "Management of companies",
    "56": "Administrative, support and waste services",
    "61": "Educational services",
    "62": "Health care and social assistance",
    "71": "Arts, entertainment and recreation",
    "72": "Accommodation and food services",
    "81": "Other services",
    "92": "Public administration",
}
# Sectors that span several two-digit NAICS codes.
SECTOR = {"31": "31-33", "32": "31-33", "33": "31-33", "44": "44-45", "45": "44-45",
          "48": "48-49", "49": "48-49"}

BASE_YEAR, YEAR = 2019, 2025  # QWI comparison years (all four quarters)
ACS_YEAR = 2024               # last year of the 5-year ACS microdata file
# 1-year ACS files for the yearly gap. Counties match PUMAs from 2012; Census released
# only an experimental file for 2020.
ACS_YEARS = [y for y in range(2012, 2025) if y != 2020]

# Full-time, year-round work: 40 hours x 52 weeks.
HOURS_PER_YEAR = 2080

# Families shown against average earnings: (adults, working adults, children).
FAMILIES = {
    "1 adult": (1, 1, 0),
    "1 adult, 2 children": (1, 1, 2),
    "2 adults (1 working), 2 children": (2, 1, 2),
    "2 adults (both working), 2 children": (2, 2, 2),
}
# Benchmarks: Census poverty thresholds times 1 and 2, and our own living wage.
MULTIPLES = {"1x poverty threshold": 1, "2x poverty threshold": 2}
LIVING_WAGE = "living wage (own estimate)"

# CPI-U averages, all items (BLS, CUUR0000SA0). 2025 is the mean of 11 months: BLS
# did not publish October because of the shutdown. They move ACS amounts from
# 2024 dollars to the 2025 dollars of QWI and the poverty thresholds.
CPI = {2012: 229.594, 2013: 232.957, 2014: 236.736, 2015: 237.017, 2016: 240.007,
       2017: 245.120, 2018: 251.107, 2019: 255.657, 2021: 270.970, 2022: 292.655,
       2023: 304.702, 2024: 313.689, 2025: 321.943}
CPI_2024, CPI_2025 = CPI[2024], CPI[2025]

# ACS hourly wages outside this range are treated as reporting errors.
HOURLY_RANGE = (2, 500)
# An ACS share is flagged when the cell is this small or this imprecise.
MIN_WORKERS, MAX_MOE = 100, 10
