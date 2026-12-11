#!/usr/bin/env python3
"""Speed test DeepSeek V4.1 Flash across providers. Never prints keys."""
import json, os, time, urllib.request, urllib.error
from pathlib import Path

OUT = Path("/data/workspace/dsv4-speed/results.jsonl")
RUNS = 5
MAX_TOKENS = 256

PROMPTS = [
    {
        "id": "escapement",
        "text": "Write a 180-word explanation of how a mechanical watch escapement works. No lists.",
    },
    {
        "id": "median-gap",
        "text": "Write a Python function that parses a CSV of timestamps and returns the median gap in seconds. Include a short docstring.",
    },
]

def load_env_file(path):
    out = {}
    p = Path(path)
    if not p.exists():
        return out
    for line in p.read_text().splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip().removeprefix("export ").strip()] = v.strip().strip("\"'")
    return out

def mistral_key():
    return load_env_file("/data/home/.vibe/.env").get("MISTRAL_API_KEY", "")

PROVIDERS = [
    {
        "name": "mistral",
        "url": "https://api.mistral.ai/v1/chat/completions",
        "model": "deepseek-v4-1-flash-1017",
        "key": mistral_key,
    },
    {
        "name": "openrouter",
        "url": "https://openrouter.ai/api/v1/chat/completions",
        "model": "deepseek/deepseek-v4.1-flash-1017",
        "key": lambda: os.environ.get("OPENROUTER_API_KEY", "").strip(),
    },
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

def run_one(provider, prompt):
    key = provider["key"]()
    if not key:
        return {"ok": False, "error": "missing key"}
    body = {
        "model": provider["model"],
        "messages": [{"role": "user", "content": prompt["text"]}],
        "max_tokens": MAX_TOKENS,
        "temperature": 0,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    # Keep reasoning off so providers are compared on the same kind of output.
    if provider["name"] == "openrouter":
        body["reasoning"] = {"effort": "none"}
    else:
        body["reasoning_effort"] = "none"

    req = urllib.request.Request(
        provider["url"],
        data=json.dumps(body).encode(),
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        },
        method="POST",
    )
    t0 = time.perf_counter()
    ttft = None
    chars = 0
    usage = {}
    finish = None
    model = None
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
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
                    model = obj.get("model")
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
        err = e.read().decode(errors="replace").replace(key, "<redacted>")
        return {"ok": False, "status": e.code, "error": err[:300]}
    except Exception as e:
        return {"ok": False, "error": type(e).__name__ + ": " + str(e)[:200].replace(key, "<redacted>")}
    t1 = time.perf_counter()
    total = t1 - t0
    completion = usage.get("completion_tokens")
    gen_time = (total - ttft) if ttft is not None else None
    tok_s = None
    if isinstance(completion, int) and gen_time and gen_time > 0:
        tok_s = completion / gen_time
    e2e_tok_s = None
    if isinstance(completion, int) and total > 0:
        e2e_tok_s = completion / total
    return {
        "ok": True,
        "status": status,
        "model": model,
        "finish": finish,
        "ttft_s": ttft,
        "total_s": total,
        "gen_s": gen_time,
        "completion_tokens": completion,
        "prompt_tokens": usage.get("prompt_tokens"),
        "output_chars": chars,
        "tok_s_after_first": tok_s,
        "tok_s_end_to_end": e2e_tok_s,
    }

def main():
    OUT.write_text("")
    for provider in PROVIDERS:
        for prompt in PROMPTS:
            for i in range(1, RUNS + 1):
                result = run_one(provider, prompt)
                row = {
                    "provider": provider["name"],
                    "requested_model": provider["model"],
                    "prompt": prompt["id"],
                    "run": i,
                    **result,
                }
                with OUT.open("a") as f:
                    f.write(json.dumps(row) + "\n")
                print(json.dumps({k: row.get(k) for k in (
                    "provider","prompt","run","ok","status","ttft_s","total_s",
                    "completion_tokens","tok_s_after_first","finish","error"
                )}), flush=True)

if __name__ == "__main__":
    main()
