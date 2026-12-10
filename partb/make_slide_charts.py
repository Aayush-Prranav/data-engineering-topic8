"""Slide-ready charts for the presentation, from the saved answers in partb/data (no API calls).

    python -B partb/make_slide_charts.py

Writes 16:9 PNGs to partb/out/slides/.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(__file__).resolve().parent / "data"
OUT = Path(__file__).resolve().parent / "out" / "slides"
BLUE, ORANGE, AQUA, GRAY = "#257de0", "#f47230", "#00b894", "#9c9c9c"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
FILES = {"DeepSeek V4 Flash": "strong_deepseek-v4-flash.csv", "Claude Haiku 4.5": "strong_claude-haiku-4-5.csv",
         "Sonnet 5.5, original question": "strong_claude-sonnet-5-5.csv",
         "Sonnet 5.5, Fresh question": "strong_claude-sonnet-5-5_verdict.csv"}
BEST = "Sonnet 5.5, Fresh question"  # chosen on validation (see compare.md)

plt.rcParams.update({"font.size": 15, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "text.color": INK, "axes.titlesize": 20, "axes.titleweight": "bold",
                     "axes.titlelocation": "left", "axes.spines.top": False, "axes.spines.right": False,
                     "figure.facecolor": "white", "savefig.facecolor": "white"})


def f1(y, h):
    tp = ((y == 1) & (h == 1)).sum(); fp = ((y == 0) & (h == 1)).sum(); fn = ((y == 1) & (h == 0)).sum()
    return 100 * 2 * tp / (2 * tp + fp + fn)


def note(fig, text):
    fig.text(0.012, 0.02, text, fontsize=11, color=INK2, ha="left")


full = pd.read_csv(ROOT / "movies_positive.csv", dtype=str)
d = full[full.split == "test"].drop(columns=[c for c in full if c.startswith("strong_")])
for name, f in FILES.items():
    s = pd.read_csv(DATA / f, dtype=str)
    s = s[(s.strong_status == "ok") & s.strong_prediction.isin(["0", "1"])]
    d = d.merge(s[["record_id", "strong_prediction", "strong_cost_usd"]].rename(
        columns={"strong_prediction": name, "strong_cost_usd": name + " cost"}), on="record_id")
y = d.ground_truth.astype(int).values; j = d.jev_prediction.astype(int).values
conf = d.confidence_chosen_A.astype(float).values; jev_cost = d.jev_list_cost_usd.astype(float).values
n = len(d)
OUT.mkdir(parents=True, exist_ok=True)
foot = f"{n:,} test movie reviews answered by every model. Labels: Rotten Tomatoes Fresh/Rotten. Cost: list price, USD."

# 1. Headline: quality and cost side by side (two panels, never two y-axes)
h = d[BEST].astype(int).values; hc = d[BEST + " cost"].astype(float).values
rows = [("Jev alone", f1(y, j), jev_cost.sum(), 0, GRAY)]
for t in (0.80, 0.90):
    r = conf < t
    rows.append((f"Cascade, conf < {t:.2f}", f1(y, np.where(r, h, j)), jev_cost.sum() + hc[r].sum(), r.mean(), BLUE))
rows.append(("Sonnet alone", f1(y, h), hc.sum(), 1, ORANGE))
fig, (a1, a2) = plt.subplots(1, 2, figsize=(16, 9), sharey=True, gridspec_kw={"wspace": 0.08})
ypos = np.arange(len(rows))[::-1]
for yp, (lab, f, c, share, col) in zip(ypos, rows):
    a1.barh(yp, f - 90, left=90, height=0.55, color=col)
    a1.text(f + 0.08, yp, f"{f:.2f}", va="center", fontsize=16)
    a2.barh(yp, c, height=0.55, color=col)
    a2.text(c + 0.012, yp, f"${c:.2f}" + (f"  ({100 * share:.0f}% sent to Sonnet)" if 0 < share < 1 else ""),
            va="center", fontsize=15)
a1.set_yticks(ypos, [r[0] for r in rows], fontsize=16); a1.set_xlim(90, 97); a1.set_xlabel("Test F1 (%), axis starts at 90")
a2.set_xlim(0, 1.15); a2.set_xlabel("Cost of the run (USD)")
for a in (a1, a2):
    a.grid(axis="x", color=GRID); a.set_axisbelow(True); a.tick_params(left=False)
a1.set_title("Quality (F1)", fontsize=16, color=INK2, fontweight="normal")
a2.set_title("Cost", fontsize=16, color=INK2, fontweight="normal")
fig.suptitle("Routing Jev's unsure reviews to Sonnet: quality and cost", x=0.012, ha="left", fontsize=22, fontweight="bold")
note(fig, foot + " Sonnet asked the Fresh question, chosen on validation.")
fig.subplots_adjust(left=0.17, right=0.98, top=0.86, bottom=0.12)
fig.savefig(OUT / "1_headline_quality_and_cost.png", dpi=120); plt.close(fig)

# 2. Routing curve: confidence order vs random
order = np.argsort(conf, kind="stable"); ks = np.arange(0, n + 1, 5)
rng = np.random.default_rng(0)
cf = [f1(y, np.where(np.isin(np.arange(n), order[:k]), h, j)) for k in ks]
rd = [np.mean([f1(y, np.where(np.isin(np.arange(n), rng.choice(n, k, replace=False)), h, j)) for _ in range(30)]) for k in ks]
fig, ax = plt.subplots(figsize=(16, 9))
ax.plot(100 * ks / n, cf, color=BLUE, lw=3)
ax.plot(100 * ks / n, rd, color=GRAY, lw=3, ls="--")
ax.axhline(f1(y, h), color=ORANGE, lw=2, ls=":")
ax.text(100 * ks[-1] / n, cf[-1] + 0.12, "Sonnet alone", color=INK, ha="right", fontsize=15)
ax.text(45, 95.9, "Route Jev's least confident reviews first", color=BLUE, fontsize=16, fontweight="bold")
ax.text(55, rd[np.searchsorted(ks, 0.55 * n)] - 0.35, "Route at random", color=INK2, fontsize=16, fontweight="bold")
for t in (0.80, 0.90):
    k = (conf < t).sum()
    ax.axvline(100 * k / n, color=INK2, lw=1, alpha=0.5)
    ax.text(100 * k / n + 0.6, 93.75, f"conf < {t:.2f}", fontsize=13, color=INK2)
ax.set_xlabel("Reviews sent to Sonnet (%)"); ax.set_ylabel("Test F1 (%)")
ax.set_title("Cascade F1 as more reviews are sent to Sonnet")
ax.grid(color=GRID); ax.set_axisbelow(True); ax.set_ylim(93.6, 96.2)
note(fig, foot + " Random line: mean of 30 random draws per point.")
fig.subplots_adjust(left=0.07, right=0.98, top=0.9, bottom=0.12)
fig.savefig(OUT / "2_routing_curve.png", dpi=120); plt.close(fig)

# 3. Which fallback? Test F1 of each stronger model alone
fig, ax = plt.subplots(figsize=(16, 9))
names = list(FILES); vals = [f1(y, d[m].astype(int).values) for m in names]
cols = [GRAY, GRAY, GRAY, ORANGE]
ax.bar(range(len(names)), [v - 92 for v in vals], bottom=92, color=cols, width=0.55)
for i, v in enumerate(vals):
    ax.text(i, v + 0.06, f"{v:.2f}", ha="center", fontsize=17)
ax.axhline(f1(y, j), color=BLUE, lw=2, ls="--")
ax.text(0.5, f1(y, j) + 0.08, f"Jev alone\n{f1(y, j):.2f}", color=BLUE, fontsize=15, ha="center", va="bottom")
ax.set_xticks(range(len(names)), [m.replace(", ", "\n") for m in names], fontsize=15)
ax.set_ylim(92, 96.3); ax.set_ylabel("Test F1 (%), axis starts at 92")
ax.set_title("Test F1 of each stronger model run alone")
ax.grid(axis="y", color=GRID); ax.set_axisbelow(True); ax.tick_params(bottom=False)
note(fig, foot + " Fresh question: did the critic give an overall positive (Fresh) rating?")
fig.subplots_adjust(left=0.07, right=0.98, top=0.9, bottom=0.17)
fig.savefig(OUT / "3_fallback_models.png", dpi=120); plt.close(fig)

# 4. Jev's confidence finds its own mistakes: error rate by confidence band
bands = [(0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 0.95), (0.95, 1.01)]
labs, rates, counts = [], [], []
for lo, hi in bands:
    m = (conf >= lo) & (conf < hi)
    labs.append(f"{lo:.2f}–{min(hi, 1):.2f}"); counts.append(m.sum()); rates.append(100 * (j[m] != y[m]).mean())
fig, ax = plt.subplots(figsize=(16, 9))
ax.bar(range(len(bands)), rates, color=[BLUE if hi <= 0.9 else GRAY for _, hi in bands], width=0.6)
for i, (r, c) in enumerate(zip(rates, counts)):
    ax.text(i, r + 0.8, f"{r:.0f}%", ha="center", fontsize=18)
    ax.text(i, -4.2, f"{c} reviews", ha="center", fontsize=13, color=INK2)
ax.set_xticks(range(len(bands)), labs, fontsize=15); ax.set_ylim(-6, max(rates) + 8)
ax.set_xlabel("Jev's confidence in its own answer", labelpad=28); ax.set_ylabel("Jev wrong (%)")
ax.set_title("How often Jev is wrong, by its confidence")
ax.text(1.5, max(rates) + 3, "Blue: routed by the conf < 0.90 rule", fontsize=15, color=INK, ha="center")
ax.grid(axis="y", color=GRID); ax.set_axisbelow(True); ax.tick_params(bottom=False); ax.spines["bottom"].set_visible(False)
note(fig, foot)
fig.subplots_adjust(left=0.07, right=0.98, top=0.9, bottom=0.16)
fig.savefig(OUT / "4_errors_by_confidence.png", dpi=120); plt.close(fig)

# 5. On routed reviews, what each fallback fixes and breaks
r = conf < 0.90
fixed = [int(((j != y) & (d[m].astype(int).values == y) & r).sum()) for m in names]
broke = [int(((j == y) & (d[m].astype(int).values != y) & r).sum()) for m in names]
fig, ax = plt.subplots(figsize=(16, 9))
x = np.arange(len(names)); w = 0.36
ax.bar(x - w / 2 - 0.01, fixed, w, color=AQUA, label="Jev errors fixed")
ax.bar(x + w / 2 + 0.01, broke, w, color=ORANGE, label="Correct Jev answers broken")
for i in range(len(names)):
    ax.text(x[i] - w / 2, fixed[i] + 0.8, str(fixed[i]), ha="center", fontsize=17)
    ax.text(x[i] + w / 2, broke[i] + 0.8, str(broke[i]), ha="center", fontsize=17)
    ax.text(x[i], max(fixed) + 9, f"net {fixed[i] - broke[i]:+d}", ha="center", fontsize=17, fontweight="bold")
ax.set_xticks(x, [m.replace(", ", "\n") for m in names], fontsize=15); ax.set_ylim(0, max(fixed) + 14)
ax.set_ylabel("Reviews")
ax.set_title(f"What each fallback changes on the {r.sum()} reviews routed at conf < 0.90", pad=40)
fig.legend(frameon=False, fontsize=15, loc="upper left", ncol=2, bbox_to_anchor=(0.062, 0.905))
ax.grid(axis="y", color=GRID); ax.set_axisbelow(True); ax.tick_params(bottom=False)
note(fig, foot + f" Jev made {int(((j != y) & r).sum())} errors among the routed reviews.")
fig.subplots_adjust(left=0.07, right=0.98, top=0.84, bottom=0.17)
fig.savefig(OUT / "5_fixed_vs_broken.png", dpi=120); plt.close(fig)

print("\n".join(sorted(p.name for p in OUT.glob("*.png"))))
