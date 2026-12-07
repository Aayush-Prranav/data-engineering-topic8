# Scored Movies CSV

Each row is one Jev call for one review and the `movies_positive` question. The original completed export contains 1,864 rows. Read `record_id`, `query_id` and `group_id` as strings. Join by `(query_id, record_id)` and check the text and question hashes.

| Column | Meaning in the original export |
| --- | --- |
| `schema_version`, `data_kind` | Matrix version `1.0` and `frozen_real`. |
| `record_id`, `query_id` | Original review ID and question ID. |
| `split`, `group_id` | Calibration, validation or test membership, and movie ID. |
| `ground_truth` | Independent reference label. Positive is 1, negative is 0. |
| `text_sha256`, `question_sha256` | SHA-256 digests of exact UTF-8 input strings. |
| `jev_source`, `jev_model`, `jev_primitive` | `live`, `jev-1.14`, `noul`. |
| `jev_config_id`, `jev_request_key` | Hash of the request configuration and hash binding that configuration to the request body. Count each request once. |
| `jev_p_yes`, `jev_prediction` | Raw positive score in [0, 1] and binary decision at 0.50. |
| `jev_confidence`, `confidence_chosen_A` | Native confidence is blank. Chosen-answer confidence is derived as `max(p_yes, 1 - p_yes)`. |
| `jev_status`, `jev_error_code` | All scored rows are `ok`, with a blank error code. A blank prediction in an incomplete export means missing. |
| `jev_input_tokens`, `jev_output_tokens` | Token counts reported for the call. |
| `jev_latency_s` | Elapsed call time, in seconds. |
| `jev_cost_usd`, `jev_list_cost_usd`, `jev_allowance_usd` | Reported extra account charge, list value and included allowance consumed, all in USD. Each measures a different quantity. |
| `jev_billing_source` | The reported billing source, `go`. |
| `strong_status`, other `strong_*` columns | Status is `not_run`. Source, model, primitive, configuration, request, prediction, telemetry, billing and error fields are empty. |

## Alias columns

The original exporter also emits these names for a single-question matrix. Each alias repeats the measurement on the same row.

| Alias | Source |
| --- | --- |
| `gt_A`, `gt_missing_A` | `ground_truth` and its missing flag, 0. |
| `gt_B`, `gt_C`, `gt_missing_B`, `gt_missing_C` | Empty labels for the unused predicates. Both missing flags are 1. |
| `sep_A`, `p_sep_A` | `jev_prediction`, `jev_p_yes` |
| `native_confidence_sep_A`, `status_sep_A` | `jev_confidence`, `jev_status` |
| `input_tokens_sep_A`, `output_tokens_sep_A` | `jev_input_tokens`, `jev_output_tokens` |
| `lat_sep_A`, `cost_sep_A` | `jev_latency_s`, `jev_cost_usd` |
| `list_cost_sep_A`, `allowance_sep_A`, `billing_source_sep_A` | `jev_list_cost_usd`, `jev_allowance_usd`, `jev_billing_source` |
