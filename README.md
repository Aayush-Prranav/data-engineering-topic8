# Confidence routing for movie reviews

NYU Data Engineering · Group 2 · Topic 8, Direction 1 · Part A · Linus Lu

Can Jev's confidence identify reviews worth sending to a stronger model? On 1,143 held-out reviews, the validation-selected rule routed 498 reviews (43.6%) and captured 87 of Jev's 99 errors (87.9%). The remaining 645 reviews included 12 errors. The stronger fallback was never run, so its accuracy, cost and error correction are unknown.

## Verify the results offline

Use Python 3.11 or later. All scripts use the standard library. Obtain the original scored `movies_positive.csv` from the private project archive, keep it outside the repository, and run this command from the repository root. The examples use a sibling directory named `private`.

```sh
python -B analyze.py --verify ../private/movies_positive.csv
```

The command checks the original CSV's SHA-256, reconstructs the frozen manifest from its row identities, groups, labels and text hashes, and checks the decisions and stored confidence. It recomputes each split's results, compares the full report with `results.json`, and prints the matching JSON. Verification needs only the scored export. [Aggregate results](results.json) · [Scored CSV schema](SCHEMA.md)

## Data and scoring

The October evaluation used 2,000 selected reviews from the SemBench Movies preparation. Removing 136 repeated texts left 1,864 reviews from 105 movies. Each movie belongs to one split. The reference label comes from the source's `scoreSentiment` field.

| Split | Reviews | Positive | Negative | Movies | Use |
| --- | ---: | ---: | ---: | ---: | --- |
| Calibration | 361 | 279 | 82 | 23 | Inspect scores and errors |
| Validation | 360 | 299 | 61 | 23 | Select the threshold |
| Test | 1,143 | 839 | 304 | 59 | Evaluate the locked rule |

Jev 1.14 received the review text and one Noul question, “Does this review express a positive opinion?” It predicted positive when `p_yes >= 0.50`. Chosen-answer confidence is `max(p_yes, 1 - p_yes)`. We locked the primary threshold of 0.90 and the comparison threshold of 0.80 before test evaluation. A row routes only when its confidence is **strictly below** the threshold. A score equal to the threshold stays with Jev. We used the raw scores without fitting a probability calibration model.

| Split | TP | FP | FN | TN | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Calibration | 254 | 4 | 25 | 78 | 98.45% | 91.04% | 94.60% |
| Validation | 274 | 2 | 25 | 59 | 99.28% | 91.64% | 95.30% |
| Test | 766 | 26 | 73 | 278 | 96.72% | 91.30% | 93.93% |

| Rule | Validation routed | Validation errors captured | Test routed | Test errors captured |
| --- | ---: | ---: | ---: | ---: |
| Confidence < 0.90 | 152/360 | 24/27 | 498/1,143 | 87/99 |
| Confidence < 0.80 | 96/360 | 16/27 | 320/1,143 | 71/99 |

The primary rule captured 63 false negatives and 24 false positives on test. Across all 1,864 successful calls, OpenCode Go reported 573,589 input tokens, 39,144 output tokens, $0 in extra account charges, $0.02409056 in list cost and $0.14454425 in included allowance. The median held-out call took 0.172 seconds. These timings cover individual Jev calls.

## Rebuild the collector inputs

Obtain the original October `movie-splits.json`, `movies.jsonl` and `movie-preparation-verification.json` from the private project archive. Obtain the version 4 ZIP containing `rotten_tomatoes_movie_reviews.csv` from andrezaza's dataset. The public paper example shares 1,857 reviews with the frozen selection and differs by seven reviews on each side. Rebuilding the measured split requires the October archive. [Upstream dataset, version 4](https://www.kaggle.com/datasets/andrezaza/clapper-massive-rotten-tomatoes-movies-and-reviews/versions/4) · [Pinned SemBench Movies scenario](https://github.com/SemBench/SemBench/blob/c4b2bcff3a5907148f504cfb6faea4c6d3f90e8f/src/scenario/movie/README.md)

```sh
python -B prepare.py --archive-dir ../private/october --reviews-zip ../private/reviews-v4.zip --out ../private/prepared
```

Use a new output directory. The script verifies the archived rows against the upstream review CSV, checks for split leakage and writes two files. `movies_frozen.csv` holds IDs, groups, splits, labels and text hashes. `model_input.csv` contains the corresponding review text and question. Keep both files private.

## Repeat collection

The original run used Jev through OpenCode Go on Windows. With the inputs above and an authorized Go account, start the first stage from an interactive terminal.

```sh
python -B collector/run.py --manifest ../private/prepared/movies_frozen.csv --input ../private/prepared/model_input.csv --ledger ../private/attempts.sqlite --out ../private/snapshots --stage calibration_16
```

Run the same command with `--stage calibration`, then `--stage validation`, then `--stage test`. The first 16 rows count toward calibration. Reuse the same ledger across stages and on restart. Each live stage asks for an allowance ceiling and reads the key at a hidden prompt. Confirm that Extra Usage is off in the Go console. The test stage also asks you to confirm the locked rule.

Omit `--stage` to export an existing ledger offline. `LATEST.txt` in the snapshot directory names the subdirectory containing `movies_positive.csv`, the text-free observations and a run summary. Keep these row-level outputs private. For a newly collected, complete export, run `python -B analyze.py PATH/TO/movies_positive.csv` to compute that run's metrics.

## Data sources and release scope

Jiale Lao and colleagues developed SemBench. Its Movies scenario uses andrezaza's distribution of Rotten Tomatoes reviews. The public release includes the project scripts, schema and measured aggregates. [SemBench paper](https://arxiv.org/abs/2511.01716) · [Pinned Movies preparation](https://github.com/SemBench/SemBench/blob/c4b2bcff3a5907148f504cfb6faea4c6d3f90e8f/src/scenario/movie/preparation/generate_data.py)

SemBench says the Movies data retain their upstream license. The Kaggle listing identifies CC0, which covers rights held by the party making the dedication. Rotten Tomatoes also has terms for its content. We could not verify permission to redistribute the joined October rows, so review text, labels by record, model outputs by record and the ledger stay local. [Kaggle listing](https://www.kaggle.com/datasets/andrezaza/clapper-massive-rotten-tomatoes-movies-and-reviews) · [SemBench license clarification](https://github.com/SemBench/SemBench/issues/16) · [CC0](https://creativecommons.org/publicdomain/zero/1.0/) · [Rotten Tomatoes terms](https://www.rottentomatoes.com/policies/terms-of-use)
