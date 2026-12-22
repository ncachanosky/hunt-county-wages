"""Draw the figures from the output tables (PNG, UTEP colors)."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from . import results
from .config import BORDER, FIGURES, LIVING_WAGE

ORANGE, BLUE, SILVER, TEXT, QUIET = "#FF8200", "#041E42", "#B1B3B3", "#1F1F1F", "#5F6163"
BAND = "#FFF1E0"  # light tint of UTEP orange, behind the border counties
plt.rcParams.update({
    "font.family": ["Open Sans", "Arial", "Inter", "DejaVu Sans"], "font.size": 11,
    "text.color": TEXT, "axes.labelcolor": QUIET, "xtick.color": QUIET, "ytick.color": TEXT,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.edgecolor": SILVER, "axes.axisbelow": True, "grid.color": "#E6E6E6"})
ACS = "Source: Census ACS microdata, 2020–2024, in 2025 dollars."


def canvas(height: float, title: str, subtitle: str, source: str, left: float = .24):
    """A figure with a left-aligned title, subtitle and source line."""
    fig, ax = plt.subplots(figsize=(10, height))
    fig.subplots_adjust(left=left, right=.93, top=1 - 1.25 / height, bottom=.85 / height)
    fig.text(.02, 1 - .32 / height, title, fontsize=15, fontweight="bold", va="center")
    fig.text(.02, 1 - .64 / height, subtitle, color=QUIET, va="center")
    fig.text(.02, .2 / height, source, fontsize=9, color=QUIET, va="center")
    ax.grid(axis="x")
    ax.tick_params(length=0)
    return fig, ax


def legend(ax, handles=None, ncol=4) -> None:
    ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0, 1), ncol=ncol,
              frameon=False, borderaxespad=0, handletextpad=.3, columnspacing=1.5)


def highlight_el_paso(ax) -> None:
    for tick in ax.get_yticklabels():
        if tick.get_text() == "El Paso":
            tick.set_fontweight("bold")


def border_first(d):
    """Border counties on top; the order inside each group is kept."""
    return d.loc[[c for c in d.index if c in BORDER] + [c for c in d.index if c not in BORDER]]


def county_rows(ax, names) -> np.ndarray:
    """Row positions with the border counties apart, on a light background."""
    n, k = len(names), len(BORDER)
    y = np.arange(n)[::-1] + np.where(np.arange(n) < k, 1.0, 0.0)
    ax.axhspan(n - k + .5, n + .5, color=BAND, lw=0, zorder=0)
    for row, text in ((n - .02, "Border counties"), (n - k - 1 + .48, "Other counties")):
        ax.annotate(text, (1, row), xycoords=("axes fraction", "data"), xytext=(-4, 0),
                    textcoords="offset points", ha="right", va="center", fontsize=9.5,
                    color=QUIET, fontweight="bold")
    return y


def dumbbell(ax, left, right, names, labels, y=None) -> None:
    """Two dots per row joined by a line. Each series is (values, label, color)."""
    y = np.arange(len(names))[::-1] if y is None else y
    ax.hlines(y, left[0], right[0], color=SILVER, lw=2, zorder=1)
    for values, label, color in (left, right):
        ax.scatter(values, y, s=75, color=color, label=label, zorder=2)
    ax.set_yticks(y, names)
    highlight_el_paso(ax)
    for yi, text in zip(y, labels):
        ax.annotate(text, (1.0, yi), xycoords=("axes fraction", "data"), xytext=(8, 0),
                    textcoords="offset points", va="center")
    ax.set_ylim(-.7, max(y) + .7)
    legend(ax)


def save(fig, name: str) -> None:
    fig.savefig(FIGURES / f"{name}.png", dpi=200)
    plt.close(fig)
    print(f"  {name}.png")


def earnings_by_county() -> None:
    d = results.county_earnings().sort_values("earnings_hispanic")
    d = border_first(d)
    fig, ax = canvas(6.9, f"Hispanic full-time workers earn {d['gap_pct'].min():.0f}% to "
                     f"{d['gap_pct'].max():.0f}% less, depending on the county",
                     "Average monthly pay of full-time, year-round workers, all industries, and "
                     "the gap in percent", ACS + " ±: 90% margin of error of the gap, in points.",
                     .14)
    fig.subplots_adjust(right=.89)
    dumbbell(ax, (d["earnings_hispanic"], "Hispanic", ORANGE),
             (d["earnings_not_hispanic"], "Not Hispanic", BLUE), d.index,
             [f"{g:.0f}% ±{m:.0f}" for g, m in zip(d["gap_pct"], d["gap_pct_moe90"])],
             county_rows(ax, d.index))
    ax.xaxis.set_major_formatter("${x:,.0f}")
    save(fig, "1_earnings_by_county")


def gap_with_and_without_controls() -> None:
    d = results.wage_gap().drop("All 14 counties").sort_values("+ education")
    d = border_first(d)
    fig, ax = canvas(6.9, "El Paso: one of the smallest gaps before controls, one of the largest after",
                     "How much less Hispanic workers earn per hour (%). Controls: industry, age, "
                     "sex, full-time status, education",
                     ACS + " Webb has a small sample (margin of ±9 points).", .14)
    dumbbell(ax, (d["+ education"], "With controls", ORANGE),
             (d["No controls"], "Without controls", BLUE), d.index, [""] * len(d),
             rows := county_rows(ax, d.index))
    for (_, r), y in zip(d.iterrows(), rows):
        ax.annotate(f"{r['+ education']:.0f}%", (r["+ education"], y), xytext=(-9, 0),
                    textcoords="offset points", ha="right", va="center")
        ax.annotate(f"{r['No controls']:.0f}%", (r["No controls"], y), xytext=(9, 0),
                    textcoords="offset points", va="center")
    ax.set_xlim(0, 40)
    ax.xaxis.set_major_formatter("{x:.0f}%")
    save(fig, "2_gap_with_and_without_controls")


def gap_step_by_step() -> None:
    gap, moe = results.wage_gap(), results.wage_gap("moe90")
    fig, ax = canvas(5.6, "Education closes most of the gap in Dallas, but less in El Paso",
                     "How much less Hispanic workers earn per hour (%), adding controls from left "
                     "to right. Bars show 90% margins of error", ACS, .07)
    x = np.arange(gap.shape[1])
    for county, color, shift, up in (("Dallas", BLUE, -.05, -1), ("El Paso", ORANGE, .05, 1)):
        g = gap.loc[county].to_numpy()
        ax.errorbar(x + shift, g, yerr=moe.loc[county], color=color, ecolor=SILVER,
                    elinewidth=3, marker="o", ms=8, lw=2, label=county)
        for i, v in enumerate(g):
            side = up if i >= 3 else -up
            ax.annotate(f"{v:.0f}%", (x[i] + shift, v), xytext=(side * 9, side * 9),
                        textcoords="offset points", va="center",
                        ha="left" if side > 0 else "right")
    ax.grid(axis="x", visible=False)
    ax.grid(axis="y")
    ax.set_xticks(x, [s.replace(", c", ",\nc").replace(", f", ",\nf") for s in gap.columns])
    ax.tick_params(axis="x", colors=TEXT)
    ax.set_ylim(-4, 38)
    ax.set_xlim(-.4, 5.4)
    ax.yaxis.set_major_formatter("{x:.0f}%")
    legend(ax)
    save(fig, "3_gap_step_by_step")


def living_wage_by_county() -> None:
    b = results.benchmarks().xs(results.MAIN_FAMILY, level="family").sort_values(LIVING_WAGE)
    b = border_first(b)
    fig, ax = canvas(6.9, "A living wage costs less on the border",
                     "Hourly pay each parent needs: two working parents, two children",
                     "Sources: Census poverty thresholds, 2025; own living wage estimate from "
                     "public data.", .14)
    y = county_rows(ax, b.index)
    ax.hlines(y, b["1x poverty threshold"], b[LIVING_WAGE], color="#E6E6E6", lw=2, zorder=1)
    for column, label, color in (("1x poverty threshold", "Poverty line", SILVER),
                                 ("2x poverty threshold", "Twice the poverty line", BLUE),
                                 (LIVING_WAGE, "Living wage (own estimate)", ORANGE)):
        ax.scatter(b[column], y, s=75, color=color, label=label, zorder=2)
    for yi, v in zip(y, b[LIVING_WAGE]):
        ax.annotate(f"${v:.2f}", (v, yi), xytext=(9, 0), textcoords="offset points", va="center")
    ax.set_yticks(y, b.index)
    highlight_el_paso(ax)
    ax.set_xlim(5, 30)
    ax.set_ylim(-.7, max(y) + .7)
    ax.xaxis.set_major_formatter("${x:.0f}")
    legend(ax)
    save(fig, "4_living_wage_by_county")


def share_below(d, name: str, title: str, subtitle: str) -> None:
    """Share of El Paso full-time workers below a line, by industry and ethnicity."""
    d = d.loc["El Paso"].droplevel("industry_name")
    d = d.loc[list(results.SHOWN)].sort_values("share_below_pct h")
    fig, ax = canvas(7.4, title, subtitle,
                     ACS + " Lines: 90% margin of error. * Fewer than 100 workers in the sample.",
                     .28)
    y = np.arange(len(d))
    for g, label, color, shift in (("h", "Hispanic", ORANGE, .17),
                                   ("n", "Not Hispanic", BLUE, -.17)):
        share, moe = d[f"share_below_pct {g}"], d[f"moe90 {g}"]
        ax.errorbar(share, y + shift, xerr=moe, fmt="o", ms=8, color=color, ecolor=SILVER,
                    elinewidth=3, label=label)
        for yi, s, m, n in zip(y + shift, share, moe, d[f"workers_in_sample {g}"]):
            ax.annotate(f"{s:.0f}%{'*' if n < 100 else ''}", (s + m, yi), xytext=(6, 0),
                        textcoords="offset points", va="center", fontsize=10)
    ax.set_yticks(y, [results.SHOWN[i] for i in d.index])
    ax.set_xlim(0, 95)
    ax.xaxis.set_major_formatter("{x:.0f}%")
    legend(ax)
    save(fig, name)


def below_living_wage() -> None:
    line = results.benchmarks().loc[("El Paso", results.MAIN_FAMILY), LIVING_WAGE]
    share_below(results.below_living_wage(), "5_below_living_wage_el_paso",
                "Low pay is shared in retail and restaurants, not in manufacturing",
                f"El Paso: full-time workers paid less than a living wage (${line:.2f} an "
                "hour, two working parents, two children)")


def households_below() -> None:
    share_below(results.households_below(), "9_households_below_2x_poverty_el_paso",
                "Hispanic workers more often live in households below twice the poverty line",
                "El Paso: full-time workers whose household income is below twice the poverty "
                "line for its own size")


def el_paso_against_dallas() -> None:
    d = results.read("19_survey_el_paso_vs_dallas")
    d = d[d["ethnicity"] == "Hispanic"].set_index("industry").loc[list(results.SHOWN)]
    d = d.sort_values("price_adjusted_pct", ascending=False)
    paid, real = d["as_paid_pct"], d["price_adjusted_pct"]
    fig, ax = canvas(6.4, "At local prices, Hispanic workers in El Paso earn about as much as in Dallas, "
                     "or more",
                     "Average pay of Hispanic full-time workers living in El Paso, relative to "
                     "those living in Dallas",
                     ACS + " Prices: BEA, 2025. Gray bars: 90% margins of error, prices taken as "
                     "exact.", .28)
    y = np.arange(len(d))[::-1]
    ax.errorbar(real, y, xerr=d["price_adjusted_moe90"], fmt="none", ecolor=SILVER,
                elinewidth=3, zorder=1)
    dumbbell(ax, (paid, "As paid", BLUE), (real, "Adjusted for local prices", ORANGE),
             [results.SHOWN[i] for i in d.index], [f"{v:+.0f}%" for v in real])
    ax.axvline(0, color=QUIET, lw=1)
    ax.xaxis.set_major_formatter("{x:+.0f}%")
    save(fig, "6_el_paso_against_dallas")


def panels(count: int, title: str, subtitle: str, source: str, height: float):
    """Small panels side by side, two per row, with the shared title and source."""
    fig, axes = plt.subplots(count // 2, 2, figsize=(10, height), sharex=True, sharey=True)
    fig.subplots_adjust(left=.07, right=.97, top=1 - 1.6 / height, bottom=1.1 / height,
                        hspace=.28, wspace=.08)
    fig.text(.02, 1 - .32 / height, title, fontsize=15, fontweight="bold", va="center")
    fig.text(.02, 1 - .64 / height, subtitle, color=QUIET, va="center")
    fig.text(.02, .35 / height, source, fontsize=9, color=QUIET, va="center")
    for ax in axes.flat:
        ax.grid(axis="y")
        ax.tick_params(length=0)
        ax.yaxis.set_major_formatter("{x:.0f}%")
    return fig, axes.flat


def yearly_line(ax, d, gap: str, moe: str | None, label: str, color: str) -> None:
    """A line by year with its margin of error, broken where a year is missing."""
    d = d.set_index("year").reindex(range(d["year"].min(), d["year"].max() + 1))
    if moe:
        ax.fill_between(d.index, -d[gap] - d[moe], -d[gap] + d[moe], color=color, alpha=.13, lw=0)
    ax.plot(d.index, -d[gap], color=color, lw=2, marker="o", ms=5, label=label)


def shared_legend(fig, ax, height: float) -> None:
    fig.legend(*ax.get_legend_handles_labels(), loc="center left", ncol=2, frameon=False,
               bbox_to_anchor=(.01, 1 - .98 / height), handletextpad=.4, columnspacing=1.5)


def gap_by_year() -> None:
    d = results.read("14_yearly_wage_gap")
    fig, axes = panels(4, "The raw gap has narrowed a little; the gap with controls has not",
                       "How much less Hispanic workers earn per hour (%). Controls: industry, "
                       "age, sex, full-time status, education",
                       "Source: Census ACS 1-year microdata. No comparable 2020 data. Bands: 90% "
                       "margins of error. Panels with several counties\ncompare workers inside "
                       "the same county.", 7.6)
    for ax, area in zip(axes, ("El Paso", "Hidalgo, Webb and Cameron", "Dallas",
                               "Other 9 counties")):
        for step, label, color in (("0. none", "Without controls", BLUE),
                                   ("3. + education", "With controls", ORANGE)):
            yearly_line(ax, d[(d["area"] == area) & (d["controls"] == step)], "gap_pct", "moe90",
                        label, color)
        border = area in BORDER or area.startswith(BORDER[1])
        ax.set_facecolor(BAND if border else "white")
        ax.set_title(area + (" (border)" if border else ""), loc="left", fontsize=11.5,
                     fontweight="bold")
        ax.set_ylim(0, 45)
        ax.set_xticks(range(2012, 2025, 2))
    shared_legend(fig, axes[0], 7.6)
    save(fig, "7_gap_by_year")


def sources_by_year() -> None:
    d = results.read("16_yearly_source_check")
    fig, axes = panels(2, "Employer records show a falling gap in El Paso; the survey shows a "
                       "smaller change",
                       "How much less Hispanic workers earn on average (%), all industries, "
                       "no controls",
                       "Sources: Census QWI (employer records, by place of work); ACS 1-year "
                       "microdata (survey, by place of residence, people who\nworked 50 weeks or "
                       "more, no federal jobs). No comparable 2020 survey data. Bands: 90% "
                       "margins of error.", 5.4)
    for ax, county in zip(axes, ("El Paso", "Dallas")):
        g = d[d["county"] == county]
        yearly_line(ax, g, "qwi_gap_pct", None, "Employer records (QWI)", BLUE)
        yearly_line(ax, g.dropna(subset="acs_gap_pct"), "acs_gap_pct", "acs_moe90",
                    "Household survey (ACS)", ORANGE)
        ax.set_title(county, loc="left", fontsize=11.5, fontweight="bold")
        ax.set_ylim(0, 60)
        ax.set_xticks(range(2012, 2026, 2))
    shared_legend(fig, axes[0], 5.4)
    save(fig, "8_gap_by_year_two_sources")


def main() -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    for draw in (earnings_by_county, gap_with_and_without_controls, gap_step_by_step,
                 living_wage_by_county, below_living_wage, el_paso_against_dallas, gap_by_year,
                 sources_by_year, households_below):
        draw()
