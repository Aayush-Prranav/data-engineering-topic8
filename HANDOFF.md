# Part A handoff for movie review routing

Start with `movies_positive.csv`. It contains Jev's predictions and the reference labels for 1,864 reviews. Run the offline check from the repository root with Python 3.11 or later.

```sh
python -B analyze.py --verify movies_positive.csv
```

The command prints the results for each split and checks them against `results.json`. It makes no API calls.

## What we measured

For each review, Jev answered the single question “Does this review express a positive opinion?” On the 1,143 held-out reviews, Jev reached **96.72% precision, 91.30% recall and 93.93% F1**.

We selected the routing threshold on validation. On test, **498 reviews (43.6%)** fell below 0.90 confidence, including **87 of Jev's 99 errors (87.9%)**. The other 645 reviews stayed with Jev and contained 12 errors. We have not run the stronger model, so we do not know how many of those 87 mistakes it would fix.

## What Part B should do next

1. Keep the original movie splits. For the test analysis, select `split = test` and `jev_status = ok`. Route a review when `confidence_chosen_A < 0.90`. A score of exactly 0.90 stays with Jev.
2. Collect one prediction from the same stronger model and prompt for every test review. Join the predictions on `query_id` and `record_id` so all three comparisons use the same reviews.
3. Compare Jev alone, the stronger model alone and the cascade against `ground_truth`. For the cascade, replace Jev's answer only on routed reviews. Report precision, recall, F1 and the number of stronger-model calls. Use measured costs for any savings claim.

See [Part A methods](PART_A.md) and the [CSV column guide](SCHEMA.md).
