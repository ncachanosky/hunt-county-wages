"""Our living wage: a basic budget from public data, plus federal taxes, by county.

It follows the structure of the MIT Living Wage Calculator, but every input is a
federal or Texas state source. It is our estimate, not an official figure.
Families have 1 or 2 adults aged 25 to 50 and up to 3 children aged 4, 9 and 15.
"""
import io
import re
import zipfile

import numpy as np
import openpyxl
import pandas as pd

from .config import COUNTIES, HOURS_PER_YEAR, INPUTS, NAMES, RAW, YEAR

FAMILY_TYPES = [(a, w, c) for a, w in ((1, 1), (2, 1), (2, 2)) for c in range(4)]

# Texas workforce board that covers each county, as named in the child care survey.
BOARDS = {
    "El Paso": "LWDA 10 Borderplex", "Harris": "LWDA 28 Gulf Coast",
    "Dallas": "LWDA 6 Greater Dallas", "Tarrant": "LWDA 5 Tarrant County",
    "Bexar": "LWDA 20 Alamo", "Travis": "LWDA 14 Capital Area",
    "Collin": "LWDA 4 North Central Texas", "Denton": "LWDA 4 North Central Texas",
    "Fort Bend": "LWDA 28 Gulf Coast", "Hidalgo": "LWDA 23 Lower Rio Grande Valley",
    "Montgomery": "LWDA 28 Gulf Coast", "Williamson": "LWDA 15 Rural Capital",
    "Webb": "LWDA 21 South Texas", "Cameron": "LWDA 24 Cameron",
}
WORK_DAYS, SCHOOL_DAYS = 260, 180

# USDA adjustment to the 4-person food plan for other household sizes.
FOOD_SIZE = {1: 1.20, 2: 1.10, 3: 1.05, 4: 1.00, 5: 0.95}

# Average annual employee contribution to employer coverage, Texas private sector,
# 2025 (AHRQ MEPS-IC tables X.C.1, X.E.1 and X.D.1).
PREMIUM = {1: 1638, 2: 5237, "family": 7913}

# Average 100/20 Mbps unlimited plan: FCC 2025 benchmark ($85.85) less its margin
# above the mean ($12.46), from the 2025 Urban Rate Survey methodology report.
INTERNET = 12 * (85.85 - 12.46)

# Federal tax parameters for 2025 (IRS; Child Tax Credit after the 2025 tax law).
DEDUCTION = {"single": 15750, "head": 23625, "joint": 31500}
BRACKETS = {  # tops of the 10%, 12%, 22% and 24% brackets
    "single": [11925, 48475, 103350, 197300],
    "head": [17000, 64850, 103350, 197300],
    "joint": [23850, 96950, 206700, 394600],
}
RATES = [0.10, 0.12, 0.22, 0.24]
FICA = 0.0765
# Earned income credit by children: phase-in rate, maximum, phase-out rate and the
# income where the phase-out starts (unmarried, joint).
EITC = {0: (.0765, 649, .0765, 10620, 17730), 1: (.34, 4328, .1598, 23350, 30470),
        2: (.40, 7152, .2106, 23350, 30470), 3: (.45, 8046, .2106, 23350, 30470)}


def net_tax(wages: float, adults: int, children: int, care: float) -> float:
    """Federal income tax plus employee payroll tax, less credits.

    wages: household pay after pre-tax health premiums. Texas taxes no wage income.
    """
    status = "joint" if adults == 2 else "head" if children else "single"
    taxable, tax, floor = max(0, wages - DEDUCTION[status]), 0.0, 0
    for top, rate in zip(BRACKETS[status], RATES):
        tax += rate * max(0, min(taxable, top) - floor)
        floor = top
    if taxable > floor:
        raise ValueError("Income above the 24% bracket is not modeled")

    # Child care credit (not refundable): children under 13, so at most two here.
    share = 0.35 - 0.01 * np.clip(np.ceil((wages - 15000) / 2000), 0, 15)
    tax -= min(tax, share * min(care, 3000 * min(children, 2)))
    # Child tax credit: $2,200 a child, of which up to $1,700 is refundable.
    used = min(tax, 2200 * children)
    refund = min(2200 * children - used, 1700 * children, 0.15 * max(0, wages - 2500))
    rate_in, most, rate_out, start, start_joint = EITC[children]
    start = start_joint if adults == 2 else start
    earned = max(0, min(rate_in * wages, most) - rate_out * max(0, wages - start))
    return tax - used - refund - earned + FICA * wages


def gross_needed(budget: float, premium: float, adults: int, children: int,
                 care: float) -> float:
    """Household pay before tax that covers the budget, the premium and taxes."""
    low, high = 0.0, 4 * budget
    for _ in range(60):
        wages = (low + high) / 2
        if wages - net_tax(wages, adults, children, care) < budget:
            low = wages
        else:
            high = wages
    return high + premium


def food(adults: int, children: int) -> float:
    """Annual food cost at national prices."""
    p = pd.read_csv(INPUTS / "food_plan.csv", comment="#", index_col="person")["monthly_cost"]
    adult = (p["female 19-50"] + p["male 19-50"]) / 2
    kids = [p["child 4-5"], p["child 9-11"], (p["female 14-18"] + p["male 14-18"]) / 2]
    return 12 * FOOD_SIZE[adults + children] * (adults * adult + sum(kids[:children]))


def child_care() -> pd.DataFrame:
    """Annual median center price by county for children aged 4 and 9.

    Age 4: full-day care every work day. Age 9: part-day care on school days and
    full-day care on the other work days. A 15-year-old needs no paid care.
    """
    sheet = openpyxl.load_workbook(RAW / "child_care.xlsx", data_only=True)["1RatesFull"]
    prices, board, kind, age, median = {}, None, None, None, 7
    for row in sheet.iter_rows(values_only=True):
        first = row[0].strip() if isinstance(row[0], str) else None
        if first and (first.startswith("LWDA") or first == "State of Texas"):
            board, kind = first, None
            continue
        if isinstance(row[median], str):
            assert row[median].strip() == "Median"
            continue
        kind = first or kind
        age = row[2] or age
        if kind and kind.startswith("Licensed Child Care Centers") and row[3]:
            prices[board, age, row[3]] = row[median]
    return pd.DataFrame({c: {
        1: WORK_DAYS * prices[b, "4 years", "Full-day"],
        2: SCHOOL_DAYS * prices[b, "6-13 years", "Part-day"]
           + (WORK_DAYS - SCHOOL_DAYS) * prices[b, "6-13 years", "Full-day"],
    } for c, b in BOARDS.items()}).T


def read_fmr() -> pd.DataFrame:
    """HUD rents by county. The file has a badly formatted date, fixed on reading."""
    fixed = io.BytesIO()
    with zipfile.ZipFile(RAW / "fmr.xlsx") as z, zipfile.ZipFile(fixed, "w") as out:
        for n in z.namelist():
            data = z.read(n)
            if n == "docProps/core.xml":
                data = re.sub(rb"(\d{4})-\s(\d)-", rb"\1-0\2-", data)
            out.writestr(n, data)
    d = pd.read_excel(fixed, dtype={"fips": str})
    d["county"] = d["fips"].str.zfill(10).str[:5].map(NAMES)
    return d[d["county"].notna()].set_index("county")


def rent_index(area: pd.Series) -> pd.Series:
    """Each county's rent relative to the study counties in its HUD rent area.

    HUD gives one rent to a whole metro area. The index is the ACS median gross rent
    of two-bedroom units in the county over the median in the area.
    """
    from .acs import puma_to_county
    with zipfile.ZipFile(RAW / "acs_households.zip") as z:
        name = next(n for n in z.namelist() if n.startswith("psam_h"))
        h = pd.read_csv(z.open(name), dtype={"PUMA": str},
                        usecols=["PUMA", "WGTP", "GRNTP", "BDSP", "ADJHSG"])
    h["county"] = h["PUMA"].str.zfill(5).map(puma_to_county())
    h = h[h["county"].notna() & (h["GRNTP"] > 0) & (h["BDSP"] == 2)]
    h = h.assign(rent=h["GRNTP"] * h["ADJHSG"] / 1e6, area=h["county"].map(area))

    def median(g):
        g = g.sort_values("rent")
        w = g["WGTP"].cumsum()
        return g.loc[w >= w.iloc[-1] / 2, "rent"].iloc[0]
    county = pd.Series({c: median(g) for c, g in h.groupby("county")})
    whole = pd.Series({a: median(g) for a, g in h.groupby("area")})
    return county / county.index.map(area).map(whole)


def price_levels() -> pd.DataFrame:
    """BEA price parities (US = 1) for goods and for services other than housing."""
    with zipfile.ZipFile(RAW / "rpp.zip") as z:
        name = next(n for n in z.namelist() if n.startswith("MARPP_MSA"))
        d = pd.read_csv(z.open(name), dtype=str, encoding="latin-1")
    d["cbsa"] = d["GeoFIPS"].str.extract(r"(\d{5})")
    d["line"] = d["Description"].str.strip()
    p = d.pivot_table(index="cbsa", columns="line", values=str(YEAR), aggfunc="first")
    p = p[["RPPs: Goods", "RPPs: Services: Other"]].astype(float) / 100
    p.columns = ["goods", "services"]
    return pd.DataFrame({n: p.loc[c] for n, c in COUNTIES.values()}).T


def budgets() -> pd.DataFrame:
    """Annual budget by item, taxes and hourly living wage, by county and family."""
    s = pd.read_csv(RAW / "spending.csv").pivot(index="item", columns="group",
                                               values="annual_mean")
    fmr, care, price = read_fmr(), child_care(), price_levels()
    rent = rent_index(fmr["hud_area_code"])
    rows = []
    for c in NAMES.values():
        goods, services = price.loc[c, "goods"], price.loc[c, "services"]
        for adults, workers, children in FAMILY_TYPES:
            people = adults + children
            size = {1: "1 person", 5: "5+ people"}.get(people, f"{people} people")
            travel = ({0: "single earner"}.get(children, "one parent with children")
                      if adults == 1 else f"2+ people, {workers} earner{'s' * (workers - 1)}")
            bedrooms = {0: adults - 1, 1: 2, 2: 2, 3: 3}[children]
            # Someone stays home when one of two adults works, so no paid care.
            paid_care = care.loc[c, list(range(1, min(children, 2) + 1))].sum() \
                if workers == adults else 0
            premium = PREMIUM.get(people, PREMIUM["family"])
            x, t = s[size], s[travel]
            items = {
                "housing": 12 * fmr.loc[c, f"fmr_{bedrooms}"] * rent[c],
                "food": food(adults, children) * goods,
                "child_care": paid_care,
                # All transport spending except new vehicles
                "transport": (t["TRANS"] - t["VEHPURCH"] + t["USEDCARS"]) * goods,
                "medical": x[["MEDSERVS", "DRUGS", "MEDSUPPL"]].sum() * services,
                "phone_internet": x["PHONE"] + INTERNET,
                "other_necessities":
                    x[["APPAREL", "HKPGSUPP", "HHFURNSH", "PERSCARE"]].sum() * goods,
                "civic_recreation":
                    x[["FEESADM", "TVAUDIO", "PETSPLAY", "READING"]].sum() * services,
            }
            needs = sum(items.values())
            gross = gross_needed(needs, premium, adults, children, paid_care)
            rows.append({"county": c, "adults": adults, "working_adults": workers,
                         "children": children, **items, "health_premium": premium,
                         "net_taxes": gross - needs - premium, "annual_before_tax": gross,
                         "living_wage_hourly": gross / workers / HOURS_PER_YEAR})
    return pd.DataFrame(rows)
