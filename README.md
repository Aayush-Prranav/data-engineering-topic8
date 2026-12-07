# Confidence Routing for Efficient Semantic Filters

NYU Data Engineering · Group 2 · Topic 8, Direction 1

Semantic filters find records by meaning rather than keywords. Running a strong language model on every record can be expensive. We study whether Jev can answer the easy cases and route only uncertain ones to a stronger model.

## Approach

1. Start with a labeled semantic filter from SemBench. Our first task is identifying positive movie reviews.
2. Run Jev on each record. Accept its answer at or above a confidence threshold and send uncertain cases to a stronger model. Choose thresholds on validation data and evaluate them on held-out data.
3. Compare Jev routing with inexpensive routers, including a calibrated baseline, at the same precision and recall targets. Track strong-model calls, total cost and runtime. Use Jev-only and strong-only runs as reference points.

## Current status

The Movies dataset, Jev runs and offline routing analysis are complete. The strong-model fallback and matched-quality cost comparison are not yet complete.

- [Part A: data, Jev pipeline and results](PART_A.md)
- [Aggregate results](results.json)
- [Scored CSV schema](SCHEMA.md)

- [Handoff and offline verification](HANDOFF.md)
- [Scored Movies results](movies_positive.csv)
