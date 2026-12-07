"""Bounded, resumable Jev Noul collection for the four frozen October Movies stages."""
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import secrets
import sqlite3

import jev
from dataset import FOLD_SIZES

SIZES = {"calibration_16": 16, **FOLD_SIZES}
OCTOBER_SCOPE_SHA256 = "0e60ffd07d76b02950b5c30a7ddda7cef819bedb1800ccaf48fe46207164ccd5"
GLOBAL_ATTEMPT_CAP = 1864
# Aggregate observed allowance across the four development receipts. Individual amounts were unavailable.
PILOT_MEAN_USD = Decimal("0.00031978") / 4
ZERO = Decimal(0)
VERSION = "october-noul-stages-v1"
_LOCAL_CODES = {"budget_unverified", "stage_budget_limit", "stage_budget_exceeded",
                "allowance_unreported", "ledger_mismatch", "attempt_cap",
                "outcome_unknown", "model_revision_changed"}


class StageError(Exception):
    def __init__(self, code):
        self.code = code if code in _LOCAL_CODES or code in jev.CODES else "ledger_unavailable"
        super().__init__(self.code)


def _amount(value):
    try:
        if isinstance(value, bool) or value is None:
            raise ValueError
        d = Decimal(str(value))
        if not d.is_finite() or d < 0:
            raise ValueError
        return d
    except (InvalidOperation, TypeError, ValueError):
        raise StageError("budget_unverified") from None


def _init(db):
    db.execute("PRAGMA synchronous=FULL")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS stage_meta(
            id INTEGER PRIMARY KEY CHECK(id=1), version TEXT NOT NULL, scope TEXT NOT NULL, nonce TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS stage_attempt(
            record_id TEXT PRIMARY KEY, request_key TEXT NOT NULL UNIQUE, split TEXT NOT NULL,
            small INTEGER NOT NULL, meta TEXT NOT NULL, chosen_stage TEXT NOT NULL,
            ceiling TEXT NOT NULL, reserve TEXT NOT NULL, started TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS stage_result(
            request_key TEXT PRIMARY KEY, result TEXT NOT NULL, allowance TEXT, stop_code TEXT, revision TEXT);
    """)
    db.execute("INSERT OR IGNORE INTO stage_meta VALUES(1,?,?,?)",
               (VERSION, OCTOBER_SCOPE_SHA256, secrets.token_hex(16)))
    _identity(db)


def _identity(db):
    row = db.execute("SELECT version,scope,nonce FROM stage_meta WHERE id=1").fetchone()
    if row is None or row[:2] != (VERSION, OCTOBER_SCOPE_SHA256):
        raise StageError("ledger_mismatch")
    return row[2]


def _history(db):
    return db.execute("""
        SELECT a.record_id,a.split,a.small,r.allowance,r.result IS NULL,r.stop_code,r.revision
        FROM stage_attempt a LEFT JOIN stage_result r USING(request_key) ORDER BY a.rowid
    """).fetchall()


def _stats(stage, history):
    spent_stage = maximum = ZERO
    attempts = ok = 0
    stop = revision = None
    for _, split, small, allowance, pending, stop_code, model in history:
        selected = bool(small) if stage == "calibration_16" else split == stage
        if allowance is not None:
            amount = _amount(allowance)
            maximum = max(maximum, amount)
            if selected:
                spent_stage += amount
        if selected:
            attempts += 1
            ok += int(not pending and not stop_code)
        stop = stop or ("outcome_unknown" if pending else stop_code)
        if model is not None:
            revision = revision or model
            if revision != model:
                stop = stop or "model_revision_changed"
    return attempts, ok, spent_stage, max(PILOT_MEAN_USD, maximum) * 2, stop, revision


def _quote(stage, history):
    attempted, ok, spent, reserve, stop, _ = _stats(stage, history)
    n = SIZES[stage] - attempted
    return dict(stage_rows=SIZES[stage], covered_rows=ok, new_rows=n,
                existing_stage_allowance_usd=spent, per_call_reserve_usd=reserve,
                estimated_stage_allowance_usd=spent + n * reserve, stop_code=stop)


def _open_ro(path):
    return sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=15)


def estimate_stage(stage, db_path):
    if not Path(db_path).exists():
        return _quote(stage, [])
    try:
        db = _open_ro(db_path)
        try:
            _identity(db)
            return _quote(stage, _history(db))
        finally:
            db.close()
    except (sqlite3.Error, OSError):
        raise StageError("ledger_unavailable") from None


def _receipt(row, nonce):
    meta, stage, started, reserve, ceiling, result = row
    r = jev.receipt(json.loads(meta), result)
    return {**r, "ledger_nonce": nonce, "collection_stage": stage, "started_at": started,
            "reserved_allowance_usd": float(reserve), "stage_ceiling_usd": float(ceiling)}


_SELECT = """
    SELECT a.meta,a.chosen_stage,a.started,a.reserve,a.ceiling,r.result
    FROM stage_attempt a LEFT JOIN stage_result r USING(request_key)
"""


def read_results(db_path):
    if not Path(db_path).is_file():
        return []
    try:
        db = _open_ro(db_path)
        try:
            nonce = _identity(db)
            return [_receipt(r, nonce) for r in db.execute(_SELECT + " ORDER BY a.record_id")]
        finally:
            db.close()
    except (sqlite3.Error, ValueError, OSError):
        raise StageError("ledger_unavailable") from None


def _reserve(db, stage, meta, small, ceiling, nonce):
    # All launches contend on this one transaction. One globally pending attempt blocks new POSTs.
    db.execute("BEGIN IMMEDIATE")
    try:
        h = _history(db)
        attempted, _, spent, reserve, stop, revision = _stats(stage, h)
        found = db.execute(_SELECT + " WHERE a.record_id=?", (meta["record_id"],)).fetchone()
        if found:
            receipt = _receipt(found, nonce)
            if receipt["request_key"] != meta["request_key"]:
                raise StageError("ledger_mismatch")
            db.commit()
            return receipt, None, None
        if stop:
            raise StageError(stop)
        if len(h) >= GLOBAL_ATTEMPT_CAP or attempted >= SIZES[stage]:
            raise StageError("attempt_cap")
        if spent + reserve > ceiling:
            raise StageError("stage_budget_limit")
        db.execute("INSERT INTO stage_attempt VALUES(?,?,?,?,?,?,?,?,?)",
                   (meta["record_id"], meta["request_key"], meta["split"], int(small), jev.canonical(meta),
                    stage, str(ceiling), str(reserve), jev.utc()))
        db.commit()
        return None, spent, revision
    except BaseException:
        db.rollback()
        raise


def stage_rows(stage, dataset):
    if stage not in SIZES:
        raise ValueError("Unknown stage.")
    rows = [row for fold in FOLD_SIZES for row in dataset.stages[fold]]
    members = [(r["record_id"], r["query_id"], r["split"], jev.sha(r["text"]),
                jev.sha(r["question"]), jev.sha(r["group_id"])) for r in rows]
    if jev.sha(jev.canonical(sorted(members))) != OCTOBER_SCOPE_SHA256:
        raise ValueError("Dataset differs from the frozen October scope.")
    rows.sort(key=lambda r: r["record_id"])
    small = [r for r in rows if r["split"] == "calibration"][:SIZES["calibration_16"]]
    selected = small if stage == "calibration_16" else [r for r in rows if r["split"] == stage]
    return selected, {r["record_id"] for r in small}


def run_stage(stage, dataset, key, db_path, *, extra_usage_verified_off, allowance_ceiling_usd,
              transport=None, on_progress=None):
    rows, small_ids = stage_rows(stage, dataset)
    if extra_usage_verified_off is not True:
        raise StageError("extra_usage_unverified")
    ceiling = _amount(allowance_ceiling_usd)
    if not ceiling:
        raise StageError("budget_unverified")
    try:
        jev.check_key(key)
        db = sqlite3.connect(db_path, timeout=15, isolation_level=None)
        try:
            _init(db)
            nonce = _identity(db)
            receipts = []
            for row in rows:
                body, meta = jev.descriptor(row)
                existing = db.execute(_SELECT + " WHERE a.record_id=?", (meta["record_id"],)).fetchone()
                if existing:
                    receipt = _receipt(existing, nonce)
                    if receipt["request_key"] != meta["request_key"]:
                        raise StageError("ledger_mismatch")
                else:
                    # Stop blocked cached runs without another GET, then recheck under the reservation lock.
                    _, _, spent, reserve, stop, _ = _stats(stage, _history(db))
                    if stop:
                        raise StageError(stop)
                    if spent + reserve > ceiling:
                        raise StageError("stage_budget_limit")
                    jev.quota_check(key, transport)
                    receipt, spent, revision = _reserve(db, stage, meta, meta["record_id"] in small_ids, ceiling, nonce)
                    if receipt is None:
                        result = jev.collect(body, meta, key, transport)
                        allowance = result.get("allowance_usd")
                        if not result["stop_code"]:
                            if allowance is None:
                                result["stop_code"] = "allowance_unreported"
                            elif spent + _amount(allowance) > ceiling:
                                result["stop_code"] = "stage_budget_exceeded"
                            elif revision and revision != result.get("model"):
                                result["stop_code"] = "model_revision_changed"
                        db.execute("INSERT INTO stage_result VALUES(?,?,?,?,?)",
                                   (meta["request_key"], jev.canonical(result),
                                    None if allowance is None else str(_amount(allowance)),
                                    result["stop_code"], result.get("model")))
                        saved = db.execute(_SELECT + " WHERE a.record_id=?", (meta["record_id"],)).fetchone()
                        receipt = _receipt(saved, nonce)
                receipts.append(receipt)
                if receipt.get("stop_code"):
                    raise StageError(receipt["stop_code"])
                if on_progress:
                    on_progress(len(receipts), len(rows))
            return receipts
        finally:
            db.close()
    except jev.ProviderError as error:
        raise StageError(error.code) from None
    except (sqlite3.Error, OSError):
        raise StageError("ledger_unavailable") from None
