-- =====================================================================
-- 03_analysis_views.sql
-- Business question: WHEN does each branch need more (or fewer) staff?
-- Workload proxies available in the data:
--   * transactions (customers at the till)
--   * items sold   (quantity scanned / shelves to refill)
-- Indexes are relative to each branch's own average hour (100 = average),
-- so branches of different size can be compared fairly.
-- =====================================================================

-- ---------- 1. Hourly demand per branch ----------
DROP VIEW IF EXISTS v_hourly_demand;
CREATE VIEW v_hourly_demand AS
WITH base AS (
    SELECT branch_key, hour_key,
           COUNT(*)            AS transactions,
           SUM(quantity)       AS items,
           ROUND(SUM(total),2) AS revenue,
           ROUND(AVG(rating),2) AS avg_rating
    FROM fact_sales
    GROUP BY branch_key, hour_key
)
SELECT b.*,
       ROUND(100.0 * transactions / AVG(transactions) OVER (PARTITION BY branch_key), 0) AS traffic_index,
       ROUND(100.0 * items        / AVG(items)        OVER (PARTITION BY branch_key), 0) AS workload_index
FROM base b;

-- ---------- 2. Weekday x hour heatmap ----------
DROP VIEW IF EXISTS v_weekday_hour;
CREATE VIEW v_weekday_hour AS
SELECT f.branch_key, d.weekday_no, d.weekday_name, f.hour_key,
       COUNT(*)        AS transactions,
       SUM(f.quantity) AS items,
       ROUND(SUM(f.total),2) AS revenue
FROM fact_sales f
JOIN dim_date d ON d.date_key = f.date_key
GROUP BY f.branch_key, d.weekday_no, d.weekday_name, f.hour_key;

-- ---------- 3. Shift summary (normalised per opening hour) ----------
DROP VIEW IF EXISTS v_shift_summary;
CREATE VIEW v_shift_summary AS
WITH s AS (
    SELECT f.branch_key, h.shift, h.shift_order,
           COUNT(DISTINCT h.hour_key)  AS hours_in_shift,
           COUNT(*)                    AS transactions,
           SUM(f.quantity)             AS items,
           ROUND(SUM(f.total),2)       AS revenue,
           ROUND(AVG(f.rating),2)      AS avg_rating
    FROM fact_sales f
    JOIN dim_hour h ON h.hour_key = f.hour_key
    GROUP BY f.branch_key, h.shift, h.shift_order
)
SELECT s.*,
       ROUND(1.0 * transactions / hours_in_shift, 1) AS transactions_per_hour,
       ROUND(1.0 * items        / hours_in_shift, 1) AS items_per_hour,
       ROUND(revenue / hours_in_shift, 0)            AS revenue_per_hour
FROM s;

-- ---------- 4. Does a busy hour hurt customer satisfaction? ----------
-- "load" = number of sales in the same branch, same day, same hour
DROP VIEW IF EXISTS v_rating_vs_load;
CREATE VIEW v_rating_vs_load AS
WITH load AS (
    SELECT branch_key, date_key, hour_key, COUNT(*) AS sales_in_hour
    FROM fact_sales
    GROUP BY branch_key, date_key, hour_key
)
SELECT CASE WHEN l.sales_in_hour >= 3 THEN '3+' ELSE CAST(l.sales_in_hour AS TEXT) END AS sales_in_same_hour,
       COUNT(*)               AS transactions,
       ROUND(AVG(f.rating),2) AS avg_rating
FROM fact_sales f
JOIN load l USING (branch_key, date_key, hour_key)
GROUP BY 1
ORDER BY 1;

-- ---------- 5. Staffing recommendation per branch and shift ----------
DROP VIEW IF EXISTS v_staffing_plan;
CREATE VIEW v_staffing_plan AS
WITH s AS (
    SELECT branch_key, shift, shift_order, items_per_hour, transactions_per_hour,
           ROUND(100.0 * items_per_hour / AVG(items_per_hour) OVER (PARTITION BY branch_key), 0) AS workload_index
    FROM v_shift_summary
)
SELECT branch_key, shift, shift_order, transactions_per_hour, items_per_hour, workload_index,
       CASE WHEN workload_index >= 110 THEN 'Add staff'
            WHEN workload_index <=  90 THEN 'Reduce staff'
            ELSE 'Keep current level' END AS recommendation
FROM s
ORDER BY branch_key, shift_order;

-- ---------- 6. Peak hours per branch (top 3 by items handled) ----------
DROP VIEW IF EXISTS v_peak_hours;
CREATE VIEW v_peak_hours AS
SELECT * FROM (
    SELECT branch_key, hour_key, transactions, items, workload_index,
           RANK() OVER (PARTITION BY branch_key ORDER BY items DESC) AS rnk
    FROM v_hourly_demand
) WHERE rnk <= 3;

-- ---------- 7. What sells in each shift (restocking guide) ----------
DROP VIEW IF EXISTS v_product_by_shift;
CREATE VIEW v_product_by_shift AS
SELECT f.branch_key, h.shift, h.shift_order, p.product_line,
       SUM(f.quantity) AS items,
       ROUND(100.0 * SUM(f.quantity) /
             SUM(SUM(f.quantity)) OVER (PARTITION BY f.branch_key, h.shift), 1) AS share_of_shift_pct
FROM fact_sales f
JOIN dim_hour h    ON h.hour_key = f.hour_key
JOIN dim_product p ON p.product_key = f.product_key
GROUP BY f.branch_key, h.shift, h.shift_order, p.product_line;

-- ---------- 8. Hour-by-hour staffing plan (the main deliverable) ----------
-- Shift totals hide the peaks, so the plan works per hour:
--   workload_index >= 130 -> peak hour: add a flexible staff member
--   workload_index <=  75 -> quiet hour: release staff or use for restocking
DROP VIEW IF EXISTS v_hourly_staffing_plan;
CREATE VIEW v_hourly_staffing_plan AS
SELECT branch_key, hour_key, transactions, items, workload_index,
       CASE WHEN workload_index >= 130 THEN 'Peak: add flex staff'
            WHEN workload_index <=  75 THEN 'Quiet: restock / release staff'
            ELSE 'Normal' END AS action,
       CASE WHEN workload_index >= 130 THEN 1
            WHEN workload_index <=  75 THEN -1
            ELSE 0 END        AS staff_change
FROM v_hourly_demand
ORDER BY branch_key, hour_key;
