"""Build the short, formatted workbook that goes to readers outside the project."""
import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import results
from .config import LIVING_WAGE, NAMES, SHARE

HEAD = PatternFill("solid", fgColor="041E42")
RULE = Border(bottom=Side(style="thin", color="B1B3B3"))
ACS = "Census ACS microdata, 2020–2024, in 2025 dollars."
PAY = ACS + " Full-time, year-round workers, not adjusted for education or age."
SMALL = "Small sample"


def flag(d: pd.DataFrame, column: str = "use_with_caution") -> pd.Series:
    """Names the groups whose result rests on a small or imprecise sample."""
    h, n = (d[f"{column} {g}"].fillna(True).astype(bool) for g in "hn")
    text = pd.Series("", index=d.index)
    text[h & n], text[h & ~n], text[~h & n] = "Both groups", "Hispanic", "Non-Hispanic"
    return text


def sheets() -> list:
    """Each sheet: name, title, note, table and number format by column."""
    c = results.county_earnings()
    counties = pd.DataFrame({
        "County": c.index, "Hispanic": c["earnings_hispanic"],
        "Non-Hispanic": c["earnings_not_hispanic"], "Difference": c["gap"],
        "Gap (%)": c["gap_pct"], "± points (%)": c["gap_pct_moe90"], "Part due to pay within industries": c["pay_within_industry"],
        "Part due to industry mix": c["industry_mix"]})

    e = results.industry_earnings().reset_index()
    industries = pd.DataFrame({
        "County": e["county"], "Industry": e["industry_name"],
        "Hispanic": e["monthly_earnings h"], "Non-Hispanic": e["monthly_earnings n"],
        "Gap (%)": e["gap_pct"],
        "Hispanic, price-adjusted": e["monthly_earnings_price_adjusted h"],
        "Non-Hispanic, price-adjusted": e["monthly_earnings_price_adjusted n"],
        SMALL: flag(e, "small_sample")})

    gap, moe = results.wage_gap(), results.wage_gap("moe90")
    controls = gap.rename_axis("County").reset_index()
    for step in ("No controls", "+ education"):
        controls[f"Margin of error: {step.lstrip('+ ').lower()}"] = moe[step].to_numpy()

    y = results.read("14_yearly_wage_gap")
    names = {"0. none": "No controls", "3. + education": "With controls"}
    y = y.assign(gap_pct=-y["gap_pct"], controls=y["controls"].map(names))
    w = y.pivot(index=["area", "year"], columns="controls", values=["gap_pct", "moe90"])
    w = w.loc[y["area"].unique().tolist()].reset_index()
    by_year = pd.DataFrame({"County": w["area"], "Year": w["year"].astype(str)} | {
        f"{prefix}{c.lower() if prefix else c}": w[value, c] for value, prefix in (
            ("gap_pct", ""), ("moe90", "Margin of error: ")) for c in names.values()})

    b = results.benchmarks().reset_index()
    needs = pd.DataFrame({
        "County": b["county"], "Family": b["family"],
        "Poverty line": b["1x poverty threshold"],
        "Twice the poverty line": b["2x poverty threshold"],
        "Living wage (own estimate)": b[LIVING_WAGE]})

    s = results.below_living_wage()
    double = results.below_living_wage("2x poverty threshold")
    below = pd.DataFrame({
        "Hispanic (%)": s["share_below_pct h"], "± points": s["moe90 h"],
        "Non-Hispanic (%)": s["share_below_pct n"], "± points ": s["moe90 n"],
        "Hispanic below 2x poverty (%)": double["share_below_pct h"],
        "Non-Hispanic below 2x poverty (%)": double["share_below_pct n"], SMALL: flag(s),
    }).reset_index().drop(columns="industry").rename(
        columns={"county": "County", "industry_name": "Industry"})

    s = results.households_below()
    poor = results.households_below("1x poverty threshold")
    households = pd.DataFrame({
        "Hispanic (%)": s["share_below_pct h"], "± points": s["moe90 h"],
        "Non-Hispanic (%)": s["share_below_pct n"], "± points ": s["moe90 n"],
        "Hispanic below the poverty line (%)": poor["share_below_pct h"],
        "Non-Hispanic below the poverty line (%)": poor["share_below_pct n"], SMALL: flag(s),
    }).reset_index().drop(columns="industry").rename(
        columns={"county": "County", "industry_name": "Industry"})

    order = {name: i for i, name in enumerate(NAMES.values())}
    rank = lambda col: col.map(lambda v: order.get(v, len(order))) if col.name == "County" else col
    industries = industries.sort_values("County", key=rank, kind="stable")
    below = below.sort_values("County", key=rank, kind="stable")
    households = households.sort_values("County", key=rank, kind="stable")
    return [
        ("Gap and controls", "Hispanic hourly wage gap, without and with controls (% less)",
         f"{ACS} Workers aged 18 to 64. Controls add up from left to right. What remains is "
         "unexplained, not a measure of discrimination. Margins are 90%, in points. The last "
         "row also reflects pay differences between counties.",
         controls, "0.0"),
        ("Gap by year", "Hispanic hourly wage gap by year, without and with controls (% less)",
         "Census ACS 1-year microdata. Workers aged 18 to 64. Controls: industry, age, sex, "
         "full-time status, education. Groups of counties compare workers inside the same "
         "county. Margins are 90%, in points. No comparable 2020 data.", by_year, "0.0"),
        ("Earnings by county", "Average monthly pay by county, all industries ($)",
         PAY + " Margins are 90%.", counties, "#,##0"),
        ("Earnings by industry", "Average monthly pay by county and industry ($)",
         f"{PAY} Prices: BEA regional price parities. The last column names groups with "
         "under 100 workers in the sample.", industries, "#,##0"),
        ("Pay needed", "Hourly pay each working adult needs ($)",
         "Poverty lines: Census Supplemental Poverty Measure, 2025, renters. The living wage is "
         "our own estimate from public data, not an official figure.", needs, "0.00"),
        ("Below living wage", "Full-time workers paid less than a living wage (%)",
         f"{ACS} Compared with what each of two working parents with two children needs. "
         "Margins are 90%. The last column names groups with a small or imprecise sample.",
         below, "0"),
        ("Households below 2x poverty",
         "Full-time workers in households below twice the poverty line (%)",
         f"{ACS} Total household income compared with twice the Census poverty threshold for that "
         "household's own size, tenure and metro area. Margins are 90%. The last column names "
         "groups with a small or imprecise sample.", households, "0"),
    ]


def write(book, name: str, title: str, note: str, d: pd.DataFrame, number: str) -> None:
    ws = book.create_sheet(name)
    ws["A1"], ws["A2"] = title, note
    ws["A1"].font = Font(name="Calibri", size=14, bold=True, color="041E42")
    ws["A2"].font = Font(name="Calibri", size=9, italic=True, color="5F6163")
    ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(d.columns))
    ws.row_dimensions[2].height = 40
    for j, column in enumerate(d.columns, 1):
        text = not pd.api.types.is_numeric_dtype(d[column])
        head = ws.cell(4, j, column.strip())
        head.font, head.fill = Font(name="Calibri", bold=True, color="FFFFFF"), HEAD
        head.alignment = Alignment(wrap_text=True, vertical="center",
                                   horizontal="left" if text else "right",
                                   indent=int(text and j > 1))
        for i, v in enumerate(d[column], 5):
            cell = ws.cell(i, j, None if pd.isna(v) else v if text else float(v))
            cell.border = RULE
            if text and j > 1:
                cell.alignment = Alignment(indent=1)
            if not text:
                cell.number_format = "0" if "(%)" in column else number
            if d.iloc[i - 5, 0] == "El Paso":
                cell.font = Font(name="Calibri", bold=True)
        width = max(d[column].str.len().max(), 12) + 2 if text else 15
        ws.column_dimensions[get_column_letter(j)].width = min(width, 48)
    ws.row_dimensions[4].height = 48
    ws.freeze_panes = "B5" if d.iloc[:, 0].is_unique else "C5"
    ws.auto_filter.ref = f"A4:{get_column_letter(len(d.columns))}{len(d) + 4}"
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation, ws.page_setup.fitToHeight = "landscape", 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "4:4"


def main() -> None:
    from openpyxl import Workbook

    SHARE.mkdir(parents=True, exist_ok=True)
    book = Workbook()
    book.remove(book.active)
    for sheet in sheets():
        write(book, *sheet)
    book.save(SHARE / "results_tables.xlsx")
    print("  results_tables.xlsx")
