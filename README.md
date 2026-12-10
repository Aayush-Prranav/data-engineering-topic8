# Confidence Routing for Efficient Semantic Filters

NYU Data Engineering · Group 2 · Topic 8, Direction 1

Semantic filters find records by meaning rather than keywords. Running a strong language model on every record can be expensive. We study whether Jev can answer the easy cases and route only uncertain ones to a stronger model.

## Approach

1. Start with a labeled semantic filter from SemBench. Our first task is identifying positive movie reviews.
2. Run Jev on each record. Accept its answer at or above a confidence threshold and send uncertain cases to a stronger model. Choose thresholds on validation data and evaluate them on held-out data.
3. Compare Jev routing with inexpensive routers, including a calibrated baseline, at the same precision and recall targets. Track strong-model calls, total cost and runtime. Use Jev-only and strong-only runs as reference points.

## Current status

Both parts are complete.

- **Part A:** the Movies dataset, the Jev runs and the offline routing analysis.
- **Part B:** the stronger-model fallback with DeepSeek V4 Flash, Claude Haiku 4.5 and Claude Sonnet 5.5. It covers the cascade, the router comparison and the matched-quality analysis.

The stronger model was chosen on validation: Claude Sonnet 5.5, asked whether the critic gave the film an overall positive (Fresh) rating. On test, the cascade at `confidence < 0.90` sends 44% of reviews to it and reaches 95.35 F1. Jev alone reaches 93.90, and Sonnet alone 95.55 at 1.7 times the cascade's cost.

- [Part A: data, Jev pipeline and results](PART_A.md)
- [Part B: stronger models, cascade and comparison](partb/README.md)
- [Aggregate results](results.json) · [Model comparison](partb/out/compare/compare.md)
- [Scored CSV schema](SCHEMA.md)
- [Handoff and offline verification](HANDOFF.md)
- [Scored Movies results](movies_positive.csv)
