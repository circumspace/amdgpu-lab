# Open questions — R9700

Current default: **Qwen4-35B-A3B stock IQ4R-V4-DFlash2** on Radiance 2.5.0,
262,144 context, int8 KV, four sequence slots, one R9700. On-demand options
are **Qwen4-35B-A3B uncensored IQ4R-V4-DFlash2** (`qwen4-heretic`) and
**Swift Qwen4-35B-A3B Q4_K_XL + Swift Heretic LoRA** (`swift-q4`). Only one
model is resident; model switching is manual.

- **Qwen4 quant recipe.** The community report
  ([r/LocalLLM](https://www.reddit.com/r/LocalLLM/comments/1yjyil1/qwen435ba3b_quantisation_discovery_the_quants/),
  one 84-test agentic task, 1–2 runs per config) found Qwen4 trunk and
  hyper-connection precision matters more than routed-expert bits: keep
  q/k/v/o, delta-net projections and the shared expert at 8-bit, and
  hyper-connection mixers at BF16. Our davetha stock/uncensored packs use
  5-bit trunk inputs and FP8 hyper-connections. The upstream
  `StillDeadcode/qwen4-35b-a3b-iqr-v4` pack (BF16 hyper-connections/PLE,
  BF16 vision, 12.32M-token GPTQ calibration, `iq4r-v4-df2`, 40.52 GiB)
  requires Radiance 2.6.0+. Downloaded `iq4r-v4-df2-1215.rad` and smoke-tested
  on 2026-12-17: Radiance 2.10.1 refuses IQR trellis MoE kernels on gfx1201
  (upstream regressions #1343/#1361/#1340), while 2.9.0 loads it at 262k with
  four sequences and answers a short request. No mini50 or depth probe yet;
  2.9.0 also has an open gfx1201 long-prefill memory-fault report (#1381).
  Wait for a fixed 2.10.x before a real gate.
  See [quantisation note](benchmarks/r9700.md#community-quantisation-note-qwen4-trunk-precision-2026-12-15)
  and [smoke test](benchmarks/r9700.md#iqr-v4-1215-pack-smoke-test-2026-12-17).

- **Stock versus uncensored Radiance.** The uncensored OpenUncensored rank-2
  ablation pack resolved 47/50 on mini50 at 262,144 context; stock Radiance
  resolved 45/50 at 221,184. The runs differ in context and weights, so they
  do not isolate the ablation. Matched-context quality, refusal, vision and
  tool-call comparisons remain open.

- **Swift Q4_K_XL + Heretic fallback.** With thinking disabled, the LoRA
  missed explicit tool calls in smoke tests; low reasoning at a 1024-token cap
  passed 9/9 calls on a small sample. A full mini50 with the LoRA has not
  passed. Keep thinking enabled for tool use if this fallback is selected,
  and do not assume a required call is guaranteed.

- **Concurrency and long agent runs.** The pure-thinking test reached
  603.9 tok/s aggregate at four concurrent streams versus 251.8 tok/s at one;
  a fifth request queued behind the four-sequence limit. Tool-call loops,
  long coding sessions and mixed prefill/decode contention still need
  measurement. The earlier two-slot prefill-starvation findings were from
  Qwen3.6-35B-A3B Heretic IQ4_XS and may not describe the Radiance stack.

- **Thermal and power headroom.** Sampled peaks were 104–105 °C junction and
  298–328 W during agent work, above the card's reported 260 W cap in some
  samples. These are sampled maxima, not sustained measurements. Sustained
  soak behavior, undervolting/power limits and cooling remain untested.

- **Agent harness tuning.** The mini50 harness is a proxy for coding-agent
  work, not the pi/omp setup used day to day. Compare tuned prompts, tool
  behavior and any pi/omp-specific LoRA or sampling configuration against
  the recorded Qwen4 runs before drawing conclusions from small quality
  differences.

- **Higher-quant Radiance with experts in system RAM — parked, not tested.**
  We have not tested a stronger Radiance quant (for example `iq4r-l-df2` or a
  Q5+ pack) with some routed experts offloaded to system RAM/NVMe. The
  llama.cpp equivalents were tested: Swift Q4_K_XL / Q5_K_XL with
  `-ncmoe 24` (24 expert layers in RAM; Q4_K_XL without LoRA scored 47/50,
  while Q5 has no full mini50). On Radiance, the `expert_tiered`/disk-tier
  path is currently blocked by upstream performance and correctness issues
  (#1346/#1349/#1347/#1348), the 2.10.1 gfx1201 IQR trellis regression
  (#1343/#1361/#1340), and the 2.9.0 gfx1201 long-prefill memory-fault report
  (#1381). Revisit after a fixed Radiance 2.10.x/2.11 release; test
  `iq4r-l-df2` or a Q5+ pack with RAM experts on the 10-task mini50 subset
  against the fully-GPU IQ4R-V4 baseline. See the
  [IQR-V4 1215 smoke test](benchmarks/r9700.md#iqr-v4-1215-pack-smoke-test-2026-12-17).

- **Alternative engines and model packs.** Avalon, ZINC, Strata and
  llama-Frankenstein have R9700 claims or partial measurements; compare the
  same model, quant, prompts and context before replacing Radiance. Qwen3.8
  Flash Next and other models that fit in 32 GB remain candidates for
  separate tests.

- **Rollback and operations.** The previous Qwen4-35B-A3B Heretic IQ4_XS + V2
  configuration remains backed up on the daemon. A request for another model
  unloads the current one; this is manual selection, not automatic fallback.
  Boot-order gating and swap reliability are documented in
  [bringup.md](bringup.md) and [`.pre-r9700` notes](benchmarks/first-load.md).
