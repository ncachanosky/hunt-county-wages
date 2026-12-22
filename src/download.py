"""Download the public source files into data/raw. Finished files are reused."""
import requests

from .config import ACS_YEAR, ACS_YEARS, COUNTIES, NO_COUNTY, RAW, STATE, YEAR

QWI = "https://lehd.ces.census.gov/data/qwi/latest_release/tx"
PUMS = f"https://www2.census.gov/programs-surveys/acs/data/pums/{ACS_YEAR}/5-Year"

FILES = {
    # Race/ethnicity tabulation, county, all ownership (private + state + local)
    "qwi_version.txt": f"{QWI}/version_qwi.txt",
    "qwi_sector.csv.gz": f"{QWI}/qwi_tx_rh_f_gc_ns_oslp_u.csv.gz",
    # Private employers only, for the comparison with QCEW
    "qwi_sector_private.csv.gz": f"{QWI}/qwi_tx_rh_f_gc_ns_op_u.csv.gz",
    "qwi_subsector.csv.gz": f"{QWI}/qwi_tx_rh_f_gc_n3_oslp_u.csv.gz",
    "acs_persons.zip": f"{PUMS}/csv_ptx.zip",
    "acs_households.zip": f"{PUMS}/csv_htx.zip",
    # Census Supplemental Poverty Measure thresholds by metro area
    "spm_thresholds.xlsx": "https://www2.census.gov/programs-surveys/demo/tables/"
                           f"p60/290/SPM-pov-threshold-{YEAR}.xlsx",
    "tract_to_puma.txt": "https://www2.census.gov/geo/docs/maps-data/data/rel2020/"
                         "2020_Census_Tract_to_2020_PUMA.txt",
    # 1-year ACS files and the 2010 PUMAs they use through 2021, for the yearly gap
    **{f"acs_persons_{y}.zip": "https://www2.census.gov/programs-surveys/acs/data/pums/"
                               f"{y}/1-Year/csv_ptx.zip" for y in ACS_YEARS},
    "tract_to_puma_2010.txt": "https://www2.census.gov/geo/docs/maps-data/data/rel/"
                              "2010_Census_Tract_to_2010_PUMA.txt",
    # HUD Fair Market Rents, FY 2026, and the 2025 Texas child care price survey
    "fmr.xlsx": "https://www.huduser.gov/portal/datasets/fmr/fmr2026/"
                "FY26_FMRs_revised.xlsx",
    "child_care.xlsx": "https://txicfw.socialwork.utexas.edu/wp-content/uploads/2025/07/"
                       "SupplementalReport_2025_Market_Rate_14Jun2025nocalc.xlsx",
    "rpp.zip": "https://apps.bea.gov/regional/zip/MARPP.zip",
    **{f"qcew_{f}.csv": f"https://data.bls.gov/cew/data/api/{YEAR}/a/area/{f}.csv"
       for f in [*COUNTIES, STATE, NO_COUNTY]},
}

# BLS Consumer Expenditure Survey means, from FRED: series CXU<item>LB<group>M.
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv"
SPENDING_ITEMS = ["TRANS", "VEHPURCH", "USEDCARS", "MEDSERVS", "DRUGS", "MEDSUPPL",
                  "APPAREL", "HKPGSUPP", "HHFURNSH", "PERSCARE", "PHONE", "FEESADM",
                  "TVAUDIO", "PETSPLAY", "READING"]
SPENDING_GROUPS = {
    "1 person": "0502", "2 people": "0504", "3 people": "0505", "4 people": "0506",
    "5+ people": "0507", "one parent with children": "0609", "single earner": "0703",
    "2+ people, 1 earner": "0705", "2+ people, 2 earners": "0706",
}


def fetch_spending() -> None:
    """Save the YEAR mean of every spending item and household group."""
    target = RAW / "spending.csv"
    if target.exists():
        return
    rows = []
    for item in SPENDING_ITEMS:
        for group, code in SPENDING_GROUPS.items():
            r = requests.get(FRED, params={"id": f"CXU{item}LB{code}M",
                                           "cosd": f"{YEAR}-01-01"}, timeout=120)
            r.raise_for_status()
            values = dict(x.split(",") for x in r.text.split()[1:])
            rows.append(f"{item},\"{group}\",{float(values[f'{YEAR}-01-01'])}")
    target.write_text("item,group,annual_mean\n" + "\n".join(rows) + "\n")


def fetch(name: str, url: str) -> None:
    """Download one file, resuming a partial download if there is one."""
    target, part = RAW / name, RAW / f"{name}.part"
    if target.exists():
        return
    done = part.stat().st_size if part.exists() else 0
    headers = {"Range": f"bytes={done}-"} if done else {}
    with requests.get(url, headers=headers, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(part, "ab" if r.status_code == 206 else "wb") as f:
            for block in r.iter_content(1 << 20):
                f.write(block)
    part.replace(target)


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for name, url in FILES.items():
        print(f"  {name}")
        fetch(name, url)
    print("  spending.csv")
    fetch_spending()
