"""Download the public source files into data/raw. Finished files are reused."""
import requests

from .config import ACS_YEAR, COUNTIES, NO_COUNTY, RAW, STATE, YEAR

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
    "rpp.zip": "https://apps.bea.gov/regional/zip/MARPP.zip",
    **{f"qcew_{f}.csv": f"https://data.bls.gov/cew/data/api/{YEAR}/a/area/{f}.csv"
       for f in [*COUNTIES, STATE, NO_COUNTY]},
}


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
