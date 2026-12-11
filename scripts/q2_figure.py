"""Plot hourly and four-hour distributions of Berkeley traffic records."""

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator, PercentFormatter


def timing_figure(profile: pd.DataFrame) -> Figure:
    """Plot a combined one-hour and four-hour timing_profile DataFrame.

    Return a Matplotlib Figure with the same percentage scale across day
    groups for each interval width. Circles and diamonds identify all tied hourly maxima.
    """
    ink, muted = "#1d2c38", "#475761"
    fills = {"Calls": "#25699E", "Collisions": "#DB6861"}
    edges = {"Calls": "#205B89", "Collisions": "#A33A37"}
    hatches = {"Calls": None, "Collisions": "//"}
    markers = {"Calls": "o", "Collisions": "D"}
    offsets = {"Calls": -0.2, "Collisions": 0.2}
    fig, axes = plt.subplots(2, 2, figsize=(13, 8.3), facecolor="white")
    fig.subplots_adjust(left=0.063, right=0.985, bottom=0.135, top=0.756,
                        hspace=0.50, wspace=0.17)
    fig.text(0.063, 0.936, "When do injury calls and collisions peak?",
             fontsize=22, weight="bold", color=ink)
    fig.text(0.063, 0.892, "Berkeley, 2025  •  Percent of each source’s weekday or weekend records",
             fontsize=12, color=muted)
    fig.legend(handles=[Patch(facecolor=fills["Calls"], edgecolor=edges["Calls"], label="Injury-related traffic calls"),
                        Patch(facecolor=fills["Collisions"], edgecolor=edges["Collisions"], hatch=hatches["Collisions"],
                              label="Reported injury collisions")],
               loc="upper left", bbox_to_anchor=(0.063, 0.864), borderaxespad=0,
               frameon=False, ncol=2, handlelength=1.2, fontsize=11, labelcolor=ink)

    by_day = profile[profile.day_group != "All days"]
    maxima = by_day.groupby("width_hours").percent.max()
    hour_limit = max(15, maxima[1] + 1.5)
    block_limit = max(38, maxima[4] + 5)
    for column, group in enumerate(("Weekdays", "Weekends")):
        subset = profile[profile.day_group == group]
        totals = subset.groupby("source")["total"].first()
        top, bottom = axes[:, column]
        top.set_title(group, loc="left", color=ink, weight="bold", fontsize=15, pad=12)
        top.set_title(f"{totals['Calls']} calls  ·  {totals['Collisions']} collisions",
                      loc="right", color=muted, fontsize=10.5, pad=13)
        peak_hours = set()
        for source, color in fills.items():
            style = dict(facecolor=color, edgecolor=edges[source], linewidth=0.65, hatch=hatches[source])
            records = subset[subset.source == source]
            hourly = records[records.width_hours == 1]
            x = hourly.start_hour + offsets[source]
            top.bar(x, hourly.percent, width=0.37, **style)
            peak = hourly["count"].eq(hourly["count"].max()) & hourly["count"].gt(0)
            peak_hours.update(hourly.loc[peak, "start_hour"])
            top.scatter(x[peak], hourly.percent[peak] + 0.59, marker=markers[source], s=32,
                        facecolor=edges[source], edgecolor="white", linewidth=0.65, zorder=3)

            blocks = records[records.width_hours == 4]
            bars = bottom.bar(blocks.start_hour / 4 + offsets[source], blocks.percent,
                              width=0.37, **style)
            bottom.bar_label(bars, fmt="%.1f", fontsize=9, padding=3, color=edges[source])

        top.set(xlim=(-0.65, 23.65), ylim=(0, hour_limit))
        top.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
        labeled_hours = sorted(set(range(0, 24, 3)) | peak_hours)
        top.set_xticks(labeled_hours, [f"{h:02}" for h in labeled_hours])
        top.set_xticks(range(24), minor=True)
        top.set_xlabel("Hour starting (local time)", color=muted, labelpad=6)
        bottom.set(xlim=(-0.6, 5.6), ylim=(0, block_limit))
        bottom.yaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))
        bottom.set_xticks(range(6), [f"{h:02}–{h+4:02}" for h in range(0, 24, 4)])
        bottom.set_xlabel("Four-hour interval (local time)", color=muted, labelpad=6)
        for axis in (top, bottom):
            axis.set_axisbelow(True)
            axis.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
            axis.grid(axis="y", color="#dce3e7", linewidth=0.7)
            axis.tick_params(length=0, pad=5, colors=muted, labelsize=10)
            for spine in axis.spines.values():
                spine.set_visible(False)
            axis.axhline(0, color="#9caab2", linewidth=0.9)
        top.tick_params(axis="x", which="both", length=2.5, color="#9caab2", labelsize=9)

    fig.text(0.063, 0.042, "Circles mark peak call hours. Diamonds mark peak collision hours. All ties are shown.",
             color=muted, fontsize=10)
    fig.text(0.063, 0.017, "Berkeley Police Department  •  Calls for service and collision reports. Times are local to Berkeley.",
             color=muted, fontsize=9)
    return fig
