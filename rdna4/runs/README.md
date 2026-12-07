# R9700 baseline sweep harness

Implements bring-up steps 2/6/8 for the production model on the production
image: occupied-depth prefill/decode, speculation on/off, one vs two slots,
per-run telemetry, needle recall at every depth. See
[../bringup.md](../bringup.md) for what the numbers must be compared against.

## Files

- `sweep-r9700.py` — the harness (python3 stdlib only, runs on the daemon).
- `sweep-models.yaml` — llama-swap model entries to append under `models:`
  in `~/llm/swap/config.yaml`. Hot-reloaded (`--watch-config`); production
  `qwen3.6` is untouched and reloaded by the harness when the sweep ends.

## Run

```sh
# on the daemon, after appending sweep-models.yaml to config.yaml:
python3 sweep-r9700.py                                        # spec on/off, depths 1k/32k/128k/240k
python3 sweep-r9700.py --models sweep262-np2 --depths 1024,32768,131072 --concurrent 2
```

Results land in `~/llm/sweep/results/<timestamp>/` as `runs.jsonl` (one record
per run, incl. telemetry peaks and recall) and `summary.md`.

## Method notes

- Occupied depth is the prompt: deterministic filler sized by a
  tokens-per-char calibration (two small probes; llama-swap does not proxy
  `/tokenize`), needle at ~10%, question at the end. The actual
  `prompt_tokens` of every run is recorded from its timings. Decode is
  measured on the generation that follows, greedy, thinking disabled per
  request.
- The needle doubles as the recall check (`recall_ok`); a speed number with
  `recall_ok: false` is not a win.
- Telemetry is sysfs sampled every 2 s during each request (VRAM, power,
  junction temp, current sclk) — no amd-smi dependency. Peaks are recorded
  per run so a throttling confound is visible.
- `--concurrent 2` fires two same-depth requests at the two-slot entry.
  With `-kvu` each slot sees the full 262144 window; the binding constraint
  is combined occupancy plus batch headroom (keep ≥ `-b` 2048 tokens free).
  Exceeding it thrashes the unified KV (~2 tok/s, "failed to find free space"
  in the server log) — measured 2026-12-07 at 2×131k and 2×130k.
- First request per model is a warmup that triggers the llama-swap load; its
  wall time and VRAM are printed separately and excluded from timed runs.
- 262144 configured context with q8_0 KV is a fit hypothesis (~11 GiB
  headroom was measured at 128k); the load-time VRAM print is the test.
- Concurrent runs automatically use a long generation (≥2048 tokens, essay
  prompt): a short answer decodes entirely inside the other slot's prefill
  and measures starvation, not steady-state dual decode. Per-request timings
  are recorded in `per_request`; a 502 (llama-swap unload/load race) is
  retried once after 15 s.
