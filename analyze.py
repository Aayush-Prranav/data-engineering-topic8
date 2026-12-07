"""Score a completed Jev Movies export on the frozen splits."""
import argparse
import csv
import hashlib
import io
import json
import math
import re
import statistics
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

from collector.dataset import FOLD_SIZES, MANIFEST_FIELDS, MANIFEST_SHA256, QUESTION

RESULTS = Path(__file__).with_name("results.json")
THRESHOLDS = (Decimal("0.90"), Decimal("0.80"))
TELEMETRY = ("jev_input_tokens", "jev_output_tokens", "jev_cost_usd", "jev_list_cost_usd", "jev_allowance_usd")


def check_manifest(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, MANIFEST_FIELDS, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(sorted(rows, key=lambda row: row["record_id"]))
    if hashlib.sha256(stream.getvalue().encode()).hexdigest() != MANIFEST_SHA256:
        raise ValueError("The rows, labels or split assignments differ from the frozen Movies manifest.")


def check_observations(rows):
    question_hash = hashlib.sha256(QUESTION.encode()).hexdigest()
    versions = {(row["jev_config_id"], row["jev_model"]) for row in rows}
    if len(versions) != 1:
        raise ValueError("Expected one Jev configuration and model revision.")
    config, model = versions.pop()
    if not re.fullmatch(r"[0-9a-f]{64}", config) or not re.fullmatch(r"jev-1\.14(?:\.\d+)?", model):
        raise ValueError("Invalid Jev configuration or model revision.")
    request_keys = set()
    for row in rows:
        if (row["jev_status"] != "ok" or row["jev_source"] != "live" or row["data_kind"] != "frozen_real"
                or row["jev_primitive"] != "noul" or row["question_sha256"] != question_hash):
            raise ValueError("A completed, single-question Noul export is required.")
        key = row["jev_request_key"]
        if not re.fullmatch(r"[0-9a-f]{64}", key) or key in request_keys:
            raise ValueError("Missing or repeated Jev request key.")
        request_keys.add(key)
        seconds = float(row["jev_latency_s"])
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Invalid Jev latency.")
        score = Decimal(row["jev_p_yes"])
        decision = str(int(score >= Decimal("0.50")))
        if (not 0 <= score <= 1 or row["jev_prediction"] != decision or row["sep_A"] != decision
                or Decimal(row["p_sep_A"]) != score or row["gt_A"] != row["ground_truth"]
                or row["gt_missing_A"] != "0" or row["strong_status"] != "not_run"):
            raise ValueError("Invalid label, prediction, alias or comparator status.")
        if Decimal(row["confidence_chosen_A"]) != max(score, 1 - score):
            raise ValueError("Stored confidence differs from the chosen-answer score.")


def score_fold(rows):
    counts = Counter((row["ground_truth"], row["jev_prediction"]) for row in rows)
    tp, fp, fn, tn = (counts[key] for key in (("1", "1"), ("0", "1"), ("1", "0"), ("0", "0")))
    routing = {}
    for threshold in THRESHOLDS:
        routed = [row for row in rows if Decimal(row["confidence_chosen_A"]) < threshold]
        errors = sum(row["ground_truth"] != row["jev_prediction"] for row in routed)
        routing[str(threshold)] = {
            "routed": len(routed), "routed_errors": errors,
            "accepted": len(rows) - len(routed), "accepted_errors": fp + fn - errors,
        }
    return {
        "n": len(rows), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn), "f1": 2 * tp / (2 * tp + fp + fn),
        "median_call_seconds": statistics.median(float(row["jev_latency_s"]) for row in rows),
        "routing": routing,
    }


def summarize(data, digest):
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True))
    check_manifest(rows)
    check_observations(rows)
    totals = {}
    for name in TELEMETRY:
        values = [Decimal(row[name]) for row in rows if row[name] != ""]
        if any(not value.is_finite() or value < 0 for value in values):
            raise ValueError(f"Invalid value in {name}.")
        totals[name] = str(sum(values)) if len(values) == len(rows) else None
    return {
        "csv_sha256": digest,
        "folds": {split: score_fold([row for row in rows if row["split"] == split]) for split in FOLD_SIZES},
        "telemetry_totals": totals,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="private movies_positive.csv from the collector")
    parser.add_argument("--verify", action="store_true", help="require the original export and match results.json")
    args = parser.parse_args()
    try:
        data = args.csv.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if args.verify:
            expected = json.loads(RESULTS.read_text(encoding="utf-8"))
            if digest != expected["csv_sha256"]:
                raise ValueError("CSV checksum differs from the original export. Use the original file bytes.")
        report = summarize(data, digest)
        if args.verify and report != expected:
            raise ValueError("Recomputed metrics differ from results.json.")
    except (OSError, KeyError, TypeError, ValueError, InvalidOperation, csv.Error) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
