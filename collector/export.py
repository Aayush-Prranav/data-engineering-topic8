"""Export immutable, text-free snapshots of attempted October Jev stages."""
from collections import Counter
from contextlib import contextmanager
import csv
from decimal import Decimal
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import tempfile

import jev
import ledger
from dataset import QUERY_ID, QUESTION, MANIFEST_SHA256, FOLD_SIZES


CALL_FIELDS = ("status", "source", "model", "primitive", "config_id", "request_key", "prediction",
               "input_tokens", "output_tokens", "latency_s", "cost_usd", "list_cost_usd",
               "allowance_usd", "billing_source", "error_code")
HEAD = ("schema_version", "data_kind", "record_id", "query_id", "split", "group_id",
        "ground_truth", "text_sha256", "question_sha256", "jev_p_yes", "jev_confidence")
HEADER = list(HEAD) + [model + "_" + field for model in ("jev", "strong") for field in CALL_FIELDS]

SINGLE = {"sep_A": "jev_prediction", "p_sep_A": "jev_p_yes", "native_confidence_sep_A": "jev_confidence",
          "status_sep_A": "jev_status", "input_tokens_sep_A": "jev_input_tokens", "output_tokens_sep_A": "jev_output_tokens",
          "lat_sep_A": "jev_latency_s", "cost_sep_A": "jev_cost_usd", "list_cost_sep_A": "jev_list_cost_usd",
          "allowance_sep_A": "jev_allowance_usd", "billing_source_sep_A": "jev_billing_source"}
ALIASES = ("gt_A", "gt_missing_A", "gt_B", "gt_missing_B", "gt_C", "gt_missing_C", *SINGLE, "confidence_chosen_A")
NUMERIC = ("p_yes", "latency_s", "cost_usd", "list_cost_usd", "allowance_usd", "estimated_list_usd")
COUNTS = ("input_tokens", "output_tokens")
CODES = jev.CODES | ledger._LOCAL_CODES
FOLDS = tuple(FOLD_SIZES)


class ExportError(ValueError):
    pass


def _require(condition):
    if not condition:
        raise ExportError("Invalid local stage receipt; retained the prior export.")


def _json(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n").encode()


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _trace(receipt, row, small):
    # Rebuild identity fields locally. Only numeric telemetry and enumerated values can cross this boundary.
    _, binding = jev.descriptor(row)
    _require(all(receipt.get(k) == v for k, v in binding.items()))
    _require(receipt.get("source") == "live" and receipt.get("requested_model") == jev.MODEL)
    stage = receipt.get("collection_stage")
    _require(stage == row["split"] or (stage == "calibration_16" and row["record_id"] in small))
    status = receipt.get("status")
    _require(status in {"ok", "unknown", "error", "in_flight"})
    model = receipt.get("model")
    _require(model is None or isinstance(model, str) and re.fullmatch(r"jev-1\.14(?:\.\d{1,10})?", model))
    billing = receipt.get("billing_source")
    _require(billing in (None, "go", "go-plus", "go-teams", "free", "balance", "byok"))
    t = dict(binding, source="live", requested_model=jev.MODEL, model=model, status=status,
             collection_stage=stage, billing_source=billing, confidence=None)
    for key in ("error_code", "stop_code"):
        value = receipt.get(key)
        t[key] = value if value in CODES or value is None else "unclassified_error"
    for key in NUMERIC:
        v = receipt.get(key)
        _require(v is None or type(v) in (int, float) and math.isfinite(v) and v >= 0)
        t[key] = v
    for key in COUNTS:
        v = receipt.get(key)
        _require(v is None or type(v) is int and v >= 0)
        t[key] = v
    code = receipt.get("http_status")
    _require(code is None or type(code) is int and 100 <= code <= 599)
    t["http_status"] = code
    prediction = receipt.get("prediction")
    if status == "ok":
        _require(model is not None and type(prediction) is int and prediction in (0, 1))
        _require(t["p_yes"] is not None and t["p_yes"] <= 1 and prediction == int(t["p_yes"] >= 0.5))
        t["prediction"] = prediction
    else:
        _require(prediction is None and t["p_yes"] is None)
        t["prediction"] = None
    return t


def _sum_known(traces, field):
    values = [t[field] for t in traces if t[field] is not None]
    return {"reported_calls": len(values),
            "known_sum": float(sum((Decimal(str(v)) for v in values), Decimal(0))) if values else None}


def _matrix_bytes(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=[*HEADER, *ALIASES], lineterminator="\n")
    writer.writeheader()
    ordered = sorted(rows.values(), key=lambda row: (FOLDS.index(row["split"]), row["record_id"]))
    for row in ordered:
        p = row["jev_p_yes"]
        chosen = max(Decimal(str(p)), 1 - Decimal(str(p))) if row["jev_status"] == "ok" else ""
        aliases = {name: row[native] for name, native in SINGLE.items()}
        writer.writerow(dict(row, **aliases, gt_A=row["ground_truth"], gt_missing_A=0, gt_B="", gt_missing_B=1,
                             gt_C="", gt_missing_C=1, confidence_chosen_A=chosen))
    return stream.getvalue().encode()


def _files(dataset, receipts):
    _require(dataset.manifest_sha256 == MANIFEST_SHA256)
    attempted = {r.get("split") for r in receipts}
    _require(attempted.issubset(FOLDS))
    model_rows = {r["record_id"]: r for fold in FOLDS if fold in attempted for r in dataset.stages[fold]}
    small = {r["record_id"] for r in dataset.stages["calibration_16"]}
    traces = []
    ids = set()
    for r in receipts:
        rid = r.get("record_id")
        _require(rid in model_rows and rid not in ids)
        ids.add(rid)
        traces.append(_trace(r, model_rows[rid], small))
    traces.sort(key=lambda t: (FOLDS.index(t["split"]), t["record_id"]))
    rows = {}
    for rid in model_rows:
        row = dict.fromkeys(HEADER, "")
        row.update(dataset.manifest_by_id[rid], schema_version="1.0", data_kind="frozen_real",
                   question_sha256=jev.sha(QUESTION), jev_status="not_run", strong_status="not_run")
        rows[rid] = row
    for trace in traces:
        row = rows[trace["record_id"]]
        for field in CALL_FIELDS:
            row["jev_" + field] = trace.get(field)
        row.update(jev_model=trace["model"] or jev.MODEL, jev_p_yes=trace["p_yes"])

    csv_data = _matrix_bytes(rows)
    observations = b"".join(_json(t) for t in traces)
    folds = {}
    for fold in FOLDS:
        if fold in attempted:
            fold_rows = [r for r in rows.values() if r["split"] == fold]
            states = dict(sorted(Counter(r["jev_status"] for r in fold_rows).items()))
            folds[fold] = {"rows": len(fold_rows), "attempted": len(fold_rows) - states.get("not_run", 0),
                           "statuses": states}
    summary = {
        "schema": "october-staged-export-v1", "native_matrix_schema": "1.0", "manifest_sha256":dataset.manifest_sha256,
        "query_id": QUERY_ID, "question": QUESTION, "rows": len(rows),
        "released_folds": [f for f in FOLDS if f in attempted], "folds": folds, "attempted_records": len(traces),
        "model_revisions": sorted({t["model"] for t in traces if t["model"]}),
        "stop_codes": dict(sorted(Counter(t["stop_code"] for t in traces if t["stop_code"]).items())),
        "strong_observations": 0, "go_allowance_usd": _sum_known(traces, "allowance_usd"),
        "account_cost_usd": _sum_known(traces, "cost_usd"),
        "aliases": {"gt_A":"ground_truth", "gt_missing_A":"0; observed source label", **SINGLE,
                    "confidence_chosen_A":"Derived max(P(yes), 1-P(yes)) for the predicted label; Noul has no native confidence.",
                    "gt_missing_B":"1; no independent B label", "gt_missing_C":"1; no independent C label"},
        "files_sha256":{"movies_positive.csv":_sha(csv_data),"jev-observations.jsonl":_sha(observations)},
    }
    return {"movies_positive.csv":csv_data, "jev-observations.jsonl":observations, "run-summary.json":_json(summary)}


@contextmanager
def _export_lock(root):
    # Serialize the ledger read and LATEST update across processes. Keep the lock outside shared snapshots.
    path = root.parent / ("." + root.name + ".export.lock")
    with path.open("a+b") as handle:
        if os.name == "nt":
            import msvcrt
            if handle.seek(0, os.SEEK_END) == 0:
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield


def export_snapshot(dataset, db_path, share_root):
    """Export the local ledger to a content-addressed snapshot."""
    root = Path(share_root)
    root.mkdir(parents=True, exist_ok=True)
    with _export_lock(root):
        files = _files(dataset, ledger.read_results(db_path))
        fingerprint = _sha(_json({name:_sha(data) for name, data in files.items()}))
        target = root / fingerprint
        with tempfile.TemporaryDirectory(dir=root) as staging:
            temp = Path(staging)
            if not target.exists():
                ready = temp / "snapshot"
                ready.mkdir()
                for name, data in files.items():
                    (ready / name).write_bytes(data)
                ready.rename(target)
            else:
                if ({p.name for p in target.iterdir()} != set(files)
                        or any((target / n).read_bytes() != b for n, b in files.items())):
                    raise ExportError("Existing snapshot differs from its verified contents.")
            latest = temp / "LATEST.txt"
            latest.write_bytes((fingerprint + "\n").encode("ascii"))
            os.replace(latest, root / "LATEST.txt")
        return target
