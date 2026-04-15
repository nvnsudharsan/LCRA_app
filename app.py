"""
LCRA Hydromet Soil Data Portal
===============================

An interactive Streamlit portal for exploring soil moisture / soil temperature
(and rainfall) from LCRA's hydromet network (hydromet.lcra.org).

Features
--------
* Interactive map (Folium + Leaflet) of all soil-monitoring stations.
* Click a marker to load that station's live hourly time series.
* Plots of soil moisture, soil temperature, and rainfall at every depth.
* One-click CSV download of the cleaned time series.

Run
---
    pip install streamlit streamlit-folium folium pandas plotly requests
    streamlit run app.py
"""

from __future__ import annotations

import io
from datetime import datetime
from typing import Dict, List

import folium
import pandas as pd
import plotly.express as px
import requests
import streamlit as st
from streamlit_folium import st_folium


# ---------------------------------------------------------------------------
# Station catalogue
# ---------------------------------------------------------------------------
# IDs come from https://hydromet.lcra.org/media (Soil Data section).
# Coordinates are pulled from the public site-locations API
# (https://hydromet.lcra.org/api/GetDataForAllSites).
STATIONS: List[Dict] = [
    {"id": "1687", "name": "Brady 11 E",                                "lat": 31.1199,   "lon": -99.1404},
    {"id": "2847", "name": "Fredericksburg 10 NNE",                     "lat": 30.42059,  "lon": -98.85185},
    {"id": "2868", "name": "Willow City 6 ENE",                         "lat": 30.43056,  "lon": -98.61361},
    {"id": "3015", "name": "Burnet 1 WSW",                              "lat": 30.75675,  "lon": -98.2353},
    {"id": "3064", "name": "Spicewood 2 NNE",                           "lat": 30.4977,   "lon": -98.1483},
    {"id": "3285", "name": "Fredericksburg 9 SW",                       "lat": 30.1658,   "lon": -98.94976},
    {"id": "3317", "name": "Fredericksburg 5 N",                        "lat": 30.34227,  "lon": -98.8679},
    {"id": "3343", "name": "Pedernales River at LBJ Ranch (Stonewall)", "lat": 30.240741, "lon": -98.63287},
    {"id": "3350", "name": "Blanco 13 WNW",                             "lat": 30.17128,  "lon": -98.61359},
    {"id": "3368", "name": "Stonewall 7 NNE",                           "lat": 30.33,     "lon": -98.6116},
]

BASE_URL = "https://hydromet.lcra.org/media/{sid}.txt"

# LCRA soil files are hourly rows with up to 4 sensor depths and 6 variables
# per depth (28 total columns including the 3 meta columns + rainfall).
# Column layout inferred from the raw feed:
#   station, date, hour, rainfall,
#   VWC_1..4, Sat_1..4, Temp_1..4, EC_1..4, Perm_1..4, Cond_1..4
VAR_GROUPS = [
    ("vwc",   "Soil Moisture (VWC, m³/m³)"),
    ("sat",   "Soil Saturation (fraction)"),
    ("temp",  "Soil Temperature (°F)"),
    ("ec",    "Bulk Electrical Conductivity (dS/m)"),
    ("perm",  "Real Dielectric Permittivity"),
    ("cond",  "Soil Conductivity (dS/m)"),
]
DEPTHS = [1, 2, 3, 4]

COLUMN_NAMES = ["station_id", "date_raw", "hour", "rainfall_in"]
for key, _ in VAR_GROUPS:
    for d in DEPTHS:
        COLUMN_NAMES.append(f"{key}_d{d}")
# LCRA rows sometimes end with a trailing comma → an extra empty column
COLUMN_NAMES.append("_trail")


# ---------------------------------------------------------------------------
# Data loader
# ---------------------------------------------------------------------------
@st.cache_data(ttl=15 * 60, show_spinner=False)
def fetch_station(station_id: str) -> pd.DataFrame:
    """Download the raw hourly soil file for a station and clean it up."""
    url = BASE_URL.format(sid=station_id)
    r = requests.get(url, timeout=30)
    r.raise_for_status()

    df = pd.read_csv(
        io.StringIO(r.text),
        header=None,
        names=COLUMN_NAMES,
        engine="python",
    )
    df = df.drop(columns=["_trail"], errors="ignore")

    # Combine date + hour → proper datetime
    df["hour"] = df["hour"].astype(str).str.zfill(2)
    df["datetime"] = pd.to_datetime(
        df["date_raw"].str.strip() + " " + df["hour"] + ":00",
        format="%b %d %Y %H:%M",
        errors="coerce",
    )
    df = df.dropna(subset=["datetime"]).sort_values("datetime").reset_index(drop=True)

    # Numeric coercion
    numeric_cols = [c for c in df.columns if c not in ("station_id", "date_raw", "hour", "datetime")]
    for c in numeric_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    return df


def available_depths(df: pd.DataFrame, key: str) -> List[int]:
    """Return the list of depth indices that have at least one non-null value."""
    return [d for d in DEPTHS if df.get(f"{key}_d{d}") is not None and df[f"{key}_d{d}"].notna().any()]


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------
st.set_page_config(page_title="LCRA Soil Data Portal", page_icon="🌱", layout="wide")
st.title("🌱 LCRA Hydromet Soil Data Portal")
st.caption(
    "Click a station marker on the map to load its live hourly data "
    "(soil moisture, soil temperature, rainfall). Data is fetched directly "
    "from hydromet.lcra.org and cached for 15 minutes."
)

if "selected_station" not in st.session_state:
    st.session_state.selected_station = STATIONS[0]["id"]

map_col, panel_col = st.columns([1.1, 1.4])

# ---- Map ---------------------------------------------------------------
with map_col:
    st.subheader("Station map")
    fmap = folium.Map(location=[30.5, -98.6], zoom_start=8, tiles="OpenStreetMap")

    for s in STATIONS:
        is_selected = s["id"] == st.session_state.selected_station
        folium.CircleMarker(
            location=[s["lat"], s["lon"]],
            radius=9 if is_selected else 7,
            color="#c0392b" if is_selected else "#2c7fb8",
            fill=True,
            fill_color="#e74c3c" if is_selected else "#41b6c4",
            fill_opacity=0.9,
            weight=2,
            tooltip=f"{s['id']} — {s['name']}",
            popup=folium.Popup(
                f"<b>{s['name']}</b><br>Station {s['id']}<br>"
                f"Lat {s['lat']:.4f}, Lon {s['lon']:.4f}",
                max_width=260,
            ),
        ).add_to(fmap)

    map_state = st_folium(fmap, width=None, height=560, returned_objects=["last_object_clicked_tooltip"])

    # Resolve click → station
    clicked = (map_state or {}).get("last_object_clicked_tooltip")
    if clicked:
        sid = clicked.split(" —")[0].strip()
        if sid != st.session_state.selected_station:
            st.session_state.selected_station = sid
            st.rerun()

    # Dropdown fallback (always works, also handy on mobile)
    id_to_label = {s["id"]: f"{s['id']} — {s['name']}" for s in STATIONS}
    picked_label = st.selectbox(
        "…or pick a station from the list",
        options=list(id_to_label.values()),
        index=[s["id"] for s in STATIONS].index(st.session_state.selected_station),
    )
    picked_id = picked_label.split(" —")[0].strip()
    if picked_id != st.session_state.selected_station:
        st.session_state.selected_station = picked_id
        st.rerun()

# ---- Data panel --------------------------------------------------------
with panel_col:
    selected = next(s for s in STATIONS if s["id"] == st.session_state.selected_station)
    st.subheader(f"Station {selected['id']} — {selected['name']}")
    st.caption(f"Lat {selected['lat']:.4f}, Lon {selected['lon']:.4f}  ·  "
               f"Source: {BASE_URL.format(sid=selected['id'])}")

    try:
        df = fetch_station(selected["id"])
    except Exception as exc:  # pragma: no cover
        st.error(f"Could not fetch data for station {selected['id']}: {exc}")
        st.stop()

    if df.empty:
        st.warning("No data returned for this station right now.")
        st.stop()

    tmin, tmax = df["datetime"].min(), df["datetime"].max()
    st.markdown(
        f"**Records:** {len(df):,} hourly rows  ·  "
        f"**Range:** {tmin:%Y-%m-%d %H:%M} → {tmax:%Y-%m-%d %H:%M} UTC"
    )

    # Date range filter
    d1, d2 = st.slider(
        "Date range",
        min_value=tmin.to_pydatetime(),
        max_value=tmax.to_pydatetime(),
        value=(tmin.to_pydatetime(), tmax.to_pydatetime()),
        format="YYYY-MM-DD HH:mm",
    )
    mask = (df["datetime"] >= d1) & (df["datetime"] <= d2)
    view = df.loc[mask].copy()

    # Variables to plot
    available = [(k, label) for k, label in VAR_GROUPS if available_depths(view, k)]
    default_pick = [k for k, _ in available if k in ("vwc", "temp")] or [available[0][0]]
    pick = st.multiselect(
        "Variables to plot",
        options=[k for k, _ in available],
        default=default_pick,
        format_func=lambda k: dict(available)[k],
    )

    # Rainfall (always useful as context)
    if view["rainfall_in"].notna().any() and view["rainfall_in"].sum() > 0:
        fig_r = px.bar(
            view, x="datetime", y="rainfall_in",
            title="Rainfall (inches, hourly)",
            labels={"datetime": "", "rainfall_in": "Rainfall (in)"},
        )
        fig_r.update_layout(height=220, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig_r, use_container_width=True)

    for key in pick:
        label = dict(VAR_GROUPS)[key]
        depths = available_depths(view, key)
        cols = [f"{key}_d{d}" for d in depths]
        long_df = view.melt(
            id_vars=["datetime"], value_vars=cols,
            var_name="depth", value_name="value",
        )
        long_df["depth"] = long_df["depth"].str.replace(f"{key}_d", "Depth ")
        fig = px.line(
            long_df, x="datetime", y="value", color="depth",
            title=label,
            labels={"datetime": "", "value": label, "depth": "Sensor depth"},
        )
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=40, b=10), legend_title_text="")
        st.plotly_chart(fig, use_container_width=True)

    # ---- Downloads ----
    st.markdown("### Download")
    export = view.drop(columns=["date_raw"]).copy()
    export.insert(0, "station_name", selected["name"])
    csv_bytes = export.to_csv(index=False).encode("utf-8")
    ts = datetime.utcnow().strftime("%Y%m%dT%H%MZ")
    st.download_button(
        "⬇️ Download cleaned CSV",
        data=csv_bytes,
        file_name=f"LCRA_{selected['id']}_{ts}.csv",
        mime="text/csv",
    )

    with st.expander("Preview data table"):
        st.dataframe(view.tail(200), use_container_width=True, height=300)

    st.caption(
        "Data courtesy of LCRA. All values are provisional and subject to change. "
        "Columns: rainfall (in), VWC (m³/m³), soil saturation, soil temperature (°F), "
        "bulk EC (dS/m), real dielectric permittivity, soil conductivity (dS/m) — "
        "each at up to 4 sensor depths (d1 shallowest → d4 deepest)."
    )
