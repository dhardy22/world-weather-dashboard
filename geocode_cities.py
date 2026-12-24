# SETUP step, run once by hand (not part of the 6-hour schedule).
# The weather API needs coordinates, not city names, so this script finds them.
#
# Input:  data/clean_weather.csv  (city names and continents only)
#         data/city_fixes.csv     (cities the lookup misses or gets wrong, corrected by hand)
# Output: data/cities.csv         (used by fetch_weather.py on every run)
#
# Look up latitude, longitude and time zone for each city,
# using the free Open-Meteo geocoding API (https://open-meteo.com/en/docs/geocoding-api).
# Data licence: CC BY 4.0, "Weather data by Open-Meteo.com".
from time import sleep

import pandas as pd
import requests

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
CITY_SOURCE = "data/clean_weather.csv"   # only the city and continent columns are used
FIXES_FILE = "data/city_fixes.csv"
CITIES_FILE = "data/cities.csv"

# Time zone names start with a region, e.g. "Europe/Paris". We use this to pick the right
# city when a name exists on several continents (Birmingham UK vs. Birmingham, Alabama).
TIMEZONE_PREFIXES = {
    "africa": ("Africa/", "Indian/", "Atlantic/"),
    "asia": ("Asia/", "Indian/"),
    "australasia": ("Australia/", "Pacific/"),
    "europe": ("Europe/", "Atlantic/"),
    "namerica": ("America/", "Pacific/Honolulu", "Atlantic/"),
    "samerica": ("America/", "Atlantic/", "Pacific/Galapagos"),
}

# A session keeps one connection open, which is faster than reconnecting for every city
session = requests.Session()


def find_city(name, continent):
    """Return the first geocoding match on the right continent, or None."""
    params = {"name": name, "count": 10, "language": "en", "format": "json"}
    response = session.get(GEOCODE_URL, params=params, timeout=20)
    response.raise_for_status()
    results = response.json().get("results", [])   # no "results" key means no match

    for place in results:
        if place.get("timezone", "").startswith(TIMEZONE_PREFIXES[continent]):
            return place
    return None


cities = pd.read_csv(CITY_SOURCE)[["city", "continent"]].drop_duplicates()
print("Cities to look up:", len(cities))

# Look up each city. Keep the matches in rows and the misses in not_found.
fixes = pd.read_csv(FIXES_FILE).set_index("city")
rows = []
not_found = []
for city, continent in zip(cities["city"], cities["continent"]):
    if city in fixes.index:
        place = fixes.loc[city]   # use our correction instead of asking the API
    else:
        place = find_city(city, continent)
        sleep(0.11)  # stay under the free API's limit of 600 requests per minute
    if place is None:
        not_found.append(city)
        continue
    rows.append({
        "city": city,
        "continent": continent,
        "country": place.get("country"),
        "latitude": place["latitude"],
        "longitude": place["longitude"],
        "timezone": place["timezone"],
    })

# Save the matches, and print the misses so they can be fixed by hand
df = pd.DataFrame(rows)
df.to_csv(CITIES_FILE, index=False)
print("Saved", len(df), "cities to", CITIES_FILE)
print("Not found:", len(not_found), not_found)
