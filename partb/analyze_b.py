"""Part B: Jev alone vs. stronger model alone vs. confidence-routed cascade, plus router comparisons.

    python -B partb/analyze_b.py --strong private/strong_gpt-4.1.csv
    python -B partb/analyze_b.py --oracle        # upper bound: pretend the strong model is always right

All metrics are against ground_truth on the reviews where both Jev and the strong model answered.
Thresholds are selected on validation and evaluated once on test.
Writes partb/out/<model>/ (results_b.json, tables_b.md, figures).
"""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "out"
LOCKED = (0.90, 0.80)        # Linus's locked rules: route when confidence < t
DELTAS = (0.0, 0.0025, 0.005, 0.01)  # matched quality: cascade F1 >= strong-alone F1 - delta
SEEDS = 200


def prf(y, h):
    tp = int(((y == 1) & (h == 1)).sum()); fp = int(((y == 0) & (h == 1)).sum())
    fn = int(((y == 1) & (h == 0)).sum())
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    return {"precision": p, "recall": r, "f1": 2 * tp / (2 * tp + fp + fn), "accuracy": float((y == h).mean())}


def fit_platt(p, y, iters=100):
    """Logistic regression of y on logit(p) (Platt scaling) by Newton's method."""
    x = np.log(np.clip(p, 1e-4, 1 - 1e-4) / (1 - np.clip(p, 1e-4, 1 - 1e-4)))
    X = np.column_stack([np.ones_like(x), x]); w = np.zeros(2)
    for _ in range(iters):
        q = 1 / (1 + np.exp(-X @ w))
        H = X.T @ (X * (q * (1 - q))[:, None]) + 1e-6 * np.eye(2)
        w -= np.linalg.solve(H, X.T @ (q - y))
    return lambda pp: 1 / (1 + np.exp(-(w[0] + w[1] * np.log(np.clip(pp, 1e-4, 1 - 1e-4) / (1 - np.clip(pp, 1e-4, 1 - 1e-4))))))


def ece(p, y, bins=10):
    k = np.minimum((p * bins).astype(int), bins - 1)
    return float(sum((k == i).mean() * abs(p[k == i].mean() - y[k == i].mean()) for i in range(bins) if (k == i).any()))


def cascade(df, route):
    return np.where(route, df.strong.values, df.jev.values)


def load(args):
    d = pd.read_csv(ROOT / "movies_positive.csv", dtype=str)
    d = d[d.jev_status == "ok"]
    df = pd.DataFrame({"record_id": d.record_id, "split": d.split, "y": d.ground_truth.astype(int),
                       "jev": d.jev_prediction.astype(int), "p": d.jev_p_yes.astype(float),
                       "conf": d.confidence_chosen_A.astype(float),
                       "jev_cost": d.jev_list_cost_usd.astype(float), "jev_lat": d.jev_latency_s.astype(float)})
    if args.oracle:
        df["strong"] = df.y; df["strong_cost"] = np.nan; df["strong_lat"] = np.nan
        df["strong_model"] = "oracle (always correct)"
    else:
        s = pd.read_csv(args.strong, dtype=str)
        s = s[(s.strong_status == "ok") & s.strong_prediction.isin(["0", "1"])]
        s = pd.DataFrame({"record_id": s.record_id, "strong": s.strong_prediction.astype(int),
                          "strong_cost": pd.to_numeric(s.strong_cost_usd, errors="coerce"),
                          "strong_lat": pd.to_numeric(s.strong_latency_s, errors="coerce"),
                          "strong_model": s.strong_model})
        df = df.merge(s, on="record_id", how="left")
        # Calibration rows only feed Platt scaling and need no strong answer. Validation and test keep
        # only reviews the strong model answered, so every comparison uses the same reviews.
        df = df[(df.split == "calibration") | df.strong.notna()].copy()
        df["strong"] = df.strong.fillna(-1).astype(int)
    return df


def pick_symmetric(val, scores, goal):
    """Smallest routed set on validation (route when score < t) whose cascade F1 reaches goal."""
    for t in np.unique(np.concatenate([[0.0], np.unique(scores(val)), [1.01]])):
        if prf(val.y.values, cascade(val, scores(val) < t))["f1"] >= goal:
            return float(t)
    return 1.01


def pick_two_sided(val, goal):
    """Route when lo < p_yes < hi; choose (lo, hi) on validation with fewest routed rows reaching goal F1."""
    grid = np.unique(np.concatenate([[-0.01], np.unique(val.p.values), [1.01]]))
    best = None
    for lo in grid:
        for hi in grid[grid > lo]:
            route = (val.p.values > lo) & (val.p.values < hi)
            f1 = prf(val.y.values, cascade(val, route))["f1"]
            if f1 >= goal:
                key = (route.sum(), -f1)
                if best is None or key < best[0]:
                    best = (key, float(lo), float(hi))
    return (best[1], best[2]) if best else (-0.01, 1.01)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--strong", type=Path, help="private/strong_<model>.csv from partb/strong.py")
    g.add_argument("--oracle", action="store_true")
    args = ap.parse_args()
    df = load(args)
    global OUT
    name = "oracle" if args.oracle else args.strong.stem.removeprefix("strong_")
    OUT = OUT / name  # one folder per strong model, so runs don't overwrite each other
    OUT.mkdir(parents=True, exist_ok=True)
    cal, val, test = (df[df.split == s].reset_index(drop=True) for s in ("calibration", "validation", "test"))
    y = test.y.values
    rng = np.random.default_rng(0)
    res = {"strong_model": test.strong_model.iloc[0], "n_test": len(test), "n_validation": len(val)}

    # 1. Three systems at the locked thresholds
    systems = {"Jev alone": (test.jev.values, 0), "Strong alone": (test.strong.values, len(test))}
    for t in LOCKED:
        r = test.conf.values < t
        systems[f"Cascade (conf < {t:.2f})"] = (cascade(test, r), int(r.sum()))
    jev_cost = test.jev_cost.sum(); s_cost = test.strong_cost
    rows = []
    for name, (h, calls) in systems.items():
        m = prf(y, h)
        if name == "Jev alone":
            cost = jev_cost; idx = np.zeros(len(test), bool)
        elif name == "Strong alone":
            cost = s_cost.sum(min_count=1); idx = np.ones(len(test), bool)
        else:
            idx = test.conf.values < float(name.split("< ")[1][:4]); cost = jev_cost + s_cost[idx].sum(min_count=1)
        lat = (test.jev_lat.sum() if name != "Strong alone" else 0) + (test.strong_lat[idx].sum(min_count=1) if idx.any() else 0)
        rows.append({"system": name, **{k: round(v * 100, 2) for k, v in m.items()},
                     "strong_calls": calls, "strong_calls_pct": round(100 * calls / len(test), 1),
                     "total_cost_usd": None if np.isnan(cost) else round(float(cost), 5),
                     "sequential_call_seconds": None if np.isnan(lat) else round(float(lat), 1)})
    res["systems"] = rows

    # Errors the strong model fixes / introduces on routed reviews (primary rule)
    r = test.conf.values < 0.90
    res["routed_0.90"] = {"routed": int(r.sum()),
                          "jev_errors_routed": int((test.jev.values[r] != y[r]).sum()),
                          "fixed_by_strong": int(((test.jev.values != y) & (test.strong.values == y))[r].sum()),
                          "broken_by_strong": int(((test.jev.values == y) & (test.strong.values != y))[r].sum()),
                          "jev_errors_kept": int((test.jev.values[~r] != y[~r]).sum())}

    jw, sw = test.jev.values != y, test.strong.values != y
    res["agreement"] = {"jev_errors": int(jw.sum()), "strong_errors": int(sw.sum()), "both_wrong": int((jw & sw).sum()),
                        "disagreements": int((test.jev.values != test.strong.values).sum()),
                        "disagreements_strong_right": int(((test.jev.values != test.strong.values) & ~sw).sum()),
                        "agreement_rate": float((test.jev.values == test.strong.values).mean())}

    # 2. Router comparison at matched quality (threshold on validation, evaluate on test)
    platt = fit_platt(cal.p.values, cal.y.values.astype(float))
    raw_conf = lambda d: d.conf.values
    platt_conf = lambda d: np.maximum(platt(d.p.values), 1 - platt(d.p.values))
    matched = []
    strong_val_f1 = prf(val.y.values, val.strong.values)["f1"]
    strong_test_f1 = prf(y, test.strong.values)["f1"]
    for delta in DELTAS:
        goal_val, goal_test = strong_val_f1 - delta, strong_test_f1 - delta
        out = {"delta_f1_points": 100 * delta, "goal_val_f1": goal_val, "goal_test_f1": goal_test}
        for name, sc in (("Jev raw confidence", raw_conf), ("Jev + Platt (fit on calibration)", platt_conf)):
            t = pick_symmetric(val, sc, goal_val)
            rt = sc(test) < t
            f1 = prf(y, cascade(test, rt))["f1"]
            out[name] = {"threshold": round(t, 4), "calls": int(rt.sum()), "f1": f1, "met": f1 >= goal_test}
        lo, hi = pick_two_sided(val, goal_val)
        rt = (test.p.values > lo) & (test.p.values < hi)
        f1 = prf(y, cascade(test, rt))["f1"]
        out["Jev two-sided (lo<p<hi)"] = {"threshold": [lo, hi], "calls": int(rt.sum()), "f1": f1, "met": f1 >= goal_test}
        # Random router with the same call budget as raw confidence: does confidence beat chance?
        k = out["Jev raw confidence"]["calls"]
        f1s = [prf(y, cascade(test, np.isin(np.arange(len(test)), rng.choice(len(test), k, replace=False))))["f1"]
               for _ in range(SEEDS)]
        out["Random (same calls)"] = {"calls": k, "f1": float(np.mean(f1s)),
                                      "met_rate": float(np.mean([f >= goal_test for f in f1s]))}
        matched.append(out)
    res["matched_quality"] = matched

    # Hindsight (descriptive, not a deployable rule): fewest test calls each ordering needs to reach the goal.
    def calls_needed(score, goal):
        order = np.argsort(score, kind="stable")
        for k in range(len(test) + 1):
            rt = np.zeros(len(test), bool); rt[order[:k]] = True
            if prf(y, cascade(test, rt))["f1"] >= goal:
                return k
        return None
    hind = []
    for delta in DELTAS:
        goal = strong_test_f1 - delta
        rand = [calls_needed(rng.random(len(test)), goal) for _ in range(50)]
        rand = [r for r in rand if r is not None]
        hind.append({"delta_f1_points": 100 * delta, "goal_test_f1": goal,
                     "Jev raw confidence": calls_needed(raw_conf(test), goal),
                     "Jev + Platt": calls_needed(platt_conf(test), goal),
                     "Random (median of 50)": int(np.median(rand)) if rand else None})
    res["hindsight_calls"] = hind

    # Paired bootstrap over test reviews: are the F1 differences larger than sampling noise?
    B = 2000; idx = rng.integers(0, len(test), (B, len(test)))
    sysh = {"Strong alone": test.strong.values, "Cascade (conf < 0.90)": cascade(test, test.conf.values < 0.90),
            "Cascade (conf < 0.80)": cascade(test, test.conf.values < 0.80)}
    boot = {}
    for name, h in sysh.items():
        diffs = np.array([prf(y[i], h[i])["f1"] - prf(y[i], test.jev.values[i])["f1"] for i in idx])
        boot[name + " minus Jev"] = {"mean": float(diffs.mean()), "ci95": [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))]}
    res["bootstrap_f1_diff"] = boot

    # 3. Calibration of Jev's raw scores vs. Platt
    res["calibration"] = {"ece_raw_test": ece(test.p.values, y), "ece_platt_test": ece(platt(test.p.values), y),
                          "brier_raw_test": float(np.mean((test.p.values - y) ** 2)),
                          "brier_platt_test": float(np.mean((platt(test.p.values) - y) ** 2))}

    # 4. Sweep: strong calls vs. cascade F1, confidence vs. random routing
    order = np.argsort(test.conf.values, kind="stable")
    ks = np.linspace(0, len(test), 41).astype(int)
    conf_f1 = []
    for k in ks:
        rt = np.zeros(len(test), bool); rt[order[:k]] = True
        conf_f1.append(prf(y, cascade(test, rt))["f1"])
    rand_f1 = [np.mean([prf(y, cascade(test, np.isin(np.arange(len(test)), rng.choice(len(test), k, replace=False))))["f1"]
                        for _ in range(50)]) for k in ks]
    res["sweep"] = {"calls": ks.tolist(), "f1_confidence": conf_f1, "f1_random": rand_f1}

    # Figures
    fig, ax = plt.subplots(figsize=(5.5, 3.8))
    ax.plot(100 * ks / len(test), np.array(conf_f1) * 100, label="Route lowest Jev confidence first")
    ax.plot(100 * ks / len(test), np.array(rand_f1) * 100, "--", label="Route at random")
    ax.axhline(prf(y, test.strong.values)["f1"] * 100, color="gray", lw=0.8, ls=":", label="Strong model alone")
    for t in LOCKED:
        k = (test.conf.values < t).sum()
        ax.axvline(100 * k / len(test), color="k", lw=0.6, alpha=0.4)
        ax.text(100 * k / len(test) + 1, ax.get_ylim()[0] + 0.3, f"conf<{t:.2f}", fontsize=7)
    ax.set_xlabel("Reviews sent to the strong model (%)"); ax.set_ylabel("Test F1 (%)")
    ax.set_title(f"Cascade quality vs. strong-model calls\n({res['strong_model']})", fontsize=9)
    ax.legend(fontsize=7, loc="lower right"); fig.tight_layout(); fig.savefig(OUT / "sweep.png", dpi=200)

    fig, ax = plt.subplots(figsize=(4, 4))
    for name, q in (("Jev raw", test.p.values), ("Jev + Platt", platt(test.p.values))):
        k = np.minimum((q * 10).astype(int), 9)
        xs = [q[k == i].mean() for i in range(10) if (k == i).sum() >= 5]
        ys = [y[k == i].mean() for i in range(10) if (k == i).sum() >= 5]
        ax.plot(xs, ys, "o-", label=f"{name} (ECE {ece(q, y):.3f})")
    ax.plot([0, 1], [0, 1], "k:", lw=0.8)
    ax.set_xlabel("Predicted P(positive)"); ax.set_ylabel("Observed fraction positive")
    ax.set_title("Reliability on test", fontsize=9); ax.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(OUT / "reliability.png", dpi=200)

    (OUT / "results_b.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    lines = [f"Strong model: {res['strong_model']} · test reviews: {len(test)}", "",
             "| System | Precision | Recall | F1 | Strong calls | Cost (USD) |", "|---|---:|---:|---:|---:|---:|"]
    for r_ in rows:
        lines.append(f"| {r_['system']} | {r_['precision']:.2f} | {r_['recall']:.2f} | {r_['f1']:.2f} | "
                     f"{r_['strong_calls']} ({r_['strong_calls_pct']}%) | {r_['total_cost_usd']} |")
    rb = res["routed_0.90"]
    lines += ["", f"At conf < 0.90: {rb['routed']} routed, {rb['jev_errors_routed']} Jev errors among them; "
              f"strong fixed {rb['fixed_by_strong']}, broke {rb['broken_by_strong']}; {rb['jev_errors_kept']} Jev errors not routed.",
              "", f"Agreement: Jev {res['agreement']['jev_errors']} errors, strong {res['agreement']['strong_errors']}, "
              f"both wrong {res['agreement']['both_wrong']}; {res['agreement']['disagreements']} disagreements, strong right on "
              f"{res['agreement']['disagreements_strong_right']}.",
              "", "Matched quality: route the fewest reviews (threshold chosen on validation) so cascade F1 >= strong-alone F1 - delta.",
              "", "| Delta (F1 pts) | Router | Test calls | Test F1 | Met on test |", "|---|---|---:|---:|---|"]
    for m in matched:
        for name in ("Jev raw confidence", "Jev + Platt (fit on calibration)", "Jev two-sided (lo<p<hi)", "Random (same calls)"):
            v = m[name]
            met = v.get("met", f"{100 * v.get('met_rate', 0):.0f}% of draws")
            lines.append(f"| {m['delta_f1_points']:.2f} | {name} | {v['calls']} ({100 * v['calls'] / len(test):.1f}%) | {100 * v['f1']:.2f} | {met} |")
    lines += ["", "Hindsight: fewest test reviews each ordering must route to reach strong-alone F1 - delta (descriptive).", "",
              "| Delta (F1 pts) | Jev raw confidence | Jev + Platt | Random (median) |", "|---|---:|---:|---:|"]
    for h in res["hindsight_calls"]:
        lines.append(f"| {h['delta_f1_points']:.2f} | {h['Jev raw confidence']} | {h['Jev + Platt']} | {h['Random (median of 50)']} |")
    lines += ["", "Paired bootstrap (2,000 resamples of test reviews), F1 difference vs. Jev alone, in points:", ""]
    for k_, v in res["bootstrap_f1_diff"].items():
        lines.append(f"- {k_}: {100 * v['mean']:+.2f} (95% CI {100 * v['ci95'][0]:+.2f} to {100 * v['ci95'][1]:+.2f})")
    c = res["calibration"]
    lines += ["", f"ECE raw {c['ece_raw_test']:.3f} → Platt {c['ece_platt_test']:.3f}; "
              f"Brier raw {c['brier_raw_test']:.4f} → Platt {c['brier_platt_test']:.4f}"]
    (OUT / "tables_b.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
