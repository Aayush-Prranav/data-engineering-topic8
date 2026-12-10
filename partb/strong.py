"""Collect one stronger-model answer per review for the movies_positive question.

Resumable: every call is appended to a JSONL ledger, and finished records are skipped on restart.
The API key is read from an environment variable or a hidden prompt, never from the command line.

    # Local Ollama (no key, $0 API cost):
    python -B partb/strong.py --provider ollama --model dolphin3

    # DeepSeek (OpenAI-compatible; asks for STRONG_API_KEY at a hidden prompt):
    python -B partb/strong.py --provider openai-compatible --base-url https://api.deepseek.com \
        --model deepseek-v4-flash --price-in 0.14 --price-out 0.28 --max-tokens 1024

    # Hosted API:
    export OPENAI_API_KEY=...        # or ANTHROPIC_API_KEY / GEMINI_API_KEY
    python -B partb/strong.py --provider openai --model gpt-4.1 --price-in 2.00 --price-out 8.00

Prices are USD per million tokens, copied from the provider's pricing page on the day you run.
Writes private/strong_ledger.jsonl and private/strong_<model>.csv (no review text in the CSV).
"""
import argparse
import csv
import getpass
import hashlib
import json
import os
import random
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROMPTS = {
    # The question every model was asked first (same as Jev's).
    "snippet": ("Review:\n{text}\n\nQuestion: {question}\n"
                "Answer with exactly one word: yes or no."),
    # Asks what the label actually records: the critic's overall Rotten Tomatoes verdict.
    "verdict": ("Below is a short excerpt from a professional critic's review of a film. On Rotten Tomatoes, "
                "each critic's review is marked Fresh (overall positive) or Rotten (overall negative). Excerpts "
                "are short and can dwell on a flaw or a mixed point even when the critic's overall verdict is Fresh.\n\n"
                "Excerpt:\n{text}\n\nQuestion: Did this critic give the film an overall positive (Fresh) rating?\n"
                "Answer with exactly one word: yes or no."),
}
KEY_ENV = {"ollama": None, "openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY",
           "gemini": "GEMINI_API_KEY", "openai-compatible": "STRONG_API_KEY"}


def post(url, headers, body, timeout=60):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def call(args, key, prompt):
    """Return (answer_text, input_tokens, output_tokens)."""
    if args.provider == "ollama":
        base = args.base_url or "http://localhost:11434"
        opts = {"num_predict": args.max_tokens}
        if not args.no_temperature:
            opts["temperature"] = 0
        r = post(f"{base.rstrip('/')}/api/chat", {}, {"model": args.model, "stream": False, "options": opts,
                                                    "messages": [{"role": "user", "content": prompt}]}, timeout=300)
        return r["message"]["content"], r.get("prompt_eval_count"), r.get("eval_count")
    if args.provider in ("openai", "openai-compatible"):
        base = args.base_url or "https://api.openai.com/v1"
        # OpenAI's own API wants max_completion_tokens; most compatible APIs (DeepSeek, OpenRouter) use max_tokens.
        limit = "max_completion_tokens" if args.provider == "openai" else "max_tokens"
        body = {"model": args.model, "messages": [{"role": "user", "content": prompt}], limit: args.max_tokens}
        if not args.no_temperature:
            body["temperature"] = 0
        r = post(f"{base.rstrip('/')}/chat/completions", {"Authorization": f"Bearer {key}"}, body)
        u = r.get("usage", {})
        return r["choices"][0]["message"]["content"] or "", u.get("prompt_tokens"), u.get("completion_tokens")
    if args.provider == "anthropic":
        body = {"model": args.model, "max_tokens": args.max_tokens,
                "messages": [{"role": "user", "content": prompt}]}
        if not args.no_temperature:
            body["temperature"] = 0
        r = post("https://api.anthropic.com/v1/messages",
                 {"x-api-key": key, "anthropic-version": "2023-06-01"}, body)
        text = "".join(b.get("text", "") for b in r.get("content", []) if b.get("type") == "text")
        u = r.get("usage", {})
        return text, u.get("input_tokens"), u.get("output_tokens")
    if args.provider == "gemini":
        cfg = {"maxOutputTokens": args.max_tokens}
        if not args.no_temperature:
            cfg["temperature"] = 0
        body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": cfg}
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{args.model}:generateContent"
        r = post(url, {"x-goog-api-key": key}, body)
        parts = r.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        u = r.get("usageMetadata", {})
        return "".join(p.get("text", "") for p in parts), u.get("promptTokenCount"), u.get("candidatesTokenCount")
    raise ValueError(args.provider)


def parse(answer):
    """Read yes/no: the first word if it is one, else the last standalone yes/no (after any explanation)."""
    import re
    word = answer.strip().lower().lstrip("*\"' ").split()[:1]
    word = word[0].strip(".,!*\"'") if word else ""
    if word in ("yes", "no"):
        return {"yes": 1, "no": 0}[word]
    found = re.findall(r"\b(yes|no)\b", answer.lower())
    return {"yes": 1, "no": 0}[found[-1]] if found else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--provider", required=True, choices=sorted(KEY_ENV))
    ap.add_argument("--model", required=True)
    ap.add_argument("--base-url", help="for --provider openai-compatible (e.g. https://openrouter.ai/api/v1)")
    ap.add_argument("--price-in", type=float, default=0.0, help="USD per 1M input tokens (0 for local Ollama)")
    ap.add_argument("--price-out", type=float, default=0.0, help="USD per 1M output tokens (0 for local Ollama)")
    ap.add_argument("--splits", default="validation,test")
    ap.add_argument("--input", type=Path, default=ROOT / "private" / "model_input_public.csv")
    ap.add_argument("--ledger", type=Path, default=ROOT / "private" / "strong_ledger.jsonl")
    ap.add_argument("--workers", type=int, help="parallel requests (default 1 for ollama, 8 for APIs)")
    ap.add_argument("--max-tokens", type=int, default=16,
                    help="raise (e.g. 2000) for reasoning models that spend tokens before answering")
    ap.add_argument("--no-temperature", action="store_true", help="omit temperature (some models reject it)")
    ap.add_argument("--limit", type=int, help="only the first N pending records (smoke test)")
    ap.add_argument("--reuse-max-tokens", default="",
                    help="comma-separated earlier --max-tokens values whose successful answers to keep "
                         "(only the unreadable or failed reviews are asked again)")
    ap.add_argument("--prompts", default="snippet",
                    help="comma-separated prompt variants to run, in turn: snippet (default), verdict")
    args = ap.parse_args()

    env = KEY_ENV[args.provider]
    key = None if env is None else (os.environ.get(env) or getpass.getpass(f"{env}: ")).strip().strip('"').strip("'")
    if env is not None:
        if not key:
            sys.exit("No key was entered. Run this again and paste the key (right-click pastes in this window).")
        print(f"Key received ({len(key)} characters, starting {key[:7]}...).")
    if args.workers is None:
        args.workers = 1 if args.provider == "ollama" else 8
    splits = set(args.splits.split(","))
    rows = [r for r in csv.DictReader(args.input.open(encoding="utf-8", newline="")) if r["split"] in splits]
    for variant in args.prompts.split(","):
        PROMPT = PROMPTS[variant]
        suffix = "" if variant == "snippet" else f"_{variant}"
        label = args.model if variant == "snippet" else f"{args.model} ({variant} prompt)"
        print(f"=== Prompt: {variant} ===")
        def cfg(max_tokens, temperature):
            return hashlib.sha256(json.dumps(
                [args.provider, args.model, PROMPT, max_tokens, temperature]).encode()).hexdigest()
        config_id = cfg(args.max_tokens, not args.no_temperature)
        reusable = {config_id} | {cfg(int(m), not args.no_temperature) for m in args.reuse_max_tokens.split(",") if m}

        done = {}
        if args.ledger.exists():
            for line in args.ledger.open(encoding="utf-8"):
                if not line.strip():
                    continue
                e = json.loads(line)
                if e["config_id"] in reusable and e["status"] == "ok":
                    done[e["record_id"]] = e
        pending = [r for r in rows if r["record_id"] not in done]
        if args.limit:
            pending = pending[:args.limit]
        print(f"{len(rows)} records in {sorted(splits)}; {len(done)} already done; running {len(pending)}.")

        lock = threading.Lock()
        args.ledger.parent.mkdir(parents=True, exist_ok=True)

        def work(row):
            prompt = PROMPT.format(text=row["text"], question=row["question"])
            for attempt in range(6):
                start = time.perf_counter()
                try:
                    answer, tin, tout = call(args, key, prompt)
                    pred = parse(answer)
                    status = "ok" if pred is not None else "unparsed"
                    err = None
                    break
                except urllib.error.HTTPError as e:
                    try:
                        detail = e.read().decode("utf-8", "replace")[:300]
                    except Exception:
                        detail = ""
                    err = f"http_{e.code}: {detail}"
                    # Some newer models reject a temperature setting: drop it once and retry.
                    if e.code == 400 and "temperature" in detail.lower():
                        if not args.no_temperature:
                            args.no_temperature = True
                            print("  The model rejected temperature; retrying without it.", file=sys.stderr)
                        continue  # every thread retries, not only the first one that saw the error
                    if e.code in (429, 500, 502, 503, 504, 529):
                        time.sleep(min(60, 2 ** attempt + random.random()))
                        continue
                    answer, tin, tout, pred, status = "", None, None, None, "error"
                    break
                except (urllib.error.URLError, TimeoutError, KeyError, IndexError) as e:
                    err = type(e).__name__
                    time.sleep(2 ** attempt)
            else:
                answer, tin, tout, pred, status = "", None, None, None, "error"
            latency = time.perf_counter() - start
            cost = None if tin is None or tout is None else (tin * args.price_in + tout * args.price_out) / 1e6
            entry = {"record_id": row["record_id"], "split": row["split"], "config_id": config_id,
                     "provider": args.provider, "model": args.model, "status": status, "error": err,
                     "prediction": pred, "raw_answer": answer[:50], "input_tokens": tin, "output_tokens": tout,
                     "latency_s": latency, "cost_usd": cost, "time": time.time()}
            with lock, args.ledger.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
            return entry

        n_ok = 0
        with ThreadPoolExecutor(args.workers) as pool:
            futures = [pool.submit(work, r) for r in pending]
            n_err = 0
            for i, fut in enumerate(as_completed(futures), 1):
                e = fut.result()
                n_err += e["status"] == "error"
                if n_err >= 5 and n_ok == 0:
                    print(f"\nStopping: the first calls all failed. Last error: {e['error']}", file=sys.stderr)
                    for f in futures:
                        f.cancel()
                    pool.shutdown(wait=False, cancel_futures=True)
                    sys.exit(1)
                if e["status"] == "ok":
                    done[e["record_id"]] = e
                    n_ok += 1
                elif i <= 3 or (e["status"] == "error" and n_err <= 3):
                    print(f"  {e['record_id']}: {e['status']} {e['error'] or repr(e['raw_answer'])}", file=sys.stderr)
                if i % 100 == 0:
                    print(f"  {i}/{len(pending)}")
        print(f"New ok calls: {n_ok}/{len(pending)}. Total ok: {len(done)}/{len(rows)}.")

        safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in args.model)
        out = ROOT / "private" / f"strong_{safe}{suffix}.csv"
        fields = ["record_id", "query_id", "split", "strong_status", "strong_source", "strong_model",
                  "strong_config_id", "strong_prediction", "strong_input_tokens", "strong_output_tokens",
                  "strong_latency_s", "strong_cost_usd"]
        with out.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fields)
            w.writeheader()
            for r in sorted(done.values(), key=lambda e: e["record_id"]):
                w.writerow({"record_id": r["record_id"], "query_id": "movies_positive", "split": r["split"],
                            "strong_status": "ok", "strong_source": "local" if r["provider"] == "ollama" else "live", "strong_model": label,
                            "strong_config_id": config_id, "strong_prediction": r["prediction"],
                            "strong_input_tokens": r["input_tokens"], "strong_output_tokens": r["output_tokens"],
                            "strong_latency_s": round(r["latency_s"], 4), "strong_cost_usd": r["cost_usd"]})
        print(f"Wrote {out} (text-free; safe to commit with git add -f).")


if __name__ == "__main__":
    main()
