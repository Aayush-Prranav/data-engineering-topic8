"""Rebuild the two private collector inputs from the frozen Movies archive."""

import argparse
import csv
import hashlib
import io
import json
import re
import tempfile
import unicodedata
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from collector.dataset import (
    MANIFEST_FIELDS,
    MANIFEST_SHA256,
    MODEL_FIELDS,
    MODEL_INPUT_SHA256,
    PROCESSED_SHA256,
    QUERY_ID,
    QUESTION,
)

REVIEW_FILE = "rotten_tomatoes_movie_reviews.csv"
REVIEW_BYTES = 410_691_413
REVIEW_SHA = "fce65e53761e807276a16a2f1409da13148450036518323b2b37202142cb322f"
ARCHIVE_SHA = "0563c53a3610aa4d2d670d0514e4c4cf46134799f346714e4d4e7eecc57cf950"
CHECK_SHA = "2cd13ff129e28e9d0e7d8caf668a20c5e0fefd8374325374467893860bbc9f62"
FOLDS = {"calibration": (361, 279, 23), "validation": (360, 299, 23), "test": (1143, 839, 59)}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical_sha(value):
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())


def read_archive(folder):
    manifest = json.loads((folder / "movie-splits.json").read_bytes())
    verified = json.loads((folder / "movie-preparation-verification.json").read_bytes())
    raw = (folder / "movies.jsonl").read_bytes().replace(b"\r\n", b"\n")
    check(canonical_sha(verified) == CHECK_SHA, "Unexpected preparation receipt")
    embedded = manifest.pop("sha256")
    check(canonical_sha(manifest) == ARCHIVE_SHA == embedded == verified["manifest_sha256"],
          "Split manifest checksum mismatch")
    check(sha(raw) == PROCESSED_SHA256 == verified["processed_sha256"], "Processed records checksum mismatch")
    check(manifest["predicates"][QUERY_ID]["predicate"] == QUESTION, "Predicate mismatch")
    check(manifest["source"]["source_files"][REVIEW_FILE]["sha256"] == REVIEW_SHA, "Source pin mismatch")
    return manifest, [json.loads(line) for line in raw.splitlines()]


def check_records(manifest, rows):
    reference = {row["id"]: row for row in manifest["records"]}
    by_id, by_source, group_split = {}, {}, {}
    normalized_texts, earlier_grams = set(), []
    index = defaultdict(list)
    counts, positives = Counter(), Counter()
    for row in rows:
        rid, sid, group, split = (row[key] for key in ("id", "source_id", "group", "split"))
        check(rid not in by_id and sid not in by_source, "Duplicate record or source ID")
        check(row["dataset"] == "movies" and split in FOLDS, "Unexpected dataset or split")
        labels = row["labels"]
        check(labels.keys() == {QUERY_ID} and type(labels[QUERY_ID]) is bool, "Invalid sentiment label")
        ref = reference[rid]
        check((ref["group"], ref["split"], ref["text_sha256"], ref["labels_sha256"]) ==
              (group, split, sha(row["text"].encode()), canonical_sha(labels)), "Manifest record mismatch")
        check(group_split.setdefault(group, split) == split, "Movie group occurs in multiple splits")
        normalized = " ".join(unicodedata.normalize("NFKC", row["text"]).casefold().split())
        check(normalized not in normalized_texts, "Duplicate normalized text")
        normalized_texts.add(normalized)
        words = re.findall(r"\w+", normalized)
        grams = set(zip(words, words[1:], words[2:])) if len(words) >= 3 else {tuple(words)}
        candidates = {i for gram in grams for i in index[gram]}
        for i in candidates:
            other, other_split = earlier_grams[i]
            if split != other_split:
                check(len(grams & other) / len(grams | other) < 0.85, "Near-duplicate texts cross splits")
        for gram in grams:
            index[gram].append(len(earlier_grams))
        earlier_grams.append((grams, split))
        by_id[rid] = row
        by_source[sid] = row
        counts[split] += 1
        positives[split] += labels[QUERY_ID]
    check(by_id.keys() == reference.keys(), "Incomplete record coverage")
    groups = Counter(group_split.values())
    for split, expected in FOLDS.items():
        check((counts[split], positives[split], groups[split]) == expected, "Partition counts changed")
    return by_source


def check_source(path, by_source):
    matches = {}
    with zipfile.ZipFile(path) as archive:
        member = archive.getinfo(REVIEW_FILE)
        check(member.file_size == REVIEW_BYTES, "Unexpected review CSV size")
        with archive.open(member) as stream:
            check(hashlib.file_digest(stream, "sha256").hexdigest() == REVIEW_SHA, "Review CSV checksum mismatch")
        with archive.open(member) as stream, io.TextIOWrapper(stream, encoding="utf-8-sig", newline="") as text:
            for item in csv.DictReader(text):
                sid = item["reviewId"]
                if sid not in by_source:
                    continue
                row = by_source[sid]
                expected = "POSITIVE" if row["labels"][QUERY_ID] else "NEGATIVE"
                check(item["id"] == row["group"] and item["scoreSentiment"] == expected, "Upstream group or label mismatch")
                raw = item["reviewText"]
                exact = raw == row["text"]
                check(exact or raw.replace("\n", " ") == row["text"], "Upstream review text mismatch")
                match = (sha(raw.encode()), exact)
                check(matches.setdefault(sid, match) == match, "Conflicting upstream source ID")
    check(matches.keys() == by_source.keys(), "Incomplete source join")
    check(sum(exact for _, exact in matches.values()) == 1862, "Unexpected number of exact text matches")


def write_outputs(rows, out):
    out.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "prepared"
        stage.mkdir(mode=0o700)
        frozen = stage / "movies_frozen.csv"
        inputs = stage / "model_input.csv"
        with frozen.open("x", encoding="utf-8", newline="") as f, inputs.open("x", encoding="utf-8", newline="") as m:
            manifest = csv.writer(f, lineterminator="\n")
            model = csv.writer(m, lineterminator="\n")
            manifest.writerow(MANIFEST_FIELDS)
            model.writerow(MODEL_FIELDS)
            for row in sorted(rows, key=lambda item: item["id"]):
                keys = (row["id"], QUERY_ID, row["split"], row["group"])
                manifest.writerow((*keys, int(row["labels"][QUERY_ID]), sha(row["text"].encode())))
                model.writerow((*keys, row["text"], QUESTION))
        for path, expected in ((frozen, MANIFEST_SHA256), (inputs, MODEL_INPUT_SHA256)):
            path.chmod(0o600)
            check(sha(path.read_bytes()) == expected, f"Checksum mismatch for {path.name}")
        stage.rename(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-dir", required=True, type=Path, help="Private directory with the three October files")
    parser.add_argument("--reviews-zip", required=True, type=Path, help="Kaggle v4 ZIP containing the reviews CSV")
    parser.add_argument("--out", required=True, type=Path, help="New private output directory")
    args = parser.parse_args()
    try:
        check(not args.out.exists(), "Choose a new output directory")
        manifest, rows = read_archive(args.archive_dir)
        check_source(args.reviews_zip, check_records(manifest, rows))
        write_outputs(rows, args.out)
    except (ValueError, OSError, KeyError, csv.Error, zipfile.BadZipFile) as exc:
        parser.exit(2, f"Preparation failed: {exc}\n")
    print(f"Verified {len(rows):,} October reviews. Wrote movies_frozen.csv and model_input.csv.")


if __name__ == "__main__":
    main()
