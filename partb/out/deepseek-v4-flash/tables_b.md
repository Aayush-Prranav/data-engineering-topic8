Strong model: deepseek-v4-flash · test reviews: 1135

| System | Precision | Recall | F1 | Strong calls | Cost (USD) |
|---|---:|---:|---:|---:|---:|
| Jev alone | 96.81 | 91.23 | 93.94 | 0 (0.0%) | 0.01472 |
| Strong alone | 97.94 | 91.47 | 94.59 | 1135 (100.0%) | 0.03723 |
| Cascade (conf < 0.90) | 97.94 | 91.23 | 94.46 | 492 (43.3%) | 0.03713 |
| Cascade (conf < 0.80) | 97.94 | 91.23 | 94.46 | 314 (27.7%) | 0.03148 |

At conf < 0.90: 492 routed, 86 Jev errors among them; strong fixed 32, broke 23; 12 Jev errors not routed.

Agreement: Jev 98 errors, strong 87, both wrong 64; 57 disagreements, strong right on 34.

Matched quality: route the fewest reviews (threshold chosen on validation) so cascade F1 >= strong-alone F1 - delta.

| Delta (F1 pts) | Router | Test calls | Test F1 | Met on test |
|---|---|---:|---:|---|
| 0.00 | Jev raw confidence | 12 (1.1%) | 94.17 | False |
| 0.00 | Jev + Platt (fit on calibration) | 42 (3.7%) | 94.26 | False |
| 0.00 | Jev two-sided (lo<p<hi) | 7 (0.6%) | 94.00 | False |
| 0.00 | Random (same calls) | 12 (1.1%) | 93.94 | 0% of draws |
| 0.25 | Jev raw confidence | 0 (0.0%) | 93.94 | False |
| 0.25 | Jev + Platt (fit on calibration) | 0 (0.0%) | 93.94 | False |
| 0.25 | Jev two-sided (lo<p<hi) | 0 (0.0%) | 93.94 | False |
| 0.25 | Random (same calls) | 0 (0.0%) | 93.94 | 0% of draws |
| 0.50 | Jev raw confidence | 0 (0.0%) | 93.94 | False |
| 0.50 | Jev + Platt (fit on calibration) | 0 (0.0%) | 93.94 | False |
| 0.50 | Jev two-sided (lo<p<hi) | 0 (0.0%) | 93.94 | False |
| 0.50 | Random (same calls) | 0 (0.0%) | 93.94 | 0% of draws |
| 1.00 | Jev raw confidence | 0 (0.0%) | 93.94 | True |
| 1.00 | Jev + Platt (fit on calibration) | 0 (0.0%) | 93.94 | True |
| 1.00 | Jev two-sided (lo<p<hi) | 0 (0.0%) | 93.94 | True |
| 1.00 | Random (same calls) | 0 (0.0%) | 93.94 | 100% of draws |

Hindsight: fewest test reviews each ordering must route to reach strong-alone F1 - delta (descriptive).

| Delta (F1 pts) | Jev raw confidence | Jev + Platt | Random (median) |
|---|---:|---:|---:|
| 0.00 | 59 | 90 | 972 |
| 0.25 | 24 | 76 | 498 |
| 0.50 | 7 | 12 | 184 |
| 1.00 | 0 | 0 | 0 |

Paired bootstrap (2,000 resamples of test reviews), F1 difference vs. Jev alone, in points:

- Strong alone minus Jev: +0.66 (95% CI -0.25 to +1.59)
- Cascade (conf < 0.90) minus Jev: +0.53 (95% CI -0.38 to +1.46)
- Cascade (conf < 0.80) minus Jev: +0.53 (95% CI -0.35 to +1.45)

ECE raw 0.094 → Platt 0.030; Brier raw 0.0732 → Platt 0.0592
