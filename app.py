"""Streamlit dashboard. Run with:  streamlit run app.py"""
from pathlib import Path

import matplotlib.pyplot as plt
import streamlit as st

import charts
from charts import label
from filters import (apply_filters, clean_data, flight_summary, get_column_types,
                     load_data)

st.set_page_config(page_title="Delivery Quadcopter Performance", page_icon="🚁", layout="wide")

DATA_DIR = Path(__file__).parent / "data"


@st.cache_data
def get_data(path):
    return clean_data(load_data(path))


def pick(options, *preferred):
    """Index of the first preferred column that exists, otherwise 0."""
    for name in preferred:
        if name in options:
            return options.index(name)
    return 0


def show(column, fig):
    with column:
        st.pyplot(fig)
    plt.close(fig)  # free memory


def reset_filters(defaults):
    for key, value in defaults.items():
        st.session_state[key] = value


st.title("🚁 Delivery Quadcopter Performance")
st.caption("Battery, power, speed, payload and wind for a DJI Matrice 100 delivery quadcopter. "
           "One row = one second of flight. All numbers and charts follow the sidebar filters.")

if not (DATA_DIR / "flights.zip").exists():
    st.error("data/flights.zip not found.")
    st.stop()

df = get_data(str(DATA_DIR))
numeric, categorical, dates, _ = get_column_types(df)
dates = [c for c in dates if df[c].notna().any()]  # logs without parameters.csv have no date
numeric = [c for c in numeric if c not in ("flight", "second", "wind_angle")]
if not numeric or not categorical:
    st.error("The dataset needs at least one numeric and one categorical column.")
    st.stop()

# ---------- Sidebar filters ----------
st.sidebar.header("Filters")
defaults = {}  # widget key -> default value, used by the Reset button
params = {}

# 1. Date range
if dates:
    date_col = dates[0]
    default = (df[date_col].min().date(), df[date_col].max().date())
    defaults["f_date"] = default
    st.session_state.setdefault("f_date", default)
    params["date_col"] = date_col
    params["date_range"] = st.sidebar.date_input(
        f"{label(date_col)} range", min_value=default[0], max_value=default[1],
        key="f_date")

# 2. Category dropdown
cat_col = st.sidebar.selectbox(
    "Category to filter", categorical, format_func=label, key="f_cat_col",
    index=pick(categorical, "payload"))
value_key = f"f_cat_value_{cat_col}"
defaults[value_key] = "All"
params["cat_col"] = cat_col
params["cat_value"] = st.sidebar.selectbox(
    label(cat_col), ["All"] + sorted(df[cat_col].unique()), key=value_key)

# 3. Numeric range slider
num_col = st.sidebar.selectbox(
    "Numeric column to filter", numeric, format_func=label, key="f_num_col",
    index=pick(numeric, "wind_speed"))
low, high = float(df[num_col].min()), float(df[num_col].max())
if low < high:
    range_key = f"f_num_range_{num_col}"
    defaults[range_key] = (low, high)
    st.session_state.setdefault(range_key, (low, high))
    params["num_col"] = num_col
    params["num_range"] = st.sidebar.slider(
        f"{label(num_col)} range", low, high, key=range_key)

# 4. Multi-select
multi_col = st.sidebar.selectbox(
    "Multi-select column", categorical, format_func=label, key="f_multi_col",
    index=pick(categorical, "flight_phase"))
multi_key = f"f_multi_values_{multi_col}"
defaults[multi_key] = []
params["multi_col"] = multi_col
params["multi_values"] = st.sidebar.multiselect(
    f"{label(multi_col)} (empty = all)", sorted(df[multi_col].unique()), key=multi_key)

# 5. Text search
defaults["f_search"] = ""
params["search"] = st.sidebar.text_input(
    "Search text", placeholder="e.g. F012, R5, hover", key="f_search")

# 6. Reset
st.sidebar.button("Reset filters", on_click=reset_filters, args=(defaults,))

# ---------- One filtered DataFrame for everything ----------
filtered_df = apply_filters(df, **params)

if filtered_df.empty:
    st.warning("No rows match these filters. Change them or press Reset filters.")
    st.stop()

flights = flight_summary(filtered_df)
if len(filtered_df) < len(df):
    st.caption("Filters are on: flight totals count only the selected seconds.")

# ---------- KPI cards ----------
delivery = flights[flights["flight_type"] == "Delivery route"]
cards = [
    ("Flights", f"{len(flights)}"),
    ("Flight time (min)", f"{len(filtered_df) / 60:,.0f}"),
    ("Average power (W)", f"{filtered_df['power_w'].mean():.0f}"),
    ("Energy used (Wh)", f"{filtered_df['energy_wh'].sum():,.0f}"),
    ("Lowest voltage (V)", f"{filtered_df['battery_voltage'].min():.1f}"),
    ("Median Wh per km", "-" if delivery["wh_per_km"].dropna().empty
     else f"{delivery['wh_per_km'].median():.1f}"),
]
for column, (name, value) in zip(st.columns(len(cards)), cards):
    column.metric(name, value)


def choose(column, title, options, key, *preferred):
    return column.selectbox(title, options, index=pick(options, *preferred),
                            format_func=label, key=key)


# Fixed lists, so the menus stay the same when only one flight is selected
f_numeric = flights.select_dtypes(include="number").columns.tolist()
f_categorical = ["payload", "set_speed", "set_altitude", "route", "flight_type"]

health, overview, distributions, relationships, trends, data_tab = st.tabs(
    ["Flight check", "Overview", "Distributions", "Relationships", "Trends", "Data"])

with health:
    a, b = st.columns(2)
    flight = a.selectbox("Flight", flights["flight_id"], key="h_flight")
    limit = b.slider("Low-voltage warning level (V)", 18.0, 24.0, 20.0, 0.1, key="h_limit")
    one = filtered_df[filtered_df["flight_id"] == flight]
    row = flights[flights["flight_id"] == flight].iloc[0]
    k = st.columns(5)
    k[0].metric("Payload", row["payload"])
    k[1].metric("Duration (s)", f"{row['duration_s']:.0f}")
    k[2].metric("Energy (Wh)", f"{row['energy_wh']:.1f}")
    k[3].metric("Lowest voltage (V)", f"{row['min_voltage_v']:.2f}")
    k[4].metric("Max tilt (deg)", f"{row['max_tilt_deg']:.0f}")
    if row["min_voltage_v"] < limit:
        st.warning(f"{flight} dropped below {limit:.1f} V. Check the battery.")
    else:
        st.success(f"{flight} stayed above {limit:.1f} V.")
    show(st.container(), charts.flight_profile(
        one, ["height_m", "speed_ms", "power_w", "battery_voltage", "wind_speed"]))
    low = flights[flights["min_voltage_v"] < limit].sort_values("min_voltage_v")
    st.subheader(f"Flights below {limit:.1f} V: {len(low)} of {len(flights)}")
    st.dataframe(low, hide_index=True)

with overview:
    a, b = st.columns(2)
    cat = choose(a, "Compare flights by", f_categorical, "o_cat", "payload")
    num = choose(b, "Value", f_numeric, "o_num", "wh_per_km")
    left, right = st.columns(2)
    show(left, charts.pie_chart(filtered_df, "flight_phase", what="flight time"))
    show(right, charts.count_plot(flights, cat, what="flights"))
    left, right = st.columns(2)
    show(left, charts.bar_chart(flights, cat, num))

with distributions:
    a, b = st.columns(2)
    num = choose(a, "Reading", numeric, "d_num", "power_w")
    cat = choose(b, "Group by", categorical, "d_cat", "flight_phase")
    left, right = st.columns(2)
    show(left, charts.histogram(filtered_df, num))
    show(right, charts.box_plot(filtered_df, cat, num))
    left, right = st.columns(2)
    show(left, charts.violin_plot(flights, "set_speed", "wh_per_km"))

with relationships:
    st.caption("Each point is one flight.")
    a, b, c, d = st.columns(4)
    x = choose(a, "X axis", f_numeric, "r_x", "avg_wind_ms")
    y = choose(b, "Y axis", f_numeric, "r_y", "avg_power_w")
    hue = choose(c, "Colour", f_categorical, "r_hue", "payload")
    size = choose(d, "Bubble size", f_numeric, "r_size", "distance_km")
    left, right = st.columns(2)
    show(left, charts.scatter_plot(flights, x, y, hue))
    show(right, charts.bubble_chart(flights, x, y, size))
    show(st.container(), charts.heatmap(filtered_df, numeric))
    pair_cols = st.multiselect("Pair plot columns (2 to 5)", f_numeric,
                               default=["duration_s", "energy_wh", "avg_power_w",
                                        "min_voltage_v"],
                               max_selections=5, format_func=label, key="r_pair")
    middle = st.columns([1, 3, 1])[1]
    show(middle, charts.pair_plot(flights, pair_cols))

with trends:
    if not dates:
        st.info("No flight dates. Add parameters.csv to see trends.")
    else:
        a, b = st.columns(2)
        num = choose(a, "Daily average of", f_numeric, "t_num", "avg_power_w")
        total = choose(b, "Cumulative total of", ["energy_wh", "distance_km", "duration_s"],
                       "t_total", "energy_wh")
        left, right = st.columns(2)
        show(left, charts.line_chart(flights, "date", num))
        show(right, charts.area_chart(flights, "date", total))

with data_tab:
    st.subheader("One row per flight")
    st.dataframe(flights, hide_index=True)
    st.download_button("Download flight summary (CSV)",
                       flights.to_csv(index=False).encode("utf-8"),
                       "flight_summary.csv", "text/csv")
