-- =====================================================================
-- 01_staging.sql
-- Clean the raw Kaggle table (raw_sales) into a typed staging table.
-- Dialect: SQLite (works with small changes in PostgreSQL / SQL Server)
-- =====================================================================

DROP TABLE IF EXISTS stg_sales;

CREATE TABLE stg_sales AS
WITH parts AS (
    SELECT *,
           substr(Date, 1, instr(Date, '/') - 1)   AS m,
           substr(Date, instr(Date, '/') + 1)      AS rest   -- e.g. '5/2019'
    FROM raw_sales
)
SELECT
    "Invoice ID"                                    AS invoice_id,
    Branch                                          AS branch,
    City                                            AS city,
    "Customer type"                                 AS customer_type,
    Gender                                          AS gender,
    "Product line"                                  AS product_line,
    CAST("Unit price" AS REAL)                      AS unit_price,
    CAST(Quantity AS INTEGER)                       AS quantity,
    CAST("Tax 5%" AS REAL)                          AS tax,
    CAST(Total AS REAL)                             AS total,
    CAST(cogs AS REAL)                              AS cogs,
    CAST("gross income" AS REAL)                    AS gross_income,
    CAST(Rating AS REAL)                            AS rating,
    Payment                                         AS payment,
    -- Date comes as M/D/YYYY -> convert to ISO YYYY-MM-DD
    printf('%04d-%02d-%02d',
        CAST(substr(Date, -4) AS INTEGER),
        CAST(m AS INTEGER),
        CAST(substr(rest, 1, instr(rest, '/') - 1) AS INTEGER)
    )                                               AS sale_date,
    Time                                            AS sale_time,
    CAST(substr(Time, 1, 2) AS INTEGER)             AS sale_hour
FROM parts;

-- Data-quality checks (each should return 0)
SELECT 'duplicate invoices' AS check_name,
       COUNT(*) - COUNT(DISTINCT invoice_id) AS issues FROM stg_sales
UNION ALL
SELECT 'missing values',
       SUM(invoice_id IS NULL OR branch IS NULL OR total IS NULL OR sale_date IS NULL) FROM stg_sales
UNION ALL
SELECT 'total <> cogs + tax (rounding > 0.01)',
       SUM(ABS(total - (cogs + tax)) > 0.01) FROM stg_sales
UNION ALL
SELECT 'hours outside opening time 10-20',
       SUM(sale_hour NOT BETWEEN 10 AND 20) FROM stg_sales;
