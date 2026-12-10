"""Compare Jev and every stronger model on the same test reviews: one table and one figure.

    python -B partb/compare_models.py private/strong_deepseek-v4-flash.csv private/strong_claude-haiku-4-5.csv
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "out" / "compare"


def f1(y, h):
    tp = ((y == 1) & (h == 1)).sum(); fp = ((y == 0) & (h == 1)).sum(); fn = ((y == 1) & (h == 0)).sum()
    return 100 * tp / (tp + fp), 100 * tp / (tp + fn), 100 * 2 * tp / (2 * tp + fp + fn)


full = pd.read_csv(ROOT / "movies_positive.csv", dtype=str)
d = full[full.split == "test"].drop(columns=[c for c in full if c.startswith("strong_")])
models, cost = {}, {}
for path in sys.argv[1:]:
    s = pd.read_csv(path, dtype=str)
    s = s[(s.strong_status == "ok") & s.strong_prediction.isin(["0", "1"])]
    name = s.strong_model.iloc[0]
    d = d.merge(s[["record_id", "strong_prediction", "strong_cost_usd"]].rename(
        columns={"strong_prediction": name, "strong_cost_usd": name + "_cost"}), on="record_id")
    models[name] = name
# Validation scores of each stronger model: choose among models or prompts here, never on test.
val_lines = ["Validation (use this to choose a model or prompt; test is scored once):", "",
             "| Model | Validation reviews | Accuracy | F1 |", "|---|---:|---:|---:|"]
vfull = full[full.split == "validation"].drop(columns=[c for c in full if c.startswith("strong_")])
for path in sys.argv[1:]:
    s = pd.read_csv(path, dtype=str)
    s = s[(s.strong_status == "ok") & s.strong_prediction.isin(["0", "1"])]
    v = vfull.merge(s[["record_id", "strong_prediction", "strong_model"]], on="record_id")
    vy, vh = v.ground_truth.astype(int).values, v.strong_prediction.astype(int).values
    tp = ((vy == 1) & (vh == 1)).sum(); fp = ((vy == 0) & (vh == 1)).sum(); fn = ((vy == 1) & (vh == 0)).sum()
    val_lines.append(f"| {v.strong_model.iloc[0]} | {len(v)} | {100 * (vy == vh).mean():.2f} | {200 * tp / (2 * tp + fp + fn):.2f} |")
vj = vfull.jev_prediction.astype(int).values; vyy = vfull.ground_truth.astype(int).values
val_lines.append(f"| Jev (cutoff 0.50) | {len(vfull)} | {100 * (vj == vyy).mean():.2f} | "
                 f"{200 * ((vyy == 1) & (vj == 1)).sum() / (2 * ((vyy == 1) & (vj == 1)).sum() + ((vyy == 0) & (vj == 1)).sum() + ((vyy == 1) & (vj == 0)).sum()):.2f} |")

y = d.ground_truth.astype(int).values; j = d.jev_prediction.astype(int).values
conf = d.confidence_chosen_A.astype(float).values; jev_cost = d.jev_list_cost_usd.astype(float).values
OUT.mkdir(parents=True, exist_ok=True)
rows = [("Jev alone", *f1(y, j), 0, jev_cost.sum())]
for m in models:
    h = d[m].astype(int).values; c = d[m + "_cost"].astype(float).values
    rows.append((f"{m} alone", *f1(y, h), len(d), c.sum()))
    for t in (0.80, 0.90):
        r = conf < t
        rows.append((f"Jev -> {m} (conf < {t:.2f})", *f1(y, np.where(r, h, j)), int(r.sum()), jev_cost.sum() + c[r].sum()))
tab = pd.DataFrame(rows, columns=["system", "precision", "recall", "f1", "strong_calls", "cost_usd"])
wrong = {"Jev": j != y, **{m: d[m].astype(int).values != y for m in models}}
all_wrong = np.logical_and.reduce(list(wrong.values()))
lines = val_lines + ["", f"Test reviews answered by every model: {len(d)}", "",
         "| System | Precision | Recall | F1 | Strong calls | Cost (USD) |", "|---|---:|---:|---:|---:|---:|"]
lines += [f"| {r.system} | {r.precision:.2f} | {r.recall:.2f} | {r.f1:.2f} | {r.strong_calls} ({100 * r.strong_calls / len(d):.0f}%) | {r.cost_usd:.4f} |"
          for r in tab.itertuples()]
lines += ["", "Errors: " + ", ".join(f"{k} {v.sum()}" for k, v in wrong.items()) +
          f"; wrong for all models: {all_wrong.sum()} (labelled positive: {int((all_wrong & (y == 1)).sum())})"]
# Follow-up analysis, added after seeing the test results above: move Jev's yes/no cutoff away from 0.50.
# The cutoff is chosen on the calibration and validation splits only (highest accuracy; ties go to the cutoff
# nearest 0.50), then applied once to test.
tune = full[full.split.isin(["calibration", "validation"])]
ty, tp_ = tune.ground_truth.astype(int).values, tune.jev_p_yes.astype(float).values
grid = np.round(np.arange(0.05, 0.96, 0.01), 2)
cut = max(grid, key=lambda c: (((tp_ >= c).astype(int) == ty).mean(), -abs(c - 0.5)))
p_yes = d.jev_p_yes.astype(float).values
j_cut = (p_yes >= cut).astype(int)
acc = lambda h: 100 * (h == y).mean()
lines += ["", f"Follow-up (added after seeing test results): Jev with its cutoff moved to P(yes) >= {cut:.2f}, "
          "chosen on calibration + validation only.", "",
          "| System | Accuracy | Precision | Recall | F1 | Strong calls |", "|---|---:|---:|---:|---:|---:|"]
lines.append(f"| Jev alone, cutoff 0.50 | {acc(j):.2f} | " + " | ".join(f"{v:.2f}" for v in f1(y, j)) + " | 0 (0%) |")
lines.append(f"| Jev alone, cutoff {cut:.2f} | {acc(j_cut):.2f} | " + " | ".join(f"{v:.2f}" for v in f1(y, j_cut)) + " | 0 (0%) |")
for m in models:
    h = d[m].astype(int).values
    lines.append(f"| {m} alone | {acc(h):.2f} | " + " | ".join(f"{v:.2f}" for v in f1(y, h)) + f" | {len(d)} (100%) |")
    r = np.abs(p_yes - cut) < 0.30  # same width as the conf < 0.80 rule, centred on the new cutoff
    hc = np.where(r, h, j_cut)
    lines.append(f"| Jev (cutoff {cut:.2f}) -> {m}, |p - {cut:.2f}| < 0.30 | {acc(hc):.2f} | " + " | ".join(f"{v:.2f}" for v in f1(y, hc)) + f" | {int(r.sum())} ({100 * r.mean():.0f}%) |")
vote = ((j + sum(d[m].astype(int).values for m in models)) >= (len(models) + 1) / 2).astype(int)
lines.append(f"| Majority vote, Jev (0.50) + {' + '.join(models)} | {acc(vote):.2f} | " + " | ".join(f"{v:.2f}" for v in f1(y, vote)) + f" | {len(models) * len(d)} |")

# Agreement with each strong model, reported separately from correctness (the handout asks for both).
lines += ["", "Agreement with the stronger model's own answers (reference = strong model, not ground truth):", "",
          "| System | Agrees with strong model | F1 vs. strong model |", "|---|---:|---:|"]
for m in models:
    h = d[m].astype(int).values
    for label, pred in [("Jev alone", j)] + [(f"Jev -> {m} (conf < {t:.2f})", np.where(conf < t, h, j)) for t in (0.80, 0.90)]:
        lines.append(f"| {label} vs. {m} | {100 * (pred == h).mean():.2f}% | {f1(h, pred)[2]:.2f} |")
(OUT / "compare.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))

fig, ax = plt.subplots(figsize=(6, 3.6))
alone = tab[~tab.system.str.contains("->")]
ax.scatter(100 * alone.strong_calls / len(d), alone.f1, s=60, zorder=3)
for r in alone.itertuples():
    ax.annotate(r.system.replace(" alone", ""), (100 * r.strong_calls / len(d), r.f1), textcoords="offset points",
                xytext=(6, -12 if "Jev" in r.system else 6), fontsize=8)
order = np.argsort(conf, kind="stable"); ks = np.arange(0, len(d) + 1, 10)
for m in models:
    h = d[m].astype(int).values; ys = []
    for k in ks:
        r = np.zeros(len(d), bool); r[order[:k]] = True
        ys.append(f1(y, np.where(r, h, j))[2])
    ax.plot(100 * ks / len(d), ys, lw=1.2, label=f"Cascade Jev -> {m}")
ax.set_xlabel("Reviews sent to the stronger model (%)"); ax.set_ylabel("Test F1 (%)")
ax.set_title("Routing by Jev confidence: quality vs. strong-model calls", fontsize=9)
ax.legend(fontsize=7, loc="lower right"); fig.tight_layout(); fig.savefig(OUT / "compare.png", dpi=200)
