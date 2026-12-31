"""Data backend: load, clean and filter. No Streamlit code here, only pandas."""
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

def load_data(data_dir):
    """Read the flight logs (one CSV per flight, inside flights.zip) and add the
    flight settings from parameters.csv if that file exists."""
    data_dir = Path(data_dir)
    frames = []
    with zipfile.ZipFile(data_dir / "flights.zip") as archive:
        for name in sorted(archive.namelist()):
            if name.lower().endswith(".csv"):
                log = pd.read_csv(archive.open(name))
                log["flight"] = int(re.sub(r"\D", "", Path(name).stem) or len(frames) + 1)
                frames.append(log)
    df = pd.concat(frames, ignore_index=True)
    settings = data_dir / "parameters.csv"
    if settings.exists():
        df = df.merge(pd.read_csv(settings), on="flight", how="left")
    return df


def flight_phase(df):
    """Label every second from power, vertical speed and horizontal speed."""
    return np.select(
        [df["power_w"] < 100, df["vertical_speed_ms"] > 0.7,
         df["vertical_speed_ms"] < -0.7, df["horizontal_speed_ms"] > 1.5],
        ["On ground", "Climb", "Descent", "Cruise"], default="Hover")


def clean_data(raw):
    """Clean the raw log (about 5-10 rows per second) and return one row per second."""
    df = raw.copy()
    df.columns = [c.strip().lower() for c in df.columns]
    df = df.drop_duplicates(subset=["flight", "time"]).sort_values(["flight", "time"])

    # Impossible values
    df["battery_current"] = df["battery_current"].clip(lower=0)  # sensor offset
    for col in ["position_x", "position_y", "position_z"]:
        if col in df:
            df[col] = df[col].mask(df[col] == 0)  # 0 means no GPS position
    for col in ["wind_speed", "wind_angle", "position_z"]:
        if col not in df:
            df[col] = np.nan

    # New measurements
    df["power_w"] = df["battery_voltage"] * df["battery_current"]
    dt = df.groupby("flight")["time"].diff().fillna(0)
    df["energy_wh"] = df["power_w"] * dt / 3600
    velocity = [c for c in ["velocity_x", "velocity_y", "velocity_z"] if c in df]
    df["speed_ms"] = np.sqrt((df[velocity] ** 2).sum(axis=1)) if velocity else np.nan
    df["distance_m"] = df["speed_ms"] * dt
    if "orientation_x" in df:
        cos_tilt = 1 - 2 * (df["orientation_x"] ** 2 + df["orientation_y"] ** 2)
        df["tilt_deg"] = np.degrees(np.arccos(cos_tilt.clip(-1, 1)))
    else:
        df["tilt_deg"] = np.nan

    # One row per second: averages for readings, sums for energy and distance
    df["second"] = df["time"].astype(int)
    mean_cols = ["wind_speed", "battery_voltage", "battery_current", "power_w",
                 "speed_ms", "position_z", "tilt_deg"]
    how = {c: "mean" for c in mean_cols}
    how.update({"energy_wh": "sum", "distance_m": "sum", "wind_angle": "first"})
    for col in ["payload", "speed", "altitude", "date", "route", "local_time"]:
        if col in df:
            how[col] = "first"
    out = df.groupby(["flight", "second"], as_index=False).agg(how)

    # Height above take-off point, vertical and horizontal speed
    ground = out.groupby("flight")["position_z"].transform("first")
    out["height_m"] = out.pop("position_z") - ground
    out["vertical_speed_ms"] = out.groupby("flight")["height_m"].diff().fillna(0)
    out["horizontal_speed_ms"] = np.sqrt(
        (out["speed_ms"] ** 2 - out["vertical_speed_ms"] ** 2).clip(lower=0))
    out["flight_phase"] = flight_phase(out)

    # Flight settings as readable categories
    for col in ["payload", "speed", "altitude", "route"]:
        if col not in out:
            out[col] = np.nan
    out["payload_g"] = pd.to_numeric(out["payload"], errors="coerce")
    out["payload"] = out["payload_g"].map(lambda v: f"{v:.0f} g", na_action="ignore")
    out["set_speed"] = out.pop("speed").map(lambda v: f"{v:.0f} m/s", na_action="ignore")
    out["set_altitude"] = out.pop("altitude").map(lambda v: f"{v} m", na_action="ignore")
    route = out["route"].astype(str)
    out["flight_type"] = np.where(route.str.match("R"), "Delivery route",
                                  np.where(route.str.match("[AH]"), "Hover / ground test",
                                           "Unknown"))
    out["date"] = pd.to_datetime(out["date"], errors="coerce") if "date" in out else pd.NaT
    out["flight_id"] = out["flight"].map(lambda n: f"F{n:03d}")
    for col in ["payload", "set_speed", "set_altitude", "route"]:
        out[col] = out[col].fillna("Unknown")
    return out


def flight_summary(df):
    """One row per flight, calculated only from the (filtered) seconds given."""
    table = df.groupby("flight_id", as_index=False).agg(
        date=("date", "first"), route=("route", "first"),
        flight_type=("flight_type", "first"), payload=("payload", "first"),
        set_speed=("set_speed", "first"), set_altitude=("set_altitude", "first"),
        duration_s=("second", "size"), energy_wh=("energy_wh", "sum"),
        distance_m=("distance_m", "sum"), avg_power_w=("power_w", "mean"),
        max_power_w=("power_w", "max"), min_voltage_v=("battery_voltage", "min"),
        avg_wind_ms=("wind_speed", "mean"), max_tilt_deg=("tilt_deg", "max"))
    table["distance_km"] = table.pop("distance_m") / 1000
    # Energy per km only makes sense if the drone really travelled
    table["wh_per_km"] = (table["energy_wh"] / table["distance_km"]).where(
        table["distance_km"] > 0.1)
    return table


def get_column_types(df, max_categories=40):
    """Work out column types automatically.

    Returns (numeric, categorical, date, text). Columns with too many unique
    values are not useful in a dropdown, so they are only used for search.
    """
    numeric = df.select_dtypes(include="number").columns.tolist()
    dates = df.select_dtypes(include="datetime").columns.tolist()
    others = [c for c in df.columns if c not in numeric + dates]
    categorical = [c for c in others if 1 < df[c].nunique() <= max_categories]
    text = others
    return numeric, categorical, dates, text


def apply_filters(df, date_col=None, date_range=None, cat_col=None, cat_value="All",
                  num_col=None, num_range=None, multi_col=None, multi_values=None,
                  search=""):
    """Combine all filters with boolean masks and return the filtered rows.
    A filter that is left at its default is skipped."""
    mask = pd.Series(True, index=df.index)

    if date_col and date_range and len(date_range) == 2:
        start, end = pd.to_datetime(date_range[0]), pd.to_datetime(date_range[1])
        full_range = start <= df[date_col].min() and end >= df[date_col].max().normalize()
        if not full_range:
            # end + 1 day, so that the last selected day is included
            mask &= (df[date_col] >= start) & (df[date_col] < end + pd.Timedelta(days=1))

    if cat_col and cat_value != "All":
        mask &= df[cat_col] == cat_value

    if num_col and num_range:
        low, high = num_range
        # At full range keep everything, including rows with a missing value
        if low > df[num_col].min() or high < df[num_col].max():
            mask &= df[num_col].between(low, high)

    if multi_col and multi_values:
        mask &= df[multi_col].isin(multi_values)

    if search and search.strip():
        text_cols = get_column_types(df)[3]
        found = pd.Series(False, index=df.index)
        for col in text_cols:
            found |= df[col].astype(str).str.contains(
                search.strip(), case=False, na=False, regex=False)
        mask &= found

    return df[mask]
