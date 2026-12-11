# Method

Run date: **10 December 2026**. Model: **DeepSeek V4.1 Flash** — requested as `deepseek/deepseek-v4.1-flash-1017` on OpenRouter, `deepseek-v4-1-flash-1017` on Mistral (direct), and `deepseek-ai/deepseek-v4.1-flash-1017` (normal) / `deepseek-ai/deepseek-v4.1-flash-1017-ultrafast` (ultrafast) on GMI.

## Prompts

Two shared prompts, `max_tokens: 256`, `temperature: 0`, streamed, reasoning disabled (`reasoning_effort: "none"`, or `reasoning: {effort: "none"}` on OpenRouter):

1. **escapement** — "Write a 180-word explanation of how a mechanical watch escapement works. No lists." (ends naturally, `finish: "stop"`)
2. **median-gap** — "Write a Python function that parses a CSV of timestamps and returns the median gap in seconds. Include a short docstring." (hit the 256-token cap on every run, `finish: "length"`)

One additional novel prompt, run on GMI only (normal and ultrafast, 4 runs each): "Write a novel of 1000 words", `max_tokens: 1800`, streamed, reasoning left at provider default (on).

## Targets and run counts

| Target | Mode | Runs per shared prompt | Source file |
|---|---|---|---|
| GMI normal | normal | 5 | `gmi.jsonl` |
| GMI (fast service tier requested) | normal | 5 | `gmi.jsonl` |
| GMI ultrafast | ultrafast | 5 | `gmi.jsonl` |
| OpenRouter: Together fast | fast | 5 | `openrouter-fast.jsonl` |
| OpenRouter: Morph fast | fast | 5 | `openrouter-fast.jsonl` |
| OpenRouter: Modal fast | fast | 5 | `openrouter-fast.jsonl` |
| OpenRouter: Particle AI fast | fast | 5 | `openrouter-fast.jsonl` |
| OpenRouter: Crusoe fast | fast | 5 | `openrouter-fast.jsonl` |
| Mistral (direct) | normal | 5 | `results.jsonl` |
| OpenRouter standard routes: Wafer, Relace, ModelRun, River, Cohere, Fireworks, DeepInfra, Mistral, Together, Modal | normal | 4 | `followup.jsonl` |

- **Baseten was not tested.**
- OpenRouter exposes fast-tagged endpoints, not ultrafast tiers. GMI is the only target with an ultrafast mode.
- A requested GMI `fast` service tier behaved like normal: responses never echoed a service tier and TTFT/tok/s matched the normal mode within noise, so its rows are reported under mode `normal`.
- `openrouter-providers.jsonl` contains an exploratory OpenRouter default-routing run in which the serving provider changed from run to run; it is kept as raw data but is not ranked, because its numbers cannot be attributed to a single provider.

## Metric definitions

All requests were streamed. Per run:

- **TTFT** — seconds from request start to the first streamed token.
- **tok/s after the first token** — `completion_tokens / (total_s − ttft_s)`.
- **end-to-end tok/s** — `completion_tokens / total_s`.

Medians are over successful runs only, per target and per prompt. Each headline ranking is the **average of the two shared-prompt medians**. `analyze.py` recomputes every published table from the raw JSONL files.

**Why both metrics matter:** tok/s after the first token overstates delivery when a provider buffers the answer and then sends it in a burst — GMI ultrafast did that on the explanation prompt (four of five runs waited ~5.3–5.5 s for the first token, then delivered nearly the whole ~200-token answer within ~0.3 s). End-to-end tok/s includes the wait and is the more honest "time until I have the answer" measure; the after-first-token figure describes steady-state generation once tokens are actually flowing. Compare providers on both.

## Failure handling

- No retries: failed runs stay failed in the raw data; medians cover successful runs.
- Modal's standard OpenRouter endpoint returned HTTP 429 ("temporarily rate-limited upstream") on 2 of 4 escapement runs, so its escapement medians cover the 2 successful runs. All other targets completed all runs.
- GMI: 30/30 shared-prompt runs succeeded. OpenRouter fast routes: 50/50. Follow-up file: 86/88 (the two failures are the Modal 429s above); one GMI normal novel run hit the 1800-token cap.

## Provenance notes

- `openrouter-fast.jsonl` combines 28 rows from an earlier session with 22 appended in a later one (same script, same parameters, matching schema).
- Standard OpenRouter routes (`followup.jsonl`) were measured with the same prompts and caps but 4 runs per prompt instead of 5, and record chunk counts (`content_chunks`) and end-to-end tok/s directly.
- GMI ultrafast TTFT was prompt-dependent in this sample: ~0.24–0.28 s on median-gap but ~5.3–5.5 s on four of five escapement runs.

## Limitations

- One day, one client, one network, one geographic vantage point; no repetition across days.
- Small samples (4–5 runs per prompt); medians, not confidence intervals.
- Fixed `max_tokens: 256` and temperature 0; the median-gap runs are capped generations, the escapement runs are natural completions, so per-prompt tok/s numbers are not comparable across prompts — only the like-for-like averages are ranked.
- The novel prompt differs from the shared prompts (longer cap, reasoning on, GMI only) and is reported separately, not ranked.
- Provider performance can change at any time; treat this as a snapshot of 10 December 2026.
