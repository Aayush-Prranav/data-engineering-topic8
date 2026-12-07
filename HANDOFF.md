# Part A handoff: confidence routing for movie reviews

Linus Lu, NYU Data Engineering, Group 2  
Topic 8, Direction 1 · Repository handoff · December 7, 2026

**Part B can start offline with `movies_positive.csv`.** It contains 1,864 scored reviews with source labels, Jev predictions, raw scores and per-call measurements. On 1,143 held-out reviews, Jev reached **93.93% F1**. The rule selected on validation routed 498 reviews and captured 87 of Jev's 99 errors. The stronger fallback and the optional joint-question experiment have not been run.

## Start from GitHub

Clone the [course repository](https://github.com/jl19097-rgb/data-engineering-topic8) and run this command from its root with Python 3.11 or later. No API key or download besides the repository is needed.

```sh
python -B analyze.py --verify movies_positive.csv
```

A successful run exits with code 0 and prints JSON matching `results.json`. The verifier checks the original CSV bytes and the frozen record identities before recomputing the scores. Keep the original CSV intact and write any derived tables to new files.

## Use the matrix in Part B

1. Read `query_id` and `record_id` as strings and use both as the row key. Preserve `split` and `group_id`. For held-out results, select `movies_positive`, `test` and `jev_status = ok`.
2. Compare `jev_prediction` with `ground_truth` (1 means positive). Use `confidence_chosen_A` for routing, or compute it from `jev_p_yes` using decimal arithmetic. Count each `jev_request_key` once for latency, tokens and costs.
3. Join future observations on both IDs and verify the exact text and question hashes. Keep blank values missing. The alternate `sep_A` and telemetry columns repeat Jev measurements. See `SCHEMA.md` for the full column guide.

## Files in the repository

| File | Use |
| --- | --- |
| [movies_positive.csv](movies_positive.csv) | 1,864 real Jev observations, labels, splits, and per-call measurements. No review text. |
| [movies_provenance.zip](movies_provenance.zip) | Frozen text-free manifest, source crosswalk, question and checksums. |
| [results.json](results.json) / [analyze.py](analyze.py) / [SCHEMA.md](SCHEMA.md) | Aggregates, offline verification, and column definitions. |
| [PART_A.md](PART_A.md) / [prepare.py](prepare.py) / [collector/](collector/) | Part A methods and scripts to rebuild inputs and rerun collection. |
| [HANDOFF.md](HANDOFF.md) / [Part_A_Handoff.pdf](Part_A_Handoff.pdf) | This handoff in Markdown and PDF. |

<!-- page -->

## What the Movies run measured

Jev 1.14 ran through OpenCode Go on Windows. For each review, its Noul input contained the text and the question “Does this review express a positive opinion?” The independent reference was the upstream `scoreSentiment` label. The model never saw that label.

The decision is positive when `p_yes >= 0.50`. Confidence is `max(p_yes, 1 - p_yes)`. Calibration was used to inspect scores and errors. Validation selected the primary threshold of 0.90. Both that threshold and the 0.80 comparator were fixed before test evaluation. A row routes when confidence is **strictly below** the threshold. All 20 test rows at exactly 0.90 stayed with Jev. We used the raw scores without fitting a calibration model.

| Split | Reviews | Movies | Positive | Negative |
| --- | ---: | ---: | ---: | ---: |
| Calibration | 361 | 23 | 279 | 82 |
| Validation | 360 | 23 | 299 | 61 |
| Held-out test | 1,143 | 59 | 839 | 304 |

| Split | TP | FP | FN | TN | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Calibration | 254 | 4 | 25 | 78 | 98.45% | 91.04% | 94.60% |
| Validation | 274 | 2 | 25 | 59 | 99.28% | 91.64% | 95.30% |
| Held-out test | 766 | 26 | 73 | 278 | 96.72% | 91.30% | 93.93% |

| Threshold | Validation routed | Validation errors captured | Test routed | Test errors captured |
| --- | ---: | ---: | ---: | ---: |
| 0.90 | 152 / 360 | 24 / 27 | 498 / 1,143 | 87 / 99 |
| 0.80 | 96 / 360 | 16 / 27 | 320 / 1,143 | 71 / 99 |

At 0.90, **43.6%** of the test reviews routed, including **87.9%** of all test errors (63 false negatives and 24 false positives). Jev was already correct on 411 routed reviews. Among the 645 accepted reviews, 12 were wrong. A fallback improves accuracy only if it fixes more routed errors than it introduces.

All 1,864 calls succeeded. The provider reported **573,589 input tokens** and **39,144 output tokens**, with **USD 0** in extra account charges, **USD 0.02409056** in list cost and **USD 0.14454425** in included allowance. Keep the three billing measures separate. The held-out median latency of **0.172 seconds** covers one Jev call.

<!-- page -->

## Frozen data and reproduction

The October preparation selected 2,000 inputs and removed 136 repeated review texts. The remaining 1,864 reviews span 105 movies. Each movie belongs to one split. Of the retained texts, 1,857 match the public SemBench paper example on text, source ID, group and label. Seven reviews differ on each side. Use the October manifest to reproduce this evaluation. [Pinned SemBench Movies scenario](https://github.com/SemBench/SemBench/blob/c4b2bcff3a5907148f504cfb6faea4c6d3f90e8f/src/scenario/movie/README.md) · [Upstream reviews, version 4](https://www.kaggle.com/datasets/andrezaza/clapper-massive-rotten-tomatoes-movies-and-reviews/versions/4)

**Benchmark revision.** SemBench paper snapshot `paper-2025-10-01`, revision `c4b2bcff3a5907148f504cfb6faea4c6d3f90e8f`. The packaged source evidence records the October split-manifest digest, processed JSONL digest and upstream review CSV checksum, with the hash conventions for each.

**File checksums (SHA-256)**

Frozen collector manifest, `movies_frozen.csv` inside `movies_provenance.zip`

```text
4a67b6c88f3b9f5346610bfb3ce1fd097e7d94689e2de603bc1038a6db8911d0
```

Original scored export, `movies_positive.csv`

```text
e9907d064e624ebf272f9380e63a7aaaef5f44fe75fa9d4085df0e23f095ae8a
```

`movies_provenance.zip` also contains the question, source evidence and text-free crosswalk. The crosswalk includes seven paper-only rows outside the evaluation. The source join confirmed all 1,864 groups and labels. Two upstream reviews have line feeds where the archived experiment used spaces.

### If you need to rebuild the inputs

The exact October `movie-splits.json`, `movies.jsonl`, `movie-preparation-verification.json` and Kaggle v4 review ZIP must be obtained separately. For a rebuild, place the three October files under `private/october/` and the ZIP at `private/reviews-v4.zip`. Use a new output directory. Run the following command from the repository root.

```sh
python -B prepare.py --archive-dir private/october --reviews-zip private/reviews-v4.zip --out private/prepared
```

This produces `movies_frozen.csv` and the text-bearing `model_input.csv` in `private/prepared/`. For an authorized collection rerun, use `collector/run.py` with the arguments in `PART_A.md`. The order is the first 16 calibration rows, full calibration, validation and locked test. Reuse one private ledger throughout. Offline analysis requires none of these collection steps.

<!-- page -->

## What was checked and what remains

**Verified.** The scored CSV matches the original export byte for byte. Running the verification command reproduces every field in both the release results and the v2 reference JSON, including the confusion counts, both routing rules, median call latency and telemetry totals.

During release testing, offline preparation reproduced both pinned collector inputs byte for byte. An offline collector export from a temporary ledger reconstructed from the scored observations also reproduced the original CSV. Tests covered stage prerequisites, resume, interrupted requests and repeated exports. Live provider behavior, credential entry, the original Windows ledger and Windows execution were outside these checks.

| Work item | Status and next input |
| --- | --- |
| Data, client and cache | Complete for Movies. Frozen splits, label provenance, resumable collector and 1,864 real Jev observations are available. |
| Part B offline work | Ready for single-predicate routing analysis. The downstream owner handles the optimizer, simulator and final plots. |
| Strong fallback and cost comparison | Open. Use one fixed strong model, prompt and revision on the same rows. Collect all evaluation rows for a strong-only baseline. Record status, tokens, elapsed time and costs. |
| Optional joint questions | Prepared only. Cars has 32 pilot rows, eight per crash/fire label pair. A alone, B alone and A+B give 96 planned calls. Zero were executed. |
| Report, slides and delivery | Methods and verified numbers are ready. Final plots, report integration, team receipt and final course submission still need confirmation. |

**Cascade comparison.** Keep Jev decisions on accepted rows and use strong decisions on routed rows. Compare Jev-only, strong-only and the cascade on the same evaluation set. Add Jev cost on every row and strong cost on routed rows, using one price basis. A matched-quality savings claim needs observed strong outcomes. The team also needs a cheap confidence baseline fitted without test labels and a random baseline at the same routing volume.

**Joint experiment.** The optional Cars candidate was kept separate from the verified Movies artifacts. The sample was balanced by design. If collected, compare separate and joint answers on the same completed rows, report the denominator and count each shared joint call once. Flip rate and joint-versus-separate F1 remain unmeasured.

The Movies CSV is the only scored matrix. Raw reviews, credentials and local request logs are not included.
