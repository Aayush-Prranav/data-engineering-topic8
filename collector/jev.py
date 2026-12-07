"""Send Noul requests and read the provider's answer and usage fields."""
from datetime import datetime, timezone
import hashlib
from http.client import HTTPException, HTTPSConnection
import json
import math
import re
import ssl
import time
from urllib.error import HTTPError


ENDPOINT = "https://opencode.ai/inference/go/systemone/v1/systemone"
USAGE_ENDPOINT = "https://opencode.ai/inference/go/v1/usage"
MODEL = "jev-1.14"
PROTOCOL = "movies-part-a-jev-v1"
MAX_BODY_BYTES = 16_384
PRICE_DATE = "2026-12-05"
INPUT_USD_PER_MILLION = 0.042
RESULT_FIELDS = (
    "model", "prediction", "p_yes", "p_no", "confidence", "input_tokens",
    "output_tokens", "latency_s", "cost_usd", "list_cost_usd", "allowance_usd",
    "billing_source", "estimated_list_usd", "response_sha256", "http_status",
    "error_code",
)

HOST = "opencode.ai"
ROUTES = {
    ("GET", USAGE_ENDPOINT): "/inference/go/v1/usage",
    ("POST", ENDPOINT): "/inference/go/systemone/v1/systemone",
}
CODES = frozenset({
    "key_missing", "invalid_key", "unauthorized", "not_entitled", "quota_exhausted",
    "quota_unverified", "extra_usage_unverified", "endpoint_rejected", "network_error",
    "provider_http_error", "provider_error_unknown", "invalid_response", "billing_unverified",
    "paid_billing", "telemetry_missing", "input_mismatch", "attempt_cap", "outcome_unknown",
    "ledger_unavailable",
})


class ProviderError(Exception):
    def __init__(self, code, http_status=None):
        self.http_status = http_status if type(http_status) is int and 100 <= http_status <= 599 else None
        self.code = code if code in CODES else "invalid_response"
        super().__init__(self.code)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def descriptor(row):
    for name in ("record_id", "query_id", "split", "text", "question"):
        if not isinstance(row.get(name), str) or not row[name].strip():
            raise ValueError("Missing required nonempty input field: " + name)
    if not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,160}", row["query_id"]):
        raise ValueError("Invalid query ID")
    question = {"type": "noul", "instructions": row["question"]}
    body = {"model": MODEL, "state": row["text"], "questions": {row["query_id"]: question}}
    config = {"endpoint": ENDPOINT, "protocol": PROTOCOL, "requested_model": MODEL,
              "questions": body["questions"]}
    config_id = sha(canonical(config))
    key = sha(canonical({"config_id": config_id, "body": body}))
    binding = {name: row[name] for name in ("record_id", "query_id", "split")}
    binding.update(request_key=key, primitive="noul", config_id=config_id,
                   question_sha256=sha(row["question"]), text_sha256=sha(row["text"]),
                   group_sha256=sha(row["group_id"]) if row.get("group_id") else None)
    return body, binding


def number(value, maximum=None):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError("invalid_numeric_field")
    if maximum is not None and value > maximum:
        raise ValueError("invalid_numeric_field")
    return value


def telemetry(payload):
    usage = payload.get("usage", {})
    if not isinstance(usage, dict):
        raise ValueError("invalid_usage")
    vendor = usage.get("opencode", {})
    if not isinstance(vendor, dict):
        raise ValueError("invalid_usage")
    result = {}
    for key in ("input_tokens", "output_tokens"):
        value = usage.get(key)
        if value is not None:
            if type(value) is not int or value < 0:
                raise ValueError("invalid_tokens")
            result[key] = value
    for name, value in (("cost_usd", usage.get("cost")), ("list_cost_usd", vendor.get("list_cost")),
                        ("allowance_usd", vendor.get("allowance"))):
        if value is not None:
            result[name] = number(value)
    if vendor.get("billing_source") in ("go", "go-plus", "go-teams", "free", "balance", "byok"):
        result["billing_source"] = vendor["billing_source"]
    if "input_tokens" in result:
        result["estimated_list_usd"] = result["input_tokens"] * INPUT_USD_PER_MILLION / 1_000_000
    return result


def parse_prediction(payload, query_id):
    model = payload["model"]
    if not isinstance(model, str) or not re.fullmatch(r"jev-1\.14(?:\.\d+)?", model):
        raise ValueError("unexpected_model")
    answers = payload["answers"]
    if not isinstance(answers, dict) or set(answers) != {query_id}:
        raise ValueError("unexpected_answers")
    answer = answers[query_id]
    if not isinstance(answer, dict) or answer.get("type") != "noul":
        raise ValueError("unexpected_primitive")
    p_yes = number(answer["noul"], 1)
    return dict(model=model, prediction=int(p_yes >= 0.5), p_yes=p_yes, p_no=None, confidence=None)


def check_key(key):
    if not key:
        raise ProviderError("key_missing")
    if not isinstance(key, str) or len(key) > 8192 or any(not 33 <= ord(c) < 127 for c in key):
        raise ProviderError("invalid_key")


def _http_code(code):
    known = {401: "unauthorized", 403: "not_entitled", 402: "paid_billing", 429: "quota_exhausted"}
    if 300 <= code < 400:
        return "endpoint_rejected"
    return known.get(code, "provider_error_unknown" if code >= 500 else "provider_http_error")


def _direct_request(method, url, key, body):
    path = ROUTES.get((method, url))
    if not path or (body is None) != (method == "GET"):
        raise ProviderError("endpoint_rejected")
    data = canonical(body).encode("utf-8") if body is not None else None
    if data is not None and len(data) > MAX_BODY_BYTES:
        raise ProviderError("input_mismatch")
    # Direct HTTPSConnection never consults proxy configuration or follows Location.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()
    conn = HTTPSConnection(HOST, timeout=30, context=context)
    try:
        conn.request(method, path, body=data, headers={
            "Authorization": "Bearer " + key, "Content-Type": "application/json",
            "User-Agent": "semanticops-movies/1.0", "Connection": "close",
        })
        reply = conn.getresponse()
        if reply.status != 200:
            raise ProviderError(_http_code(reply.status), reply.status)
        raw = reply.read(1_048_577)
        if len(raw) > 1_048_576:
            raise ProviderError("invalid_response")
        return raw
    finally:
        conn.close()


def _get_bytes(method, url, key, body, transport):
    try:
        raw = (transport or _direct_request)(method, url, key, body)
        if not isinstance(raw, bytes) or len(raw) > 1_048_576:
            raise ProviderError("invalid_response")
        return raw
    except HTTPError as err:
        code = _http_code(err.code)
        err.close()
        raise ProviderError(code, err.code) from None
    except ProviderError:
        raise
    except (OSError, HTTPException):
        raise ProviderError("network_error") from None
    except Exception:
        raise ProviderError("network_error") from None


def quota_check(key, transport=None):
    check_key(key)
    raw = _get_bytes("GET", USAGE_ENDPOINT, key, None, transport)
    meters = {}
    try:
        usage = json.loads(raw)["usage"]
        for name in ("rolling", "weekly", "monthly"):
            meter = usage[name]
            percent, status = meter["percent"], meter["status"]
            if type(percent) is not int or not 0 <= percent <= 100 or status not in ("ok", "rate-limited"):
                raise ProviderError("quota_unverified")
            if status != "ok" or percent >= 99:
                raise ProviderError("quota_exhausted")
            meters[name] = {"status": "ok", "percent": percent}
    except (KeyError, TypeError, ValueError):
        raise ProviderError("quota_unverified") from None
    return meters


def _assess(payload, meta, result):
    if not isinstance(payload, dict):
        raise ValueError("invalid_response")
    result.update(telemetry(payload))
    vendor = payload.get("usage", {}).get("opencode", {})
    if vendor.get("estimated", False) is not False:
        result["cost_usd"] = None
    if not isinstance(payload.get("model"), str) or len(payload["model"]) > 40:
        raise ValueError("invalid_revision")
    result.update(parse_prediction(payload, meta["query_id"]))
    if result.get("cost_usd", 0) and result["cost_usd"] > 0:
        return "paid_billing"
    if result.get("billing_source") in {"byok", "balance"}:
        return "paid_billing"
    if result.get("cost_usd") != 0 or result.get("billing_source") not in {"go", "go-plus", "go-teams"}:
        return "billing_unverified"
    if any(result.get(k) is None for k in ("input_tokens", "output_tokens")):
        return "telemetry_missing"
    return None


def receipt(meta, stored):
    result = {k: None for k in RESULT_FIELDS}
    result.update({"status": "in_flight", "error_code": "outcome_unknown", "stop_code": "outcome_unknown"})
    if stored is not None:
        result.update(json.loads(stored))
    return {**meta, **result, "attempt": 1, "source": "live", "requested_model": MODEL,
            "protocol": PROTOCOL, "price_date": PRICE_DATE}


def collect(body, meta, key, transport):
    start = time.monotonic()
    result = {"status": "unknown", "error_code": "outcome_unknown", "stop_code": "outcome_unknown"}
    try:
        raw = _get_bytes("POST", ENDPOINT, key, body, transport)
        result.update(latency_s=time.monotonic() - start, http_status=200,
                      response_sha256=hashlib.sha256(raw).hexdigest())
        stop_code = _assess(json.loads(raw), meta, result)
        # A valid prediction can coexist with missing billing information.
        result.update(status="ok", error_code=None, stop_code=stop_code)
    except ProviderError as error:
        known = error.code not in {"network_error", "provider_error_unknown"}
        result.update(status="error" if known else "unknown", error_code=error.code, stop_code=error.code,
                      http_status=error.http_status)
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        result.update(status="error", error_code="invalid_response", stop_code="invalid_response")
    result.setdefault("latency_s", time.monotonic() - start)
    result["finished_at"] = utc()
    return result
