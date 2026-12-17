"""
Generate the Power BI Project (PBIP) for the Supermarket Staffing Planner.

Output: powerbi/SupermarketStaffingPlanner.pbip
        powerbi/SupermarketStaffingPlanner.SemanticModel/  (model.bim: tables, relationships, DAX)
        powerbi/SupermarketStaffingPlanner.Report/         (PBIR: 5 report pages)

The format follows Microsoft's PBIR/PBIP structure as written by Power BI Desktop (2026).
Run:  python scripts/build_pbip.py
"""
from pathlib import Path
import hashlib
import json
import shutil

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "powerbi"
NAME = "SupermarketStaffingPlanner"
SM = OUT / f"{NAME}.SemanticModel"
RP = OUT / f"{NAME}.Report"

S = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
VC_SCHEMA = f"{S}/visualContainer/2.9.0/schema.json"
M = "_Measures"


def write(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = obj if isinstance(obj, str) else json.dumps(obj, indent=2, ensure_ascii=False)
    path.write_text(text + ("\n" if not text.endswith("\n") else ""), encoding="utf-8")


def vid(*parts) -> str:
    """Stable 20-char hex id, like the ones Power BI Desktop generates."""
    return hashlib.md5("|".join(map(str, parts)).encode()).hexdigest()[:20]


# =====================================================================
# 1. SEMANTIC MODEL (model.bim)
# =====================================================================
CSV_OPTS = '[Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]'


def m_csv(file: str, types: list[tuple[str, str]]) -> list[str]:
    """Power Query that reads one pipeline CSV with en-US culture (safe on German Windows)."""
    t = ", ".join(f'{{"{c}", {mt}}}' for c, mt in types)
    return [
        "let",
        f'    Source = Csv.Document(File.Contents(OutputsFolder & "{file}"), {CSV_OPTS}),',
        "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),",
        f'    Typed = Table.TransformColumnTypes(Promoted, {{{t}}}, "en-US")',
        "in",
        "    Typed",
    ]


M_TYPE = {"string": "type text", "int64": "Int64.Type", "double": "type number", "dateTime": "type date"}


def table(name, cols, file, measures=None, extra=None):
    """cols: list of (name, dataType, options dict)."""
    columns = []
    for c, dt, opt in cols:
        col = {"name": c, "dataType": dt, "sourceColumn": c,
               "summarizeBy": opt.pop("summarizeBy", "none")}
        col.update(opt)
        columns.append(col)
    t = {"name": name, "columns": columns,
         "partitions": [{"name": name, "mode": "import",
                         "source": {"type": "m",
                                    "expression": m_csv(file, [(c, M_TYPE[dt]) for c, dt, _ in cols])}}]}
    if measures:
        t["measures"] = measures
    if extra:
        t.update(extra)
    return t


tables = [
    table("fact_sales", [
        ("invoice_id", "string", {"isHidden": True}),
        ("date_key", "dateTime", {"isHidden": True, "formatString": "yyyy-mm-dd"}),
        ("hour_key", "int64", {"isHidden": True}),
        ("branch_key", "string", {"isHidden": True}),
        ("product_key", "int64", {"isHidden": True}),
        ("customer_type", "string", {}),
        ("gender", "string", {}),
        ("payment", "string", {}),
        ("quantity", "int64", {"summarizeBy": "sum"}),
        ("unit_price", "double", {"summarizeBy": "none", "formatString": "#,0.00"}),
        ("total", "double", {"summarizeBy": "sum", "formatString": "#,0.00"}),
        ("cogs", "double", {"summarizeBy": "sum", "formatString": "#,0.00"}),
        ("gross_income", "double", {"summarizeBy": "sum", "formatString": "#,0.00"}),
        ("rating", "double", {"summarizeBy": "none", "formatString": "0.0"}),
    ], "fact_sales.csv"),
    table("dim_date", [
        ("date_key", "dateTime", {"isKey": True, "formatString": "yyyy-mm-dd"}),
        ("month_no", "int64", {"isHidden": True}),
        ("month_name", "string", {"sortByColumn": "month_no"}),
        ("week_no", "int64", {}),
        ("weekday_no", "int64", {"isHidden": True}),
        ("weekday_name", "string", {"sortByColumn": "weekday_no"}),
        ("day_type", "string", {}),
    ], "dim_date.csv", extra={"dataCategory": "Time"}),
    table("dim_hour", [
        ("hour_key", "int64", {}),
        ("hour_label", "string", {"sortByColumn": "hour_key"}),
        ("shift", "string", {"sortByColumn": "shift_order"}),
        ("shift_order", "int64", {"isHidden": True}),
    ], "dim_hour.csv"),
    table("dim_branch", [
        ("branch_key", "string", {}),
        ("city", "string", {}),
    ], "dim_branch.csv"),
    table("dim_product", [
        ("product_key", "int64", {"isHidden": True}),
        ("product_line", "string", {}),
    ], "dim_product.csv"),
]


def meas(name, expr, fmt=None, folder=None):
    m = {"name": name, "expression": expr if isinstance(expr, list) else [expr]}
    if fmt:
        m["formatString"] = fmt
    if folder:
        m["displayFolder"] = folder
    return m


measures = [
    meas("Transactions", "COUNTROWS ( fact_sales )", "#,0", "Base"),
    meas("Items Sold", "SUM ( fact_sales[quantity] )", "#,0", "Base"),
    meas("Revenue", "SUM ( fact_sales[total] )", "#,0", "Base"),
    meas("Gross Income", "SUM ( fact_sales[gross_income] )", "#,0", "Base"),
    meas("Avg Rating", "AVERAGE ( fact_sales[rating] )", "0.00", "Base"),
    meas("Avg Basket", "DIVIDE ( [Revenue], [Transactions] )", "#,0.00", "Base"),
    meas("Avg Items per Hour (Branch)",
         ["AVERAGEX (", "    ALLSELECTED ( dim_hour ),", "    CALCULATE ( [Items Sold] )", ")"], "#,0.0", "Staffing"),
    meas("Workload Index", "DIVIDE ( [Items Sold], [Avg Items per Hour (Branch)] ) * 100", "0", "Staffing"),
    meas("Traffic Index",
         ["DIVIDE (", "    [Transactions],",
          "    AVERAGEX ( ALLSELECTED ( dim_hour ), CALCULATE ( [Transactions] ) )", ") * 100"], "0", "Staffing"),
    meas("Staffing Action",
         ["VAR idx = [Workload Index]", "RETURN", "    SWITCH (", "        TRUE (),",
          "        ISBLANK ( idx ), BLANK (),",
          "        idx >= 130, \"Peak: add flex staff\",",
          "        idx <= 75,  \"Quiet: restock / release staff\",",
          "        \"Normal\"", "    )"], None, "Staffing"),
    meas("Staff Change",
         ["VAR idx = [Workload Index]",
          "RETURN IF ( ISBLANK ( idx ), BLANK (), SWITCH ( TRUE (), idx >= 130, 1, idx <= 75, -1, 0 ) )"],
         "+0;-0;0", "Staffing"),
    # Return BLANK for 'Normal' hours so the action table only lists hours that need a change
    meas("Action Hour Index", "IF ( [Staff Change] <> 0, [Workload Index] )", "0", "Staffing"),
    meas("Action", "IF ( [Staff Change] <> 0, [Staffing Action] )", None, "Staffing"),
    meas("Heatmap Colour",
         ["VAR idx = [Workload Index]", "RETURN", "    SWITCH (", "        TRUE (),",
          "        idx >= 130, \"#DC3C3D\",", "        idx >= 110, \"#F39A9A\",",
          "        idx <= 75,  \"#1B64BE\",", "        idx <= 90,  \"#84B9F3\",",
          "        \"#EFEFEF\"", "    )"], None, "Staffing"),
    meas("Peak Hour (Items)",
         ["VAR t = ADDCOLUMNS ( VALUES ( dim_hour[hour_label] ), \"@items\", [Items Sold] )",
          "RETURN MAXX ( TOPN ( 1, t, [@items], DESC ), dim_hour[hour_label] )"], None, "KPI"),
    meas("Quietest Hour (Items)",
         ["VAR t = ADDCOLUMNS ( VALUES ( dim_hour[hour_label] ), \"@items\", [Items Sold] )",
          "RETURN MAXX ( TOPN ( 1, t, [@items], ASC ), dim_hour[hour_label] )"], None, "KPI"),
    meas("Peak-to-Quiet Ratio",
         ["VAR t = ADDCOLUMNS ( VALUES ( dim_hour[hour_key] ), \"@items\", [Items Sold] )",
          "RETURN DIVIDE ( MAXX ( t, [@items] ), MINX ( t, [@items] ) )"], "0.0\"x\"", "KPI"),
    meas("Hours Needing Extra Staff",
         "COUNTROWS ( FILTER ( CROSSJOIN ( VALUES ( dim_branch[branch_key] ), VALUES ( dim_hour[hour_key] ) ), [Workload Index] >= 130 ) )",
         "0", "KPI"),
    meas("Hours With Spare Staff",
         "COUNTROWS ( FILTER ( CROSSJOIN ( VALUES ( dim_branch[branch_key] ), VALUES ( dim_hour[hour_key] ) ), [Workload Index] <= 75 ) )",
         "0", "KPI"),
]

tables.append({
    "name": M,
    "columns": [{"name": "Measures", "dataType": "string", "sourceColumn": "Measures",
                 "isHidden": True, "summarizeBy": "none"}],
    "partitions": [{"name": M, "mode": "import",
                    "source": {"type": "m", "expression": [
                        "let", "    Source = #table(type table [Measures = text], {})", "in", "    Source"]}}],
    "measures": measures,
})

relationships = [
    {"name": f"rel_{t}", "fromTable": "fact_sales", "fromColumn": c, "toTable": t, "toColumn": c}
    for t, c in [("dim_date", "date_key"), ("dim_hour", "hour_key"),
                 ("dim_branch", "branch_key"), ("dim_product", "product_key")]
]

model = {
    "name": "SemanticModel",
    "compatibilityLevel": 1567,
    "model": {
        "culture": "en-US",
        "sourceQueryCulture": "en-US",
        "defaultPowerBIDataSourceVersion": "powerBI_V3",
        "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True},
        "tables": tables,
        "relationships": relationships,
        "expressions": [{
            "name": "OutputsFolder",
            "kind": "m",
            "expression": ["\"C:\\supermarket-staffing-planner\\outputs\\\" meta "
                           "[IsParameterQuery=true, Type=\"Text\", IsParameterQueryRequired=true]"],
            "annotations": [{"name": "PBI_ResultType", "value": "Text"}],
        }],
        "annotations": [
            {"name": "__PBI_TimeIntelligenceEnabled", "value": "0"},
            {"name": "PBI_QueryOrder", "value": json.dumps(
                ["OutputsFolder", "fact_sales", "dim_date", "dim_hour", "dim_branch", "dim_product", M])},
        ],
    },
}

# =====================================================================
# 2. REPORT (PBIR)
# =====================================================================
def col(entity, prop):
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def mea(prop):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": M}}, "Property": prop}}


def proj(field, active=False):
    """active=True marks the field as the active one; a string renames the field in the visual."""
    e = next(iter(field.values()))
    ent, prop = e["Expression"]["SourceRef"]["Entity"], e["Property"]
    p = {"field": field, "queryRef": f"{ent}.{prop}", "nativeQueryRef": prop}
    if isinstance(active, str):
        p["displayName"] = active
    elif active:
        p["active"] = True
    return p


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def title(text):
    return {"title": [{"properties": {"show": lit("true"), "text": lit(f"'{text}'")}}]}


def container(name, x, y, w, h, z, visual, tab):
    return {"$schema": VC_SCHEMA, "name": name,
            "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": tab},
            "visual": visual}


def textbox(runs, size="11pt"):
    paragraphs = []
    for para in runs:
        tr = []
        for text, bold in para:
            style = {"fontSize": size}
            if bold:
                style["fontWeight"] = "bold"
            tr.append({"value": text, "textStyle": style})
        paragraphs.append({"textRuns": tr})
    return {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": paragraphs}}]}}


def card(measure, label):
    return {"visualType": "cardVisual",
            "query": {"queryState": {"Data": {"projections": [proj(mea(measure), label)]}}}}


def slicer(entity, prop, label):
    return {"visualType": "slicer",
            "query": {"queryState": {"Values": {"projections": [proj(col(entity, prop), True)]}}},
            "objects": {"data": [{"properties": {"mode": lit("'Dropdown'")}}],
                        "header": [{"properties": {"show": lit("false")}}]},
            "visualContainerObjects": title(label)}


def chart(vtype, category, ys, label, series=None, sort_by_category=True):
    qs = {"Category": {"projections": [proj(category, True)]},
          "Y": {"projections": [proj(y) for y in ys]}}
    if series:
        qs["Series"] = {"projections": [proj(series)]}
    q = {"queryState": qs}
    if sort_by_category:
        q["sortDefinition"] = {"sort": [{"field": category, "direction": "Ascending"}], "isDefaultSort": True}
    return {"visualType": vtype, "query": q, "visualContainerObjects": title(label)}


BRANCH_COLORS = {"Yangon": "#257DE0", "Mandalay": "#F47230", "Naypyitaw": "#00B894"}  # A, B, C


def branch_colors():
    return [{"properties": {"fill": {"solid": {"color": lit(f"'{c}'")}}},
             "selector": {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0,
                                                               "Left": col("dim_branch", "city"),
                                                               "Right": {"Literal": {"Value": f"'{city}'"}}}}}]}}
            for city, c in BRANCH_COLORS.items()]


def heat_cases():
    """Background colour rules for the Workload Index (same thresholds as SQL and DAX)."""
    def case(kind, value, colour):
        return {"Condition": {"Comparison": {"ComparisonKind": kind, "Left": mea("Workload Index"),
                                             "Right": {"Literal": {"Value": f"{value}D"}}}},
                "Value": {"Literal": {"Value": f"'{colour}'"}}}
    # ComparisonKind: 2 = greater or equal, 4 = less or equal; first match wins
    return [case(2, 130, "#DC3C3D"), case(2, 110, "#F39A9A"),
            case(4, 75, "#1B64BE"), case(4, 90, "#84B9F3")]


def matrix(rows, cols, value, label, heat=False):
    v = {"visualType": "pivotTable",
         "query": {"queryState": {"Rows": {"projections": [proj(rows, True)]},
                                  "Columns": {"projections": [proj(cols, True)]},
                                  "Values": {"projections": [proj(value)]}}},
         "objects": {"subTotals": [{"properties": {"rowSubtotals": lit("false"),
                                                   "columnSubtotals": lit("false")}}],
                     "values": []},
         "visualContainerObjects": title(label)}
    vref = proj(value)["queryRef"]
    if heat:
        v["objects"]["values"].append({
            "properties": {"backColor": {"solid": {"color": {"expr": {"Conditional": {"Cases": heat_cases()}}}}}},
            "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": vref}})
    else:
        gradient = {"linearGradient2": {
            "min": {"color": {"Literal": {"Value": "'#EAF3FD'"}}},
            "max": {"color": {"Literal": {"Value": "'#1757AC'"}}},
            "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'asZero'"}}}}}
        fill = {"expr": {"FillRule": {"Input": value, "FillRule": gradient}}}
        v["objects"]["values"].append({
            "properties": {"backColor": {"solid": {"color": fill}}},
            "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": vref}})
    return v


def table_visual(fields, label):
    return {"visualType": "tableEx",
            "query": {"queryState": {"Values": {"projections": [proj(f) for f in fields]}}},
            "objects": {"total": [{"properties": {"totals": lit("false")}}]},
            "visualContainerObjects": title(label)}


# ---------- page layout (1280 x 720) ----------
CITY, MONTH, DAYTYPE = col("dim_branch", "city"), col("dim_date", "month_name"), col("dim_date", "day_type")
HOUR, SHIFT = col("dim_hour", "hour_label"), col("dim_hour", "shift")
WEEKDAY, PRODUCT = col("dim_date", "weekday_name"), col("dim_product", "product_line")


def header(page, heading, sub):
    return [
        (vid(page, "title"), 24, 12, 760, 64, textbox([[(heading, True)], [(sub, False)]], "12pt")),
        (vid(page, "s_branch"), 800, 10, 150, 72, slicer("dim_branch", "city", "Branch")),
        (vid(page, "s_month"), 960, 10, 140, 72, slicer("dim_date", "month_name", "Month")),
        (vid(page, "s_day"), 1110, 10, 146, 72, slicer("dim_date", "day_type", "Weekday / weekend")),
    ]


pages = {}

pages["p1_overview"] = ("Overview", header(
    "p1", "Supermarket Staffing Planner", "When does each branch need more staff? Jan–Mar 2019, 3 branches, 1,000 sales") + [
    (vid("p1", "c1"), 24, 92, 300, 110, card("Revenue", "Revenue")),
    (vid("p1", "c2"), 340, 92, 300, 110, card("Transactions", "Transactions")),
    (vid("p1", "c3"), 656, 92, 300, 110, card("Avg Rating", "Average rating")),
    (vid("p1", "c4"), 972, 92, 284, 110, card("Peak-to-Quiet Ratio", "Peak-to-quiet ratio")),
    (vid("p1", "line"), 24, 218, 1232, 400, {
        **chart("lineChart", HOUR, [mea("Items Sold")], "Items sold per opening hour, by branch", series=CITY),
        "objects": {"dataPoint": branch_colors(),
                    "lineStyles": [{"properties": {"showMarker": lit("true")}}]}}),
    (vid("p1", "note"), 24, 632, 1232, 64, textbox([[
        ("Key finding: ", True),
        ("Branch B (Mandalay) handles 3.3× more items at 19:00 than at 16:00. "
         "Moving one person from the 16:00 slot to 19:00 covers the rush without adding paid hours.", False)]])),
])

pages["p2_staffing"] = ("Staffing heatmap", header(
    "p2", "Mandalay (branch B) needs an extra person at 19:00", "Workload index: items handled vs. the branch's average hour (100 = average)") + [
    (vid("p2", "matrix"), 24, 92, 1232, 230, matrix(CITY, HOUR, mea("Workload Index"),
                                                    "Workload index by hour (red ≥ 130: add staff · blue ≤ 75: release staff)",
                                                    heat=True)),
    (vid("p2", "c1"), 24, 338, 300, 110, card("Hours Needing Extra Staff", "Branch-hours needing extra staff")),
    (vid("p2", "c2"), 24, 462, 300, 110, card("Hours With Spare Staff", "Branch-hours with spare staff")),
    (vid("p2", "table"), 340, 338, 916, 358, table_visual(
        [CITY, HOUR, mea("Action Hour Index"), mea("Action")], "Staffing plan: hours that need a change")),
])

pages["p3_weekday"] = ("Weekday × hour", header(
    "p3", "When in the week is it busy?", "Items sold by weekday and hour. Use the Branch slicer to compare branches") + [
    (vid("p3", "matrix"), 24, 92, 1232, 420, matrix(WEEKDAY, HOUR, mea("Items Sold"), "Items sold: weekday × hour")),
    (vid("p3", "bar"), 24, 526, 1232, 170, chart("clusteredColumnChart", WEEKDAY, [mea("Items Sold")],
                                                 "Items sold by weekday")),
])

pages["p4_quality"] = ("Service quality", header(
    "p4", "Busy hours do not lower customer ratings", "Average rating stays about 7.0 at every hour") + [
    (vid("p4", "col"), 24, 92, 1232, 440, chart("clusteredColumnChart", HOUR, [mea("Avg Rating")],
                                                "Average customer rating by hour (axis starts at 0)")),
    (vid("p4", "note"), 24, 548, 1232, 120, textbox([
        [("What this means: ", True),
         ("ratings are 6.95, 7.04 and 6.85 when 1, 2 or 3+ sales happen in the same branch and hour "
          "(Spearman ρ = 0.01, p = 0.66). There is no sign that staff are overloaded today, so the goal "
          "of the staffing plan is shorter queues and better use of paid hours.", False)]])),
])

pages["p5_restock"] = ("Restocking", header(
    "p5", "What to restock before each shift", "Items sold per product line and shift") + [
    (vid("p5", "bar"), 24, 92, 1232, 604, chart("clusteredBarChart", PRODUCT, [mea("Items Sold")],
                                                "Items sold by product line and shift", series=SHIFT,
                                                sort_by_category=False)),
])

# =====================================================================
# 3. WRITE FILES
# =====================================================================
def main() -> None:
    for d in (SM, RP):
        if d.exists():
            shutil.rmtree(d)

    write(OUT / f"{NAME}.pbip", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0",
        "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
        "settings": {"enableAutoRecovery": True}})

    # semantic model
    write(SM / "definition.pbism", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "1.0", "settings": {}})
    write(SM / "model.bim", model)

    # report
    write(RP / "definition.pbir", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/1.0.0/schema.json",
        "version": "4.0",
        "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    D = RP / "definition"
    write(D / "version.json", {"$schema": f"{S}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    write(D / "report.json", {
        "$schema": f"{S}/report/3.3.0/schema.json",
        "themeCollection": {"baseTheme": {"name": "Fluent2-CY26SU08",
                                          "reportVersionAtImport": {"visual": "2.12.0", "report": "3.4.0", "page": "2.3.1"},
                                          "type": "SharedResources"}},
        "resourcePackages": [{"name": "SharedResources", "type": "SharedResources",
                              "items": [{"name": "Fluent2-CY26SU08", "path": "BaseThemes/Fluent2-CY26SU08.json",
                                         "type": "BaseTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultFilterActionIsDataFilter": True,
                     "useEnhancedTooltips": True}})
    order = list(pages)
    write(D / "pages" / "pages.json", {"$schema": f"{S}/pagesMetadata/1.1.0/schema.json",
                                       "pageOrder": order, "activePageName": order[0]})
    for pid, (display, visuals) in pages.items():
        write(D / "pages" / pid / "page.json", {"$schema": f"{S}/page/2.1.0/schema.json", "name": pid,
                                                "displayName": display, "displayOption": "FitToPage",
                                                "height": 720, "width": 1280})
        for i, (name, x, y, w, h, visual) in enumerate(visuals):
            write(D / "pages" / pid / "visuals" / name / "visual.json",
                  container(name, x, y, w, h, 1000 + i * 100, visual, i * 100))
    n = sum(len(v) for _, v in pages.values())
    print(f"Wrote {NAME}.pbip: {len(tables)} tables, {len(measures)} measures, {len(pages)} pages, {n} visuals")


if __name__ == "__main__":
    main()
