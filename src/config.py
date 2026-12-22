"""Study definitions. Change the scope here, not in the other modules."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"
INPUTS = ROOT / "inputs"
TABLES = ROOT / "output" / "tables"          # public data only; committed
RESTRICTED = ROOT / "output" / "restricted"  # uses MIT living wages; not committed

# Texas counties above 500,000 people plus the main border counties.
# Value: (name, CBSA code used for the BEA regional price parity)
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

INDUSTRIES = {
    "23": "Construction",
    "31-33": "Manufacturing",
    "54": "Professional, scientific and technical services",
    "61": "Educational services",
    "62": "Health care and social assistance",
}

BASE_YEAR, YEAR = 2019, 2025  # QWI comparison years (all four quarters)
ACS_YEAR = 2024               # last year of the 5-year ACS microdata file

# Full-time hours behind the MIT living wage: 40 hours x 52 weeks.
HOURS_PER_MONTH = 2080 / 12

# CPI-U, all items, not seasonally adjusted (BLS, CUUR0000SA0). ACS wages are
# in 2024 dollars; MIT's 2026 update is in December 2025 dollars.
CPI_ACS = 313.689   # 2024 annual average
CPI_MIT = 324.054   # December 2025

# ACS hourly wages outside this range are treated as reporting errors.
HOURLY_RANGE = (2, 500)
# An ACS share is flagged when the cell is this small or this imprecise.
MIN_WORKERS, MAX_MOE = 100, 10
