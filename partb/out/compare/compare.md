Validation (use this to choose a model or prompt; test is scored once):

| Model | Validation reviews | Accuracy | F1 |
|---|---:|---:|---:|
| deepseek-v4-flash | 358 | 92.74 | 95.44 |
| claude-haiku-4-5 | 359 | 91.64 | 94.74 |
| claude-sonnet-5-5 | 359 | 92.20 | 95.10 |
| claude-sonnet-5-5 (verdict prompt) | 359 | 94.15 | 96.39 |
| Jev (cutoff 0.50) | 360 | 92.50 | 95.30 |

Test reviews answered by every model: 1133

| System | Precision | Recall | F1 | Strong calls | Cost (USD) |
|---|---:|---:|---:|---:|---:|
| Jev alone | 96.81 | 91.22 | 93.93 | 0 (0%) | 0.0147 |
| deepseek-v4-flash alone | 97.94 | 91.46 | 94.59 | 1133 (100%) | 0.0371 |
| Jev -> deepseek-v4-flash (conf < 0.80) | 97.93 | 91.22 | 94.45 | 312 (28%) | 0.0314 |
| Jev -> deepseek-v4-flash (conf < 0.90) | 97.93 | 91.22 | 94.45 | 490 (43%) | 0.0370 |
| claude-haiku-4-5 alone | 97.45 | 91.82 | 94.55 | 1133 (100%) | 0.1005 |
| Jev -> claude-haiku-4-5 (conf < 0.80) | 97.45 | 91.82 | 94.55 | 312 (28%) | 0.0422 |
| Jev -> claude-haiku-4-5 (conf < 0.90) | 97.45 | 91.82 | 94.55 | 490 (43%) | 0.0580 |
| claude-sonnet-5-5 alone | 98.43 | 90.49 | 94.29 | 1133 (100%) | 0.4656 |
| Jev -> claude-sonnet-5-5 (conf < 0.80) | 98.43 | 90.25 | 94.16 | 312 (28%) | 0.2633 |
| Jev -> claude-sonnet-5-5 (conf < 0.90) | 98.43 | 90.37 | 94.23 | 490 (43%) | 0.3182 |
| claude-sonnet-5-5 (verdict prompt) alone | 97.50 | 93.86 | 95.65 | 1133 (100%) | 0.7685 |
| Jev -> claude-sonnet-5-5 (verdict prompt) (conf < 0.80) | 97.60 | 92.90 | 95.19 | 312 (28%) | 0.3308 |
| Jev -> claude-sonnet-5-5 (verdict prompt) (conf < 0.90) | 97.61 | 93.38 | 95.45 | 490 (43%) | 0.4487 |

Errors: Jev 98, deepseek-v4-flash 87, claude-haiku-4-5 88, claude-sonnet-5-5 91, claude-sonnet-5-5 (verdict prompt) 71; wrong for all models: 36 (labelled positive: 27)

Follow-up (added after seeing test results): Jev with its cutoff moved to P(yes) >= 0.40, chosen on calibration + validation only.

| System | Accuracy | Precision | Recall | F1 | Strong calls |
|---|---:|---:|---:|---:|---:|
| Jev alone, cutoff 0.50 | 91.35 | 96.81 | 91.22 | 93.93 | 0 (0%) |
| Jev alone, cutoff 0.40 | 92.41 | 95.82 | 93.74 | 94.77 | 0 (0%) |
| deepseek-v4-flash alone | 92.32 | 97.94 | 91.46 | 94.59 | 1133 (100%) |
| Jev (cutoff 0.40) -> deepseek-v4-flash, |p - 0.40| < 0.30 | 92.41 | 97.94 | 91.58 | 94.65 | 290 (26%) |
| claude-haiku-4-5 alone | 92.23 | 97.45 | 91.82 | 94.55 | 1133 (100%) |
| Jev (cutoff 0.40) -> claude-haiku-4-5, |p - 0.40| < 0.30 | 92.50 | 97.46 | 92.18 | 94.74 | 290 (26%) |
| claude-sonnet-5-5 alone | 91.97 | 98.43 | 90.49 | 94.29 | 1133 (100%) |
| Jev (cutoff 0.40) -> claude-sonnet-5-5, |p - 0.40| < 0.30 | 92.06 | 98.31 | 90.73 | 94.37 | 290 (26%) |
| claude-sonnet-5-5 (verdict prompt) alone | 93.73 | 97.50 | 93.86 | 95.65 | 1133 (100%) |
| Jev (cutoff 0.40) -> claude-sonnet-5-5 (verdict prompt), |p - 0.40| < 0.30 | 94.00 | 97.63 | 94.10 | 95.83 | 290 (26%) |
| Majority vote, Jev (0.50) + deepseek-v4-flash + claude-haiku-4-5 + claude-sonnet-5-5 + claude-sonnet-5-5 (verdict prompt) | 93.12 | 98.21 | 92.30 | 95.16 | 4532 |

Agreement with the stronger model's own answers (reference = strong model, not ground truth):

| System | Agrees with strong model | F1 vs. strong model |
|---|---:|---:|
| Jev alone vs. deepseek-v4-flash | 94.97% | 96.34 |
| Jev -> deepseek-v4-flash (conf < 0.80) vs. deepseek-v4-flash | 99.65% | 99.74 |
| Jev -> deepseek-v4-flash (conf < 0.90) vs. deepseek-v4-flash | 99.82% | 99.87 |
| Jev alone vs. claude-haiku-4-5 | 96.65% | 97.57 |
| Jev -> claude-haiku-4-5 (conf < 0.80) vs. claude-haiku-4-5 | 100.00% | 100.00 |
| Jev -> claude-haiku-4-5 (conf < 0.90) vs. claude-haiku-4-5 | 100.00% | 100.00 |
| Jev alone vs. claude-sonnet-5-5 | 94.79% | 96.19 |
| Jev -> claude-sonnet-5-5 (conf < 0.80) vs. claude-sonnet-5-5 | 99.82% | 99.87 |
| Jev -> claude-sonnet-5-5 (conf < 0.90) vs. claude-sonnet-5-5 | 99.91% | 99.93 |
| Jev alone vs. claude-sonnet-5-5 (verdict prompt) | 93.38% | 95.26 |
| Jev -> claude-sonnet-5-5 (verdict prompt) (conf < 0.80) vs. claude-sonnet-5-5 (verdict prompt) | 99.21% | 99.43 |
| Jev -> claude-sonnet-5-5 (verdict prompt) (conf < 0.90) vs. claude-sonnet-5-5 (verdict prompt) | 99.56% | 99.69 |
