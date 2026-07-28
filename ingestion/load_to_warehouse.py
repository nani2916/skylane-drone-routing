"""Load raw parquet (telemetry, missions, assets, incidents, conflicts, resolutions)
into a DuckDB warehouse under schema `raw`. This is the EL; dbt does the T."""
import os, glob, duckdb
from simulation.config import CFG

def main():
    os.makedirs(os.path.dirname(CFG.warehouse), exist_ok=True)
    con = duckdb.connect(CFG.warehouse)
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    for path in sorted(glob.glob(f"{CFG.raw_path}/*.parquet")):
        table = os.path.splitext(os.path.basename(path))[0]
        con.execute(f"CREATE OR REPLACE TABLE raw.{table} AS SELECT * FROM read_parquet('{path}')")
        n = con.execute(f"SELECT count(*) FROM raw.{table}").fetchone()[0]
        print(f"loaded raw.{table}: {n} rows")
    con.close()

if __name__ == "__main__":
    main()
