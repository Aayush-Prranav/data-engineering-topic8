# Part B: stronger-model fallback and router comparison

NYU Data Engineering · Group 2 · Topic 8, Direction 1 · Part B

Part A routes a movie review to a stronger model when Jev's confidence in its own answer falls below a threshold. Part B runs those stronger models, builds the cascade, and compares routers.

Every review gets one stronger-model answer. The cascade then keeps Jev's answer when its confidence is at least the threshold, and uses the stronger model's answer otherwise. Each table compares Jev alone, the stronger model alone, and the cascade on the same test reviews.

## Results at a glance

The stronger model was chosen on validation: Claude Sonnet 5.5, asked about the critic's overall Fresh verdict. These are its results on the 1,133 test reviews that every model answered:

| System | Accuracy | F1 | Stronger-model calls | Cost (USD) |
| --- | ---: | ---: | ---: | ---: |
| Jev alone | 91.35% | 93.93 | 0 | 0.015 |
| Sonnet 5.5 alone | 93.73% | 95.65 | 1,133 (100%) | 0.768 |
| Cascade, confidence < 0.90 | 93.47% | 95.45 | 490 (43%) | 0.449 |
| Cascade, confidence < 0.80 | 93.12% | 95.19 | 312 (28%) | 0.331 |

A paired bootstrap shows the cascade at 0.90 beats Jev alone by +1.52 F1, with a 95% interval of +0.53 to +2.58.

DeepSeek V4 Flash, Claude Haiku 4.5, and Sonnet 5.5 asked the original question all score 94.3–94.6 F1. None differs significantly from Jev alone. Their cascades still agree with their own stronger model on 99.2–100% of test reviews while routing only 28–43% of them.

See [out/compare/compare.md](out/compare/compare.md) for the full comparison, and one folder per model under `out/` for the details.

## Slide charts

`partb/out/slides/` has five 16:9 charts for the presentation:

1. Quality and cost
2. The routing curve
3. Each fallback model alone
4. Jev's error rate by confidence
5. What each fallback fixes and breaks

Rebuild them with `python -B partb/make_slide_charts.py`.

## Reproduce the tables offline

You need Python 3.10 or later, plus `numpy`, `pandas` and `matplotlib`. Run every command from the repository root. None of these commands makes an API call.

```sh
python -B partb/compare_models.py partb/data/strong_deepseek-v4-flash.csv partb/data/strong_claude-haiku-4-5.csv partb/data/strong_claude-sonnet-5-5.csv partb/data/strong_claude-sonnet-5-5_verdict.csv
python -B partb/analyze_b.py --strong partb/data/strong_claude-sonnet-5-5_verdict.csv
python -B partb/analyze_b.py --oracle
```

`partb/data/` holds each stronger model's answers. The files contain no review text. They hold IDs, predictions, token counts, latency and cost.

## Rerun the stronger models

### 1. Rebuild the review text

`movies_positive.csv` contains no review text. Rebuild it from SemBench's public Movies file. The script keeps only reviews whose SHA-256 matches the frozen manifest. It recovers 1,857 of the 1,864 reviews: 1,140 of 1,143 test, 359 of 360 validation, and 358 of 361 calibration.

```sh
git clone --depth 1 https://github.com/SemBench/SemBench.git ../SemBench
python -B partb/build_inputs.py --sembench-reviews ../SemBench/files/movie/data/sf_2000/Reviews.csv
```

This writes `private/model_input_public.csv`, which Git ignores.

### 2. Collect answers

The script asks for the API key at a hidden prompt. It is resumable: rerun the same command and it skips finished reviews. Pass the provider's current prices in USD per million tokens.

```sh
python -B partb/strong.py --provider openai-compatible --base-url https://api.deepseek.com --model deepseek-v4-flash --price-in 0.14 --price-out 0.28 --max-tokens 1024
python -B partb/strong.py --provider anthropic --model claude-haiku-4-5 --price-in 1 --price-out 5
python -B partb/strong.py --provider anthropic --model claude-sonnet-5-5 --price-in 2 --price-out 10 --prompts snippet,verdict --no-temperature --max-tokens 400 --reuse-max-tokens 16
```

On Windows, `partb/run_deepseek.bat`, `run_claude.bat` and `run_sonnet.bat` run these steps together with the analysis.

- **Prompts.** `snippet` asks Jev's question: "Does this review express a positive opinion?" `verdict` asks whether the critic gave the film an overall positive (Fresh) rating, which is what the reference label records.
- **Cut-off answers.** The Sonnet runs first used a 16-token answer limit. Sonnet sometimes explains before it answers, so some answers were cut off. Those reviews were asked again with a 400-token limit; `--reuse-max-tokens 16` keeps the answers that had already succeeded.
- **Missing reviews.** Three test reviews are not in SemBench's public text. A few others got no readable answer. Each table counts only the reviews that every system in it answered.

## Method notes

- **Locked rules.** Part A fixed the routing rules (`confidence < 0.90` and `< 0.80`) on validation before any test evaluation.
- **Model and prompt choice.** These are chosen by validation scores, which come first in `compare.md`. Test is scored once.
- **Matched quality.** `analyze_b.py` chooses on validation the threshold that routes the fewest reviews while keeping F1 close to the stronger model's. Here validation cannot separate Jev from the stronger models, since they differ by about one error, so this selection is unreliable. The hindsight table lists the fewest test calls each ordering needs, as description only.
- **Router comparison.** Routing by raw Jev confidence is compared with Platt scaling fitted on the calibration split, a two-sided threshold on `p_yes`, and random routing with the same number of calls.
- **Agreement.** Agreement with each stronger model is reported apart from correctness against `ground_truth`.
- **Follow-up analysis.** The section labelled "Follow-up" in `compare.md` was added after seeing test results. It moves Jev's yes/no cutoff, chosen on calibration and validation only. Treat it as exploratory.
- **Label audit.** 36 test reviews are wrong for every model. Many of them read as negative but are labelled Fresh, because the label is the critic's overall verdict rather than the tone of the excerpt.
