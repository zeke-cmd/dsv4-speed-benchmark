#!/usr/bin/env python3
"""Recompute the headline rankings from the raw JSONL result files.

Reads gmi.jsonl, openrouter-fast.jsonl, followup.jsonl and results.jsonl from
this directory and prints, per target and per shared prompt:

  - median time to first token (TTFT)
  - median tok/s after the first token  = completion_tokens / (total_s - ttft_s)
  - median end-to-end tok/s             = completion_tokens / total_s

The two headline rankings average the per-prompt medians across the two shared
prompts (escapement, median-gap). Medians are over successful runs only.

Usage: python3 analyze.py
"""
import json
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHARED_PROMPTS = ("escapement", "median-gap")

# target label -> (jsonl file, row filter, mode)
TARGETS = [
    ("GMI ultrafast", "gmi.jsonl", lambda r: r.get("mode") == "ultrafast", "ultrafast"),
    ("GMI normal", "gmi.jsonl", lambda r: r.get("mode") == "normal", "normal"),
    ("GMI normal (fast tier requested)", "gmi.jsonl",
     lambda r: r.get("mode") == "fast-service-tier", "normal"),
    ("OpenRouter Together fast", "openrouter-fast.jsonl",
     lambda r: r.get("route") == "together/fast", "fast"),
    ("OpenRouter Morph fast", "openrouter-fast.jsonl",
     lambda r: r.get("route") == "morph/fast", "fast"),
    ("OpenRouter Modal fast", "openrouter-fast.jsonl",
     lambda r: r.get("route") == "modal/fast", "fast"),
    ("OpenRouter Particle AI fast", "openrouter-fast.jsonl",
     lambda r: r.get("route") == "particle-ai/us/fast", "fast"),
    ("OpenRouter Crusoe fast", "openrouter-fast.jsonl",
     lambda r: r.get("route") == "crusoe/fp8/fast", "fast"),
    ("Mistral (direct)", "results.jsonl",
     lambda r: r.get("provider") == "mistral", "normal"),
    ("OpenRouter Wafer", "followup.jsonl",
     lambda r: r.get("target") == "openrouter:wafer/us", "normal"),
    ("OpenRouter Relace", "followup.jsonl",
     lambda r: r.get("target") == "openrouter:relace/fp4", "normal"),
    ("OpenRouter ModelRun", "followup.jsonl",
     lambda r: r.get("target") == "openrouter:modelrun/fp4", "normal"),
    ("OpenRouter River", "followup.jsonl",
     lambda r: r.get("target") == "openrouter:river", "normal"),
    ("OpenRouter Cohere", "followup.jsonl",
     lambda r: r.get("target") == "openrouter:cohere/fp8", "normal"),
    ("OpenRouter Fireworks", "followup.jsonl",
     lambda r: r.get("target") == "openrouter:fireworks", "normal"),
    ("OpenRouter DeepInfra", "followup.jsonl",
     lambda r: r.get("target") == "openrouter:deepinfra/fp8", "normal"),
    ("OpenRouter Mistral", "followup.jsonl",
     lambda r: r.get("target") == "openrouter:mistral/fp8", "normal"),
    ("OpenRouter Together", "followup.jsonl",
     lambda r: r.get("target") == "openrouter:together", "normal"),
    ("OpenRouter Modal", "followup.jsonl",
     lambda r: r.get("target") == "openrouter:modal", "normal"),
]


def load(path):
    rows = []
    for line in (ROOT / path).read_text().splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def rates(row):
    """tok/s after the first token and end-to-end, from the raw run fields."""
    comp, total, ttft = row.get("completion_tokens"), row.get("total_s"), row.get("ttft_s")
    if not isinstance(comp, int) or not total or total <= 0:
        return None, None
    e2e = comp / total
    after = comp / (total - ttft) if ttft is not None and total > ttft else None
    return after, e2e


def per_prompt(rows, prompt):
    sel = [r for r in rows if r.get("prompt") == prompt and r.get("ok")]
    ttfts = [r["ttft_s"] for r in sel if r.get("ttft_s") is not None]
    afters, e2es, ns = [], [], []
    for r in sel:
        after, e2e = rates(r)
        if after is not None:
            afters.append(after)
        if e2e is not None:
            e2es.append(e2e)
        ns.append(r)
    return {
        "n_ok": len(sel),
        "n_total": len([r for r in rows if r.get("prompt") == prompt]),
        "median_ttft": statistics.median(ttfts) if ttfts else None,
        "median_after_first": statistics.median(afters) if afters else None,
        "median_e2e": statistics.median(e2es) if e2es else None,
    }


def main():
    files = sorted({t[1] for t in TARGETS}) + ["followup.jsonl"]
    data = {name: load(name) for name in files}
    print(f"{'target':<36} {'mode':<10} {'prompt':<11} {'n':<5} "
          f"{'ttft med':>9} {'after-first med':>16} {'e2e med':>9}")
    stats = {}
    for label, path, filt, mode in TARGETS:
        rows = [r for r in data[path] if filt(r)]
        for prompt in SHARED_PROMPTS:
            s = per_prompt(rows, prompt)
            stats[(label, prompt)] = s
            print(f"{label:<36} {mode:<10} {prompt:<11} {s['n_ok']}/{s['n_total']:<3} "
                  f"{fmt(s['median_ttft'], 3):>9} {fmt(s['median_after_first']):>16} "
                  f"{fmt(s['median_e2e']):>9}")

    def ranking(metric):
        out = []
        for label, _p, filt, mode in TARGETS:
            vals = [stats[(label, p)][metric] for p in SHARED_PROMPTS]
            if all(v is not None for v in vals):
                out.append((label, mode, vals, sum(vals) / len(vals)))
        out.sort(key=lambda t: -t[3])
        return out

    for metric, title in (("median_e2e", "END-TO-END (median tok/s, avg of the two shared-prompt medians)"),
                          ("median_after_first", "AFTER FIRST TOKEN (median tok/s, avg of the two shared-prompt medians)")):
        print("\n== " + title)
        for i, (label, mode, vals, avg) in enumerate(ranking(metric), 1):
            print(f"{i:>2}. {label:<36} {mode:<10} "
                  f"esc={fmt(vals[0]):>8}  gap={fmt(vals[1]):>8}  avg={fmt(avg):>8}")

    # Novel prompt (GMI only, followup.jsonl)
    print("\n== NOVEL PROMPT (GMI normal vs ultrafast, followup.jsonl)")
    fu = data["followup.jsonl"]
    for target in ("gmi-normal", "gmi-ultrafast"):
        sel = [r for r in fu if r.get("target") == target and r.get("prompt") == "novel" and r.get("ok")]
        cols = {
            "ttft": [r["ttft_s"] for r in sel],
            "total": [r["total_s"] for r in sel],
            "after_first": [r["tok_s_after_first"] for r in sel if r.get("tok_s_after_first")],
            "e2e": [r["tok_s_end_to_end"] for r in sel if r.get("tok_s_end_to_end")],
            "chunks": [r["content_chunks"] for r in sel],
            "comp": [r["completion_tokens"] for r in sel],
        }
        print(f"{target:<16} n={len(sel)}/{len([r for r in fu if r.get('target') == target and r.get('prompt') == 'novel'])}  "
              + "  ".join(f"{k} med={fmt(statistics.median(v))}" for k, v in cols.items() if v))

    # Known-value check (values quoted in the report request)
    known_e2e = {"OpenRouter Together fast": 417, "OpenRouter Morph fast": 403,
                 "OpenRouter Modal fast": 399, "OpenRouter Particle AI fast": 310,
                 "GMI ultrafast": 288, "OpenRouter Crusoe fast": 239, "GMI normal": 62}
    known_after = {"GMI ultrafast": 1086, "OpenRouter Modal fast": 947,
                   "OpenRouter Morph fast": 818, "OpenRouter Together fast": 691,
                   "OpenRouter Crusoe fast": 673, "OpenRouter Particle AI fast": 551}
    e2e_rank = {label: avg for label, _m, _v, avg in ranking("median_e2e")}
    after_rank = {label: avg for label, _m, _v, avg in ranking("median_after_first")}
    print("\n== KNOWN-VALUE CHECK (known -> recomputed)")
    for label, known in known_e2e.items():
        print(f"e2e   {label:<36} {known:>6} -> {fmt(e2e_rank.get(label))}")
    for label, known in known_after.items():
        print(f"after {label:<36} {known:>6} -> {fmt(after_rank.get(label))}")


def fmt(v, nd=1):
    return f"{v:.{nd}f}" if isinstance(v, (int, float)) else "-"


if __name__ == "__main__":
    main()
