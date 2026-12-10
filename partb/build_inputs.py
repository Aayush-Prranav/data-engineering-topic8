"""Rebuild review text for the frozen Movies records from SemBench's public Reviews file.

Joins Linus's provenance crosswalk (record_id -> Rotten Tomatoes reviewId) to SemBench's
Reviews_2000.csv and keeps only rows whose text hash matches the frozen manifest.
The output contains review text, so it is written under private/ (ignored by Git).

    python -B partb/build_inputs.py --sembench-reviews PATH/TO/SemBench/files/movie/data/sf_2000/Reviews.csv
"""
import argparse
import csv
import hashlib
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEMBENCH_SHA256 = "df231cfb189c9e169aa6afe415e4fa24533b04499179bbd61416c4c6af28ca21"
QUESTION = "Does this review express a positive opinion?"


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sembench-reviews", type=Path, required=True,
                    help="SemBench files/movie/data/sf_2000/Reviews.csv (same bytes as the paper's Reviews_2000.csv)")
    ap.add_argument("--provenance", type=Path, default=ROOT / "movies_provenance.zip")
    ap.add_argument("--out", type=Path, default=ROOT / "private" / "model_input_public.csv")
    args = ap.parse_args()

    raw = args.sembench_reviews.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SEMBENCH_SHA256:
        sys.exit("SemBench Reviews file checksum differs from the pinned paper snapshot.")
    by_review = {}
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8"), newline="")):
        by_review.setdefault(row["reviewId"], row["reviewText"])

    with zipfile.ZipFile(args.provenance) as z:
        crosswalk = list(csv.DictReader(io.StringIO(z.read("source_crosswalk.csv").decode("utf-8"), newline="")))

    out_rows, missing = [], []
    for row in crosswalk:
        if row["status"] == "paper_only":  # in SemBench but not in our frozen selection
            continue
        text = by_review.get(row["source_review_id"])
        if text is None:
            missing.append(row)
            continue
        # Two archived texts had line feeds replaced by spaces; accept either form, keep the hashed one.
        candidates = [text, text.replace("\r\n", " ").replace("\n", " ")]
        match = next((t for t in candidates if sha(t) == row["text_sha256"]), None)
        if match is None:
            sys.exit(f"Text hash mismatch for {row['record_id']}.")
        out_rows.append({"record_id": row["record_id"], "query_id": "movies_positive", "split": row["split"],
                         "group_id": row["group_id"], "text": match, "question": QUESTION})

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(out_rows[0]))
        w.writeheader()
        w.writerows(sorted(out_rows, key=lambda r: r["record_id"]))

    counts = {}
    for r in out_rows:
        counts[r["split"]] = counts.get(r["split"], 0) + 1
    print(f"Wrote {len(out_rows)} hash-verified reviews to {args.out}: {counts}")
    print(f"Not in the public SemBench file ({len(missing)}): "
          + ", ".join(f"{r['record_id']} [{r['split']}]" for r in missing))


if __name__ == "__main__":
    main()
