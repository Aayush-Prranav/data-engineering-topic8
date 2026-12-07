"""Load the frozen review texts and validate their split, label and question."""
import csv
from dataclasses import dataclass
import hashlib
import io
import json
from pathlib import Path, PureWindowsPath


MANIFEST_SHA256 = "4a67b6c88f3b9f5346610bfb3ce1fd097e7d94689e2de603bc1038a6db8911d0"
PROCESSED_SHA256 = "6db99f444a1c4221a75c8489f10e57ba064881d7a8931f50cd8d44f52a9f7fd3"
MODEL_INPUT_SHA256 = "98275e2527044003f91576544fa154fe4face06d655c43e2de72a3d99f6cf555"
QUERY_ID = "movies_positive"
QUESTION = "Does this review express a positive opinion?"
MANIFEST_FIELDS = ("record_id", "query_id", "split", "group_id", "ground_truth", "text_sha256")
MODEL_FIELDS = ("record_id", "query_id", "split", "group_id", "text", "question")
FOLD_SIZES = {"calibration": 361, "validation": 360, "test": 1143}
MAX_FILE_BYTES = 1_048_576


class StageDataError(ValueError):
    pass


@dataclass(frozen=True, repr=False)
class StageDataset:
    stages: dict
    manifest_by_id: dict
    manifest_sha256: str


def _local_path(value):
    # Never treat a URL, Windows UNC share, or device path as a local input.
    if "://" in str(value) or PureWindowsPath(value).drive.startswith("\\\\"):
        raise StageDataError("Choose a local dataset file.")
    return Path(value)


def _read_pinned(path, expected):
    try:
        with _local_path(path).open("rb") as stream:
            data = stream.read(MAX_FILE_BYTES + 1)
    except OSError:
        raise StageDataError("Unable to read the selected local dataset file.") from None
    if len(data) > MAX_FILE_BYTES:
        raise StageDataError("Selected file exceeds the frozen dataset size limit.")
    # Windows archives use CRLF. The source checksum is defined on LF record delimiters.
    data = data.replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != expected:
        raise StageDataError("Checksum differs from the pinned October data file.")
    return data


def _read_csv(blob, expected_fields):
    reader = csv.DictReader(io.StringIO(blob.decode("utf-8"), newline=""), strict=True)
    if tuple(reader.fieldnames or ()) != expected_fields:
        raise StageDataError("Unexpected CSV header.")
    return reader


def load_manifest(manifest_path):
    """Return verified text-free reference fields keyed by original record ID."""
    raw = _read_pinned(manifest_path, MANIFEST_SHA256)
    by_id = {}
    for row in _read_csv(raw, MANIFEST_FIELDS):
        rid = row["record_id"]
        if rid in by_id or row["query_id"] != QUERY_ID or row["ground_truth"] not in ("0", "1"):
            raise StageDataError("Invalid record in the frozen manifest.")
        row["ground_truth"] = int(row["ground_truth"])
        by_id[rid] = row
    return by_id


def _archive_inputs(raw, truth):
    for line in raw.splitlines():
        row = json.loads(line)
        expected = truth.get(row["id"])
        labels = row["labels"]
        if (expected is None or row["dataset"] != "movies" or set(labels) != {QUERY_ID}
                or type(labels[QUERY_ID]) is not bool or int(labels[QUERY_ID]) != expected["ground_truth"]):
            raise StageDataError("Archived record, dataset, or label differs from the frozen manifest.")
        yield {"record_id": row["id"], "query_id": QUERY_ID, "split": row["split"],
               "group_id": row["group"], "text": row["text"], "question": QUESTION}


def _verified_stages(inputs, truth):
    model_by_id = {}
    for row in inputs:
        rid = row["record_id"]
        expected = truth.get(rid)
        if (rid in model_by_id or expected is None or row["query_id"] != QUERY_ID
                or row["question"] != QUESTION or row["split"] != expected["split"]
                or row["group_id"] != expected["group_id"]
                or hashlib.sha256(row["text"].encode("utf-8")).hexdigest() != expected["text_sha256"]):
            raise StageDataError("Missing, duplicate, or mismatched October input record.")
        model_by_id[rid] = row
    if model_by_id.keys() != truth.keys():
        raise StageDataError("The input file does not cover the entire frozen manifest.")
    folds = {split: [] for split in FOLD_SIZES}
    for rid in sorted(model_by_id):
        row = model_by_id[rid]
        folds[row["split"]].append(row)
    if {split: len(rows) for split, rows in folds.items()} != FOLD_SIZES:
        raise StageDataError("October partition sizes differ from the frozen reference.")
    stages = {"calibration_16": tuple(folds["calibration"][:16])}
    stages.update({split: tuple(rows) for split, rows in folds.items()})
    return stages


def load_dataset(source_path, manifest_path):
    """Load all four ordered stages. Only the six fields in MODEL_FIELDS enter model records."""
    path = _local_path(source_path)
    truth = load_manifest(manifest_path)
    if path.suffix.lower() == ".jsonl":
        raw = _read_pinned(path, PROCESSED_SHA256)
        inputs = _archive_inputs(raw, truth)
    elif path.suffix.lower() == ".csv":
        raw = _read_pinned(path, MODEL_INPUT_SHA256)
        inputs = _read_csv(raw, MODEL_FIELDS)
    else:
        raise StageDataError("Choose the October processed JSONL or verified v2 model-input CSV.")
    return StageDataset(_verified_stages(inputs, truth), truth, MANIFEST_SHA256)
