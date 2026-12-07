# Open questions

- **Card purchase.** Resolved: a new Radeon AI PRO R9700 (RDNA4, gfx1201,
  32 GB) arrived 2026-12-07 and is installed in the daemon; first-load notes
  in [benchmarks/first-load.md](benchmarks/first-load.md). A second is a
  separate decision.
- **Quadlet boot ordering.** All three LLM services started before
  tailscaled had the IP up after the 2026-12-07 reboot; the gateway could
  not bind 100.123.43.50:4000 and llama-swap died on the dependency, taking
  production down until a manual restart. Fixed same day: `ExecStartPre`
  gates on the gateway (tailscale address present) and swap-build (DNS up),
  `TimeoutStartSec=600`. Verified on the attended boot at 12:57: all
  services auto-started, zero bind errors. A ~90 s boot stall remains from
  podman's network-online helper (`NetworkManager-wait-online.service` is
  masked; unmasking is the user's call).
- **Two-slot prefill starvation — resolved on r442.** The baseline's ~40×
  short-answer collapse and ~81 tok/s combined steady state are fixed by
  rdna-boosts r442's prompt-admission scheduling: 64k×2 probe 138/130 tok/s
  at `-ib 256`, long-gen ~194 combined. Promotion path: r442 + `-ib 256`.
  The optional two-lane-prefill patch is untested (needs a source build).
  Baseline-era details and the separate 262k capacity thrash (keep ≥
  batch-size headroom in unified KV) remain in
  [benchmarks/two-slot-collapse-2026-12-07.md](benchmarks/two-slot-collapse-2026-12-07.md)
  and [benchmarks/r442-gates-2026-12-07.md](benchmarks/r442-gates-2026-12-07.md).
- **Swap unload/load race.** A llama-swap model swap during the baseline
  tried to load 17.6 GiB while the previous model was still resident →
  device OOM, 502s until automatic retry. Transient, but worth a guard if
  swaps become frequent.
- **PSU cabling.** The invoice confirms a 750 W PSU, matching AMD's
  [minimum recommendation](https://www.amd.com/en/products/graphics/workstations/radeon-ai-pro/ai-9000-series/amd-radeon-ai-pro-r9700.html).
  Check the PSU's connectors and the card's supported 12V-2×6 cabling.
- **Full GPU residency and context.** Test Qwen3.6 heretic IQ4_XS at a
  configured 262,144 tokens with q8 KV and DSpark, at 32k, 128k and near
  256k occupied depth. Measure load and runtime VRAM, offload and recall,
  with speculation on/off and one/two slots. A different Q4_K_M setup has
  an R9700 near-256k report, subject to re-verification; our fit and quality
  are unmeasured. See [bringup.md](bringup.md).
- **ROCm vs Vulkan on gfx1201.** ROCm is officially supported on this exact
  card and upstream HIP ships WMMA FA for RDNA4, so the RDNA3 conflict is
  expected to resolve toward ROCm — but it still gets its own A/B.
- **RDNA boosts on RDNA4.** The fork's WMMA flash-attn, chunked-GDN and
  k-quant VDR work was first built and validated on RDNA4, and upstream's
  RDNA4 WMMA derives from it — the fork is the primary stack, not a back-port
  (r362, 2026-11-25). A/B a pinned release against matched
  upstream. See [Qwen3.6 results](../rdna2/benchmarks/qwen36.md) for the
  RDNA2 method, and llama-Frankenstein as the measured add-on layer above it
  (see [../projects/README.md](../projects/README.md)).
- **Speculation on RDNA4.** Re-test DSpark and n-gram draft lengths and MTP.
  Seven-token DSpark drafts lost on RDNA2 and the published RDNA3 result went
  the other way; nothing transfers. Quantized-target draft divergence
  (llama.cpp #25618) may bite here — verify greedy correctness without drafts.
- **Qwen3.8 Flash Next.** Retest VRAM, speed, tools, vision and broader agent
  quality. The [RDNA2 trial](../rdna2/benchmarks/qwen38.md) used a Q2 model
  with CPU-offloaded experts and has only small quality samples. On 32 GB the
  serving shape changes completely; the RDNA2 flags are a starting point only.
- **DaisyRose-27B.** New candidate (see [bringup.md](bringup.md)): needs a
  post-2026-11-12 llama.cpp build for the HIP Gated DeltaNet state leak, and
  the published thinking-mode sampling. Validate agent quality at IQ4 before
  trusting the BF16 benchmark delta.

The second RAM DIMM was installed: the 2026-10-28 measurements used 64 GiB
dual-channel at 3200 MT/s. The pending r123 plan is superseded by the measured
r126 and later matched-upstream comparisons; their RDNA2 verdicts are not a
substitute for an RDNA4 test.
