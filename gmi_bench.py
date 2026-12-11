#!/usr/bin/env python3
"""GMI DeepSeek V4.1 Flash speed test. Never prints the key."""
import json, os, time, urllib.request, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "gmi.jsonl"
RUNS = 5
MAX_TOKENS = 256

# The GMI endpoint URL is kept private at the provider's request and is not
# stored anywhere in this repo. Point GMI_BASE_URL at the service base URL,
# e.g. https://<host>; the scripts append /v1/chat/completions.
BASE_URL = os.environ.get("GMI_BASE_URL", "").strip().rstrip("/")
if not BASE_URL:
    raise SystemExit("Set GMI_BASE_URL to the GMI service base URL (kept private, not stored in this repo).")
URL = BASE_URL + "/v1/chat/completions"

# Key comes from GMI_API_KEY, or from a local .gmi_key file (gitignored).
KEY = os.environ.get("GMI_API_KEY", "").strip()
if not KEY and (ROOT / ".gmi_key").exists():
    KEY = (ROOT / ".gmi_key").read_text().strip()
if not KEY:
    raise SystemExit("Set GMI_API_KEY, or place the key in a local .gmi_key file.")

PROMPTS = [
    ("escapement", "Write a 180-word explanation of how a mechanical watch escapement works. No lists."),
    ("median-gap", "Write a Python function that parses a CSV of timestamps and returns the median gap in seconds. Include a short docstring."),
]

MODES = [
    {"mode": "normal", "model": "deepseek-ai/deepseek-v4.1-flash-1017"},
    {"mode": "fast-service-tier", "model": "deepseek-ai/deepseek-v4.1-flash-1017", "service_tier": "fast"},
    {"mode": "ultrafast", "model": "deepseek-ai/deepseek-v4.1-flash-1017-ultrafast"},
]

def delta_text(obj):
    choices = obj.get("choices") or []
    if not choices:
        return ""
    delta = choices[0].get("delta") or {}
    parts = []
    for k in ("content", "reasoning", "reasoning_content"):
        v = delta.get(k)
        if isinstance(v, str) and v:
            parts.append(v)
    return "".join(parts)

def run_one(mode, prompt_text):
    body = {
        "model": mode["model"],
        "messages": [{"role": "user", "content": prompt_text}],
        "max_tokens": MAX_TOKENS,
        "temperature": 0,
        "stream": True,
        "stream_options": {"include_usage": True},
        "reasoning_effort": "none",
    }
    if mode.get("service_tier"):
        body["service_tier"] = mode["service_tier"]
    req = urllib.request.Request(
        URL,
        data=json.dumps(body).encode(),
        headers={
            "Authorization": "Bearer " + KEY,
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
            "User-Agent": "Mozilla/5.0",
        },
        method="POST",
    )
    t0 = time.perf_counter()
    ttft = None
    usage = {}
    finish = None
    resp_model = None
    tier = None
    chars = 0
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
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
                if obj.get("model"):
                    resp_model = obj.get("model")
                if obj.get("service_tier"):
                    tier = obj.get("service_tier")
                if obj.get("usage"):
                    usage = obj["usage"]
                choices = obj.get("choices") or []
                if choices and choices[0].get("finish_reason"):
                    finish = choices[0].get("finish_reason")
                piece = delta_text(obj)
                if piece:
                    if ttft is None:
                        ttft = time.perf_counter() - t0
                    chars += len(piece)
    except urllib.error.HTTPError as e:
        err = e.read().decode(errors="replace").replace(KEY, "<redacted>")
        return {"ok": False, "status": e.code, "error": err[:300]}
    except Exception as e:
        return {"ok": False, "error": type(e).__name__ + ": " + str(e)[:200].replace(KEY, "<redacted>")}
    total = time.perf_counter() - t0
    completion = usage.get("completion_tokens")
    gen = (total - ttft) if ttft is not None else None
    tok_s = completion / gen if isinstance(completion, int) and gen and gen > 0 else None
    details = usage.get("completion_tokens_details") or {}
    return {
        "ok": True,
        "status": status,
        "resp_model": resp_model,
        "service_tier_echo": tier,
        "finish": finish,
        "ttft_s": ttft,
        "total_s": total,
        "completion_tokens": completion,
        "reasoning_tokens": details.get("reasoning_tokens") if isinstance(details, dict) else None,
        "output_chars": chars,
        "tok_s": tok_s,
    }

def main():
    OUT.write_text("")
    for mode in MODES:
        for pid, text in PROMPTS:
            for i in range(1, RUNS + 1):
                result = run_one(mode, text)
                row = {"mode": mode["mode"], "requested_model": mode["model"], "prompt": pid, "run": i, **result}
                with OUT.open("a") as f:
                    f.write(json.dumps(row) + "\n")
                print(json.dumps({k: row.get(k) for k in (
                    "mode", "prompt", "run", "ok", "status", "resp_model", "ttft_s", "total_s",
                    "completion_tokens", "tok_s", "finish", "error"
                )}), flush=True)

if __name__ == "__main__":
    main()
