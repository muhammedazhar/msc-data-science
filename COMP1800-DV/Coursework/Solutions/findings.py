"""Recompute the numbers and draw the three charts used in ../Reports/Findings.md.

Everything is derived from the six CSV files in ../Datasets, so the page can be
checked without running the notebook.

    python findings.py

Needs pandas, numpy and matplotlib. Prints the numbers and writes
Findings-1.png, Findings-2.png and Findings-3.png to ../Reports/Images.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "Datasets"
IMAGES = HERE.parent / "Reports" / "Images"

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK_2, GRID, AXIS, CONTEXT = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#c2c2c2"

pd.set_option("display.width", 200)
pd.set_option("display.max_rows", 100)


def heading(text):
    print(f"\n== {text} ==")


def show(table):
    """Print a table without the trailing spaces pandas leaves on header lines."""
    print("\n".join(line.rstrip() for line in table.to_string().splitlines()))


def style(ax, grid_axis="y"):
    ax.set_facecolor("white")
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    ax.grid(axis=grid_axis, color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    ax.tick_params(colors=INK_2, length=0, labelsize=9)


def thousands(value, _):
    return "0" if value == 0 else f"{value / 1000:.0f}K"


# ---------------------------------------------------------------- data
attributes = {
    "CinemaAge": "Age",
    "CinemaCapacity": "Seats",
    "CinemaMarketing": "Marketing",
    "CinemaOverheads": "Overheads",
    "CinemaSpend": "Spend",
}
cinemas = None
for file_name, column in attributes.items():
    table = pd.read_csv(DATA / f"{file_name}.csv")
    table.columns = ["Id", column]
    cinemas = table if cinemas is None else cinemas.merge(table, on="Id")
file_order = list(cinemas["Id"])
cinemas = cinemas.set_index("Id")

weekly = pd.read_csv(DATA / "CinemaWeeklyVisitors.csv", parse_dates=["Date"]).set_index("Date")
first_week, last_week = weekly.index.min(), weekly.index.max()

heading("Data")
print(f"{weekly.shape[1]} cinemas, {len(weekly)} weekly counts from {first_week.date()} to {last_week.date()}")
print(f"Total visits: {int(weekly.to_numpy().sum()):,}")

# ---------------------------------------------------------------- lifecycle and volume groups
open_weeks = weekly.gt(0)
cinemas["Opened"] = open_weeks.idxmax()
cinemas["Last week"] = open_weeks[::-1].idxmax()
cinemas["Total"] = weekly.sum()
cinemas["Weekly, open"] = [
    weekly.loc[row["Opened"]:row["Last week"], name].mean() for name, row in cinemas.iterrows()
]
cinemas["Zero weeks"] = [
    int((weekly.loc[row["Opened"]:, name] == 0).sum()) if row["Last week"] >= last_week - pd.Timedelta(weeks=1)
    else int((weekly.loc[row["Opened"]:row["Last week"], name] == 0).sum())
    for name, row in cinemas.iterrows()
]
cinemas["Throughout"] = (cinemas["Opened"] == first_week) & (cinemas["Last week"] == last_week)

low_limit, high_limit = cinemas["Total"].quantile([0.33, 0.66])
cinemas["Group"] = pd.cut(
    cinemas["Total"], [-np.inf, low_limit, high_limit, np.inf], labels=["Low", "Medium", "High"]
)
ranked = cinemas.sort_values("Total", ascending=False)

heading("Volume groups (the notebook's rule: 33rd and 66th percentiles of total visits)")
print(f"Low up to {low_limit:,.0f} visits, Medium up to {high_limit:,.0f}, High above")
show(ranked.assign(**{"Weekly, open": ranked["Weekly, open"].round(1),
                      "Opened": ranked["Opened"].dt.date, "Last week": ranked["Last week"].dt.date}))

groups = cinemas.groupby("Group", observed=True)
summary = groups.agg(
    Cinemas=("Total", "size"), Visits=("Total", "sum"), Seats=("Seats", "mean"),
    Marketing=("Marketing", "mean"), Overheads=("Overheads", "mean"), Spend=("Spend", "mean"),
    Open_throughout=("Throughout", "sum"),
)
summary["Share of visits %"] = 100 * summary["Visits"] / summary["Visits"].sum()
heading("Group summary")
show(summary.round(1))
print(f"Top four cinemas: {100 * ranked['Total'].iloc[:4].sum() / ranked['Total'].sum():.1f}% of all visits")
medium_throughout = cinemas[(cinemas["Group"] == "Medium") & cinemas["Throughout"]]["Weekly, open"]
print(f"Medium cinemas open throughout: {medium_throughout.min():.0f} to {medium_throughout.max():.0f} visitors a week")

# ---------------------------------------------------------------- correlations and outliers
heading("Correlations (Pearson)")
show(cinemas[["Age", "Seats", "Marketing", "Overheads", "Spend", "Total"]].corr().round(2))

heading("Marketing spend outliers")
q1, q3 = cinemas["Marketing"].quantile([0.25, 0.75])
z = (cinemas["Marketing"] - cinemas["Marketing"].mean()) / cinemas["Marketing"].std(ddof=0)
print("Above Q3 + 1.5 IQR:", cinemas.index[cinemas["Marketing"] > q3 + 1.5 * (q3 - q1)].tolist())
print("z-score above 3:", cinemas.index[z > 3].tolist())
cinemas["Per seat"] = cinemas["Weekly, open"] / cinemas["Seats"]
print("Weekly visitors per seat, highest five:", cinemas["Per seat"].nlargest(5).round(1).to_dict())

# ---------------------------------------------------------------- seasonality and trend
total = weekly.sum(axis=1)
monthly_total = total.resample("MS").sum()
weeks_in_month = total.resample("MS").count()
throughout = cinemas.index[cinemas["Throughout"]]
steady = weekly[throughout].sum(axis=1)
month_index = 100 * steady.groupby(steady.index.month).mean() / steady.mean()
year_month = steady.groupby([steady.index.year, steady.index.month]).mean().unstack(0)
year_month_index = 100 * year_month / steady.groupby(steady.index.year).mean()

heading("Seasonality and trend")
print("Monthly totals by number of weekly counts in the month:")
show(monthly_total.groupby(weeks_in_month).agg(["count", "mean", "min", "max"]).round(0))
print(f"Correlation of monthly total with weeks in month: {np.corrcoef(monthly_total, weeks_in_month)[0, 1]:.2f}")
print(f"Calendar month index, {len(throughout)} cinemas open throughout (annual average = 100):")
print(month_index.round(1).to_dict())
print("Weekly total by year, all cinemas:", total.groupby(total.index.year).mean().round(0).to_dict())
print("Weekly total by year, open throughout:", steady.groupby(steady.index.year).mean().round(0).to_dict())

# ---------------------------------------------------------------- openings and closures
heading("Openings and closures")
opened = cinemas[cinemas["Opened"] > first_week].sort_values("Opened")
for name, row in opened.iterrows():
    life = weekly.loc[row["Opened"]:, name]
    print(f"{name} opened {row['Opened'].date()}: first 13 weeks {life.iloc[:13].mean():.0f} a week, "
          f"last 13 weeks {life.iloc[-13:].mean():.0f}, zero weeks {int((life == 0).sum())} of {len(life)}")
for name, row in cinemas[cinemas["Last week"] < last_week].iterrows():
    life = weekly.loc[row["Opened"]:row["Last week"], name]
    print(f"{name} last week with visitors {row['Last week'].date()}: last 13 weeks {life.iloc[-13:].mean():.0f} a week, "
          f"before that {life.iloc[:-13].mean():.0f}")

# ---------------------------------------------------------------- unusual weeks
heading("Unusual weeks in the cinemas open throughout")
scores = (weekly[throughout] - weekly[throughout].mean()) / weekly[throughout].std()
print(f"Weeks more than 2 standard deviations from a cinema's mean: {100 * (scores.abs() > 2).to_numpy().mean():.1f}%")
extreme = scores.abs().stack()
extreme = extreme[extreme > 3].sort_values(ascending=False)
print(f"More than 3: {len(extreme)} of {scores.size}")
for (date, name), score in extreme.head(5).items():
    print(f"  {name} {date.date()}: {int(weekly.loc[date, name])} visitors against a mean of {weekly[name].mean():.0f}")

# ---------------------------------------------------------------- checks on two notebook charts
heading("Checks on two charts in the notebook")
alphabetical = cinemas["Total"].sort_index()
by_position = pd.Series(
    pd.cut(alphabetical, [-np.inf, low_limit, high_limit, np.inf], labels=["Low", "Medium", "High"]).to_numpy(),
    index=file_order,
)
matches = int((by_position == cinemas["Group"].reindex(file_order).astype(str)).sum())
print(f"Pair plot of 'high volume' cinemas: labels match the cinema for {matches} of {len(file_order)}")
print("  cinemas it plots:", sorted(by_position.index[by_position == "High"]))
first_low = next(name for name in file_order if cinemas.loc[name, "Group"] == "Low")
series = weekly[first_low]
flagged = series[((series - series.mean()) / series.std()).abs() > 2]
print(f"Anomaly chart for {first_low}: {len(flagged)} weeks flagged, {flagged.index.min().date()} to "
      f"{flagged.index.max().date()}, all at {int(flagged.min())} visitors or more")

# ---------------------------------------------------------------- charts
IMAGES.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "text.color": INK,
                     "axes.labelcolor": INK_2, "figure.facecolor": "white", "savefig.facecolor": "white"})

# Chart 1: total visits per cinema, coloured by whether the cinema was open throughout.
fig, ax = plt.subplots(figsize=(9, 8.6))
style(ax, grid_axis="x")
positions = np.arange(len(ranked))[::-1]
colours = [BLUE if flag else ORANGE for flag in ranked["Throughout"]]
ax.barh(positions, ranked["Total"], height=0.62, color=colours)
ax.set_yticks(positions, ranked.index, color=INK)
ax.xaxis.set_major_formatter(thousands)
ax.set_xlabel("Total visits, January 2019 to December 2022")
ax.set_xlim(0, 262000)
ax.set_ylim(-0.7, len(ranked) - 0.3)
for position, (name, row) in zip(positions, ranked.iterrows()):
    if not row["Throughout"]:
        note = (f"opened {row['Opened']:%b %Y}" if row["Opened"] > first_week
                else f"closed after {row['Last week']:%b %Y}")
        ax.text(row["Total"] + 3000, position, note, va="center", fontsize=8.5, color=INK_2)
labels = [f"High volume\nmore than {high_limit:,.0f} visits", f"Medium volume\nup to {high_limit:,.0f}",
          f"Low volume\nup to {low_limit:,.0f}"]
for index, label in enumerate(labels):
    top = len(ranked) - 0.5 - 10 * index
    if index:
        ax.axhline(top, color=AXIS, linewidth=1)
    ax.text(259000, top - 0.6, label, ha="right", va="top", fontsize=9, color=INK_2)
handles = [plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=ORANGE)]
ax.legend(handles, ["Open for all four years", "Opened or closed during the period"], loc="lower right",
          bbox_to_anchor=(1, 1.01), ncol=2, frameon=False, fontsize=9, borderaxespad=0)
ax.set_title("Eight of the ten low volume cinemas were open for only part of the period",
             loc="left", fontsize=12, fontweight="bold", pad=26)
fig.tight_layout()
fig.savefig(IMAGES / "Findings-1.png", dpi=160)
plt.close(fig)

# Chart 2: monthly totals against the number of weekly counts, and the calendar month index.
fig, (top_ax, bottom_ax) = plt.subplots(2, 1, figsize=(9, 8), gridspec_kw={"height_ratios": [1, 1], "hspace": 0.5})
style(top_ax)
top_ax.bar(monthly_total.index, monthly_total, width=20,
           color=[ORANGE if count == 5 else BLUE for count in weeks_in_month])
top_ax.yaxis.set_major_formatter(thousands)
top_ax.set_ylabel("Visits in the month")
top_ax.legend([plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=ORANGE)],
              ["Month with four weekly counts", "Month with five weekly counts"], loc="lower right",
              bbox_to_anchor=(1, 1.0), ncol=2, frameon=False, fontsize=9, borderaxespad=0)
top_ax.set_title("Monthly totals rise and fall with the number of weekly counts in the month",
                 loc="left", fontsize=12, fontweight="bold", pad=24)

style(bottom_ax)
months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
for year in year_month_index.columns:
    bottom_ax.plot(range(12), year_month_index[year], color=CONTEXT, linewidth=1.2)
bottom_ax.plot(range(12), month_index, color=BLUE, linewidth=2, marker="o", markersize=6,
               markeredgecolor="white", markeredgewidth=1.5)
bottom_ax.axhline(100, color=INK_2, linewidth=1.5, linestyle=(0, (6, 4)))
bottom_ax.text(5.5, 100.15, "Annual average, 100", ha="center", va="bottom", fontsize=8.5, color=INK_2)
low_month = int(month_index.idxmin()) - 1
bottom_ax.annotate(f"{month_index.iloc[-1]:.1f}", (11, month_index.iloc[-1]), textcoords="offset points",
                   xytext=(0, 9), ha="center", fontsize=9, color=INK)
bottom_ax.annotate(f"{month_index.iloc[low_month]:.1f}", (low_month, month_index.iloc[low_month]),
                   textcoords="offset points", xytext=(0, -15), ha="center", fontsize=9, color=INK)
bottom_ax.set_xticks(range(12), months)
bottom_ax.set_xlim(-0.5, 11.5)
bottom_ax.set_ylim(95.5, 105.5)
bottom_ax.set_ylabel("Weekly visitors, index")
bottom_ax.legend([plt.Line2D([], [], color=BLUE, linewidth=2, marker="o", markersize=6),
                  plt.Line2D([], [], color=CONTEXT, linewidth=1.2)],
                 ["Average of the four years", "Each year"], loc="lower right", bbox_to_anchor=(1, 1.0),
                 ncol=2, frameon=False, fontsize=9, borderaxespad=0)
bottom_ax.set_title(f"The real seasonal pattern is small: {len(throughout)} cinemas open throughout",
                    loc="left", fontsize=12, fontweight="bold", pad=24)
fig.savefig(IMAGES / "Findings-2.png", dpi=160, bbox_inches="tight", pad_inches=0.25)
plt.close(fig)

# Chart 3: growth of the six cinemas that opened during the period.
fig, ax = plt.subplots(figsize=(9, 5.2))
style(ax)
ax.axhspan(medium_throughout.min(), medium_throughout.max(), color="#f1f1f1", zorder=0)
ax.text(1, medium_throughout.max() - 6, "Range of the medium volume cinemas open throughout: "
        f"{medium_throughout.min():.0f} to {medium_throughout.max():.0f} a week", va="top", fontsize=8.5, color=INK_2)
cohort_colours = {2020: BLUE, 2021: ORANGE, 2022: AQUA}
for name, row in opened.iterrows():
    smooth = weekly.loc[row["Opened"]:, name].rolling(13).mean().dropna()
    weeks = np.arange(13, 13 + len(smooth))
    ax.plot(weeks, smooth, color=cohort_colours[row["Opened"].year], linewidth=2, solid_capstyle="round")
    ax.scatter(weeks[-1], smooth.iloc[-1], s=45, color=cohort_colours[row["Opened"].year],
               edgecolor="white", linewidth=1.5, zorder=3)
    ax.text(weeks[-1] + 2, smooth.iloc[-1], name, va="center", fontsize=9, color=INK)
ax.set_xlim(0, 168)
ax.set_ylim(0, 310)
ax.set_xlabel("Weeks since opening")
ax.set_ylabel("Visitors a week, 13-week average")
ax.legend([plt.Line2D([], [], color=colour, linewidth=2) for colour in cohort_colours.values()],
          [f"Opened January {year}" for year in cohort_colours], loc="lower right", bbox_to_anchor=(1, 1.0),
          ncol=3, frameon=False, fontsize=9, borderaxespad=0)
ax.set_title("Five of the six new cinemas have grown into the medium volume range",
             loc="left", fontsize=12, fontweight="bold", pad=24)
fig.tight_layout()
fig.savefig(IMAGES / "Findings-3.png", dpi=160)
plt.close(fig)

heading("Charts")
print("Wrote Findings-1.png, Findings-2.png and Findings-3.png to", IMAGES.relative_to(HERE.parent))
