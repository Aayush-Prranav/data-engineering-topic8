Strong model: claude-sonnet-5-5 · test reviews: 1139

| System | Precision | Recall | F1 | Strong calls | Cost (USD) |
|---|---:|---:|---:|---:|---:|
| Jev alone | 96.70 | 91.27 | 93.91 | 0 (0.0%) | 0.01477 |
| Strong alone | 98.31 | 90.31 | 94.14 | 1139 (100.0%) | 0.47669 |
| Cascade (conf < 0.90) | 98.31 | 90.19 | 94.07 | 496 (43.5%) | 0.3293 |
| Cascade (conf < 0.80) | 98.30 | 90.07 | 94.01 | 318 (27.9%) | 0.27441 |

At conf < 0.90: 496 routed, 87 Jev errors among them; strong fixed 32, broke 28; 12 Jev errors not routed.

Agreement: Jev 99 errors, strong 94, both wrong 66; 61 disagreements, strong right on 33.

Matched quality: route the fewest reviews (threshold chosen on validation) so cascade F1 >= strong-alone F1 - delta.

| Delta (F1 pts) | Router | Test calls | Test F1 | Met on test |
|---|---|---:|---:|---|
| 0.00 | Jev raw confidence | 0 (0.0%) | 93.91 | False |
| 0.00 | Jev + Platt (fit on calibration) | 0 (0.0%) | 93.91 | False |
| 0.00 | Jev two-sided (lo<p<hi) | 0 (0.0%) | 93.91 | False |
| 0.00 | Random (same calls) | 0 (0.0%) | 93.91 | 0% of draws |
| 0.25 | Jev raw confidence | 0 (0.0%) | 93.91 | True |
| 0.25 | Jev + Platt (fit on calibration) | 0 (0.0%) | 93.91 | True |
| 0.25 | Jev two-sided (lo<p<hi) | 0 (0.0%) | 93.91 | True |
| 0.25 | Random (same calls) | 0 (0.0%) | 93.91 | 100% of draws |
| 0.50 | Jev raw confidence | 0 (0.0%) | 93.91 | True |
| 0.50 | Jev + Platt (fit on calibration) | 0 (0.0%) | 93.91 | True |
| 0.50 | Jev two-sided (lo<p<hi) | 0 (0.0%) | 93.91 | True |
| 0.50 | Random (same calls) | 0 (0.0%) | 93.91 | 100% of draws |
| 1.00 | Jev raw confidence | 0 (0.0%) | 93.91 | True |
| 1.00 | Jev + Platt (fit on calibration) | 0 (0.0%) | 93.91 | True |
| 1.00 | Jev two-sided (lo<p<hi) | 0 (0.0%) | 93.91 | True |
| 1.00 | Random (same calls) | 0 (0.0%) | 93.91 | 100% of draws |

Hindsight: fewest test reviews each ordering must route to reach strong-alone F1 - delta (descriptive).

| Delta (F1 pts) | Jev raw confidence | Jev + Platt | Random (median) |
|---|---:|---:|---:|
| 0.00 | 13 | 27 | 354 |
| 0.25 | 0 | 0 | 0 |
| 0.50 | 0 | 0 | 0 |
| 1.00 | 0 | 0 | 0 |

Paired bootstrap (2,000 resamples of test reviews), F1 difference vs. Jev alone, in points:

- Strong alone minus Jev: +0.23 (95% CI -0.74 to +1.19)
- Cascade (conf < 0.90) minus Jev: +0.16 (95% CI -0.83 to +1.12)
- Cascade (conf < 0.80) minus Jev: +0.10 (95% CI -0.87 to +1.06)

ECE raw 0.095 → Platt 0.030; Brier raw 0.0737 → Platt 0.0594
