"""Create the README preview charts from outputs/*.csv (run after run_pipeline.py)."""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

ROOT = Path(__file__).resolve().parents[1]
OUT, IMG = ROOT / "outputs", ROOT / "images"
IMG.mkdir(exist_ok=True)
TXT, TXT2, GRID = "#191919", "#666666", "#e6e6e6"
SERIES = {"A": "#257de0", "B": "#f47230", "C": "#00b894"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "text.color": TXT,
                     "axes.labelcolor": TXT2, "xtick.color": TXT2, "ytick.color": TXT2,
                     "axes.edgecolor": GRID, "axes.spines.top": False, "axes.spines.right": False})

hourly = pd.read_csv(OUT / "v_hourly_demand.csv")
city = {"A": "A · Yangon", "B": "B · Mandalay", "C": "C · Naypyitaw"}

# 1) Heatmap: workload index per branch and hour (100 = branch average)
piv = hourly.pivot(index="branch_key", columns="hour_key", values="workload_index")
cmap = LinearSegmentedColormap.from_list("div", ["#1b64be", "#84b9f3", "#efefef", "#f39a9a", "#dc3c3d"])
fig, ax = plt.subplots(figsize=(11, 3.4), dpi=150)
ax.imshow(piv.values, cmap=cmap, norm=TwoSlopeNorm(vmin=40, vcenter=100, vmax=160), aspect="auto")
for i in range(piv.shape[0]):
    for j in range(piv.shape[1]):
        v = int(piv.values[i, j]); dark = v <= 60 or v >= 140
        ax.text(j, i, v, ha="center", va="center", fontsize=10,
                color="white" if dark else TXT, fontweight="bold" if v >= 130 or v <= 75 else "normal")
ax.set_xticks(range(piv.shape[1]), [f"{h}:00" for h in piv.columns])
ax.set_yticks(range(piv.shape[0]), [city[b] for b in piv.index])
ax.tick_params(length=0); [s.set_visible(False) for s in ax.spines.values()]
ax.set_title("Workload index by hour (items handled, 100 = branch average)", loc="left", fontsize=13, pad=12)
fig.text(0.01, 0.01, "Red = busier than usual, blue = quieter. Bold = action hour (≥130 add staff, ≤75 release staff).",
         color=TXT2, fontsize=9)
fig.tight_layout(rect=(0, 0.05, 1, 1)); fig.savefig(IMG / "workload_heatmap.png"); plt.close(fig)

# 2) Line chart: items handled per hour, one line per branch
fig, ax = plt.subplots(figsize=(11, 4.6), dpi=150)
for b, g in hourly.groupby("branch_key"):
    ax.plot(g.hour_key, g["items"], color=SERIES[b], lw=2, marker="o", ms=5)
    nudge = {"A": 7, "B": -7, "C": 0}[b]
    ax.text(20.15, g["items"].iloc[-1] + nudge, city[b], color=TXT, va="center", fontsize=10)
pk = hourly[(hourly.branch_key == "B") & (hourly.hour_key == 19)].iloc[0]
ax.annotate("Branch B evening rush:\n255 items at 19:00 (index 154)", (19, pk["items"]), (15.3, 250),
            fontsize=9, color=TXT, arrowprops=dict(arrowstyle="-", color=TXT2, lw=1))
ax.set_xticks(range(10, 21), [f"{h}:00" for h in range(10, 21)]); ax.set_xlim(9.7, 21.6)
ax.set_ylim(0, 280); ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
ax.set_ylabel("Items sold (Jan–Mar 2019)")
ax.set_title("Items handled per opening hour, by branch", loc="left", fontsize=13, pad=12)
fig.tight_layout(); fig.savefig(IMG / "items_per_hour.png"); plt.close(fig)

# 3) Bar chart: does a busy hour lower customer ratings?
r = pd.read_csv(OUT / "v_rating_vs_load.csv")
fig, ax = plt.subplots(figsize=(7, 4), dpi=150)
bars = ax.bar(r.sales_in_same_hour.astype(str), r.avg_rating, color="#257de0", width=0.55)
for bar, v, n in zip(bars, r.avg_rating, r.transactions):
    ax.text(bar.get_x() + bar.get_width() / 2, v + 0.15, f"{v:.2f}\n(n={n})", ha="center", fontsize=9, color=TXT)
ax.set_ylim(0, 10); ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
ax.set_xlabel("Sales in the same branch during the same hour"); ax.set_ylabel("Average customer rating (1–10)")
ax.set_title("Busy hours do not lower customer ratings", loc="left", fontsize=13, pad=12)
fig.tight_layout(); fig.savefig(IMG / "rating_vs_load.png"); plt.close(fig)
print("charts written to", IMG)
