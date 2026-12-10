Strong model: claude-haiku-4-5 · test reviews: 1140

| System | Precision | Recall | F1 | Strong calls | Cost (USD) |
|---|---:|---:|---:|---:|---:|
| Jev alone | 96.70 | 91.27 | 93.91 | 0 (0.0%) | 0.01478 |
| Strong alone | 97.34 | 91.87 | 94.52 | 1140 (100.0%) | 0.10114 |
| Cascade (conf < 0.90) | 97.34 | 91.87 | 94.52 | 497 (43.6%) | 0.05879 |
| Cascade (conf < 0.80) | 97.34 | 91.87 | 94.52 | 319 (28.0%) | 0.04294 |

At conf < 0.90: 497 routed, 87 Jev errors among them; strong fixed 24, broke 14; 12 Jev errors not routed.

Agreement: Jev 99 errors, strong 89, both wrong 75; 38 disagreements, strong right on 24.

Matched quality: route the fewest reviews (threshold chosen on validation) so cascade F1 >= strong-alone F1 - delta.

| Delta (F1 pts) | Router | Test calls | Test F1 | Met on test |
|---|---|---:|---:|---|
| 0.00 | Jev raw confidence | 0 (0.0%) | 93.91 | False |
| 0.00 | Jev + Platt (fit on calibration) | 0 (0.0%) | 93.91 | False |
| 0.00 | Jev two-sided (lo<p<hi) | 0 (0.0%) | 93.91 | False |
| 0.00 | Random (same calls) | 0 (0.0%) | 93.91 | 0% of draws |
| 0.25 | Jev raw confidence | 0 (0.0%) | 93.91 | False |
| 0.25 | Jev + Platt (fit on calibration) | 0 (0.0%) | 93.91 | False |
| 0.25 | Jev two-sided (lo<p<hi) | 0 (0.0%) | 93.91 | False |
| 0.25 | Random (same calls) | 0 (0.0%) | 93.91 | 0% of draws |
| 0.50 | Jev raw confidence | 0 (0.0%) | 93.91 | False |
| 0.50 | Jev + Platt (fit on calibration) | 0 (0.0%) | 93.91 | False |
| 0.50 | Jev two-sided (lo<p<hi) | 0 (0.0%) | 93.91 | False |
| 0.50 | Random (same calls) | 0 (0.0%) | 93.91 | 0% of draws |
| 1.00 | Jev raw confidence | 0 (0.0%) | 93.91 | True |
| 1.00 | Jev + Platt (fit on calibration) | 0 (0.0%) | 93.91 | True |
| 1.00 | Jev two-sided (lo<p<hi) | 0 (0.0%) | 93.91 | True |
| 1.00 | Random (same calls) | 0 (0.0%) | 93.91 | 100% of draws |

Hindsight: fewest test reviews each ordering must route to reach strong-alone F1 - delta (descriptive).

| Delta (F1 pts) | Jev raw confidence | Jev + Platt | Random (median) |
|---|---:|---:|---:|
| 0.00 | 183 | 119 | 1037 |
| 0.25 | 52 | 70 | 532 |
| 0.50 | 13 | 7 | 114 |
| 1.00 | 0 | 0 | 0 |

Paired bootstrap (2,000 resamples of test reviews), F1 difference vs. Jev alone, in points:

- Strong alone minus Jev: +0.61 (95% CI -0.15 to +1.40)
- Cascade (conf < 0.90) minus Jev: +0.61 (95% CI -0.15 to +1.40)
- Cascade (conf < 0.80) minus Jev: +0.61 (95% CI -0.15 to +1.40)

ECE raw 0.095 → Platt 0.030; Brier raw 0.0738 → Platt 0.0597
