# R9700 benchmark index

Guided entry point for measurements on the Radeon AI PRO R9700 (32 GB,
gfx1201). For the current daemon setup and headline numbers, start with the
[root README](../../README.md).

Each focused report sits beside its raw JSONL/JSON/text records. The
[chronological results log](r9700.md) contains later engine, model,
quantisation and concurrency runs that were not split into dated files.

## Current production set and why

The current production/default set is **`qwen4`: Qwen4-35B-A3B, stock,
IQ4R-V4-DFlash2 on Radiance 2.5.0** — 262,144 context, int8 KV, four
sequence slots, 160 MiB headroom, one R9700. It is the default for the best
measured balance of end-to-end speed and usable context, not because it was
clearly smartest on the small quality benchmark:

| Setup | Role | Mini50 | Agent time | What it means |
|---|---|---:|---:|---|
| Radiance 2.5.0 stock Qwen4-35B-A3B IQ4R-V4-DFlash2, 221k | **Default `qwen4`** (now 262k) | 45/50 | **1h04m49s** | Fastest, 262k verified, two tasks behind quality leaders |
| Radiance 2.5.0 uncensored Qwen4-35B-A3B IQ4R-V4-DFlash2, 262k | On-demand `qwen4-heretic` | **47/50** | 2h04m33s | Tied top quality; 3/100 refusals; ~2× wall time vs stock |
| Swift Qwen4-35B-A3B Q4_K_XL, **no LoRA**, llama.cpp r486 | Not deployed | **47/50** | 1h22m52s | Tied top; never the configured `swift-q4` fallback |
| Swift Qwen4-35B-A3B Q4_K_XL + **Heretic LoRA**, low reasoning | Removed 2026-12-22 | 40/50 | 1h02m15s | Former fallback shape; tool-call issues |
| Qwen4-35B-A3B Heretic IQ4_XS + V2, llama.cpp r453, 221k | Earlier default | 44/50 | 1h45m25s | Not smarter than stock Radiance |
| Strata v0.2.30 Qwen4 Ultra, 221k | Not deployed | 44/50 | 1h43m14s | Slower and lower score |

Key points to keep in mind:

- A 2-task gap in one 50-task run is not a stable intelligence ranking.
- The old llama.cpp Heretic IQ4_XS + V2 setup scored 44/50, one task below
  stock Radiance; it was not consistently smarter despite individual prompts
  where it looked better. On the tiny 3-task SWE-bench Live slice it did score
  3/3 versus Radiance 2/3 — one task on three tasks proves little.
- Q4_K_XL has better measured KLD than IQ4_XS (0.0375 vs 0.0612), and the
  [community quantisation note](r9700.md#community-quantisation-note-qwen4-trunk-precision-2026-12-15)
  suggests the current Radiance pack trunk precision could be improved with
  Radiance 2.6.0+ and a BF16-hyper-connection recipe. The `iq4r-v4-df2-1215.rad`
  pack was smoke-tested on 2026-12-17: 2.10.1 refuses IQR trellis MoE models on
  gfx1201, while 2.9.0 loads it at 262k with four sequences; no mini50 or
  long-context gate yet. See the
  [smoke-test log](r9700.md#iqr-v4-1215-pack-smoke-test-2026-12-17).
- **Parked, not tested yet:** a higher-quant Radiance pack (for example
  `iq4r-l-df2` or a Q5+ pack) with some routed experts offloaded to system
  RAM/NVMe. Radiance's expert-tiered/disk-tier path is currently blocked by
  upstream issues (#1346/#1349/#1347/#1348, 2.10.1 gfx1201 IQR trellis
  regression #1343/#1361/#1340, and 2.9.0 long-prefill fault #1381); revisit
  after a fixed 2.10.x/2.11 release. See [open questions](../open-questions.md).
- No matched 262k stock-vs-uncensored run exists yet. See the
  [full mini50 table](r9700.md#mini50-comparison-across-r9700-runs-2026-12-14).

## Focused reports

| Report | Date | What it covers |
|---|---|---|
| [First load](first-load.md) | 2026-12-07 | Arrival state, gfx1201 image rebuild, boot-order fix, first smoke requests |
| [Baseline](baseline-2026-12-07.md) | 2026-12-07 | Qwen3.6-35B-A3B Heretic IQ4_XS depth sweep, two slots, first quality check |
| [Two-slot collapse](two-slot-collapse-2026-12-07.md) | 2026-12-07 | Prefill starvation and KV-capacity failure with two concurrent requests |
| [Backend A/B](ab-2026-12-07.md) | 2026-12-07 | Official ROCm, Vulkan and rdna-boosts r442 on Qwen3.6-35B-A3B Heretic IQ4_XS |
| [r442 gates](r442-gates-2026-12-07.md) | 2026-12-07 | Greedy parity, concurrency probes, mini50 and deployment soak |
| [Qwen4 Q3 fit](qwen4-fit-2026-12-07.md) | 2026-12-07 | Qwen4-35B-A3B Q3 fit check at 262k context |
| [Bring-up day report](bringup-report-2026-12-07.md) | 2026-12-07 | One-day summary of arrival, baseline, backend A/B and first gate |

## Chronological log drilldowns

The [R9700 results log](r9700.md) is the full record. Jump to:

- [Qwen3.6 baseline and backends](r9700.md#qwen36-baseline-and-backends)
- [Concurrency and quality gates](r9700.md#concurrency-and-quality-gates)
- [Qwen4 IQ4_XS and MTP](r9700.md#qwen4-35b-a3b-heretic-iq4_xs-and-mtp)
- [V2 adapter trial](r9700.md#qwen4-35b-a3b-heretic-iq4_xs--v2-adapter-trial)
- [Radiance 2.5.0 patched build](r9700.md#radiance-250-patched-build-2026-12-08-night)
- [r480/r483 candidate study](r9700.md#r480r483-candidate-study-2026-12-11)
- [Swift Qwen4-35B-A3B IQ4_XS versus Qwen4-35B-A3B Heretic IQ4_XS + V2](r9700.md#swift-qwen4-35b-a3b-iq4_xs-versus-qwen4-35b-a3b-heretic-iq4_xs--v2-2026-12-13)
- [Swift Q4_K_XL full-context fit](r9700.md#swift-q4_k_xl-full-context-fit-2026-12-13)
- [Swift Q4_K_XL mini50 gate](r9700.md#swift-q4_k_xl-mini50-gate-2026-12-13)
- [Strata Qwen4 Ultra full-context fit](r9700.md#strata-qwen4-ultra-full-context-fit-2026-12-13)
- [Swift Heretic LoRA: Q4 versus Q5](r9700.md#swift-heretic-lora-q4-versus-q5-full-context-fit-2026-12-14)
- [Swift tool-call diagnostics](r9700.md#swift-tool-call-diagnostics-and-quant-control-2026-12-14)
- [Swift Q4 + Heretic GPU-resident experts](r9700.md#swift-q4--heretic-with-gpu-resident-experts-2026-12-14)
- [Radiance at 221,184 context and mini50](r9700.md#radiance-at-221184-context-and-mini50-2026-12-14)
- [256k context bump on default qwen4](r9700.md#256k-context-bump-on-radiance-stock-qwen4-35b-a3b-2026-12-14)
- [Mini50 comparison across R9700 runs](r9700.md#mini50-comparison-across-r9700-runs-2026-12-14)
- [Radiance uncensored pack mini50](r9700.md#radiance-uncensored-pack-mini50-2026-12-15)
- [Community quantisation note: Qwen4 trunk precision](r9700.md#community-quantisation-note-qwen4-trunk-precision-2026-12-15)
- [Thinking concurrency test](r9700.md#thinking-concurrency-test-2026-12-15)
- [IQR-V4 1215 pack smoke test](r9700.md#iqr-v4-1215-pack-smoke-test-2026-12-17)

## Historical default-model timeline

Older notes called the then-default serving entry “production”. It changed
several times, so use this table instead of assuming one baseline:

| Window | Then-default model + size + variant | Runtime / context |
|---|---|---|
| Through 2026-12-07 15:38 | **Qwen3.6-35B-A3B Heretic IQ4_XS** | 6700 XT default and initial R9700 baseline on upstream b11804 (131,072 ctx, DSpark + n-gram, 24 CPU expert layers). Switched to rdna-boosts r442 at 15:38 with `-ib 256`. |
| 2026-12-07 15:38 to ~20:03 | **Qwen3.6-35B-A3B Heretic IQ4_XS** | rdna-boosts r442, 131,072 ctx, DSpark + n-gram, one slot. |
| 2026-12-07 ~20:03 to ~20:16 | **Qwen4-35B-A3B Heretic IQ4_XS** (no V2 adapter) | The newly added `qwen4` entry: rdna-boosts r442, 131,072 f16 KV, MTP max 2, one slot. V2 adapter trial ran at ~20:15. |
| 2026-12-07 ~20:16 to 2026-12-14 evening | **Qwen4-35B-A3B Heretic IQ4_XS + V2 DenseOnly LoRA (scale 1.5)** | Live `qwen4-v2` entry (renamed to `qwen4` on 2026-12-08 ~13:22). Initially 131,072 f16 KV; raised to 221,184 q8_0 KV during 2026-12-08 morning. MTP max 2, one slot; rdna-boosts r442 → r453 (2026-12-08) → r486 (2026-12-11). |
| 2026-12-14 evening to present | **Radiance 2.5.0 stock Qwen4-35B-A3B IQ4R-V4-DFlash2** | 221,184 ctx, then 262,144 ctx with int8 KV and four sequence slots; one R9700. |

Caveats from the daemon history:

- The checked-in gateway default and `env.example` still said `qwen3.6` until
  2026-12-09 00:46 (infrastructure commit `897b0cd`), while the live
  benchmark notes route live traffic to `qwen4-v2` during the Dec 7–8
  window. Treat “production” in notes from that window as the active serving
  entry described by the document, not necessarily the repo default.
- From 2026-12-15, **Qwen4-35B-A3B uncensored IQ4R-V4-DFlash2** (`qwen4-heretic`)
  and **Swift Qwen4-35B-A3B Q4_K_XL + Swift Heretic LoRA** (`swift-q4`) were
  on-demand options; neither replaced the stock Radiance `qwen4` default.
  `swift-q4` and the Glimmer entries were removed from daemon's serving
  config on 2026-12-22.

## Reading the numbers

- **Prefill / input tok/s** measures reading a prompt. **Decode / output
  tok/s** measures generated tokens. Agent-run rates are weighted by tokens
  and inference time across saved trajectories.
- **SWE-bench Verified Mini** is a 50-task subset. One run per setup cannot
  establish a quality ranking; a few tasks of difference are within sample
  noise.
- VRAM, junction temperature and power are sampled maxima. They are not
  continuous measurements or proof of safe sustained operation.
- Comparisons labelled "reasonably controlled" change one setting.
  Complete-setup rows compare different weights, engines, placements or
  context settings and describe what could be deployed, not a single cause.
- Historical RDNA2 measurements live in [../../rdna2/README.md](../../rdna2/README.md).
