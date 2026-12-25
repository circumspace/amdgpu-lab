# amdgpu-lab

Field notes and reproducible benchmarks for local LLM inference on AMD Radeon
GPUs. The current focus is the 32 GB **Radeon AI PRO R9700** (RDNA4,
gfx1201) in the daemon host. Results on this card are labelled R9700;
the older RX 6700 XT (RDNA2) and third-party RDNA3 notes are kept as history.

Source repository:
[`circumspace/amdgpu-lab`](https://git.circum.space/circumspace/amdgpu-lab).

## What the R9700 can do

A 35B-parameter mixture-of-experts model, **Qwen4-35B-A3B**, fits fully on one
32 GB R9700 with a long context window and a speculative drafter. In the
recorded runs:

- **Qwen4-35B-A3B stock IQ4R-V4-DFlash2** on Radiance 2.5.0 ran with
  **262,144 context**, int8 KV, four sequence slots and 160 MiB GPU headroom.
  A near-limit probe read **261,050 prompt tokens** and returned the marker in
  18 output tokens (8,876.7 prefill / 250.3 decode tok/s), peaking at
  31.33 GiB VRAM and 90 °C junction.
- SWE-bench Verified Mini (50 tasks, one worker, 4,096 max output tokens per
  turn) recorded **45/50 resolved** for stock Radiance at 221,184 context
  (350.05 output / 8,252 input tok/s, 1h04m49s, 29.58 GiB / 104 °C) and
  **47/50** for the uncensored Radiance pack at 262,144 context
  (270.86 output / 8,218 input tok/s, 2h04m33s, 31.32 GiB / 105 °C).
- A pure-thinking concurrency probe reached **603.9 tok/s aggregate** at four
  concurrent streams versus 251.8 tok/s for one stream; requests above four
  queued behind the four-sequence limit.

These are single-run measurements with sampled telemetry, not sustained
throughput guarantees. See [the benchmark index](rdna4/benchmarks/README.md)
and the full [R9700 results log](rdna4/benchmarks/r9700.md).

### Quick start for R9700

The full path is in [R9700 quick start](rdna4/quickstart.md): required hardware
and RAM, building the patched Radiance 2.5.0 image, downloading the model,
starting the server, smoke-testing it and the production config. In short, you
need an R9700 with gfx1201, native `amdgpu` support (no HSA override), ~24 GiB
free host RAM and ~43 GB of disk for the model:

1. Build [Spizzerp/qwen4-35b-a3b-r9700-radiance](https://github.com/Spizzerp/qwen4-35b-a3b-r9700-radiance)
   (`./build.sh`).
2. Download [davetha/Qwen4-35B-A3B-Radiance-IQ4R-V4-DFlash2](https://huggingface.co/davetha/Qwen4-35B-A3B-Radiance-IQ4R-V4-DFlash2)
   (`qwen4-35b-a3b-iq4r-v4-df2.rad`, 42.8 GB).
3. Run `MODEL_DIR=~/models/radiance ./run.sh` and call
   `http://127.0.0.1:18999/v1/chat/completions` with model `qwen4`.

**Important:** use the patched Radiance 2.5.0 build. Radiance 2.10.1 currently
fails to load IQR trellis MoE models on gfx1201, and 2.9.0 has an open
long-prefill memory-fault report; both are documented in the
[IQR-V4 1215 smoke test](rdna4/benchmarks/r9700.md#iqr-v4-1215-pack-smoke-test-2026-12-17).

### Current production set and why

The current production/default set is **`qwen4`: Qwen4-35B-A3B, stock,
IQ4R-V4-DFlash2 on Radiance 2.5.0** — 262,144 context, int8 KV, four sequence
slots, 160 MiB GPU headroom, one R9700. It is the default because it gave the
best measured balance of end-to-end speed and usable context on this card, not
because it won the quality table:

- **Why this one:** fastest recorded agent run (1h04m49s mini50), highest
  throughput (350.05 output / 8,252 input tok/s), confirmed near-limit
  262,144-token context (261,050 prompt tokens) and four-stream capacity.
- **Quality tradeoff:** it resolved 45/50 on mini50. Swift Qwen4-35B-A3B
  **Q4_K_XL without LoRA** on llama.cpp r486 and **Radiance 2.5.0 uncensored**
  Qwen4-35B-A3B IQ4R-V4-DFlash2 tied higher at 47/50. That is a two-task gap in
  one 50-task run — not a decisive intelligence difference.
- **Why the higher scores are not the default:** Swift's run was 1h22m52s and
  the no-LoRA setup is not the configured fallback; uncensored Radiance took
  2h04m33s (about twice the wall time), peaked at 31.32 GiB and had 3/100
  refusals in preflight.
- **Old llama.cpp setup:** Qwen4-35B-A3B Heretic IQ4_XS + V2 scored 44/50,
  one task below stock Radiance and slower (1h45m25s). It was not smarter on
  mini50, despite sometimes feeling better in individual prompts.
- **Configured fallback, then removed:** `swift-q4` used Swift Q4_K_XL +
  Swift Heretic LoRA; that LoRA configuration scored 40/50 in the
  low-reasoning run and had tool-call problems. It was removed from
  daemon's serving config on 2026-12-22 with Glimmer; the files remain on
  daemon. The 47/50 Swift result never applied to the fallback.

The quality evidence is limited: one 50-task run per setup, no matched
262,144-context stock-versus-uncensored comparison, and a community report
suggests the current Radiance packs may have weaker trunk precision than a
newer Radiance 2.6.0+ recipe. The `iq4r-v4-df2-1215.rad` pack was downloaded
and smoke-tested on 2026-12-17: Radiance 2.10.1 refuses IQR trellis MoE models
on gfx1201, while 2.9.0 loads it at 262k with four sequences; no mini50 or
long-context gate has run yet. See the
[R9700 log](rdna4/benchmarks/r9700.md#iqr-v4-1215-pack-smoke-test-2026-12-17).
Treat “which is smarter” as unresolved beyond these small mini50 samples.

## Current daemon setup (R9700)

The daemon serves one model at a time through an OpenAI-compatible gateway.
The live configuration is kept beside this repo in
`../infrastructure/daemon/llm/`.

| Role | Request name | Model + size + variant | Engine and placement | Context |
|---|---|---|---|---:|
| Default | `qwen4` | Qwen4-35B-A3B, stock, IQ4R-V4-DFlash2 | Radiance 2.5.0 on one R9700, i8 KV, four sequences | 262,144 |
| On-demand uncensored | `qwen4-heretic` | Qwen4-35B-A3B, uncensored (OpenUncensored rank-2 directional ablation), IQ4R-V4-DFlash2 | Radiance 2.5.0 on one R9700, i8 KV, four sequences | 262,144 |

`qwen4` aliases: `:fast` disables thinking; `:private` removes server-side and
client-supplied tools; `:private-fast` does both. `qwen4-heretic` mirrors
those aliases. Only one model is resident: requesting
another model unloads the current one. Older benchmark reports document
earlier defaults; see the [historical default-model
timeline](rdna4/benchmarks/README.md#historical-default-model-timeline).
`swift-q4` was removed from daemon's serving config on 2026-12-22; its
launcher and model files remain on daemon.

### SWE-bench Verified Mini: quality and speed

| Setup | Resolved | Output tok/s | Input tok/s | Agent time | Peak VRAM / junction |
|---|---:|---:|---:|---:|---:|
| Qwen4-35B-A3B Swift Q4_K_XL, **no LoRA**, llama.cpp r486, 221,184 ctx | **47/50** | 149.81 | 1,548.01 | 1h22m52s | 29.91 GiB / 106 °C |
| Qwen4-35B-A3B uncensored IQ4R-V4-DFlash2, Radiance 2.5.0, 262,144 ctx | **47/50** | 270.86 | 8,218.16 | 2h04m33s | 31.32 GiB / 105 °C |
| Qwen4-35B-A3B stock IQ4R-V4-DFlash2, Radiance 2.5.0, 221,184 ctx | 45/50 | 350.05 | 8,252.02 | **1h04m49s** | 29.58 GiB / 104 °C |
| Qwen4-35B-A3B Heretic IQ4_XS + V2, llama.cpp r453, 221,184 ctx | 44/50 | 135.81 | 1,780.38 | 1h45m25s | 25.03 GiB / 105 °C |
| Strata v0.2.30, Qwen4 Ultra pack, 221,184 ctx, i8 KV | 44/50 | 117.10 | 1,596.91 | 1h43m14s | 31.03 GiB / 105 °C |
| Qwen4-35B-A3B Swift Q4_K_XL + **Heretic LoRA**, low reasoning | 40/50 | 145.13 | 1,484.91 | 1h02m15s | 30.75 GiB / 103 °C |

One run per setup; the 50-task subset is small. The 47/50 Swift result does
**not** describe the removed `swift-q4` fallback, which uses the Heretic
LoRA (40/50). [Full comparison and
caveats](rdna4/benchmarks/r9700.md#mini50-comparison-across-r9700-runs-2026-12-14).

## Benchmark drilldowns

Start with the [R9700 benchmark index](rdna4/benchmarks/README.md) for the
focused run reports, raw records and links into the chronological log.

Focused reports:

- [First load and arrival fixes](rdna4/benchmarks/first-load.md) — 2026-12-07
- [Qwen3.6-35B-A3B Heretic IQ4_XS baseline](rdna4/benchmarks/baseline-2026-12-07.md) — depth sweep and two slots
- [Two-slot prefill starvation](rdna4/benchmarks/two-slot-collapse-2026-12-07.md) — concurrent-prompt collapse
- [Backend A/B](rdna4/benchmarks/ab-2026-12-07.md) — ROCm, Vulkan and rdna-boosts
- [r442 gates](rdna4/benchmarks/r442-gates-2026-12-07.md) — sanity, long generation, soak
- [Qwen4 Q3 fit](rdna4/benchmarks/qwen4-fit-2026-12-07.md) — 262k fit check
- [Bring-up day report](rdna4/benchmarks/bringup-report-2026-12-07.md) — one-day overview
- [Full R9700 results log](rdna4/benchmarks/r9700.md) — Qwen4, Radiance, Swift, Strata, mini50 comparisons, quant note, concurrency

## Repo layout

```
rdna4/                 Radeon AI PRO R9700 (gfx1201) — current card
  quickstart.md        shortest path to serving Qwen4 on one R9700
  specs/r9700.md       card facts
  bringup.md           historical bring-up plan and runbook
  expectations.md      pre-arrival predictions, kept for comparison
  open-questions.md    current unresolved questions
  benchmarks/          measured results, raw records and run index
  runs/                sweep and probe scripts, Containerfiles
rdna2/                 RX 6700 XT (gfx1031) — historical archive
rdna3/                 RX 7900 XTX — historical third-party references
projects/              external projects inspected, with verdicts
firmware/              on-card firmware notes and imported Astra analysis
docs/                  cross-cutting notes (Worm scheduler, Bonsai method)
```

### Historical hardware

- **RDNA2 — RX 6700 XT 12 GB:** the card before the R9700. Qwen3.6/Qwen3.8/Qwen4
  trials, Bonsai checks, host specs and earlier sweeps are in
  [`rdna2/`](rdna2/README.md). RDNA2 results do not transfer to RDNA4.
- **RDNA3 — RX 7900 XTX:** never purchased; third-party references only in
  [`rdna3/`](rdna3/benchmarks/third-party.md).

## Two tracks

1. **Inference** — measurable local LLM serving on Radeon cards: engines,
   quantisation, speculation, context capacity, concurrency and agent quality.
2. **Firmware and scheduling** — longer-horizon work on tinygrad's Worm
   persistent scheduler and on-card PSP/firmware execution. See
   [docs/worm.md](docs/worm.md) and [firmware/README.md](firmware/README.md).

## Notes for local agents

When checked out alongside `infrastructure/`, the live gateway, swap scheduler
and inference configuration are at `../infrastructure/daemon/llm/` and
`../infrastructure/inventory/fra6.yaml`.
