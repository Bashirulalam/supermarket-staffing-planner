# 🛒 Supermarket Staffing Planner: When does each branch need more staff?

**SQL + Power BI project** · turning 1,000 supermarket transactions into an hour-by-hour staffing plan for three branches.

![SQL](https://img.shields.io/badge/SQL-SQLite-003B57?logo=sqlite&logoColor=white) ![Power BI](https://img.shields.io/badge/Power%20BI-F2C811?logo=powerbi&logoColor=black) ![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)

---

## 💡 Why this project is different

Most analyses of this dataset ask *"Which branch sells the most?"*. A store manager has a more practical question:

> **At which hours should I add a person at the till, and when can I send someone to restock instead?**

The data has no staff numbers, so I use **items handled per hour** as a workload proxy and compare every hour to the branch's own average (**Workload Index, 100 = average hour**). This makes small and large branches comparable and turns sales data into a concrete roster decision.

## 📌 Key findings

| # | Finding | Evidence |
|---|---|---|
| 1 | **Branch B (Mandalay) has a sharp evening rush at 19:00**: 255 items, index **154** | 50 sales vs. ~30 in an average hour (Poisson test p < 0.001) |
| 2 | Branch B's **quietest hours come right before the rush**: 16:00 (index 47) and 17:00 (index 64) | 3.3× fewer items at 16:00 than at 19:00 |
| 3 | **Branch C (Naypyitaw) also peaks at 19:00** (index 133) | |
| 4 | **Branch A (Yangon) is busiest in the morning**; 14:00 and 20:00 are quiet (index 72 / 74) | |
| 5 | **Busy hours do not lower customer ratings** (6.95 / 7.04 / 6.85 for 1 / 2 / 3+ sales in the same hour) | Spearman ρ = 0.01, p = 0.66 |
| 6 | Over the whole day, the three branches' hourly patterns are not significantly different | χ² test, p = 0.25 |

### Workload index by hour (100 = the branch's average hour)

| Branch | 10:00 | 11:00 | 12:00 | 13:00 | 14:00 | 15:00 | 16:00 | 17:00 | 18:00 | 19:00 | 20:00 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A · Yangon | 114 | 109 | 110 | 108 | 🔵 **72** | 114 | 108 | 93 | 96 | 102 | 🔵 **74** |
| B · Mandalay | 92 | 116 | 90 | 121 | 121 | 115 | 🔵 **47** | 🔵 **64** | 106 | 🔴 **154** | 🔵 **73** |
| C · Naypyitaw | 109 | 82 | 100 | 121 | 104 | 88 | 97 | 91 | 83 | 🔴 **133** | 94 |

🔴 peak hour (≥ 130): add flexible staff · 🔵 quiet hour (≤ 75): release staff or restock

```mermaid
xychart-beta
    title "Branch B (Mandalay): items sold per opening hour"
    x-axis ["10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20"]
    y-axis "Items sold (Jan-Mar 2019)" 0 --> 280
    bar [152, 192, 149, 201, 201, 191, 77, 106, 175, 255, 121]
```

## ✅ Recommendation: the staffing plan

| Branch | Hour | Workload index | Action |
|---|---|---|---|
| B · Mandalay | 16:00–17:59 | 47 / 64 | Move one person from the till to restocking |
| B · Mandalay | **19:00** | **154** | **Add a flexible staff member** (shift moved from 16:00) |
| B · Mandalay | 20:00 | 73 | Release staff |
| C · Naypyitaw | **19:00** | **133** | **Add a flexible staff member** |
| A · Yangon | 14:00, 20:00 | 72 / 74 | Release staff / restock |

For Branch B this is **cost-neutral**: the same hours are worked, just moved from 16:00 to 19:00.

Because ratings do not drop in busy hours (finding 5), the goal is **shorter queues and better use of paid hours**, not fixing a service problem.

| Sales in the same branch and hour | Transactions | Average rating |
|---|---|---|
| 1 | 686 | 6.95 |
| 2 | 268 | 7.04 |
| 3+ | 46 | 6.85 |

## 📊 Power BI dashboard

Five report pages built on the star schema, with slicers for branch, month and weekday/weekend. To open it yourself, download [`powerbi/SupermarketStaffingPlanner_PowerBI.zip`](powerbi/SupermarketStaffingPlanner_PowerBI.zip), unzip it to `C:\` and open the `.pbip` file.

**Staffing heatmap:** workload index per branch and hour, with the hours that need a change listed below

![Staffing heatmap](images/dashboard_staffing_heatmap.png)

**Overview:** KPIs and items sold per hour for each branch

![Overview](images/dashboard_overview.png)

<details>
<summary><b>More pages:</b> weekday × hour, service quality, restocking</summary>

![Weekday x hour](images/dashboard_weekday_hour.png)

![Service quality](images/dashboard_service_quality.png)

![Restocking](images/dashboard_restocking.png)

</details>

## 🛠️ How it works

```
data/raw/supermarket_sales.csv
        │   scripts/run_pipeline.py  (loads CSV into SQLite, runs the SQL files)
        ▼
sql/01_staging.sql        → typed staging table + 4 data-quality checks
sql/02_star_schema.sql    → fact_sales + dim_date, dim_hour, dim_branch, dim_product
sql/03_analysis_views.sql → 8 analysis views (window functions, CTEs, ranking)
        ▼
outputs/*.csv             → loaded into Power BI (star schema + DAX measures)
```

**SQL techniques used:** CTEs, recursive CTEs (date and hour dimensions), window functions (`AVG() OVER`, `RANK() OVER`, `SUM(SUM()) OVER`), `CASE` logic, star-schema modelling, data-quality checks.

**Power BI:** star schema with 4 dimensions, 19 DAX measures (Workload Index, staffing action, dynamic peak-hour KPIs) and a 5-page report with a conditionally formatted staffing heatmap. `scripts/build_pbip.py` generates the complete **Power BI Project (.pbip)**, validated against Microsoft's PBIR JSON schemas. Steps are in [`powerbi/POWER_BI_GUIDE.md`](powerbi/POWER_BI_GUIDE.md); all measures are listed in [`powerbi/measures.dax`](powerbi/measures.dax).

## 📂 Repository structure

| Path | Content |
|---|---|
| `data/raw/` | Original Kaggle CSV |
| `sql/` | Staging, star schema and analysis SQL |
| `scripts/run_pipeline.py` | Runs the SQL pipeline and exports tables for Power BI |
| `scripts/build_pbip.py` | Generates the Power BI Project (model, DAX measures, 5 report pages) |
| `scripts/make_charts.py` | Creates PNG versions of the charts in `images/` |
| `outputs/` | Created by the pipeline: star-schema tables and analysis views as CSV (not stored in the repo) |
| `powerbi/` | Power BI guide, DAX measures and the generated `.pbip` project |
| `images/` | Power BI dashboard screenshots |

## ▶️ Run it yourself

```bash
pip install pandas matplotlib
python scripts/run_pipeline.py   # builds outputs/supermarket.db and outputs/*.csv
python scripts/build_pbip.py     # creates powerbi/SupermarketStaffingPlanner.pbip
python scripts/make_charts.py    # optional: PNG charts in images/
```

Then open `powerbi/SupermarketStaffingPlanner.pbip` in Power BI Desktop, set the `OutputsFolder` parameter and refresh. Details in [`powerbi/POWER_BI_GUIDE.md`](powerbi/POWER_BI_GUIDE.md).

## ⚠️ Limitations

- 1,000 transactions over 89 days is a small sample: about 30 sales per branch per opening hour in total. Single-hour peaks (like Branch B at 19:00) are statistically clear, but smaller differences should be confirmed with more data.
- Items sold is a proxy for workload. Real staffing would also use footfall, queue times and actual rosters.
- The dataset is widely used for teaching and may be partly synthetic, so the results show the **method**, not real advice for these stores.

## 📊 Data

[Supermarket Sales](https://www.kaggle.com/datasets/aungpyaeap/supermarket-sales) by Aung Pyae (Kaggle): 1,000 sales from three branches of a supermarket chain in Myanmar, January–March 2019.

---

**Author:** [Bashirul Alam](https://www.linkedin.com/in/bashirul-alam), M.Sc. Data Science, TU Dortmund

<sub>The MIT license covers the code in this repository (sql/, scripts/, powerbi/). The dataset in data/raw/ belongs to its original author on Kaggle.</sub>
