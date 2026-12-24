import math
import os
import sqlite3

import pandas as pd
import plotly.express as px
import streamlit as st

DB_FILE = "data/weather.db"
CSV_FILE = "data/clean_weather.csv"
TIME_ORDER = ["night", "morning", "afternoon", "evening"]
WARMER = "#ec4647"  # red: above the city's average
COOLER = "#257de0"  # blue: below the city's average
CONTINENT_NAMES = {
    "africa": "Africa",
    "asia": "Asia",
    "australasia": "Australasia",
    "europe": "Europe",
    "namerica": "North America",
    "samerica": "South America",
}
# One fixed color per continent, so a continent keeps its color when others are filtered out
CONTINENT_COLORS = {
    "Africa": "#257de0",
    "Asia": "#f47230",
    "Australasia": "#00b894",
    "Europe": "#f2a600",
    "North America": "#ee7fac",
    "South America": "#008a17",
}


# ---------- Load the data ----------
def build_database():
    """Create the database from the clean CSV.
    weather.db is in .gitignore, so a fresh copy of the repo (like Streamlit Cloud) doesn't have it."""
    df = pd.read_csv(CSV_FILE)
    with sqlite3.connect(DB_FILE) as conn:
        df.to_sql("clean_weather", conn, if_exists="replace", index=False)
    conn.close()


@st.cache_data(ttl="1h")  # remember the result, but check for new data again after an hour
def load_data():
    """Read the cleaned weather table from the SQLite database."""
    # Rebuild the database if it's missing, or if the CSV is newer (a new update came in)
    if not os.path.exists(DB_FILE) or os.path.getmtime(CSV_FILE) > os.path.getmtime(DB_FILE):
        build_database()

    with sqlite3.connect(DB_FILE) as conn:
        df = pd.read_sql_query("SELECT * FROM clean_weather", conn)
    conn.close()
    df["continent"] = df["continent"].map(CONTINENT_NAMES)
    return df


def hour_label(hour):
    """Turn 0-23 into a clock time: 0 -> 12 am, 14 -> 2 pm."""
    suffix = "am" if hour < 12 else "pm"
    return f"{hour % 12 or 12} {suffix}"


# ---------- Page title and instructions ----------
st.set_page_config(page_title="World Weather by Time of Day", page_icon="🌍", layout="wide")

df = load_data()
first_day = df["first_day"].iloc[0]
last_day = df["last_day"].iloc[0]
updated_at = df["updated_at"].iloc[0]

st.title("How does temperature relate to the local time of day?")
st.markdown(
    f"Hourly temperatures for {df['city'].nunique()} world cities, 7 days for each city "
    f"(between {first_day} and {last_day}), updated once a week. Each city is compared with **its own average**, "
    "so hot and cold places can be compared fairly.  \n"
    "[Weather data by Open-Meteo.com](https://open-meteo.com/) "
    "([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), averaged by local hour."
)
st.markdown("**How to use:** pick continents and a temperature range in the sidebar. All charts update to match.")

# ---------- Key findings (written by hand, so they don't change with the data) ----------
st.info(
    "**Key findings** (from the week ending Dec 22, 2026)\n\n"
    "- **Afternoon is the warmest time of day**, about 5 °F above a city's own average. "
    "Night is the coolest, almost 4 °F below. This is true on all 6 continents (chart 1).\n"
    "- Afternoon was the warmest part of the day in 559 of 609 cities (92%).\n"
    "- On average, cities are warmest around 2 pm and coldest around 6 am.\n"
    "- The size of the change depends on the place: about 31 °F in Mexicali, "
    "but less than 1 °F in Weno, on a small Pacific island (chart 3).\n"
    "- This is one week in December, so other seasons may look different."
)

# ---------- Sidebar: data freshness ----------
st.sidebar.header("Data")
st.sidebar.caption(f"Last update: {updated_at} Eastern")
if st.sidebar.button("Refresh data"):
    st.cache_data.clear()  # forget the cached data so load_data() runs again
    st.rerun()

# ---------- Sidebar filters ----------
st.sidebar.header("Filter Options")
all_continents = sorted(df["continent"].unique())
selected_continents = st.sidebar.multiselect("Continents", all_continents, default=all_continents)

# Round outward (down for the coldest, up for the warmest) so the slider includes every city
min_temp = math.floor(df["city_average"].min())
max_temp = math.ceil(df["city_average"].max())
temp_range = st.sidebar.slider("City's average temperature (°F)", min_temp, max_temp, (min_temp, max_temp))

# Keep only the cities that match the sidebar choices
filtered_df = df[
    (df["continent"].isin(selected_continents))
    & (df["city_average"] >= temp_range[0])
    & (df["city_average"] <= temp_range[1])
]

if filtered_df.empty:
    st.warning("No cities match these filters. Try selecting more continents or widening the temperature range.")
    st.stop()

# ---------- One row per city: how much does it change over a day? ----------
cities = (
    filtered_df.groupby(["city", "continent"])
    .agg(average=("city_average", "first"), coldest=("temperature", "min"), warmest=("temperature", "max"))
    .reset_index()
)
cities["daily_swing"] = (cities["warmest"] - cities["coldest"]).round(1)

# ---------- Key numbers ----------
# Average difference at each hour across the cities; idxmax/idxmin give the hour of the highest/lowest
by_hour = filtered_df.groupby("local_hour")["difference"].mean()
col1, col2, col3, col4 = st.columns(4)
with col1:
    st.metric("Cities shown", len(cities))
with col2:
    st.metric("Warmest hour", hour_label(by_hour.idxmax()))
with col3:
    st.metric("Coldest hour", hour_label(by_hour.idxmin()))
with col4:
    st.metric("Typical daily swing", f"{cities['daily_swing'].median():.1f} °F")

# ---------- Chart 1: the 24-hour curve for each continent ----------
st.subheader("1. How temperature moves through the day")
curve = filtered_df.groupby(["continent", "local_hour"])["difference"].mean().round(1).reset_index()
chart1 = px.line(
    curve,
    x="local_hour",
    y="difference",
    color="continent",
    color_discrete_map=CONTINENT_COLORS,
    labels={"local_hour": "Local time", "difference": "Difference from average (°F)", "continent": "Continent"},
)
hours = list(range(0, 24, 3))
chart1.update_xaxes(tickvals=hours, ticktext=[hour_label(hour) for hour in hours])
chart1.update_layout(hovermode="x unified")  # hovering shows every continent at that hour
st.plotly_chart(chart1, alt="Difference from average at each local hour, one line per continent")
st.caption("0 is each city's own 7-day average. A taller curve means a bigger change between day and night. Click a continent in the legend to hide it.")

# ---------- Chart 2: difference from average by time of day ----------
st.subheader("2. Warmer or cooler than the city's own average")
by_time = filtered_df.groupby("time_of_day")["difference"].mean().round(1).reset_index()
by_time["direction"] = by_time["difference"].apply(lambda x: "warmer" if x > 0 else "cooler")
chart2 = px.bar(
    by_time,
    x="time_of_day",
    y="difference",
    color="direction",
    color_discrete_map={"warmer": WARMER, "cooler": COOLER},
    category_orders={"time_of_day": TIME_ORDER},
    labels={"time_of_day": "Local time of day", "difference": "Difference from average (°F)"},
    text="difference",
)
chart2.update_traces(texttemplate="%{text:+.1f}", textposition="outside", cliponaxis=False)
chart2.update_layout(showlegend=False)  # the + and - signs already say warmer or cooler
st.plotly_chart(chart2, alt="Average difference from each city's own temperature, by time of day")
st.caption("Night is 12-5 am, morning 6-11 am, afternoon 12-5 pm, evening 6-11 pm.")

# ---------- Chart 3: biggest and smallest swings ----------
st.subheader("3. Cities that change the most and the least in a day")
ranked = cities.sort_values("daily_swing")
biggest_swing = ranked["daily_swing"].max()


def swing_chart(data):
    """Draw a horizontal bar chart of daily swings. Both charts use the same scale."""
    chart = px.bar(
        data,
        x="daily_swing",
        y="city",
        orientation="h",
        color_discrete_sequence=[COOLER],
        labels={"daily_swing": "Daily swing (°F)", "city": ""},
        hover_data=["continent"],
        text="daily_swing",
    )
    chart.update_traces(textposition="outside", cliponaxis=False)
    chart.update_xaxes(range=[0, biggest_swing * 1.15])
    chart.update_yaxes(type="category")
    return chart


left, right = st.columns(2)
with left:
    st.markdown("**Biggest swings**")
    st.plotly_chart(swing_chart(ranked.tail(8)), key="biggest", alt="The cities with the biggest daily temperature swings")
with right:
    st.markdown("**Smallest swings**")
    st.plotly_chart(swing_chart(ranked.head(8)[::-1]), key="smallest", alt="The cities with the smallest daily temperature swings")
st.caption("Daily swing is the city's warmest hour minus its coldest hour, using its 7-day average for each hour.")

# ---------- Data table ----------
with st.expander("Show the data for each city"):
    st.dataframe(
        cities.sort_values("city").rename(columns={
            "city": "City", "continent": "Continent", "average": "Average (°F)",
            "coldest": "Coldest hour (°F)", "warmest": "Warmest hour (°F)", "daily_swing": "Daily swing (°F)",
        }),
        hide_index=True,
        alt="Average temperature and daily swing for each city",
    )
