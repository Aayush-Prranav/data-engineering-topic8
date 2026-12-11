# Confidence Routing for Efficient Semantic Filters

NYU Data Engineering · Group 2 · Topic 8, Direction 1

Semantic filters find records by meaning rather than keywords. Running a strong language model on every record can be expensive. We study whether Jev can answer the easy cases and route only uncertain ones to a stronger model.

## Approach

1. Start with a labeled semantic filter from SemBench. Our first task is identifying positive movie reviews.
2. Run Jev on each record. Accept its answer at or above a confidence threshold and send uncertain cases to a stronger model. Choose thresholds on validation data and evaluate them on held-out data.
3. Compare Jev routing with inexpensive routers, including a calibrated baseline, at the same precision and recall targets. Track strong-model calls, total cost and runtime. Use Jev-only and strong-only runs as reference points.

## Current status

Both parts are complete.

On 1,133 test reviews, Jev alone reaches 93.93 F1. Claude Sonnet 5.5 asked the Fresh question, the stronger model chosen on validation, reaches 95.65 F1 and costs $0.77. The cascade at `confidence < 0.90` sends 43% of reviews to Sonnet and reaches 95.45 F1 for $0.45. The gain over Jev is +1.52 F1, with a 95% interval of +0.53 to +2.58.

## What is in this repository

### Part A: data, Jev and routing rules

Linus Lu built Part A. He froze the dataset, ran Jev on every review, and locked the routing thresholds on validation.

| File or folder | What it is |
| --- | --- |
| `prepare.py` | Builds the frozen Movies dataset from SemBench, with hash checks and splits that never put one film in two splits |
| `collector/` | The Jev client, a resumable SQLite ledger, the run loop and the CSV export |
| `analyze.py` | Offline analysis of Jev's answers and the routing thresholds; `--verify` rechecks the results |
| `movies_positive.csv` | Jev's scored answer for every review, without review text |
| `movies_provenance.zip` | Maps each record to its SemBench source review, with checksums |
| `results.json` | Part A's aggregate results |
| `PART_A.md`, `HANDOFF.md`, `SCHEMA.md`, `Part_A_Handoff.pdf` | Part A documentation, the handoff to Part B and the CSV schema |

### Part B: stronger models, cascade and comparison

Aayush Pranav Chandrashekar built Part B. He collected answers from stronger models, built the cascade, compared routers and made the presentation charts. Everything is in [`partb/`](partb/README.md).

| File or folder | What it is |
| --- | --- |
| `partb/build_inputs.py` | Rebuilds review text from SemBench's public file, keeping only hash-verified reviews |
| `partb/strong.py` | Collects one stronger-model answer per review: DeepSeek, Claude or a local Ollama model. It is resumable and asks for the key at a hidden prompt |
| `partb/analyze_b.py` | Compares Jev, the stronger model and the cascade, plus router comparisons, calibration, matched quality and bootstrap intervals |
| `partb/compare_models.py` | Compares every stronger model and its cascade on the same reviews, including validation scores and agreement |
| `partb/make_slide_charts.py` | Builds the five presentation charts |
| `partb/run_*.bat` | One-click Windows runs for DeepSeek, Claude Haiku and Claude Sonnet |
| `partb/data/` | Each stronger model's answers, without review text. Every Part B table rebuilds from these offline |
| `partb/out/compare/` | The cross-model comparison table and chart |
| `partb/out/<model>/` | Per-model tables, the routing curve and calibration plots |
| `partb/out/slides/` | The five 16:9 presentation charts |
| `partb/README.md` | Part B results, how to reproduce them and method notes |

Both parts keep review text out of Git. To rebuild everything offline, see [Handoff and offline verification](HANDOFF.md) for Part A and [Part B](partb/README.md#reproduce-the-tables-offline) for Part B.

## Links

- [Part A: data, Jev pipeline and results](PART_A.md)
- [Part B: stronger models, cascade and comparison](partb/README.md)
- [Model comparison](partb/out/compare/compare.md) · [Presentation charts](partb/out/slides/)
- [Aggregate Part A results](results.json) · [Scored CSV schema](SCHEMA.md)
