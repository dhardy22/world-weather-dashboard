# World Weather Dashboard

**Live dashboard:** https://world-weather-dashboard.streamlit.app

**Question:** How does temperature relate to the local time of day in cities around the world?

**Answer so far:** afternoon is the warmest time of day on all 6 continents, about 5 °F above a city's own average, and night is the coolest, almost 4 °F below. This comes from one week in December 2026.

An automated data pipeline that gets the past 7 days of hourly temperatures for 609 world cities once a week from the free [Open-Meteo](https://open-meteo.com/) API, cleans it with pandas, stores it in SQLite, and shows it in an interactive Streamlit dashboard.

[Weather data by Open-Meteo.com](https://open-meteo.com/), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

![Dashboard screenshot](images/dashboard.png)

## How it works

```
One-time setup
  geocode_cities.py      finds each city's coordinates     -> data/cities.csv

GitHub Actions (once a week)
  -> fetch_weather.py    asks Open-Meteo for 7 days        -> data/raw_weather.csv (not committed)
  -> clean_weather.py    cleans it, compares each city
                         with its own average              -> data/clean_weather.csv
  -> commits the new clean CSV to the repo
Streamlit Community Cloud picks up the new commit
  -> streamlit_app.py    rebuilds data/weather.db from the clean CSV and updates the charts
```

- **Schedule:** `.github/workflows/scrape.yml` runs every Monday at 10:17 UTC. It can also be started by hand from the Actions tab (**Run workflow**).
- **Each update replaces the last one:** one run covers a full week, so the dashboard always shows the latest 7 days.
- **Refresh:** the sidebar shows the time of the latest update and has a **Refresh data** button that clears the cache and reloads the database.

## Why each city is compared with itself

My first version took one reading per city, all at the same moment. That mixed up time of day with geography: the "afternoon" cities were mostly in South America, where it was summer, so afternoon looked much hotter than it should.

Now every city is seen at all 24 hours, and each hour is compared with that city's own average:

```
difference = temperature at that hour - the city's average temperature
```

"5 °F warmer than usual for this city" means the same thing in Cairo and in Oslo, so all the cities can be compared fairly.

## Data source and license

- **Source:** [Open-Meteo](https://open-meteo.com/). Weather comes from the [forecast API](https://open-meteo.com/en/docs), and most city coordinates come from the [geocoding API](https://open-meteo.com/en/docs/geocoding-api).
- **License:** the data is shared under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), which allows reuse with credit. The dashboard shows the credit and links too.
- **Changes made:** temperatures are requested in °F, averaged over 7 days for each local hour, compared with each city's average, and grouped by time of day.
- **Free API limits:** non-commercial use, under 10,000 calls per day and 600 per minute. Cities are requested 100 at a time with a pause in between, which stays under the limits even if every city counts as one call (609 calls, once a week).
- **Accuracy:** the values come from weather models, not from a thermometer in each city, so they can differ from a local station.

### Why it moved from scraping to an API

This project began as my Code the Dream Python 100 capstone, which scraped a weather website with Selenium. When I reviewed the source's terms before keeping a live version online, I found that they don't allow publishing its data or using extraction tools. I replaced the scraper with Open-Meteo, whose license allows this use.

## Run it locally

```
git clone https://github.com/dhardy22/world-weather-dashboard.git
cd world-weather-dashboard
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

No API key is needed. The repo already has data, so you can go straight to the dashboard:

```
streamlit run streamlit_app.py
```

It opens at http://localhost:8501. If `data/weather.db` is missing or older than the clean CSV, the app rebuilds it first. Stop it with Ctrl + C in the terminal.

To update the data yourself:

1. `python fetch_weather.py` saves the past 7 days to `data/raw_weather.csv`. It takes a little over a minute because of the pauses.
2. `python clean_weather.py` prints the data before and after cleaning, then saves `data/clean_weather.csv`.
3. `python load_weather_db.py` (optional) loads both CSVs into SQLite and runs sample SQL queries. Run step 1 first, because the raw file isn't in the repo.

`python geocode_cities.py` only needs to run again if the city list changes. To correct a city's location, edit `data/city_fixes.csv` and run it again.

Because GitHub Actions commits new data every week, run `git pull` before working locally.

## Cleaning steps

- Remove duplicate hours for the same city.
- Make sure temperature is a number. Drop missing values and anything not possible on Earth (outside -130 to 135 °F).
- Turn local time (`2026-12-22T14:00`) into the hour of the day (0-23).
- Average the 7 days, so each city has one typical temperature for each hour.
- Keep only cities with all 24 hours. A city missing its nights would look too warm on average.
- Subtract the city's own average from each hour.
- Group the hours: night 0-5, morning 6-11, afternoon 12-17 and evening 18-23.
  In the code these are the `pd.cut` bin edges `[-1, 5, 11, 17, 23]`. The first edge is -1 so that hour 0 (midnight) is included in night.

## Finding the right cities

Looking up a city by name can return the wrong place without any error. "Ankara" first matched a village in Madagascar, and "Bridgetown" matched Portland, Oregon. I found these by comparing each match's time zone and country with what was expected. The 57 corrections are in `data/city_fixes.csv`.

## Project files

| File | Purpose |
| --- | --- |
| `geocode_cities.py` | One-time setup: finds latitude, longitude and time zone for each city |
| `fetch_weather.py` | Gets 7 days of hourly temperatures for every city from Open-Meteo |
| `clean_weather.py` | Cleans the raw CSV and compares each city with its own average |
| `load_weather_db.py` | Loads both CSVs into SQLite tables and runs sample queries |
| `streamlit_app.py` | Streamlit dashboard; builds `data/weather.db` when needed and reads from it |
| `.github/workflows/scrape.yml` | GitHub Actions schedule: fetch, clean, and commit the new data |
| `data/cities.csv` | City list with coordinates |
| `data/city_fixes.csv` | Hand-made corrections for cities the lookup misses or gets wrong |
| `data/raw_weather.csv` | Raw hourly temperatures (made by `fetch_weather.py`, not committed) |
| `data/clean_weather.csv` | Cleaned data, 24 rows per city |
| `data/weather.db` | SQLite database (built locally, not committed) |
| `.streamlit/config.toml` | Dashboard color theme |
| `images/dashboard.png` | Dashboard screenshot used in this README |
| `requirements.txt` | Python packages |
