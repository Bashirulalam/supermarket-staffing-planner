"""
Run the full SQL pipeline:
  1. load data/raw/supermarket_sales.csv into SQLite (table raw_sales)
  2. run sql/01_staging.sql, 02_star_schema.sql, 03_analysis_views.sql
  3. export star-schema tables and analysis views to outputs/*.csv for Power BI

Usage:  python scripts/run_pipeline.py
Needs:  Python 3.9+ and pandas (pip install pandas)
"""
from pathlib import Path
import sqlite3
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "outputs" / "supermarket.db"
SQL_FILES = ["01_staging.sql", "02_star_schema.sql", "03_analysis_views.sql"]
EXPORT = ["fact_sales", "dim_date", "dim_hour", "dim_branch", "dim_product",
          "v_hourly_demand", "v_weekday_hour", "v_shift_summary",
          "v_rating_vs_load", "v_staffing_plan", "v_peak_hours", "v_product_by_shift",
          "v_hourly_staffing_plan"]


def main() -> None:
    DB.parent.mkdir(exist_ok=True)
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)

    raw = pd.read_csv(ROOT / "data" / "raw" / "supermarket_sales.csv")
    raw.to_sql("raw_sales", con, index=False)
    print(f"Loaded raw_sales: {len(raw)} rows")

    for name in SQL_FILES:
        sql = (ROOT / "sql" / name).read_text(encoding="utf-8")
        # drop comment lines, then split into single statements
        code = "\n".join(l for l in sql.splitlines() if not l.strip().startswith("--"))
        statements = [s.strip() for s in code.split(";") if s.strip()]
        for stmt in statements:
            cur = con.execute(stmt)
            if stmt.lstrip().upper().startswith(("SELECT", "WITH")) and cur.description:
                cols = [c[0] for c in cur.description]
                print(f"\n[{name}] check:")
                print(pd.DataFrame(cur.fetchall(), columns=cols).to_string(index=False))
        con.commit()
        print(f"Ran {name}")

    for obj in EXPORT:
        df = pd.read_sql(f"SELECT * FROM {obj}", con)
        df.to_csv(ROOT / "outputs" / f"{obj}.csv", index=False)
    print(f"\nExported {len(EXPORT)} tables/views to outputs/")
    con.close()


if __name__ == "__main__":
    main()
