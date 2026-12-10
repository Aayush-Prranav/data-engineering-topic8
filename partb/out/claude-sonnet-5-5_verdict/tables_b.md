Strong model: claude-sonnet-5-5 (verdict prompt) · test reviews: 1139

| System | Precision | Recall | F1 | Strong calls | Cost (USD) |
|---|---:|---:|---:|---:|---:|
| Jev alone | 96.70 | 91.26 | 93.90 | 0 (0.0%) | 0.01477 |
| Strong alone | 97.27 | 93.89 | 95.55 | 1139 (100.0%) | 0.77956 |
| Cascade (conf < 0.90) | 97.38 | 93.41 | 95.35 | 496 (43.5%) | 0.45992 |
| Cascade (conf < 0.80) | 97.37 | 92.93 | 95.10 | 318 (27.9%) | 0.34198 |

At conf < 0.90: 496 routed, 87 Jev errors among them; strong fixed 47, broke 24; 12 Jev errors not routed.

Agreement: Jev 99 errors, strong 73, both wrong 48; 76 disagreements, strong right on 51.

Matched quality: route the fewest reviews (threshold chosen on validation) so cascade F1 >= strong-alone F1 - delta.

| Delta (F1 pts) | Router | Test calls | Test F1 | Met on test |
|---|---|---:|---:|---|
| 0.00 | Jev raw confidence | 478 (42.0%) | 95.35 | False |
| 0.00 | Jev + Platt (fit on calibration) | 110 (9.7%) | 94.98 | False |
| 0.00 | Jev two-sided (lo<p<hi) | 78 (6.8%) | 95.17 | False |
| 0.00 | Random (same calls) | 478 (42.0%) | 94.61 | 0% of draws |
| 0.25 | Jev raw confidence | 380 (33.4%) | 95.16 | False |
| 0.25 | Jev + Platt (fit on calibration) | 70 (6.1%) | 94.21 | False |
| 0.25 | Jev two-sided (lo<p<hi) | 79 (6.9%) | 94.12 | False |
| 0.25 | Random (same calls) | 380 (33.4%) | 94.46 | 0% of draws |
| 0.50 | Jev raw confidence | 219 (19.2%) | 95.15 | True |
| 0.50 | Jev + Platt (fit on calibration) | 42 (3.7%) | 94.19 | False |
| 0.50 | Jev two-sided (lo<p<hi) | 40 (3.5%) | 94.95 | False |
| 0.50 | Random (same calls) | 219 (19.2%) | 94.21 | 0% of draws |
| 1.00 | Jev raw confidence | 12 (1.1%) | 94.07 | False |
| 1.00 | Jev + Platt (fit on calibration) | 5 (0.4%) | 93.90 | False |
| 1.00 | Jev two-sided (lo<p<hi) | 7 (0.6%) | 93.97 | False |
| 1.00 | Random (same calls) | 12 (1.1%) | 93.92 | 0% of draws |

Hindsight: fewest test reviews each ordering must route to reach strong-alone F1 - delta (descriptive).

| Delta (F1 pts) | Jev raw confidence | Jev + Platt | Random (median) |
|---|---:|---:|---:|
| 0.00 | 690 | 142 | 1090 |
| 0.25 | 170 | 122 | 928 |
| 0.50 | 76 | 118 | 818 |
| 1.00 | 35 | 89 | 367 |

Paired bootstrap (2,000 resamples of test reviews), F1 difference vs. Jev alone, in points:

- Strong alone minus Jev: +1.66 (95% CI +0.53 to +2.70)
- Cascade (conf < 0.90) minus Jev: +1.46 (95% CI +0.38 to +2.47)
- Cascade (conf < 0.80) minus Jev: +1.20 (95% CI +0.17 to +2.22)

ECE raw 0.094 → Platt 0.030; Brier raw 0.0737 → Platt 0.0598
