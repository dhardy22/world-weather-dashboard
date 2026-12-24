# OPTIONAL: load both CSVs into SQLite and try some SQL queries.
# The dashboard doesn't need this script, because it builds its own table.
#
# Run fetch_weather.py first: raw_weather.csv is not stored in the repo.
import pandas as pd
import sqlite3

DB_FILE = "data/weather.db"
TABLES = ["raw_weather", "clean_weather"]

try:
    with sqlite3.connect(DB_FILE) as conn:
        # Load each CSV into its own table
        for table in TABLES:
            csv_file = "data/" + table + ".csv"
            df = pd.read_csv(csv_file)
            df.to_sql(table, conn, if_exists="replace", index=False)
            print(f"Loaded {len(df)} rows into the {table} table")

        # Check the row counts in the database
        for table in TABLES:
            check = pd.read_sql_query(f"SELECT COUNT(*) AS num_rows FROM {table}", conn)
            print(f"{table}: {check['num_rows'].iloc[0]} rows in the database")

        # Example query: the cities with the biggest swing between their warmest and coldest hour
        sql_statement = """
        SELECT city, continent,
               ROUND(MAX(temperature) - MIN(temperature), 1) AS daily_swing
        FROM clean_weather
        GROUP BY city, continent
        ORDER BY daily_swing DESC
        LIMIT 5
        """
        swings = pd.read_sql_query(sql_statement, conn)
        print("\nBiggest daily swings (°F):")
        print(swings)

        # Example query: degrees above or below each city's own average
        sql_statement = """
        SELECT continent, time_of_day,
               ROUND(AVG(difference), 1) AS avg_difference,
               COUNT(DISTINCT city) AS num_cities
        FROM clean_weather
        GROUP BY continent, time_of_day
        ORDER BY continent, avg_difference
        """
        by_continent = pd.read_sql_query(sql_statement, conn)
        print("\nDifference from each city's own average, by continent and time of day (°F):")
        print(by_continent)

    conn.close()

except sqlite3.Error as e:
    print(f"Database error: {e}")
