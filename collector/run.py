"""Collect one Jev stage or export the local ledger offline."""
import argparse
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from getpass import getpass, GetPassWarning
from pathlib import Path
import sys
import warnings

import dataset
import export
import jev
import ledger


PRIOR = {"calibration": "calibration_16", "validation": "calibration", "test": "validation"}


def collect(stage, data, db):
    quote = ledger.estimate_stage(stage, db)
    if quote["stop_code"]:
        raise ledger.StageError(quote["stop_code"])
    if quote["covered_rows"] == quote["stage_rows"]:
        print(f"{stage} is already complete.")
        return
    if stage in PRIOR:
        prior = ledger.estimate_stage(PRIOR[stage], db)
        if prior["covered_rows"] != prior["stage_rows"]:
            raise ValueError(f"Finish {PRIOR[stage]} before {stage}.")
    if not all(stream.isatty() for stream in (sys.stdin, sys.stdout, sys.stderr)):
        raise ValueError("Open an interactive terminal to collect a stage.")
    if stage == "test":
        print("The validation rule routes chosen-label confidence below 0.90.")
        if input("Type LOCKED to confirm the rule is frozen before opening test: ") != "LOCKED":
            raise ValueError("Test stays closed.")

    estimate = quote["estimated_stage_allowance_usd"]
    suggested = estimate.quantize(Decimal("0.0001"), rounding=ROUND_CEILING)
    print(f"{stage}: {quote['covered_rows']}/{quote['stage_rows']} covered, up to {quote['new_rows']} new requests.")
    print(f"Included allowance used in this stage: USD {quote['existing_stage_allowance_usd']:.8f}.")
    print(f"Suggested cumulative ceiling: USD {suggested}. The final receipt can exceed its reserve.")
    choice = input("Type USE for this ceiling, enter another amount in USD, or press Enter to cancel: ").strip()
    if not choice:
        raise ValueError("Collection cancelled.")
    try:
        ceiling = suggested if choice == "USE" else Decimal(choice)
    except InvalidOperation:
        raise ValueError("Enter a positive decimal ceiling.") from None
    if not ceiling.is_finite() or ceiling <= 0:
        raise ValueError("Enter a positive decimal ceiling.")
    remaining = ceiling - quote["existing_stage_allowance_usd"]
    if remaining < quote["per_call_reserve_usd"]:
        raise ValueError("The ceiling does not cover the next request reserve.")

    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        key = getpass("OpenCode Go key (hidden): ")
    meters = jev.quota_check(key)
    print("Go usage: " + ", ".join(f"{name} {meter['percent']}%" for name, meter in meters.items()))
    if input("Check Extra Usage in the Go console. Type OFF to confirm and start this stage: ") != "OFF":
        raise ValueError("Extra Usage OFF must be confirmed.")
    db.parent.mkdir(parents=True, exist_ok=True)
    def progress(done, total):
        if done % 10 == 0 or done == total:
            print(f"Covered {done}/{total}.")

    ledger.run_stage(stage, data, key, db, extra_usage_verified_off=True,
                     allowance_ceiling_usd=ceiling, on_progress=progress)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path, help="private frozen movies_frozen.csv")
    parser.add_argument("--input", required=True, type=Path, help="private model_input.csv or October movies.jsonl")
    parser.add_argument("--ledger", required=True, type=Path, help="reuse the same private attempts.sqlite for all stages")
    parser.add_argument("--out", required=True, type=Path, help="private snapshot directory")
    parser.add_argument("--stage", choices=list(ledger.SIZES), help="select a live stage; omit for offline export")
    args = parser.parse_args()
    try:
        data = dataset.load_dataset(args.input, args.manifest)
        if args.stage:
            try:
                collect(args.stage, data, args.ledger)
            finally:
                if args.ledger.is_file():
                    print("Snapshot:", export.export_snapshot(data, args.ledger, args.out))
        else:
            if not args.ledger.is_file():
                raise ValueError("Offline export requires an existing collection ledger.")
            print("Snapshot:", export.export_snapshot(data, args.ledger, args.out))
    except (ValueError, OSError, jev.ProviderError, ledger.StageError, GetPassWarning) as error:
        parser.exit(1, f"{error}\n")
    except (KeyboardInterrupt, EOFError):
        parser.exit(1, "Collection cancelled. Reuse the same ledger to resume.\n")


if __name__ == "__main__":
    main()
