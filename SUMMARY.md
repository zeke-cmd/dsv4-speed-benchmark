# DeepSeek V4.1 Flash speed tests — summary

Run date: 2026-12-10. Both prompts, 5 runs each per mode/route, streaming, `max_tokens: 256`, `temperature: 0`.

- **TTFT** — seconds to first streamed token.
- **tok/s** — `completion_tokens / (total_s - ttft_s)`.
- Medians are over successful runs only. Data: [gmi.jsonl](gmi.jsonl) (written this session), [openrouter-fast.jsonl](openrouter-fast.jsonl) (28 rows from earlier + 22 appended this session).

## GMI

| Mode | Model served | Prompt | n ok | Median TTFT (s) | Median tok/s |
|---|---|---|---|---|---|
| normal | deepseek-v4.1-flash-1017 | escapement | 5/5 | 2.438 | 133.8 |
| normal | deepseek-v4.1-flash-1017 | median-gap | 5/5 | 2.554 | 282.5 |
| fast-service-tier | deepseek-v4.1-flash-1017 | escapement | 5/5 | 2.458 | 118.9 |
| fast-service-tier | deepseek-v4.1-flash-1017 | median-gap | 5/5 | 2.578 | 286.5 |
| ultrafast | deepseek-ai/deepseek-v4.1-flash-1017-ultrafast | escapement | 5/5 | 5.350 | 725.0 |
| ultrafast | deepseek-ai/deepseek-v4.1-flash-1017-ultrafast | median-gap | 5/5 | 0.275 | 1447.8 |

Notes:

- **fast-service-tier showed no effect.** With `service_tier: "fast"` the responses never echoed a service tier, and latencies are indistinguishable from the `normal` mode (TTFT within ~0.02–0.06 s, tok/s within noise).
- **ultrafast TTFT is prompt-dependent in this sample:** ~0.24–0.28 s on median-gap but consistently ~5.3–5.5 s on all 5 escapement runs — worse than every other GMI mode on that prompt, despite ~725 tok/s once generation starts.

## OpenRouter fast routes (deepseek/deepseek-v4.1-flash-1017)

Provider serving was consistent across all runs of each route (from the `provider` field in the stream):

| Route | Served by | Prompt | n ok | Median TTFT (s) | Median tok/s |
|---|---|---|---|---|---|
| crusoe/fp8/fast | Crusoe | escapement | 5/5 | 0.525 | 475.6 |
| crusoe/fp8/fast | Crusoe | median-gap | 5/5 | 0.661 | 870.5 |
| modal/fast | Modal | escapement | 5/5 | 0.271 | 634.0 |
| modal/fast | Modal | median-gap | 5/5 | 0.271 | 1260.2 |
| morph/fast | Morph | escapement | 5/5 | 0.314 | 464.1 |
| morph/fast | Morph | median-gap | 5/5 | 0.235 | 1172.5 |
| particle-ai/us/fast | Particle AI | escapement | 5/5 | 0.319 | 351.8 |
| particle-ai/us/fast | Particle AI | median-gap | 5/5 | 0.252 | 750.9 |
| together/fast | Together | escapement | 5/5 | 0.233 | 406.7 |
| together/fast | Together | median-gap | 5/5 | 0.212 | 975.7 |

## Failures

- GMI: 30/30 runs succeeded (HTTP 200, no streaming errors).
- OpenRouter: 50/50 rows in openrouter-fast.jsonl succeeded — the 28 collected earlier plus the 22 appended this session (crusoe median-gap runs 4–5; morph/fast and particle-ai/us/fast, both prompts, runs 1–5).
- No failed requests, no missing metrics. Baseten was not called.

## Caveats

- All median-gap runs hit the 256-token cap (`finish_reason: length`), so their tok/s covers a full capped generation; all escapement runs ended naturally (`finish_reason: stop`).
- OpenRouter modal/fast, together/fast rows and the first 3 crusoe median-gap rows were collected in an earlier session with the same script parameters; the appended rows match their schema.

## Follow-up: novel prompt on GMI, plus ten more OpenRouter providers

Run date: 2026-12-10, data in [followup.jsonl](followup.jsonl) (written in one session by `followup_bench.py`).

- GMI normal and GMI ultrafast on the brief's quick-test prompt, "Write a novel of 1000 words": 4 runs each, streaming, reasoning left at default, `max_tokens: 1800`.
- Ten OpenRouter routes (Baseten excluded) on the same two comparison prompts as the main test: 4 runs each, `max_tokens: 256`, reasoning effort none.
- Definitions: tok/s after first token = `completion_tokens / (total_s − ttft_s)`; end-to-end tok/s = `completion_tokens / total_s`; content_chunks = streamed SSE chunks carrying content. "Best" TTFT is the minimum, "best" tok/s the maximum.

### GMI on "Write a novel of 1000 words"

| Target | n ok | TTFT med (s) | TTFT best (s) | tok/s post-1st med | tok/s post-1st best | tok/s e2e med | tok/s e2e best | content chunks med (range) |
|---|---|---|---|---|---|---|---|---|
| gmi-normal | 4/4 | 1.364 | 1.265 | 462.9 | 527.1 | 329.1 | 378.5 | 752 (677–821) |
| gmi-ultrafast | 4/4 | 2.838 | 0.245 | 710.5 | 714.6 | 403.4 | 633.5 | 48 (45–52) |

Notes:

- Reasoning was on by default: gmi-normal spent 260–343 reasoning tokens per run, gmi-ultrafast 260 on every run. One gmi-normal run hit the 1800-token cap (`finish: length`); all ultrafast runs ended naturally.
- **gmi-ultrafast burst behavior:** only ~45–52 content chunks carry ~1.3k–1.5k tokens, so tok/s after the first token (~710) far overstates the real delivery rate; end-to-end tok/s (median ~403, and as low as 194 in one run) is the honest figure. TTFT was also bimodal — one run at 0.245 s, the others ~2.4 s and ~5.3–5.4 s.
- gmi-normal streamed fine-grained (677–821 chunks), so its post-first-token and end-to-end tok/s are close.

### OpenRouter: other providers on escapement and median-gap

Each route was served by a single provider on every successful run (from the stream's `provider` field): wafer/us → **Wafer**, relace/fp4 → **Relace**, modelrun/fp4 → **ModelRun**, river → **River**, cohere/fp8 → **Cohere**, fireworks → **Fireworks**, deepinfra/fp8 → **DeepInfra**, mistral/fp8 → **Mistral**, together → **Together**, modal → **Modal**. All runs reported the model as `deepseek/deepseek-v4.1-flash-1017`.

| Route | Prompt | n ok | TTFT med/best (s) | tok/s post-1st med/best | tok/s e2e med/best | chunks med (range) |
|---|---|---|---|---|---|---|
| wafer/us | escapement | 4/4 | 0.526 / 0.399 | 129.7 / 139.3 | 97.3 / 99.0 | 90 (82–95) |
| wafer/us | median-gap | 4/4 | 0.544 / 0.467 | 150.1 / 216.9 | 111.7 / 149.1 | 52 (49–56) |
| relace/fp4 | escapement | 4/4 | 0.664 / 0.498 | 182.4 / 188.3 | 111.2 / 122.9 | 5 (5–6) |
| relace/fp4 | median-gap | 4/4 | 0.966 / 0.688 | 397.9 / 778.9 | 172.2 / 182.8 | 5 (5–5) |
| modelrun/fp4 | escapement | 4/4 | 0.856 / 0.627 | 97.8 / 138.7 | 63.1 / 92.9 | 19 (17–19) |
| modelrun/fp4 | median-gap | 4/4 | 0.900 / 0.814 | 223.8 / 390.5 | 129.1 / 153.9 | 22 (22–24) |
| river | escapement | 4/4 | 0.602 / 0.491 | 130.1 / 132.1 | 91.9 / 98.3 | 91 (91–91) |
| river | median-gap | 4/4 | 0.491 / 0.380 | 280.6 / 304.8 | 184.5 / 205.1 | 53 (53–53) |
| cohere/fp8 | escapement | 4/4 | 0.296 / 0.264 | 76.2 / 83.3 | 68.9 / 74.1 | 88 (86–96) |
| cohere/fp8 | median-gap | 4/4 | 0.291 / 0.270 | 168.2 / 187.7 | 141.9 / 154.9 | 56 (51–58) |
| fireworks | escapement | 4/4 | 0.577 / 0.464 | 169.0 / 176.0 | 114.1 / 117.5 | 90 (83–97) |
| fireworks | median-gap | 4/4 | 0.510 / 0.478 | 265.7 / 278.0 | 174.0 / 177.1 | 72 (72–74) |
| deepinfra/fp8 | escapement | 4/4 | 0.379 / 0.331 | 101.3 / 106.7 | 83.3 / 85.0 | 22 (22–24) |
| deepinfra/fp8 | median-gap | 4/4 | 0.492 / 0.408 | 220.8 / 232.3 | 155.2 / 169.2 | 25 (24–25) |
| mistral/fp8 | escapement | 4/4 | 0.445 / 0.431 | 204.9 / 215.0 | 139.5 / 148.0 | 86 (79–89) |
| mistral/fp8 | median-gap | 4/4 | 0.483 / 0.429 | 453.5 / 487.9 | 233.6 / 266.7 | 55 (54–57) |
| together | escapement | 4/4 | 0.502 / 0.304 | 173.2 / 181.7 | 123.0 / 146.0 | 94 (79–97) |
| together | median-gap | 4/4 | 0.454 / 0.276 | 345.3 / 407.9 | 204.1 / 256.6 | 54 (52–56) |
| modal | escapement | 2/4 | 0.654 / 0.644 | 132.3 / 136.0 | 92.1 / 92.8 | 88 (83–93) |
| modal | median-gap | 4/4 | 0.622 / 0.618 | 223.6 / 229.8 | 137.5 / 147.2 | 54 (52–56) |

Chunking caveat: relace (~5 chunks), modelrun and deepinfra (~17–25 chunks) batch their streamed output the same way GMI ultrafast does, so their tok/s after the first token overstates real delivery speed — compare against the end-to-end column. River, Cohere, Fireworks, Mistral, Together, Wafer and Modal stream at ~50–97 chunks, where the two measures are closer.

### Failures (follow-up)

- `openrouter:modal` escapement runs 2 and 3: HTTP 429, "deepseek/deepseek-v4.1-flash-1017 is temporarily rate-limited upstream" (OpenRouter provider error). The script does not retry, so modal escapement finished with 2/4 successful runs; its medians above are over those 2 runs.
- Everything else succeeded: 86/88 rows ok, no other HTTP errors, no missing metrics.
