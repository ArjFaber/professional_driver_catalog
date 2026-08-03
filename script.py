import pandas as pd
import requests
from bs4 import BeautifulSoup
from io import StringIO
import re
import time

championship_pages = {

    "f2": [
        f"https://en.wikipedia.org/wiki/{y}_FIA_Formula_2_Championship"
        for y in range(2022, 2027)
    ],

    "f3": [
        f"https://en.wikipedia.org/wiki/{y}_FIA_Formula_3_Championship"
        for y in range(2022, 2027)
    ],

    "frec": [
        f"https://en.wikipedia.org/wiki/{y}_Formula_Regional_European_Championship"
        for y in range(2022, 2027)
    ],

    "f4_spanish": [
        f"https://en.wikipedia.org/wiki/{y}_F4_Spanish_Championship"
        for y in range(2022, 2027)
    ],

    "f4_italian": [
        f"https://en.wikipedia.org/wiki/{y}_Italian_F4_Championship"
        for y in range(2022, 2027)
    ],

    "f4_british": [
        f"https://en.wikipedia.org/wiki/{y}_F4_British_Championship"
        for y in range(2022, 2027)
    ]
}


headers = {
    "User-Agent": "F4DataScraper/1.0 "
}


def clean_name(name):

    name = str(name).lower()

    # remove references like [12]
    name = re.sub(r"\[.*?\]", "", name)

    # remove car numbers
    name = re.sub(r"^\d+\s*", "", name)

    # remove rookie markers
    name = name.replace("(r)", "")
    
    # remove extra spaces
    name = re.sub(r"\s+", " ", name)

    return name.strip()



def get_tables(url):

    r = requests.get(
        url,
        headers=headers,
        timeout=20
    )

    r.raise_for_status()

    soup = BeautifulSoup(
        r.text,
        "html.parser"
    )

    tables = []

    for table in soup.find_all(
        "table",
        class_="wikitable"
    ):

        try:
            df = pd.read_html(
                StringIO(str(table))
            )[0]

            tables.append(df)

        except:
            pass

    return tables



def find_driver_columns(df):

    cols = []

    for col in df.columns:

        col_name = str(col).lower()

        if (
            "driver" in col_name
            or "drivers" in col_name
            or "entrant" in col_name
        ):
            cols.append(col)

    return cols



all_drivers = []


for championship, pages in championship_pages.items():

    print("\nProcessing:", championship)

    for url in pages:

        print(url)

        try:

            tables = get_tables(url)

            for df in tables:

                driver_cols = find_driver_columns(df)


                for col in driver_cols:

                    for driver in df[col]:

                        name = clean_name(driver)

                        if (
                            len(name) > 3
                            and "driver" not in name
                        ):

                            all_drivers.append(
                                {
                                    "championship": championship,
                                    "driver": name
                                }
                            )
                            

        except Exception as e:

            print("Failed:", e)



drivers = pd.DataFrame(all_drivers)


# remove duplicates
drivers = drivers.drop_duplicates()


# only unique driver names
driver_master = (
    drivers["driver"]
    .drop_duplicates()
    .sort_values()
    .reset_index(drop=True)
)

print("\nTotal unique drivers:",
      len(driver_master))

print(
    driver_master.head(50)
)
import psycopg2

# Convert Series to DataFrame
combined_df = driver_master.to_frame(name="driver")

# PostgreSQL connection
conn = psycopg2.connect(
                host="ep-long-glitter-at9v26w9-pooler.c-9.us-east-1.aws.neon.tech",
                database="neondb",
                user="neondb_owner",
                password="npg_P6OimSTt9ngC",
                port=5432,
                sslmode="require"
            )
cur = conn.cursor()

table_name = "professional_drivers"


# Remove existing table
cur.execute(f'DROP TABLE IF EXISTS "{table_name}";')
conn.commit()


# Create table dynamically
columns = combined_df.columns.tolist()

column_definitions = ", ".join(
    f'"{col}" TEXT'
    for col in columns
)

cur.execute(f"""
CREATE TABLE "{table_name}" (
    {column_definitions}
);
""")

conn.commit()


# Insert data dynamically
column_names = ", ".join(
    f'"{col}"'
    for col in columns
)

placeholders = ", ".join(
    ["%s"] * len(columns)
)

insert_query = f"""
INSERT INTO "{table_name}" ({column_names})
VALUES ({placeholders})
"""


# Convert NaN -> None for PostgreSQL NULL
data = combined_df.where(
    pd.notnull(combined_df),
    None
).values.tolist()


# Safety check
assert all(
    len(row) == len(columns)
    for row in data
), "Column/value mismatch"


cur.executemany(
    insert_query,
    data
)

conn.commit()

cur.close()
conn.close()

print(f"Imported {len(combined_df)} rows into {table_name}")
