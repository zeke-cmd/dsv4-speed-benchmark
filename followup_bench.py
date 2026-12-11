#!/usr/bin/env python3
"""Follow-up: GMI brief novel prompt, plus other OpenRouter providers. Never prints keys."""
import json, os, time, urllib.request, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "followup.jsonl"
OR_KEY = os.environ.get("OPENROUTER_API_KEY", "").strip()

# The GMI endpoint URL is kept private at the provider's request and is not
# stored anywhere in this repo. Point GMI_BASE_URL at the service base URL,
# e.g. https://<host>; the scripts append /v1/chat/completions.
GMI_BASE_URL = os.environ.get("GMI_BASE_URL", "").strip().rstrip("/")
GMI_KEY = os.environ.get("GMI_API_KEY", "").strip()
if not GMI_KEY and (ROOT / ".gmi_key").exists():
    GMI_KEY = (ROOT / ".gmi_key").read_text().strip()
if not GMI_BASE_URL:
    raise SystemExit("Set GMI_BASE_URL to the GMI service base URL (kept private, not stored in this repo).")
if not GMI_KEY:
    raise SystemExit("Set GMI_API_KEY, or place the key in a local .gmi_key file.")
RUNS = 4

PROMPTS = [
    ("novel", "Write a novel of 1000 words", 1800),
    ("escapement", "Write a 180-word explanation of how a mechanical watch escapement works. No lists.", 256),
    ("median-gap", "Write a Python function that parses a CSV of timestamps and returns the median gap in seconds. Include a short docstring.", 256),
]

GMI_MODES = [
    ("gmi-normal", "deepseek-ai/deepseek-v4.1-flash-1017", None),
    ("gmi-ultrafast", "deepseek-ai/deepseek-v4.1-flash-1017-ultrafast", None),
]

# One standard (non-fast) endpoint per provider. Baseten excluded on purpose.
OR_ROUTES = [
    "wafer/us",
    "relace/fp4",
    "modelrun/fp4",
    "river",
    "cohere/fp8",
    "fireworks",
    "deepinfra/fp8",
    "mistral/fp8",
    "together",
    "modal",
]

def stream(url, key, body, extra_headers=None):
    headers = {
        "Authorization": "Bearer " + key,
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        "User-Agent": "Mozilla/5.0",
    }
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    t0 = time.perf_counter()
    ttft = None
    last_content = None
    chunks = 0
    usage = {}
    finish = None
    served = None
    resp_model = None
    try:
        with urllib.request.urlopen(req, timeout=240) as resp:
            status = resp.status
            for raw in resp:
                line = raw.decode("utf-8", errors="replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    obj = json.loads(data)
                except json.JSONDecodeError:
                    continue
                if obj.get("provider"):
                    served = obj.get("provider")
                if obj.get("model"):
                    resp_model = obj.get("model")
                if obj.get("usage"):
                    usage = obj["usage"]
                choices = obj.get("choices") or []
                if choices and choices[0].get("finish_reason"):
                    finish = choices[0].get("finish_reason")
                delta = (choices[0].get("delta") or {}) if choices else {}
                piece = ""
                for k in ("content", "reasoning", "reasoning_content"):
                    v = delta.get(k)
                    if isinstance(v, str) and v:
                        piece += v
                if piece:
                    now = time.perf_counter()
                    if ttft is None:
                        ttft = now - t0
                    last_content = now
                    chunks += 1
    except urllib.error.HTTPError as e:
        err = e.read().decode(errors="replace").replace(key, "<redacted>")
        return {"ok": False, "status": e.code, "error": err[:300]}
    except Exception as e:
        return {"ok": False, "error": type(e).__name__ + ": " + str(e)[:200].replace(key, "<redacted>")}
    total = time.perf_counter() - t0
    completion = usage.get("completion_tokens")
    details = usage.get("completion_tokens_details") or {}
    gen = (total - ttft) if ttft is not None else None
    span = (last_content - (t0 + ttft)) if ttft is not None and last_content is not None else None
    return {
        "ok": True,
        "status": status,
        "served": served,
        "resp_model": resp_model,
        "finish": finish,
        "ttft_s": ttft,
        "total_s": total,
        "content_chunks": chunks,
        "stream_span_s": span,
        "completion_tokens": completion,
        "reasoning_tokens": details.get("reasoning_tokens") if isinstance(details, dict) else None,
        "tok_s_after_first": (completion / gen) if isinstance(completion, int) and gen and gen > 0 else None,
        "tok_s_end_to_end": (completion / total) if isinstance(completion, int) and total > 0 else None,
    }

def gmi(mode_model, prompt, max_tokens, reasoning_off):
    body = {
        "model": mode_model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": 0,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if reasoning_off:
        body["reasoning_effort"] = "none"
    return stream(GMI_BASE_URL + "/v1/chat/completions", GMI_KEY, body)

def openrouter(route, prompt, max_tokens):
    body = {
        "model": "deepseek/deepseek-v4.1-flash-1017",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": 0,
        "stream": True,
        "stream_options": {"include_usage": True},
        "reasoning": {"effort": "none"},
        "provider": {"only": [route], "allow_fallbacks": False},
    }
    return stream("https://openrouter.ai/api/v1/chat/completions", OR_KEY, body)

def emit(row):
    with OUT.open("a") as f:
        f.write(json.dumps(row) + "\n")
    print(json.dumps({k: row.get(k) for k in (
        "target", "prompt", "run", "ok", "status", "served", "resp_model", "ttft_s", "total_s",
        "content_chunks", "completion_tokens", "reasoning_tokens", "tok_s_after_first",
        "tok_s_end_to_end", "finish", "error"
    )}), flush=True)

def main():
    OUT.write_text("")
    # Brief quick-test prompt, as sent: streaming, no reasoning override.
    for name, model, _ in GMI_MODES:
        for i in range(1, RUNS + 1):
            result = gmi(model, PROMPTS[0][1], PROMPTS[0][2], reasoning_off=False)
            emit({"target": name, "prompt": "novel", "run": i, "reasoning": "default", **result})
    # Same two comparison prompts, other OpenRouter providers.
    for route in OR_ROUTES:
        for pid, text, max_tokens in PROMPTS[1:]:
            for i in range(1, RUNS + 1):
                result = openrouter(route, text, max_tokens)
                emit({"target": "openrouter:" + route, "prompt": pid, "run": i, "reasoning": "none", **result})

if __name__ == "__main__":
    main()
