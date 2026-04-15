# LCRA Hydromet Soil Data Portal

Interactive Streamlit portal for LCRA soil-moisture / soil-temperature stations
([hydromet.lcra.org](https://hydromet.lcra.org/media)). Click a station on the
map to load live hourly time series, plot soil moisture + temperature at every
sensor depth, and download the cleaned CSV.

## Quick start

```bash
pip install streamlit streamlit-folium folium pandas plotly requests
streamlit run app.py
```

Then open the URL Streamlit prints (usually http://localhost:8501).

## What it does

- Plots 10 LCRA soil-monitoring stations on a Leaflet map (coordinates from the
  public `api/GetDataForAllSites` endpoint).
- Pulls the raw hourly file `https://hydromet.lcra.org/media/{station_id}.txt`
  on demand (cached 15 min), parses the 28-column fixed layout into a clean
  `DataFrame`, and coerces dates/numerics.
- Shows hourly rainfall (bars) plus per-depth line charts for any combination
  of: Soil Moisture (VWC), Saturation, Soil Temperature (°F), Bulk EC,
  Dielectric Permittivity, Soil Conductivity.
- CSV download button for the current date-filtered view.

## Stations included

| ID   | Name                                              | Lat      | Lon       |
| ---- | ------------------------------------------------- | -------- | --------- |
| 1687 | Brady 11 E                                        | 31.1199  | -99.1404  |
| 2847 | Fredericksburg 10 NNE                             | 30.42059 | -98.85185 |
| 2868 | Willow City 6 ENE                                 | 30.43056 | -98.61361 |
| 3015 | Burnet 1 WSW                                      | 30.75675 | -98.2353  |
| 3064 | Spicewood 2 NNE                                   | 30.4977  | -98.1483  |
| 3285 | Fredericksburg 9 SW                               | 30.1658  | -98.94976 |
| 3317 | Fredericksburg 5 N                                | 30.34227 | -98.8679  |
| 3343 | Pedernales River at LBJ Ranch (Stonewall)         | 30.240741| -98.63287 |
| 3350 | Blanco 13 WNW                                     | 30.17128 | -98.61359 |
| 3368 | Stonewall 7 NNE                                   | 30.33    | -98.6116  |

## Data format notes

Each `{id}.txt` is comma-separated with one row per hour and 28 columns:

```
station, date ("Mon  D YYYY"), hour (00-23), rainfall_in,
VWC_1..4, Sat_1..4, Temp_1..4, EC_1..4, Perm_1..4, Cond_1..4
```

Stations with 2-depth sensor strings leave depths 3 & 4 empty; 4-depth stations
(e.g. 3317, 3343) populate all four. Values are provisional per LCRA's
disclaimer.

## Extending

- To add more stations, append to the `STATIONS` list in `app.py`. Their IDs
  can be read off https://hydromet.lcra.org/media and their lat/lon looked up
  from https://hydromet.lcra.org/api/GetDataForAllSites.
- To add rainfall-only or river-gauge stations, point at the Rain / stage
  `.csv` endpoints on the same media page and adapt the parser.
