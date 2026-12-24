# STEP 1 of the pipeline (GitHub Actions runs this once a week).
# Get the past 7 days of temperatures for every city in data/cities.csv from the free Open-Meteo API.
#
# Input:  data/cities.csv       (made once by geocode_cities.py)
# Output: data/raw_weather.csv  (one row per city per hour, replaced on every run)
# Next:   clean_weather.py
#
# Data licence: CC BY 4.0, "Weather data by Open-Meteo.com" (https://open-meteo.com/).
# Free API: non-commercial use, under 10,000 calls per day. ~600 cities once a week is far below that.
from datetime import datetime
from time import sleep

import pandas as pd
import requests

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
CITIES_FILE = "data/cities.csv"
RAW_FILE = "data/raw_weather.csv"
BATCH_SIZE = 100  # how many cities to ask about in one request
MAX_ATTEMPTS = 3   # how many times to try each request before giving up

# One Session keeps the connection to Open-Meteo open between requests,
# so each batch doesn't have to set up a new secure connection
session = requests.Session()


def get_batch(batch):
    """Ask Open-Meteo for the past week of several cities in one request."""
    params = {
        # comma-separated lists, e.g. "5.35,48.85"
        "latitude": ",".join(batch["latitude"].astype(str)),
        "longitude": ",".join(batch["longitude"].astype(str)),
        "hourly": "temperature_2m",        # one temperature for each hour, 2 meters above the ground
        "past_days": 7,                    # the last 7 full days...
        "forecast_days": 0,                # ...and no forecast
        "temperature_unit": "fahrenheit",  # the default is °C
        "timezone": "auto",                # report each city's time in its own local time zone
    }
    # Retry pattern (same idea as the old scraper): try up to 3 times, waiting longer each time.
    # GitHub's servers sometimes can't connect to Open-Meteo on the first try.
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = session.get(FORECAST_URL, params=params, timeout=60)
            response.raise_for_status()  # treat an error reply as a failed attempt too
            break
        except requests.exceptions.RequestException as e:
            print(f"  Attempt {attempt} failed: {type(e).__name__}")
            if attempt == MAX_ATTEMPTS:
                raise  # give up and stop the script with the error
            sleep(30 * attempt)  # wait 30 s, then 60 s
    data = response.json()
    # With several cities the API returns a list (one item per city);
    # with one city it returns a single dict, so wrap that in a list
    if isinstance(data, dict):
        data = [data]
    return data


cities = pd.read_csv(CITIES_FILE)
updated_at = datetime.now().strftime("%Y-%m-%d %H:%M")
results = []

# Work through the cities 100 at a time
for start in range(0, len(cities), BATCH_SIZE):
    batch = cities.iloc[start:start + BATCH_SIZE]
    print(f"Requesting cities {start + 1}-{start + len(batch)}")
    data = get_batch(batch)

    # The answers come back in the same order as the cities we asked about
    for (_, city), weather in zip(batch.iterrows(), data):
        hourly = weather["hourly"]
        # "time" and "temperature_2m" are two lists of the same length, so pair them up
        for local_time, temperature in zip(hourly["time"], hourly["temperature_2m"]):
            results.append({
                "city": city["city"],
                "continent": city["continent"],
                "local_time": local_time,  # e.g. "2026-12-22T14:00", already in local time
                "temperature": temperature,
                "updated_at": updated_at,
            })
    # The free API allows under 600 calls per minute. Each city may count as one call,
    # so waiting 11 seconds per 100 cities keeps us below that.
    sleep(11)

df = pd.DataFrame(results)
df.to_csv(RAW_FILE, index=False)
print(f"Saved {len(df)} rows for {df['city'].nunique()} cities to {RAW_FILE}")
