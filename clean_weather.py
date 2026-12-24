# STEP 2 of the pipeline (runs right after fetch_weather.py).
# Clean the hourly temperatures, then compare each city with its OWN average.
#
# Why its own average? Cairo is always hotter than Oslo, so comparing their temperatures
# tells us about geography, not time of day. "5 degrees warmer than usual for this city"
# means the same thing everywhere.
#
# Input:  data/raw_weather.csv    (one row per city per hour, 7 days)
# Output: data/clean_weather.csv  (24 rows per city: one for each hour of the day)
# Next:   streamlit_app.py reads the clean file
import pandas as pd

RAW_FILE = "data/raw_weather.csv"
CLEAN_FILE = "data/clean_weather.csv"

df = pd.read_csv(RAW_FILE)

# --- Before cleaning ---
print("BEFORE CLEANING")
print(df.shape)
print(df.head())
print("Missing values per column:")
print(df.isna().sum())

# 1. Remove duplicates: each city should have each hour only once
df = df.drop_duplicates(subset=["city", "local_time"])

# 2. Temperature must be a number; anything else becomes NaN
df["temperature"] = pd.to_numeric(df["temperature"], errors="coerce")

# 3. Range check: keep only temperatures possible on Earth (°F). This also drops missing values.
df = df[df["temperature"].between(-130, 135)]

# 4. Local time: "2026-12-22T14:00" -> hour of the day (0-23)
df["local_time"] = pd.to_datetime(df["local_time"])
df["local_hour"] = df["local_time"].dt.hour

# Remember which days the data covers, to show on the dashboard
first_day = df["local_time"].min().date()
last_day = df["local_time"].max().date()
updated_at = df["updated_at"].iloc[0]

# 5. Average the 7 days, so each city has one typical temperature for each hour
clean = df.groupby(["city", "continent", "local_hour"])["temperature"].mean().reset_index()

# 6. Keep only cities with all 24 hours. A city missing its nights would look too warm on average.
hours_per_city = clean.groupby("city")["local_hour"].transform("count")
clean = clean[hours_per_city == 24].copy()

# 7. The main idea: how far is each hour from the city's own average?
# transform("mean") puts the city's average on every one of its rows
clean["city_average"] = clean.groupby("city")["temperature"].transform("mean")
clean["difference"] = clean["temperature"] - clean["city_average"]

# 8. Group hours into parts of the day
clean["time_of_day"] = pd.cut(
    clean["local_hour"],
    bins=[-1, 5, 11, 17, 23],
    labels=["night", "morning", "afternoon", "evening"],
)

clean = clean.round(2)
clean["first_day"] = first_day
clean["last_day"] = last_day
clean["updated_at"] = updated_at

# --- After cleaning ---
print("\nAFTER CLEANING")
print(clean.shape)
print(clean.head())
print("Missing values per column:")
print(clean.isna().sum())

# The answer to the question
print("\nDegrees above or below each city's own average, by time of day:")
print(clean.groupby("time_of_day", observed=True)["difference"].mean().round(1))

clean.to_csv(CLEAN_FILE, index=False)
print("\nSaved to", CLEAN_FILE)
