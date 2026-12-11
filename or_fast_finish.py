#!/usr/bin/env python3
"""Finish missing OpenRouter fast-endpoint runs. Never prints the key."""
import json, os, time, urllib.request, urllib.error
from pathlib import Path

ROOT = Path("/data/workspace/dsv4-speed")
OUT = ROOT / "openrouter-fast.jsonl"
KEY = os.environ.get("OPENROUTER_API_KEY", "").strip()
URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "deepseek/deepseek-v4.1-flash-1017"
MAX_TOKENS = 256

PROMPTS = {
    "escapement": "Write a 180-word explanation of how a mechanical watch escapement works. No lists.",
    "median-gap": "Write a Python function that parses a CSV of timestamps and returns the median gap in seconds. Include a short docstring.",
}

# Finish crusoe median-gap to 5, and morph/fast + particle-ai/us/fast for both prompts, 5 each.
NEEDED = [
    ("crusoe/fp8/fast", "median-gap"),
    ("morph/fast", "escapement"),
    ("morph/fast", "median-gap"),
    ("particle-ai/us/fast", "escapement"),
    ("particle-ai/us/fast", "median-gap"),
]

def existing():
    counts = {}
    if not OUT.exists():
        return counts
    for line in OUT.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get("ok"):
            key = (r.get("route"), r.get("prompt"))
            counts[key] = max(counts.get(key, 0), int(r.get("run") or 0))
    return counts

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

def run_one(route, prompt_text):
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt_text}],
        "max_tokens": MAX_TOKENS,
        "temperature": 0,
        "stream": True,
        "stream_options": {"include_usage": True},
        "reasoning": {"effort": "none"},
        "provider": {"only": [route], "allow_fallbacks": False},
    }
    req = urllib.request.Request(
        URL,
        data=json.dumps(body).encode(),
        headers={
            "Authorization": "Bearer " + KEY,
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        },
        method="POST",
    )
    t0 = time.perf_counter()
    ttft = None
    usage = {}
    finish = None
    served = None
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
                if obj.get("provider"):
                    served = obj.get("provider")
                if obj.get("usage"):
                    usage = obj["usage"]
                choices = obj.get("choices") or []
                if choices and choices[0].get("finish_reason"):
                    finish = choices[0].get("finish_reason")
                piece = delta_text(obj)
                if piece and ttft is None:
                    ttft = time.perf_counter() - t0
    except urllib.error.HTTPError as e:
        err = e.read().decode(errors="replace").replace(KEY, "<redacted>")
        return {"ok": False, "status": e.code, "error": err[:300]}
    except Exception as e:
        return {"ok": False, "error": type(e).__name__ + ": " + str(e)[:200].replace(KEY, "<redacted>")}
    total = time.perf_counter() - t0
    completion = usage.get("completion_tokens")
    gen = (total - ttft) if ttft is not None else None
    tok_s = completion / gen if isinstance(completion, int) and gen and gen > 0 else None
    return {
        "ok": True,
        "status": status,
        "served": served,
        "finish": finish,
        "ttft_s": ttft,
        "total_s": total,
        "completion_tokens": completion,
        "tok_s": tok_s,
    }

def main():
    if not KEY:
        print("missing openrouter key")
        return
    have = existing()
    for route, prompt in NEEDED:
        start = have.get((route, prompt), 0) + 1
        for i in range(start, 6):
            result = run_one(route, PROMPTS[prompt])
            row = {"route": route, "prompt": prompt, "run": i, **result}
            with OUT.open("a") as f:
                f.write(json.dumps(row) + "\n")
            print(json.dumps({k: row.get(k) for k in (
                "route", "prompt", "run", "ok", "status", "served", "ttft_s", "tok_s", "finish", "error"
            )}), flush=True)

if __name__ == "__main__":
    main()
