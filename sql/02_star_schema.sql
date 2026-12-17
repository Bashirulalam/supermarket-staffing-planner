-- =====================================================================
-- 02_star_schema.sql
-- Build a star schema for Power BI:
--   fact_sales  ->  dim_date, dim_hour, dim_branch, dim_product
-- =====================================================================

-- ---------- dim_branch ----------
DROP TABLE IF EXISTS dim_branch;
CREATE TABLE dim_branch AS
SELECT DISTINCT branch AS branch_key, city
FROM stg_sales
ORDER BY branch;

-- ---------- dim_product ----------
DROP TABLE IF EXISTS dim_product;
CREATE TABLE dim_product AS
SELECT ROW_NUMBER() OVER (ORDER BY product_line) AS product_key,
       product_line
FROM (SELECT DISTINCT product_line FROM stg_sales);

-- ---------- dim_date (one row per calendar day, Jan-Mar 2019) ----------
DROP TABLE IF EXISTS dim_date;
CREATE TABLE dim_date AS
WITH RECURSIVE d(dt) AS (
    SELECT MIN(sale_date) FROM stg_sales
    UNION ALL
    SELECT date(dt, '+1 day') FROM d
    WHERE dt < (SELECT MAX(sale_date) FROM stg_sales)
)
SELECT dt                                         AS date_key,
       CAST(strftime('%m', dt) AS INTEGER)        AS month_no,
       CASE strftime('%m', dt) WHEN '01' THEN 'Jan' WHEN '02' THEN 'Feb' ELSE 'Mar' END AS month_name,
       CAST(strftime('%W', dt) AS INTEGER)        AS week_no,
       -- ISO weekday: 1 = Monday ... 7 = Sunday
       ((CAST(strftime('%w', dt) AS INTEGER) + 6) % 7) + 1 AS weekday_no,
       CASE strftime('%w', dt)
            WHEN '1' THEN 'Monday'   WHEN '2' THEN 'Tuesday' WHEN '3' THEN 'Wednesday'
            WHEN '4' THEN 'Thursday' WHEN '5' THEN 'Friday'  WHEN '6' THEN 'Saturday'
            ELSE 'Sunday' END                     AS weekday_name,
       CASE WHEN strftime('%w', dt) IN ('0','6') THEN 'Weekend' ELSE 'Weekday' END AS day_type
FROM d;

-- ---------- dim_hour (opening hours 10:00-20:59, grouped into shifts) ----------
DROP TABLE IF EXISTS dim_hour;
CREATE TABLE dim_hour AS
WITH RECURSIVE h(hr) AS (SELECT 10 UNION ALL SELECT hr + 1 FROM h WHERE hr < 20)
SELECT hr                                         AS hour_key,
       printf('%02d:00', hr)                      AS hour_label,
       CASE WHEN hr BETWEEN 10 AND 13 THEN 'Morning (10-14)'
            WHEN hr BETWEEN 14 AND 16 THEN 'Afternoon (14-17)'
            ELSE 'Evening (17-21)' END            AS shift,
       CASE WHEN hr BETWEEN 10 AND 13 THEN 1
            WHEN hr BETWEEN 14 AND 16 THEN 2 ELSE 3 END AS shift_order
FROM h;

-- ---------- fact_sales ----------
DROP TABLE IF EXISTS fact_sales;
CREATE TABLE fact_sales AS
SELECT s.invoice_id,
       s.sale_date    AS date_key,
       s.sale_hour    AS hour_key,
       s.branch       AS branch_key,
       p.product_key,
       s.customer_type,
       s.gender,
       s.payment,
       s.quantity,
       s.unit_price,
       s.total,
       s.cogs,
       s.gross_income,
       s.rating
FROM stg_sales s
JOIN dim_product p ON p.product_line = s.product_line;

-- Sanity check: fact rows must equal staging rows
SELECT (SELECT COUNT(*) FROM fact_sales) AS fact_rows,
       (SELECT COUNT(*) FROM stg_sales)  AS staging_rows;
