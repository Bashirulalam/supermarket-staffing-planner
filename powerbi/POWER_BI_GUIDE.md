# Power BI build guide

## ⚡ Quick start: open the ready-made Power BI Project (5 minutes)

**Fastest way:** download [`SupermarketStaffingPlanner_PowerBI.zip`](SupermarketStaffingPlanner_PowerBI.zip), unzip it to `C:\` (so you get `C:\supermarket-staffing-planner`), open `powerbi\SupermarketStaffingPlanner.pbip` and click **Refresh**. The zip contains the Power BI Project and the data it needs.

To build everything yourself from the raw data:

The repo contains a generator that writes a complete **Power BI Project (`.pbip`)**: data model, relationships, all DAX measures and 5 report pages.

1. `python scripts/run_pipeline.py` creates the CSVs in `outputs/`
2. `python scripts/build_pbip.py` creates `powerbi/SupermarketStaffingPlanner.pbip` and its two folders
3. Open `SupermarketStaffingPlanner.pbip` in **Power BI Desktop** (a 2026 version; older versions may not read this report format)
4. **Home → Transform data → Edit parameters → `OutputsFolder`**: paste the full path of your `outputs` folder **ending with a backslash**, for example `C:\Users\you\supermarket-staffing-planner\outputs\`
5. **Close & Apply**, then **Refresh**
6. Check the result: page *Staffing heatmap* must show **154** for Mandalay at 19:00, and the cards must show **2** branch-hours needing extra staff and **5** with spare staff. Page *Overview*: revenue **322,967**, transactions **1,000**, average rating **6.97**
7. **File → Save as** `powerbi/Supermarket_Staffing_Planner.pbix` if you want a single file, and export page screenshots to `images/dashboard_page1.png` etc.

The pages are: Overview · Staffing heatmap · Weekday × hour · Service quality · Restocking.

The rest of this guide explains how to build the same report **by hand**, which is useful for learning or if your Power BI version can't open the `.pbip`.

---

## Manual build

Build time: about 60–90 minutes in Power BI Desktop (free, Windows).

---

## 1. Load the data

1. Run the SQL pipeline first: `python scripts/run_pipeline.py`. This writes the CSVs into `outputs/`.
2. **Home → Get data → Text/CSV** and load these five files:
   - `fact_sales.csv`
   - `dim_date.csv`, `dim_hour.csv`, `dim_branch.csv`, `dim_product.csv`
3. In Power Query, check the data types:
   - `dim_date[date_key]` and `fact_sales[date_key]` → **Date**
   - `hour_key`, `product_key`, `quantity`, `weekday_no`, `shift_order` → **Whole number**
   - `total`, `cogs`, `gross_income`, `unit_price`, `rating` → **Decimal number**

*(Optional, to show SQL Server skills: load `outputs/supermarket.db` through an SQLite ODBC driver instead of the CSVs. The model is the same.)*

## 2. Build the model (Model view)

Create four relationships, all **one-to-many, single direction**, from dimension to fact:

| From (1) | To (*) |
|---|---|
| `dim_date[date_key]` | `fact_sales[date_key]` |
| `dim_hour[hour_key]` | `fact_sales[hour_key]` |
| `dim_branch[branch_key]` | `fact_sales[branch_key]` |
| `dim_product[product_key]` | `fact_sales[product_key]` |

Then:
- Mark `dim_date` as a date table (**Table tools → Mark as date table → date_key**).
- Sort `dim_date[weekday_name]` by `weekday_no`, and `dim_hour[shift]` by `shift_order`.
- Hide the key columns in `fact_sales` from report view.

## 3. Add the measures

Create an empty table `_Measures` (**Home → Enter data**) and add every measure from [`measures.dax`](measures.dax).

**Check:** in a matrix with `dim_branch[branch_key]` on rows, `dim_hour[hour_key]` on columns and `Workload Index` as the value, Branch B at 19 must show **154** and Branch B at 16 must show **47**. These are the same numbers as `outputs/v_hourly_demand.csv`.

## 4. Report pages

Use one slicer row at the top of every page: **Branch**, **Month**, **Weekday / Weekend** (`dim_date[day_type]`). Sync slicers across pages (**View → Sync slicers**).

### Page 1: Overview
- 4 KPI cards: `Revenue`, `Transactions`, `Avg Rating`, `Peak-to-Quiet Ratio`
- Line chart: `dim_hour[hour_label]` on the x-axis, `Items Sold` as value, `dim_branch[city]` as legend
- Short text box with the key finding: *"Branch B (Mandalay) handles 3.3× more items at 19:00 than at 16:00."*

### Page 2: Staffing heatmap (the main page)
- Matrix: rows `dim_branch[city]`, columns `dim_hour[hour_label]`, value `Workload Index` (0 decimals)
- Conditional formatting → Background colour → **Format style: Field value → `Heatmap Colour`**
- Cards: `Hours Needing Extra Staff`, `Hours With Spare Staff`
- Table below: `city`, `hour_label`, `Workload Index`, `Staffing Action`, filtered to `Staff Change` ≠ 0

### Page 3: Weekday × hour
- Matrix: rows `dim_date[weekday_name]`, columns `dim_hour[hour_label]`, value `Items Sold`, with a single-colour background scale (light to dark blue)
- Use the Branch slicer to compare branches

### Page 4: Service quality
- Column chart: `Avg Rating` by `dim_hour[hour_label]` (y-axis starting at 0)
- Text box: *"Ratings stay at about 7.0 in busy and quiet hours (6.95 vs 7.04 vs 6.85 for 1, 2 and 3+ sales in the same hour), so there is no sign that staff are overloaded today."*

### Page 5: What to restock before each peak
- Clustered bar chart: `dim_product[product_line]` × `Items Sold`, small multiples by `dim_hour[shift]`

## 5. Design rules

- Colours for branches: A `#257DE0`, B `#F47230`, C `#00B894` (always the same colour per branch)
- One y-axis per chart; bar and column axes start at 0
- Titles that state the finding, for example *"Branch B needs an extra person at 19:00"*, not *"Items by hour"*

## 6. Publish

1. Export each page: **File → Export → Export to PDF**, or take screenshots → save as `images/dashboard_page1.png` etc.
2. Commit the `.pbix` and the images to the repo.
3. Optional: **Publish to web** (needs a Power BI work or school account) and put the link in the README.
