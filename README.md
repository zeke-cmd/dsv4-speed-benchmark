# DeepSeek V4.1 Flash speed benchmark

Streaming speed comparison of DeepSeek V4.1 Flash (`deepseek/deepseek-v4.1-flash-1017`) served by different providers and service tiers, measured on 10 December 2026.

**Published report:** https://puri-adityakumar.github.io/dsv4-speed-benchmark/

## What was measured

Two shared prompts (a watch-escapement explanation and a median-gap Python function), both capped at `max_tokens: 256`, plus a brief "Write a novel of 1000 words" prompt run on GMI only. Every request was streamed, `temperature: 0`. For each run the harness recorded time to first token (TTFT), tok/s after the first token, and end-to-end tok/s = completion tokens / total time.

The headline rankings are built from medians over successful runs per prompt, averaged across the two shared prompts. Two metrics are reported because they disagree in an instructive way:

- **End-to-end tok/s** rewards providers that start delivering immediately.
- **tok/s after the first token** overstates delivery when a provider buffers the answer and sends it in a burst — GMI ultrafast did exactly that on the explanation prompt, so read both tables.

## Repository layout

| Path | What it is |
|---|---|
| `docs/index.html` | The published report (served by GitHub Pages from `/docs`). |
| `METHODS.md` | Method: prompts, parameters, metric definitions, caveats. |
| `SUMMARY.md` | Working session notes produced while running the benchmarks. |
| `bench.py` | Main harness: Mistral (direct) and OpenRouter default routing. |
| `gmi_bench.py` | GMI harness: normal, requested fast service tier, ultrafast. |
| `or_fast_finish.py` | Top-up script that completes missing OpenRouter fast-route runs. |
| `followup_bench.py` | Follow-up harness: novel prompt on GMI, plus ten standard OpenRouter routes. |
| `analyze.py` | Recomputes every published table from the raw JSONL files. Run `python3 analyze.py`. |
| `results.jsonl` | Raw runs: Mistral (direct) and OpenRouter default routing. |
| `gmi.jsonl` | Raw runs: GMI normal / fast tier / ultrafast. |
| `openrouter-fast.jsonl` | Raw runs: OpenRouter fast-tagged routes (together, morph, modal, particle-ai, crusoe). |
| `openrouter-providers.jsonl` | Exploratory OpenRouter default-routing run; the serving provider changed per run, so it is kept as raw data only and is not ranked. |
| `followup.jsonl` | Raw runs: novel prompt on GMI + ten standard OpenRouter routes. |

## Reading the raw results

Each `.jsonl` file holds one JSON object per line, one line per request. Fields of interest:

- `ok` — request succeeded; medians use successful runs only.
- `ttft_s` — time to first streamed token (seconds).
- `total_s` — total wall-clock time of the request.
- `completion_tokens` — tokens returned (the median-gap prompt hit the 256-token cap, `finish: "length"`).
- `finish` — `stop` (natural end) or `length` (token cap).
- `tok_s` / `tok_s_after_first` — `completion_tokens / (total_s - ttft_s)`.
- `tok_s_end_to_end` — `completion_tokens / total_s`.
- `served` / `resp_model` — the provider and model id reported back by the API.

`python3 analyze.py` prints the detailed per-prompt medians, both headline rankings, and a check of the published values against the recomputed ones.

## Re-running

The scripts are stdlib-only Python 3. Keys and the GMI endpoint are read from the environment and are never stored in this repository:

- `OPENROUTER_API_KEY` — OpenRouter.
- `MISTRAL_API_KEY` via a local `.env` (see `bench.py`) — Mistral direct.
- `GMI_BASE_URL` — base URL of the GMI endpoint. It is kept private at GMI's request and must be supplied by whoever re-runs the GMI tests; the scripts append `/v1/chat/completions`.
- `GMI_API_KEY`, or a local `.gmi_key` file (gitignored) — GMI key.

Example:

```sh
export OPENROUTER_API_KEY=...      # OpenRouter runs
export GMI_BASE_URL=https://<your-private-gmi-endpoint>
export GMI_API_KEY=...             # GMI runs
python3 gmi_bench.py               # writes gmi.jsonl
python3 analyze.py                 # recomputes the published tables
```

## Notes and limitations

- **Baseten was not tested.**
- A requested GMI `fast` service tier behaved like normal (latencies indistinguishable from the normal mode), so it is reported under mode `normal`.
- OpenRouter exposes fast-tagged endpoints, not ultrafast tiers; GMI is the only provider with an ultrafast mode here.
- One snapshot, one day (2026-12-10), one client/network, no retries; standard OpenRouter routes used 4 runs per prompt vs 5 elsewhere.
- The GMI endpoint URL is intentionally absent from this repository.
