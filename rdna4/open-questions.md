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
- **r486 upgrade (2026-12-11).** Production moved r453 → r486
  (`v19-8e821c729-r486`, fork `8e821c729`); image
  `localhost/llm-swap:r486-rocm10.2-podman`. r486 carries r480's int8 GEMM
  (+3.6% Q4_K prefill at `-ub` 512/2048/4096, skips 1024) and r483's hipBLASLt
  BF16 route (Q6_K +21–30%, Q4_K +2.4% at ub 2048), plus MTP/WDDM
  changes. Production runs `-ub 1024`, which r480 skips; these Q4_K
  optimizations do not directly target the production IQ4_XS quant.
  The +3.6% Q4_K_XL prefill only lands at `-ub 512` or `-ub 2048`; the ub4096
  lesson (probe win didn't survive mini50) applies — re-gate before promoting.
  See [r9700.md](benchmarks/r9700.md) §r480/r483 candidate study.
- **CPU expert offload for UD-Q4_K_XL (2026-12-11).** Q4_K_XL halves the
  KLD gap vs BF16 (0.0375 vs IQ4_XS 0.0612) but needs ~+4 GB over IQ4_XS,
  which pushes 216k context over the 31.86 GiB card. `--n-cpu-moe N` moves
  the first N MoE layers' experts to system RAM, freeing VRAM for context.
  Precedents (all 32 GB RAM, 256k-class context): the 3090's 256K at
  `--n-cpu-moe 4` (23.5 GiB VRAM, 24 GB card); the 9070 XT 16 GB at 256k with
  `--n-cpu-moe 37` + a 9 GiB GPU-side expert cache (33/32 tok/s); the R9700
  at 262k with a 16 GiB expert cache (137–144 tok/s, Strata issue #8030).
  Candidate: UD-Q4_K_XL at 216k with a small `-ncmoe` (2–4) or a `--moe-cache-mib`
  GPU cache, keeping IQ4_XS's decode speed. Verify the KLD gain locally before
  switching. The 3090's data point (24 GB card, 256k, `--n-cpu-moe 4`) is the
  closest analogue to our 32 GB card.
- **Radiance uncensored pack and Qwen4 quant recipe (2026-12-15).**
  The DFlash2 uncensored Radiance pack (`davetha/Qwen4-35B-A3B-Uncensored-Radiance-IQ4R-V4-DFlash2`,
  OpenUncensored rank-2 directional ablation) completed a full mini50 at
  262144 context: **47/50 resolved**, 3 unresolved, 0 errors/empty, agent
  phase 2h04m33s, peak 31.32 GiB / 105 °C; production remains stock
  Radiance. A separate community report (u/PlasticRevenue4601, r/LocalLLM,
  one 84-test agentic task, 1–2 runs per config, R9700/Pi xhigh) found
  Qwen4's always-used trunk and hyper-connection precision matter more than
  routed-expert bits: 8-bit/calibrated trunk and BF16 hyper-connections,
  with 4-bit routed experts fine. Our davetha IQ4R-V4 stock/uncensored packs
  use 5-bit trunk inputs and FP8 hyper-connections; the official
  `StillDeadcode/qwen4-35b-a3b-iqr-v4` pack (BF16 hyper-connections/PLE,
  BF16 vision, 12.32M-token GPTQ calibration, `iq4r-v4-df2` 40.52 GiB,
  requires Radiance 2.6.0+) is a candidate to test at 262144 on the R9700,
  but has no uncensored equivalent in our files yet. Also still open:
  real pi/omp-use comparison and the pi/omp harness LoRAs; details and
  caveats are in [r9700.md](benchmarks/r9700.md).

The second RAM DIMM was installed: the 2026-10-28 measurements used 64 GiB
dual-channel at 3200 MT/s. The pending r123 plan is superseded by the measured
r126 and later matched-upstream comparisons; their RDNA2 verdicts are not a
substitute for an RDNA4 test.
