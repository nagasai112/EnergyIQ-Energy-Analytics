"""Load modeled hours into a dedicated local MySQL 8 database."""
import getpass
from pathlib import Path
import mysql.connector
import pandas as pd


def load(connection):
    cursor = connection.cursor()
    for statement in Path("sql/schema.sql").read_text().split(";"):
        if statement.strip():
            cursor.execute(statement)
    data = pd.read_csv("results/hourly.csv")
    for table, columns in [
        ("readings", ["ts","kwh","kitchen","laundry","water_ac"]),
        ("predictions", ["ts","profile","score","flag","split"])
    ]:
        rows = list(data[columns].itertuples(index=False, name=None))
        # Update existing timestamps so a second import is safe.
        names = ["kwh","kitchen","laundry","water_ac"] if table == "readings" else [
            "profile_id","score","flag","sample_name"]
        changes = ", ".join(f"{col}=VALUES({col})" for col in names)
        query = f"INSERT INTO {table} VALUES (%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE {changes}"
        for start in range(0, len(rows), 1000):
            cursor.executemany(query, rows[start:start+1000])
    connection.commit()
    print("Imported", len(data), "modeled hours")
    cursor.close()


if __name__ == "__main__":
    user = input("Local MySQL username: ")
    with mysql.connector.connect(host="localhost", user=user,
                                 password=getpass.getpass()) as connection:
        load(connection)
