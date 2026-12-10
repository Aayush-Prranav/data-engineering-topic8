Strong model: oracle (always correct) · test reviews: 1143

| System | Precision | Recall | F1 | Strong calls | Cost (USD) |
|---|---:|---:|---:|---:|---:|
| Jev alone | 96.72 | 91.30 | 93.93 | 0 (0.0%) | 0.01482 |
| Strong alone | 100.00 | 100.00 | 100.00 | 1143 (100.0%) | None |
| Cascade (conf < 0.90) | 99.76 | 98.81 | 99.28 | 498 (43.6%) | None |
| Cascade (conf < 0.80) | 99.39 | 97.26 | 98.31 | 320 (28.0%) | None |

At conf < 0.90: 498 routed, 87 Jev errors among them; strong fixed 87, broke 0; 12 Jev errors not routed.

Agreement: Jev 99 errors, strong 0, both wrong 0; 99 disagreements, strong right on 99.

Matched quality: route the fewest reviews (threshold chosen on validation) so cascade F1 >= strong-alone F1 - delta.

| Delta (F1 pts) | Router | Test calls | Test F1 | Met on test |
|---|---|---:|---:|---|
| 0.00 | Jev raw confidence | 957 (83.7%) | 99.94 | False |
| 0.00 | Jev + Platt (fit on calibration) | 620 (54.2%) | 99.88 | False |
| 0.00 | Jev two-sided (lo<p<hi) | 620 (54.2%) | 99.88 | False |
| 0.00 | Random (same calls) | 957 (83.7%) | 99.06 | 0% of draws |
| 0.25 | Jev raw confidence | 957 (83.7%) | 99.94 | True |
| 0.25 | Jev + Platt (fit on calibration) | 597 (52.2%) | 99.76 | True |
| 0.25 | Jev two-sided (lo<p<hi) | 357 (31.2%) | 99.17 | False |
| 0.25 | Random (same calls) | 957 (83.7%) | 99.06 | 0% of draws |
| 0.50 | Jev raw confidence | 553 (48.4%) | 99.52 | True |
| 0.50 | Jev + Platt (fit on calibration) | 597 (52.2%) | 99.76 | True |
| 0.50 | Jev two-sided (lo<p<hi) | 311 (27.2%) | 98.47 | False |
| 0.50 | Random (same calls) | 553 (48.4%) | 96.90 | 0% of draws |
| 1.00 | Jev raw confidence | 458 (40.1%) | 99.16 | True |
| 1.00 | Jev + Platt (fit on calibration) | 205 (17.9%) | 98.57 | False |
| 1.00 | Jev two-sided (lo<p<hi) | 164 (14.3%) | 97.87 | False |
| 1.00 | Random (same calls) | 458 (40.1%) | 96.45 | 0% of draws |

Hindsight: fewest test reviews each ordering must route to reach strong-alone F1 - delta (descriptive).

| Delta (F1 pts) | Jev raw confidence | Jev + Platt | Random (median) |
|---|---:|---:|---:|
| 0.00 | 1117 | 1118 | 1135 |
| 0.25 | 696 | 499 | 1092 |
| 0.50 | 513 | 434 | 1052 |
| 1.00 | 423 | 279 | 952 |

Paired bootstrap (2,000 resamples of test reviews), F1 difference vs. Jev alone, in points:

- Strong alone minus Jev: +6.07 (95% CI +4.92 to +7.24)
- Cascade (conf < 0.90) minus Jev: +5.35 (95% CI +4.24 to +6.49)
- Cascade (conf < 0.80) minus Jev: +4.38 (95% CI +3.37 to +5.42)

ECE raw 0.095 → Platt 0.030; Brier raw 0.0737 → Platt 0.0596
