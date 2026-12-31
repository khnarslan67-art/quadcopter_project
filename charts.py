"""Chart functions. Every function takes a (filtered) DataFrame and returns a figure."""
import matplotlib

matplotlib.use("Agg")  # draw without opening windows

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

# One colour theme for the whole project
PALETTE = ["#1F5F8B", "#E07A2F", "#3C8D6E", "#8A5A9E", "#B8433F", "#7A8A99", "#C9A227"]
MAIN = PALETTE[0]
sns.set_theme(style="whitegrid", palette=PALETTE, font_scale=0.95)

SIZE = (7, 4.5)


def label(col):
    """'country_of_origin' -> 'Country Of Origin'."""
    return col.replace("_", " ").title()


def short(text, width=22):
    text = str(text)
    return text if len(text) <= width else text[: width - 1] + "…"


def empty_figure(message="No data for this chart"):
    fig, ax = plt.subplots(figsize=SIZE)
    ax.text(0.5, 0.5, message, ha="center", va="center")
    ax.axis("off")
    return fig


def top_values(df, col, n):
    """The n most frequent categories, ignoring 'Unknown'."""
    return df.loc[df[col] != "Unknown", col].value_counts().head(n).index.tolist()


def pie_chart(df, cat_col, top=5, what="samples"):
    data = df.loc[df[cat_col] != "Unknown", cat_col].value_counts()
    if data.empty:
        return empty_figure()
    if len(data) > top:
        rest = data.iloc[top:].sum()
        data = data.iloc[:top]
        data["All others"] = rest
    fig, ax = plt.subplots(figsize=SIZE)
    wedges, _, _ = ax.pie(data, autopct=lambda p: f"{p:.0f}%" if p >= 4 else "", startangle=90, colors=PALETTE,
                          pctdistance=0.75, textprops={"color": "white"})
    ax.legend(wedges, [short(i) for i in data.index], title=label(cat_col),
              loc="center left", bbox_to_anchor=(0.95, 0.5))
    ax.set_title(f"Share of {what} by {label(cat_col)}")
    fig.tight_layout()
    return fig


def histogram(df, num_col):
    data = df[num_col].dropna()
    if data.empty:
        return empty_figure()
    fig, ax = plt.subplots(figsize=SIZE)
    sns.histplot(data, bins=30, kde=data.nunique() > 1, color=MAIN, ax=ax)
    ax.set(title=f"Distribution of {label(num_col)}", xlabel=label(num_col),
           ylabel="Seconds of flight")
    fig.tight_layout()
    return fig


def line_chart(df, date_col, num_col):
    data = df.dropna(subset=[date_col, num_col])
    if data.empty:
        return empty_figure()
    series = data.groupby(date_col)[num_col].mean()  # average per flying day
    fig, ax = plt.subplots(figsize=SIZE)
    ax.plot(series.index, series.values, marker="o", color=MAIN)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.set(title=f"Average {label(num_col)} per flying day", xlabel=label(date_col),
           ylabel=f"Average {label(num_col)}")
    ax.tick_params(axis="x", rotation=45)
    fig.tight_layout()
    return fig


def bar_chart(df, cat_col, num_col, top=10, min_count=3):
    data = df[df[cat_col] != "Unknown"].dropna(subset=[num_col])
    if data.empty:
        return empty_figure()
    stats = data.groupby(cat_col)[num_col].agg(["mean", "count"])
    # Skip tiny groups (unreliable average), unless nothing else is left
    if (stats["count"] >= min_count).any():
        stats = stats[stats["count"] >= min_count]
        note = f" (groups with {min_count}+ samples)"
    else:
        note = " (small groups)"
    means = stats["mean"].sort_values(ascending=False).head(top)
    fig, ax = plt.subplots(figsize=SIZE)
    ax.barh([short(i) for i in means.index], means.values, color=MAIN)
    ax.invert_yaxis()
    ax.bar_label(ax.containers[0], fmt="%.1f", padding=3, fontsize=8)
    ax.margins(x=0.1)
    ax.set_title(f"Average {label(num_col)} by {label(cat_col)}\n{note.strip()}")
    ax.set(xlabel=f"Average {label(num_col)}", ylabel=label(cat_col))
    fig.tight_layout()
    return fig


def scatter_plot(df, x_col, y_col, hue_col=None):
    data = df.dropna(subset=list({x_col, y_col}))
    if data.empty:
        return empty_figure()
    fig, ax = plt.subplots(figsize=SIZE)
    if hue_col:
        keep = top_values(data, hue_col, 4)
        groups = data[hue_col].where(data[hue_col].isin(keep), "Rest / unknown")
        order = keep + (["Rest / unknown"] if (~data[hue_col].isin(keep)).any() else [])
        sns.scatterplot(x=data[x_col], y=data[y_col], hue=groups, hue_order=order,
                        alpha=0.6, s=25, ax=ax)
        ax.legend(title=label(hue_col), fontsize=8)
    else:
        sns.scatterplot(x=data[x_col], y=data[y_col], color=MAIN, alpha=0.6, ax=ax)
    ax.set(title=f"{label(y_col)} vs {label(x_col)}", xlabel=label(x_col),
           ylabel=label(y_col))
    fig.tight_layout()
    return fig


def _grouped_plot(plot, df, cat_col, num_col, title):
    """Shared code for the box plot and the violin plot."""
    data = df.dropna(subset=[num_col])
    order = top_values(data, cat_col, 6)
    data = data[data[cat_col].isin(order)]
    if data.empty:
        return empty_figure()
    fig, ax = plt.subplots(figsize=SIZE)
    plot(data=data, x=cat_col, y=num_col, order=order, hue=cat_col,
         hue_order=order, legend=False, ax=ax)
    ax.set_xticks(range(len(order)), [short(i, 18) for i in order], rotation=35,
                  ha="right")
    ax.set(title=f"{title}: {label(num_col)} by {label(cat_col)}",
           xlabel=label(cat_col), ylabel=label(num_col))
    fig.tight_layout()
    return fig


def box_plot(df, cat_col, num_col):
    return _grouped_plot(sns.boxplot, df, cat_col, num_col, "Spread")


def violin_plot(df, cat_col, num_col):
    return _grouped_plot(sns.violinplot, df, cat_col, num_col, "Shape")


def heatmap(df, num_cols):
    data = df[num_cols]
    # Correlation needs columns that actually vary
    data = data.loc[:, data.nunique() > 1]
    if len(data) < 3 or data.shape[1] < 2:
        return empty_figure("Not enough data for a correlation")
    corr = data.corr()
    corr.index = corr.columns = [label(c) for c in corr.columns]
    fig, ax = plt.subplots(figsize=(11, 8))
    cmap = sns.diverging_palette(220, 20, as_cmap=True)
    sns.heatmap(corr, annot=True, fmt=".2f", cmap=cmap, vmin=-1, vmax=1,
                annot_kws={"size": 7}, cbar_kws={"label": "Correlation"}, ax=ax)
    ax.set(title="Correlation between numeric columns", xlabel="Variable",
           ylabel="Variable")
    fig.tight_layout()
    return fig


def area_chart(df, date_col, num_col=None):
    """Running total over time: of a numeric column, or of the number of samples."""
    data = df.dropna(subset=[date_col]).sort_values(date_col)
    if data.empty:
        return empty_figure()
    values = data[num_col].fillna(0) if num_col else pd.Series(1, index=data.index)
    name = label(num_col) if num_col else "Samples"
    total = values.cumsum()
    fig, ax = plt.subplots(figsize=SIZE)
    ax.fill_between(data[date_col], total, color=PALETTE[1], alpha=0.5)
    ax.plot(data[date_col], total, color=MAIN)
    ax.set(title=f"Cumulative {name} over time", xlabel=label(date_col),
           ylabel=f"Cumulative {name}")
    ax.tick_params(axis="x", rotation=45)
    fig.tight_layout()
    return fig


def count_plot(df, cat_col, top=10, what="samples"):
    order = top_values(df, cat_col, top)
    if not order:
        return empty_figure()
    data = df[df[cat_col].isin(order)]
    fig, ax = plt.subplots(figsize=SIZE)
    sns.countplot(data=data, y=cat_col, order=order, color=MAIN, ax=ax)
    ax.set_yticks(range(len(order)), [short(i) for i in order])
    ax.set(title=f"Number of {what} by {label(cat_col)}",
           xlabel=f"Number of {what}", ylabel=label(cat_col))
    fig.tight_layout()
    return fig


def bubble_chart(df, x_col, y_col, size_col):
    """Bonus: three numeric variables at once."""
    data = df.dropna(subset=list({x_col, y_col, size_col}))
    if data.empty:
        return empty_figure()
    biggest = data[size_col].max() or 1
    sizes = 10 + 250 * data[size_col] / biggest
    fig, ax = plt.subplots(figsize=SIZE)
    points = ax.scatter(data[x_col], data[y_col], s=sizes, color=MAIN, alpha=0.3)
    handles, texts = points.legend_elements(
        prop="sizes", num=4, color=MAIN, alpha=0.5,
        func=lambda s: (s - 10) * biggest / 250)
    ax.legend(handles, texts, title=label(size_col), fontsize=8, labelspacing=1.4)
    ax.set(title=f"Bubble chart: size shows {label(size_col)}",
           xlabel=label(x_col), ylabel=label(y_col))
    fig.tight_layout()
    return fig


def pair_plot(df, num_cols):
    """Bonus: every pair of 3 to 5 numeric columns."""
    data = df[num_cols].dropna()
    if len(data) < 3 or len(num_cols) < 2:
        return empty_figure("Not enough data for a pair plot")
    grid = sns.pairplot(data.rename(columns=label), corner=True, diag_kind="hist",
                        plot_kws={"s": 12, "alpha": 0.5, "color": MAIN},
                        diag_kws={"color": MAIN})
    grid.figure.suptitle("Pair plot of selected numeric columns", y=1.02)
    return grid.figure


def flight_profile(df, columns):
    """Readings of one flight against time, one panel per column."""
    if df.empty:
        return empty_figure()
    fig, axes = plt.subplots(len(columns), 1, figsize=(11, 2.1 * len(columns)), sharex=True)
    for i, (ax, col) in enumerate(zip(axes, columns)):
        ax.plot(df["second"], df[col], color=PALETTE[i % len(PALETTE)])
        ax.set_ylabel(label(col), fontsize=8)
    axes[0].set_title(f"Flight {df['flight_id'].iloc[0]} from take-off to landing")
    axes[-1].set_xlabel("Time (seconds)")
    fig.tight_layout()
    return fig
