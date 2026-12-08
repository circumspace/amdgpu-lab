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
- **Two-slot prefill starvation.** On r442 the 64k×2 short-answer probe
  improved from the baseline's worst observed ~2.5 tok/s to 138/130 tok/s
  per-request decode at `-ib 256`. These 17-token answers and one long-gen
  sample do not establish a general fix or steady-state aggregate rate.
  The long-gen sample used `-ib 64`, not 256. Test more workloads and
  concurrent latency; optional two-lane prefill remains untested. See
  [baseline investigation](benchmarks/two-slot-collapse-2026-12-07.md)
  and [r442 probes](benchmarks/r442-gates-2026-12-07.md).
- **Swap unload/load race.** A llama-swap model swap during the baseline
  tried to load 17.6 GiB while the previous model was still resident →
  device OOM, 502s until automatic retry. Transient, but worth a guard if
  swaps become frequent.
- **PSU cabling.** The invoice confirms a 750 W PSU, matching AMD's
  [minimum recommendation](https://www.amd.com/en/products/graphics/workstations/radeon-ai-pro/ai-9000-series/amd-radeon-ai-pro-r9700.html).
  Check the PSU's connectors and the card's supported 12V-2×6 cabling.
- **Full GPU residency and context.** The Qwen3.6 sweep loaded a 262144
  context with q8 KV and DSpark and recalled one needle at 245802 prompt
  tokens. Broader recall and quality at depth, and two-slot capacity and
  latency, remain open. The live Qwen3.6 configuration is 131072 and one
  slot. See [bringup.md](bringup.md).
- **ROCm vs Vulkan on gfx1201.** A first matched-flag, short-answer A/B was
  run; broader workloads and quality remain open. See
  [A/B](benchmarks/ab-2026-12-07.md).
- **RDNA boosts on RDNA4.** r442 was compared with upstream in that A/B and
  deployed for an overnight soak. Builds and ROCm versions differed; isolate
  components before attributing the result to specific kernels. Further
  work includes [llama-Frankenstein](../projects/README.md).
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
