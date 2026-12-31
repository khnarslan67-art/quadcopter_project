# Delivery Quadcopter Performance Dashboard
An interactive Streamlit dashboard that checks how a package-delivery quadcopter performs:
battery health, power, energy per km, speed, payload and wind.

## Screenshot
![Dashboard](screenshot.png)

## Dataset
- **Name:** Data Collected with Package Delivery Quadcopter Drone (`flights.zip`, `parameters.csv`)
- **Authors:** Rodrigues, Patrikar, Choudhry et al., Carnegie Mellon University (Scientific Data 8, 155, 2021)
- **Link:** https://doi.org/10.1184/R1/12683453
- **License:** CC BY 4.0
- **Size:** 257,896 sensor rows x 28 columns, 209 recordings (38,820 rows x 24 columns after cleaning)
- **About:** DJI Matrice 100 flights with different payload, speed and altitude settings, April to October 2019

## Installation
```
python -m venv venv
venv\Scripts\activate          (Windows)
source venv/bin/activate       (Mac / Linux)
pip install -r requirements.txt
```

## How to run
```
streamlit run app.py
```
The first start takes longer because all flight files are read. The notebook is `notebooks/analysis.ipynb`.

## Project structure
```
quadcopter_project/
├── data/flights.zip, data/parameters.csv
├── notebooks/analysis.ipynb
├── .streamlit/config.toml
├── app.py          layout and filters
├── charts.py       one function per chart
├── filters.py      load, clean, filter, flight summary
├── screenshot.png
├── requirements.txt
└── README.md
```

## Cleaning summary
- One file per flight joined into a single table and matched with its settings
- Negative battery current (sensor offset) set to 0
- Position 0 (no GPS) treated as missing
- Added power, energy, speed, tilt, height, vertical and horizontal speed, and flight phase
- Reduced to one row per second
- Payload, set speed and set altitude turned into categories; hover and ground tests marked
- Unusual power values are real flight events, so they are kept

## Features
**Flight check:** timeline of any flight and an adjustable low-voltage warning.

**Charts (10):** pie, histogram, line, bar, scatter, box, heatmap, area, count, violin. **Bonus:** bubble, pair plot.

**Filters:** date range, category dropdown, numeric range slider, multi-select, text search, reset.

With filters on, flight totals count only the selected seconds.

## Key insights (delivery-route flights)
- Median energy per km rises from 31.0 Wh with no package to 38.2 Wh with 500 g (about 23% more).
- At a set speed of 12 m/s the drone used 30.6 Wh per km, against 45.8 Wh at 4 m/s.
- Climbing draws the most power (about 599 W on average), compared with 511 W in cruise.
- 7 recordings dropped below 20 V.
- Average wind speed and average power are only weakly linked (r = 0.15).

## Using your own flight logs
Put one CSV per flight (`1.csv`, `2.csv`, ...) in `data/flights.zip`. Each needs the columns
`time` (seconds), `battery_voltage`, `battery_current` and, for the full dashboard, the other
columns used in this dataset. `parameters.csv` is optional.
