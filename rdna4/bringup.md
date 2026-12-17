# benchmark-host bring-up plan

Target host: `benchmark-host`. The planned card changed from a used RX 7900
XTX to a new Radeon AI PRO R9700 (RDNA4, gfx1201); the 7900 was never bought.
Specs: [r9700.md](specs/r9700.md).

This is the historical pre-arrival and bring-up plan. It is kept for the
method and decision history; the current daemon setup and measured results
are in the [root README](../README.md) and the
[R9700 benchmark index](benchmarks/README.md).

## Host facts

- Ryzen 5 5600X, MSI B550-A PRO (MS-7C56, BIOS A.I1), bare metal.
- Slot 1: PCIe 4.0 x16 from the CPU. The PCIe 5.0 R9700 runs at 4.0;
  measure the effect on inference, especially if anything is offloaded.
  PCI_E3: PCIe 3.0 x4 via chipset, disabled when
  M.2_2 is populated. (The board is **not** "2x PCIe 4.0" — an earlier pitch
  draft got this wrong.)
- **Disk encrypted; boot needs a physical keyboard unlock.** Never reboot
  this host remotely without the user present at the console — a remote
  reboot strands it at the unlock prompt, offline, until someone types the
  passphrase. (Learned the hard way 2026-12-07.)
- OS: Omarchy (Arch), bare metal. SDDM/Hyprland disabled to free VRAM.
- Stack: rootless podman quadlets, llama-swap, Python gateway, `llm-llama`.
- Previous GPU: RX 6700 XT Red Devil, 12 GB, run as gfx1030; replaced by
  the R9700 on 2026-12-07.
- RAM: 64 GiB dual-channel at 3200 MT/s, measured 2026-10-28; see
  [RDNA2 Qwen3.6 results](../rdna2/benchmarks/qwen36.md).
- PSU: 750 W, confirmed from the invoice. The R9700 has 300 W board power
  and one 12V-2×6 connector; AMD recommends a
  [minimum 750 W PSU](https://www.amd.com/en/products/graphics/workstations/radeon-ai-pro/ai-9000-series/amd-radeon-ai-pro-r9700.html).
  Verify the card's supported cabling and the PSU's available connectors.

## Pre-arrival checklist

- Check the PSU's available connectors and the card's supported 12V-2×6 cabling.
- Check case clearance against the dimensions of the actual R9700 model;
  it is a dual-slot card, but partner designs can differ.

## Bring-up, in order

1. Confirm no `HSA_OVERRIDE_GFX_VERSION` is needed: gfx1201 is natively
   supported. Measure VRAM headroom with the intended context, drafter and
   two slots — the old plan assumed 24 GB forced compromises; 32 GB changes
   the fit.
   Start the clock, temperature, power and VRAM sampling described in step 6
   before any timed run.
2. Baseline the Qwen3.6-35B-A3B Heretic IQ4_XS on the
   official llama.cpp ROCm image, with GPU expert layers, before changing models.
   Run the context and one-/two-slot sweep below with DSpark off and on;
   check recall and greedy output before treating speed as a win.
   Pin the ROCm runtime version (open segfault reports on
   `hip-runtime-amd` 10.1-2.1).
   Pin compiler and runtime separately: a Windows R9700 report measured
   ROCm 10.1 compiler builds 1–3% slower than 10.0 with the same runtime,
   and 10.2 still regressed at long context
   ([TheRock#9990](https://github.com/ROCm/TheRock/issues/9990)); verify on
   Linux rather than assuming the result transfers. Avalon recommends the
   TheRock 10.2.0 gfx120X-all archive and explicit compiler and header paths
   to avoid conflicting distro HIP headers.
3. A/B ROCm vs Vulkan on that same Qwen3.6-35B-A3B Heretic IQ4_XS model, at matched occupied
   depths, KV dtype, speculation and slot count — lower stakes than on RDNA3
   (ROCm is first-class on RDNA4), but still measured, not assumed.
   Vulkan arm: RDNA4 reportedly
   needs `RADV_DEBUG=nocompute` for performance (aguaishuo, Mesa 25.2.8; full
   measured guide:
   [aguaishuo/AMD-Radeon-AI-PRO-R9700-llama-cpp-Vulkan-MTP](https://github.com/aguaishuo/AMD-Radeon-AI-PRO-R9700-llama-cpp-Vulkan-MTP)).
   Vulkan `mul_mat_vecq` dequant-hoist + 8-row blocking gives +13% aggregate at
   8 slots, single-stream unchanged — upstream
   [ggml-org/llama.cpp#31022](https://github.com/ggml-org/llama.cpp/pull/31022).
   Pin the Vulkan build too: a submission-batching change caused a reported
   7–16× regression on an R9700 with Mesa 26.1.6
   ([llama.cpp#26679](https://github.com/ggml-org/llama.cpp/issues/26679)).
   Re-check stock vLLM and SGLang as they evolve: the RDNA4 attention tables
   in [vLLM#67445](https://github.com/vllm-project/vllm/pull/67445) are
   still an open PR and opt-in; [SGLang#46900](https://github.com/sgl-project/sglang/issues/46900)
   tracks RDNA CI and upstream support.
   The packaged-ROCm vs source-built-TheRock vs Vulkan A/B itself is automated
   with per-run provenance by
   [seanwilliamcarroll/gpu-bench](https://github.com/seanwilliamcarroll/gpu-bench).
4. Test engines with Qwen3.6-35B-A3B Heretic IQ4_XS first, then model-specific stacks in this
   order. First, a pinned
   [rdna-boosts](https://github.com/stew675/llama-cpp-rdna-boosts) release on
   the Qwen3.6-35B-A3B Heretic IQ4_XS baseline — **primary** low-disruption alternative.
   The WMMA flash-attn, chunked-GDN and k-quant
   VDR work was first built and validated on RDNA4; r360–r362 add per-device
   `--fit` FA-arena reserves, native bf16 KV using gfx1201 bf16 MMA, and an
   exact top-k fast path reported to improve MTP decode 4.3%.

   Next, [Loom](https://loom-fun.dev/) with its
   [Qwen3.6-35B-A3B R9700 package](https://huggingface.co/loom-fun/ggml-org-Qwen3.6-35B-A3B-loom),
   ahead of Frankenstein and the broader engine/model sweep. Its author
   reports 210.4 tok/s short-context decode, 125.3 after 32k and 5,814 tok/s
   prefill at 32k on R9700-class hardware with Q4_K_M + DFlash; these are
   external measurements, not predictions for our heretic IQ4_XS + DSpark.
   Compare identical supported weights without speculation first, then
   each engine's best speculative setup. Establish heretic IQ4_XS
   compatibility separately. The shipped R9700 preset caps context at
   84,992 tokens: do not replace the 128k Qwen3.6-35B-A3B Heretic IQ4_XS window or claim 256k
   support without measuring fit and recall. Require tools, vision,
   concurrent requests and long-context quality before promotion.
   Loom is a tech preview; native RDNA2 compilation is unsupported.

   Next, [Paiton](https://github.com/Eliovp-BV/paiton-vllm-plugin), ahead of
   Frankenstein and the broader sweep: an early **model-specific** trial,
   not a drop-in accelerator for the Qwen3.6-35B-A3B Heretic GGUF. Start with
   [Qwen3.8-27B MXFP4 + DFlash2](https://github.com/Eliovp-BV/paiton-vllm-plugin/blob/main/models/Qwen3.8-MXFP4-DFlash2/README.md),
   then [Inkling 2 Mini](https://github.com/Eliovp-BV/paiton-vllm-plugin/blob/main/models/Inkling-2-Mini/README.md)
   default and `--fast`. The publisher reports 156 tok/s for Qwen MXFP4 at
   short context and 87–98 tok/s for default Inkling across its temperature-1
   prose/context matrix; these are different workloads, not our measurements.
   Compare with the same source weights on another engine where supported;
   otherwise score an engine/model combination, not an isolated engine win.
   Revisit [Qwen4-35B-A3B r2.3](https://github.com/Eliovp-BV/paiton-vllm-plugin/releases/tag/qwen4-35b-a3b-rocm10-vllm029-20261211-r2.3)
   after the Swift Q4_K_XL gate, using Paiton's 4-bit weights and drafter.
   This is a comparable bit width, not the same Swift weights or GGUF quant;
   score the complete model-and-engine stack. The earlier 4-bit low-refusal
   trial resolved 0/3 SWE-bench Live tasks (two exhausted the step budget):
   [results](benchmarks/r9700.md#swe-bench-live-three-task-slice-2026-12-07-evening).
   r2.3 fixes prefix-cache corruption and updates the runtime; it uses the
   same weights as r2.1/r2.2, so do not assume agent quality is fixed.
   First verify the actual context capacity is at least 221184 tokens and
   run near-limit recall without truncation. **No reduction in context is
   acceptable**; stop the trial if it cannot meet that requirement. Then
   repeat the three earlier tasks and run the same mini50 quality gate,
   sampling GPU telemetry and restoring the previous default afterward. Start without
   the lossy `--fast-prefill` option; test it separately if warranted.
   Keep Qwen 3-bit and Inkling `--w3` outside the initial promotion trials:
   Paiton's Qwen 3-bit SWE-bench run solved 323/500 versus 390/500 for its
   16-bit reference, and Inkling `--w3` additionally relaxes draft acceptance,
   changing the sampling distribution. Inkling's default/`--fast` use the
   publisher's expert weights and standard draft verification. Its advertised
   1M context fits, but published long-context checks include loops and
   exhausted reasoning budgets: prove recall and completed answers at our
   intended depths before increasing the serving window.
   Use each model's exact pinned image/runtime; Qwen MXFP4 currently needs
   image r5, while r6 serves only 3-bit. Adapt Docker launchers to rootless
   Podman without changing their qualified dependencies. Paiton ships native
   binaries from a proprietary compiler; record image and weight digests,
   and retain a rollback image. Bind locally behind the existing gateway,
   check tools, reasoning fields, vision, sampling-parameter compatibility
   and one-/two-/four-request behavior. Keep optional RAM/SSD cache tiers off
   initially; disk caches persist unencrypted prompt-derived state.

   Next, [RDNA-FAST](https://github.com/serrynaimo/rdna-fast), a **secondary**
   llama.cpp/ROCmFPX serving trial. Its shared-slot passes, recurrent-state
   replay, SSD prompt cache and request priorities target long agent loops.
   gfx1201 builds, but the published performance is from a Windows 7900 XT;
   several RDNA4 fast paths have not run on the author's RDNA4 hardware.
   Establish Linux/gfx1201 correctness with the same supported weights before
   comparing speed; leave experimental FP8 prefill off initially. Measure
   active-versus-idle slots and conversation restore latency, not just peak
   decode. Treat SSD caching as a separate privacy-reviewed opt-in. Leave
   `xhigh` preemption off for serving trials: it can truncate a running
   low-priority answer to reclaim KV room.

   Then test the remaining candidates, each on its own A/B:
   llama-Frankenstein on top of the same pinned rdna-boosts baseline
   (R9700-only patches: fp8 prefill attention, hipBLASLt fp8 matmuls,
   GPU-resident spec loop; source-only,
   [projects/README.md](../projects/README.md) has the measured numbers);
   rock8 (targets gfx1201 incl. MXFP6/FP8, but stale since 2026-06-30);
   ExLlamaV3 + TabbyAPI;
   [vllm-sly-radiance](https://github.com/SlyBase/vllm-sly-radiance) — prebuilt vLLM 0.32 / ROCm
   10.1 image for gfx1201 with RDNA4 MXFP4 W4A8 kernels and DFlash2 spec decoding; runs the
   Qwen3.8-27B heretic as MXFP4-GPTQ + DFlash2 drafter (k = 7), maintainer measured 154 tok/s
   single-stream / 480 tok/s at 8 concurrent on an R9700 at 300 W;
   [GGZ14/vllm-mxfp4](https://github.com/GGZ14/vllm-mxfp4) (codeberg
   ggz14/radiance-vllm-mxfp4) — the other big containerized vLLM stack for
   this card: MXFP4 gfx1201 GEMM/attention kernels, DFlash2 + MTP spec decode,
   no host ROCm; [bkvargyas/r9700-stack](https://github.com/bkvargyas/r9700-stack)
   — stock vLLM 0.33 + stock ROCm 10 with a runtime plugin, no fork, but
   measured on an 8-card 210 W rig, so single-card numbers need re-measuring;
   [Lucebox](https://github.com/Luce-Org/lucebox) — standalone engine,
   Qwen3.8-27B + DFlash2 drafter measured 108.6 tok/s on one R9700, up to
   227 tok/s single-stream code in their
   [announcement](https://x.com/pupposandro/status/2092614392202313848);
   Strata (MoE expert streaming; single-card R9700 setups documented in
   [adiirfan/strata-r9700](https://github.com/adiirfan/strata-r9700)).
   Start Qwen4 trials with Strata v0.2.30: Qwen4 requires v0.2.26 or newer,
   so the older [Seabraid v0.2.15 patch set](https://github.com/saltwater-research/seabraid)
   is not a Qwen4 baseline. Compare the existing Swift Q4_K_XL weights where
   supported and the native Qwen4 Ultra pack as a separate model-and-engine
   stack. Require at least 221184 tokens of actual context occupancy and
   near-limit recall before speed or quality trials; stop a configuration
   that cannot meet that requirement. Sample telemetry during timed runs and
   restore the previous default afterward;
   [ZINC](https://github.com/zolotukhin/zinc) — Vulkan engine with a public
   same-file server-vs-llama.cpp harness on the R9700; ahead of llama.cpp on
   Qwen3.8-27B (decode 104%, prefill 123%, overall 109%), 35B-A3B decode 151%,
   medians with provenance on the [dashboard](https://zolotukhin.ai/zinc/benchmarks/);
   SelfRef FP4 (RDNA3 Vulkan fork — only if someone
   shows RDNA4 coverage). For reference rates, kr4ckhe4d/local-llm-benchmarks
   measured the same card: Qwen3.8-27B UD-Q6_K + MTP 57 tok/s.
   Single-card llama.cpp notes worth mining for settings:
   [TheRealBluesun/llama.cpp-r9700-tuning](https://github.com/TheRealBluesun/llama.cpp-r9700-tuning)
   (Vulkan, Qwen3.8-27B UD-Q4_K_XL + MTP n=3: 88 tok/s code vs 36 stock
   Vulkan, with a KLD quant table — Q4_K_XL diverges 3× less than IQ4_XS for
   6% more step time) and
   [Shali12/r9700-flash-next-notes](https://github.com/Shali12/r9700-flash-next-notes)
   (llama.cpp settings, tool-calling results; rdna-boosts r29/r30 needed
   `GGML_SCHED_DEVGATHER=0` or output turned to garbage — check text before
   quoting any speed). Curated index:
   [1337hero/awesome-rdna](https://github.com/1337hero/awesome-rdna).
5. Tune `-ub` (sweep 2048 and 4096 — sly-radiance measured the larger
   prefill chunk better at 65k context), draft depth (DFlash2 k = 7 was the
   measured optimum on this card: 124 tok/s vs 114 at k = 5, 92 at k = 3),
   KV q8/q4, reasoning-effort medium + budget, and `preserve_thinking` on
   for multi-turn tool loops (Qwen3.8 template feature: reasoning retained
   in history at a KV cost — the agentic-quality lever Nanbeige's harness
   uses).
   Note llama.cpp draft-divergence on quantized targets (issue #25618, open):
   sanity-check greedy output against a no-speculation run. MTP pays off per
   concurrency, not just per model: on the 35B-A3B MoE it gave 133 tok/s with
   one slot but made a 3-slot run 1.58× slower at ~50% acceptance
   ([dad__vibes](https://x.com/dad__vibes/status/2114398619004739947)) —
   sweep draft depth per slot count. Per-card dflash2-vs-mtp and
   `--spec-draft-n-max` sweeps including an R9700:
   [dspine thread](https://x.com/ItsmeAjayKV/status/2119671112179310653).
   Sweep `-np` from 2 to 16 and size the queue from measured throughput and
   latency. One R9700 Q4_K_M dense benchmark reported 29.5 tok/s at one
   sequence, 127.3 at eight and 174.6 at sixteen with a threshold patch.
   In [llama.cpp#29820](https://github.com/ggml-org/llama.cpp/issues/29820),
   routing 5–8 column batches to MMQ instead of MMVQ improved eight-sequence
   throughput 44%; the issue was stale-closed and tested on one card and
   quant. Check current code, then A/B the threshold on our workloads before
   considering an architecture-gated upstream fix.
   Include the [Loom-inspired experiments](#loom-inspired-experiments) below.
6. Check `power1_cap` reports 300 W and clocks hold under load, via
   `amd-smi` (the rocm-smi successor): sample clocks, junction temp, power
   and VRAM-in-use during every timed run, not once. Three reasons: a
   config that "wins" because it throttled less must not be scored as a
   kernel win; VRAM-in-use sanity-checks the resident-fit math in the
   target-model section (35B + expert cache, Inkling's 30.6 GiB peak); and
   continuous sampling is the only tool that could resolve confounds like
   sly-radiance's unexplained prefill-only-vs-full-run gap (same junction
   temp both arms, 5-7% apart). [gpu-bench](https://github.com/seanwilliamcarroll/gpu-bench)
   already logs per-run amd-smi telemetry with llama-bench JSON — reuse its
   provenance pattern for the harness. Then try LACT −50 mV at the same
   cap — sly-radiance's host tuning; free headroom if clocks hold, no
   kernel changes.
7. Check whether the official image sets `GGML_HIP_ROCWMMA_FATTN`; on RDNA4
   this may already be the default path.
8. Quality checks: recall, mini50, SWE-bench-Live tasks or private PR replays.
   Run recall and greedy-output checks per backend, build and KV dtype:
   [Modular#7482](https://github.com/modular/modular/issues/7482) reported
   silently wrong bf16 flash attention on gfx1201 in a different stack.
   Compare each speed result against the pre-arrival predictions in
   [expectations.md](expectations.md) and correct them where reality differs.

## Loom-inspired experiments

Run these during the Qwen3.6-35B-A3B Heretic IQ4_XS baseline and early engine trials,
before model swaps. Loom's
[saved tuning records](https://huggingface.co/loom-fun/ggml-org-Qwen3.6-35B-A3B-loom/blob/main/llm_config.json)
motivate the experiments; they do not establish R9700 optima.

- **Resident speculation:** compare no speculation, ngram-only,
  DSpark + ngram and DFlash on the fully resident Qwen3.6-35B-A3B Heretic IQ4_XS weights.
  Earlier DFlash parity across the 6700 XT's RAM boundary is not an R9700
  result. Match occupied context, KV dtype, prompts, sampling and slot count;
  sweep draft depth per slot count rather than copying Loom's depth 3.
  Check greedy output against no speculation and record acceptance, prefill,
  decode, TTFT and end-to-end latency.
- **Concurrency and occupancy gating:** at one, two and four active requests,
  compare drafting always on with always off. On engines supporting runtime
  occupancy gating, also test drafting only while one request is active,
  disabling it when a second arrives and restoring it when occupancy falls.
  Exercise those transitions without restarting or dropping requests.
  Check output consistency and measure aggregate throughput, per-request
  latency and starvation during a long prefill. Establish engine support
  before treating this policy as a deployable setting.
- **Prefill sizing:** sweep llama.cpp `-ub` 1024, 2048 and 4096 with `-b`
  at least as large as `-ub`, holding other settings fixed. Measure both
  prompt throughput and the latency imposed on another decoding request.
  Loom's R9700 `prefill_capacity=2048` is a separate engine control, not a
  direct translation to either llama.cpp flag.
- **Residency versus context:** account separately for weights, drafter,
  projector, KV and compute buffers at load and under use. Repeat the
  one-/two-slot context sweep, recording actual per-slot capacity, offload
  and spare VRAM. Loom's 84,992-token preset is a memory-budget choice, not
  proof of an architectural 128k/256k limit.
- **Loom runtime controls:** A/B its active-wait setting and fixed versus
  elastic pool backing separately at the same model and memory budget.
  Record CPU use, TTFT, request latency and peak VRAM as well as token rates;
  distinguish startup allocation from steady-state performance.
  Do not translate `completion_spin_ns` or `--pool_backing` into guessed
  llama.cpp/HIP settings.

## Target models

Qwen3.8-27B. Prefer a heretic GGUF that keeps the MTP layer (HauhauCS or
cygnal) at Q6_K — at 32 GB the Q6_K (22 GiB) that did not fit the 24 GB plan
becomes the default starting quant; Q5_K_M and IQ4_XS are the headroom
fallbacks. ThinkingCap-Qwen3.8-27B (RCO 4.2bpw) is an alternative. More than
90K compact is realistic now; re-measure instead of carrying the old cap —
a single-card Vulkan run with Q4_K_M + MTP decoded 18 tok/s with 247K
context loaded, no cliff
([dad__vibes, 2026-11-16](https://x.com/dad__vibes/status/2120048462758826024)).

The pre-arrival reference was Qwen3.6-35B-A3B heretic IQ4_XS + DSpark on the
6700 XT: fresh code 60–67 tok/s, 38 tok/s after a 117k prompt, 487 tok/s
prefill at 117k, 27/50 SWE-bench Verified Mini
([RDNA2 records](../rdna2/benchmarks/qwen36.md)). Full residency was expected
to remove expert offload and improve decode; the 2.5–3.5× fresh-decode
estimate was a prediction, not a guarantee. Short R9700 needle tests and
their limitations are recorded in the results above; they do not establish
zero risk or a general speedup for every workload.

For the first context sweep, configure 262,144 tokens with Qwen3.6-35B-A3B Heretic IQ4_XS, q8 KV and DSpark. Record VRAM at load and under use, and
measure prefill and decode at occupied depths of 32k, 128k and near 256k.
Repeat with speculation off and on, and one slot separately from two; record
actual per-slot context allocation, latency, aggregate throughput and any
offload. Check recall and agent quality at depth before choosing a serving window. The [model card](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)
states 262,144 native tokens; extension beyond that is not a fit or quality
guarantee.

R9700 reference: [AMDai's Q4_K_M sweep](https://amdai.net/qwen/) reports
117.7 / 101.9 / 72.5 / 47.8 tok/s decode at short / 32k / 128k / 256k,
respectively, with Vulkan, f16 KV and one slot. Its
[256k run](https://amdai.net/results/local-desktop-20261012-2344-35b-q4km-1gpu-256k-llamacpp-f16/)
reports 26.36 GiB on the inference GPU and 558.5 tok/s for a 2,048-token
prefill at depth 259,968, not a fresh 256k prefill. It used one repetition,
inferred no host offload and awaits re-verification after unstable system RAM;
it does not establish heretic IQ4_XS, DSpark, two-slot fit or recall.
Another [owner report](https://llamaperf.com/report/43554ac8-a2c8-41b0-8539-4a4f0882a254)
configured 262,144 with Q5_K_M and q8 KV, reporting 84.5 tok/s decode and
2,000 tok/s prefill, but did not specify occupied depth. A separate
[ROCm benchmark](https://github.com/truelies444/amd-radeon-ai-pro-r9700-llama-cpp-rocm-benchmarks)
reported 77.3 tok/s generation and 1,637 tok/s for a 32k prompt with
UD-Q5_K_M and q8 KV; its benchmark shape differs.

After the Qwen3.6-35B-A3B Heretic IQ4_XS baseline, locate the heretic BF16 source used for the
current IQ4_XS and make a Q5_K_M GGUF from the same weights. Preserve and
verify MTP support during conversion and test compatibility with the separate
DSpark drafter. Compare the two quants at matched occupied depths, KV type,
backend, speculation and slot count; measure VRAM, prefill, decode, recall and
agent quality. If the BF16 source is unavailable, [heretic-gguf](https://github.com/MoriNoNushi/heretic-gguf)
reports Qwen3.6-35B-A3B support for ablating an existing GGUF into an adapter
or merged model, but that produces a different ablation, not an isolated
quantization comparison; its R9700/ROCm behavior remains untested.

Add [Inkling 2 Mini](https://huggingface.co/thinkingmachines/Inkling-2-Mini)
as the second candidate (TML, 2026-11-20): 26.4B MoE, 3.4B active, middle 12 of
24 layers looped 3× (5.4B weight activations/token). Beats Qwen3.8-27B on
agentic coding (DeepSWE 48.2 vs 42.2, SWE-bench Pro Hard 77.9 vs 73.8,
PMPP-Hard 456 vs 263) and is built for multiple persistent agents on one
card — the llama-swap multi-slot case. Prioritize Paiton's default and
`--fast` original-expert-precision profiles described in step 4; benchmark
them before treating the RDNA2 failure below as a model verdict. Other
paths: original-precision NVFP4/MXFP8 (~20 GB) via
[SGLang](https://github.com/Spizzerp/inkling-2-mini-r9700-sglang) (112-125
tok/s code, ~30.6 GiB peak VRAM, tight) or
[vllm-redshift](https://github.com/abhinand5/vllm-redshift) (196K ctx); or
unsloth GGUFs under llama.cpp (loads in mainline since unsloth's 2026-11-23
update; their build is up to 1.9× faster than mainline and ships a ROCm
gfx103X prebuilt; measured elsewhere: 189 tok/s IQ3_XXS on a 9070 XT).
Weaknesses: multi-turn chat, factuality (26B total). Measured on the
6700 XT (2026-11-26, unsloth b12649-mix gfx103X build, llama.cpp): both
fitting quants lose to the bar on every axis — the 3× looped middle makes
decode compute-bound on RDNA2 and the ~160 tok/s bandwidth extrapolation
never appears (same weights measure 189 tok/s IQ3_XXS on a 9070 XT, RDNA4).
IQ3_XXS loads at 12,180 of 12,272 MiB only with `-c 16384` q8 KV and
`-b 256 -ub 128` — the looped graph reserves ~1.45 GiB of compute at ub 512
and OOMs; decode 40.8 fresh, 37.8 at 10k depth, prefill ~190, marker
retrieval correct; no drafter or vision fits. Q2_K_XL (8.5 GiB) at 64k
loads with 408 MiB spare (k-quant compute reserve is fatter: 3.9 GiB at ub
512, 2.4 at ub 128): 42.0 fresh, 110 tok/s prefill at 33.6k, 35.6 decode at
30k depth, marker retrieval correct. Serve with `--jinja`: raw /completion
without the chat template returns garbage. Not a 6700 XT candidate; the
R9700 paths above stand. Results:
daemon `~/llm/eval/results/inkling2-20261126-114002/RESULTS-inkling2.md`.

Also A/B [llama-inkling-2-mini](https://forge.dmz.skyfritt.net/ruben/llama-inkling-2-mini)
against a matched upstream build: its Inkling-specific fusion, persistent
layer-visit kernels, merged weights and multi-slot work target a 7900 XTX,
not gfx1201. The author reports 92 tok/s prose and 255 tok/s aggregate at
short context over six slots; neither number predicts R9700 performance.
Pin its base and patch revision, check gfx1201 kernel coverage, model format
and VRAM fit, and gate results on output/KLD and long-context recall.
Its 128k needle test was 10/10; the 508k run was 6/10 with four answers
truncated, so this is a retrieval smoke test, not a quality benchmark.

Add [DaisyRose-27B](https://huggingface.co/RadixArk/DaisyRose-27B) as the
third candidate: an RL-only Qwen3.8-27B finetune for long-horizon agent
tasks (Terminal Bench 4.1 pass@1 12.0 vs base 5.6). bartowski IQ4_XS (14.3
GiB) fits fully resident with the 0.9 GiB mmproj for vision. Requirements:
llama.cpp build newer than 2026-11-12 (ROCm/HIP Gated DeltaNet state leak,
#29092) and newer than 2026-10-23 (hybrid-arch instant-EOS beyond ~130k
context, #27756); sampling must match the card's published settings
(temperature 1.0, top_p 0.95, top_k 20, min_p 0) in thinking mode.

Two more 27B-arch variants ride the same tooling and are cheap A/Bs:
[Swift-1.5-Qwen3.8-27B](https://huggingface.co/tsaipifong/Swift-1.5-Qwen3.8-27b-MXFP4-GGUF)
(heretic MXFP4, ~19 GB, thinks much less than base — fewer thinking tokens
is agent wall-time; the checkpoint the vLLM stacks measure with) and
[Nous Arete-27B](https://huggingface.co/NousResearch/Arete-27B)
(post-train, 2026-11-06; verify it keeps the MTP layer).
[Qwen3.8-Flash-Next](https://huggingface.co/Qwen/Qwen3.8-Flash-Next) fits
only via Strata-style NVMe/RAM expert streaming (Shali12 measured 36 tok/s
one worker, 50 combined, on this card + 64 GB RAM) — slower than the daemon
bar, kept only as the hard-task quality option (93.9 Hard-Mode tool-calling
vs 79.8 for the 27B). Also a cheap A/B:
[Nanbeige4.3-33B](https://huggingface.co/Nanbeige/Nanbeige4.3-33B) (Apache 2.0,
2026-10-24, dense llama-arch, GGUFs exist) — an agentic teacher model whose
same-harness table puts it ahead of the 27B on agentic tasks (TB2.1 80.9 vs
73.0, DeepSWE 65.5 vs 42.5); AA independently ties it with the 27B at 20
("stronger terminal use, weaker knowledge"). Fits 32 GB at ~23 GB Q4 + q8 KV
to ~64k, or 3-bit + q8 at 117k — the dense-attention KV is fat (104 GiB at
512k). Same decode class as the 27B Q6_K but no MTP/DSpark drafter exists,
so fresh-code speed loses to the 27B-with-MTP config; A/B it where
speculation matters least (deep context, concurrency). Watch the announced
distillation pipeline: a mid-size (8-20B) distill of this teacher would be
the first plausible 12 GB daemon agent model.

Watch for a Qwen4-27B/35B: no open weights as of 2026-11-24 (Qwen4-Max shipped
API-only 2026-11-16; smaller open models promised without size, date or
license). Same-arch point releases have brought large quality gains (3.6→3.8
27B: SWE-bench Pro 53.5→61.7), and Qwen3.8-Flash-Next — the qwen4-arch preview
(125B-A6B + 51B n-gram embeddings) — already runs on RDNA4. Three gates before
switching: license (Flash-Next's requires a separate license for any inference
service), real memory (the qwen4 lineage adds n-gram embedding tables; a "27B"
may not fit 32 GB with a drafter), and arch support in the pinned builds.
Drafter ecosystem (DSpark/DFlash2/MTP heads) is Qwen3.8-family, so expect the
model to lead the tuned stack by weeks. Until then Qwen3.8-27B stays primary.
Also watch
[NariQ](https://huggingface.co/nari-labs/Qwen3.8-27B-NariQ-GGUF) (2026-11-20):
trellis-coded 3/2.5/2 bpw quants of the 27B — 3-bit (10.1 GB) matches BF16 on
long-horizon agentic tasks, the best quality-per-byte available. Not usable
today on either rig: it requires Nari Labs' llama.cpp fork (CUDA-only, SM120-
focused; AMD unsupported), KV/activations stay BF16, and the MTP module is
not quantized (no spec decode). If it reaches stock llama.cpp with a HIP
backend, the 3-bit file + full 262k context + drafter fits 32 GB at once, or
a 35B and a 27B side by side; speed will be at-or-below the Q6_K config
(~52% of bandwidth in their kernels), so it buys capacity, not tok/s.

The 6700 XT default uses Qwen3.6-35B-A3B Heretic IQ4_XS with upstream llama.cpp (`draft-dspark,ngram-mod`,
`n-max 256`). Compare it against the candidate configurations on the R9700.

## Separate media trial: MiniMax H3

[Paiton's MiniMax H3](https://github.com/Eliovp-BV/paiton-vllm-plugin/blob/main/models/MiniMax-H3/README.md)
adds local video with native stereo audio, not chat inference speed. Schedule
it only after the LLM baseline and promotion checks, with exclusive GPU time:
drain requests, unload the chat engine, run the media worker, then stop it and
restore and health-check the chat stack. Do not assume both fit together.

**License gate before downloading or running:** the
[upstream H3 license](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE)
excludes the EU, UK, US and South Korea from its territory grant. Obtain
separate authorization where required; the Paiton maintainer's authorization
does not establish ours. Quantization and Turbo adapters retain these terms.

The v1.2 native runner is a release candidate with an HTTP API and an optional
ComfyUI client. Its publisher reports 30.4 s for 124 frames at 864×480 with
one image reference, Turbo4, weights already loaded, and 26.8 GiB peak VRAM.
This is a separate path from the older v1.1 ComfyUI pipeline and its timings.
Start with Turbo4 at that size; measure cold load, warm request latency,
audio/video quality, prompt adherence and total driver VRAM at 300 W.
The runner uses FP8 denoiser weights; Turbo4/Turbo8 are distillation choices,
not quality-equivalent compiler speedups. Allow 51 GB for Turbo4 weights,
2.9 GB for the image and room for outputs; Turbo8 adds 20.5 GB. The tested
host has at least 64 GB RAM; pinning the text encoder needs about 41 GB
available, otherwise the runner streams it from disk.

Adapt the pinned Docker image to rootless Podman, keep the unauthenticated
API on loopback behind access control, and serialize jobs. Validate the
release's reference-input, resolution and packed-token limits; do not carry
v1.1's standalone-audio support or limits over to v1.2.

## Outside this host's bring-up

[FastFlowLM](https://fastflowlm.com/) targets Ryzen AI's XDNA2 NPU and
integrated GPU (Strix, Strix Halo, Kraken and Gorgon Point). Linux support
does not make the 5600X + discrete R9700 a supported target. Keep it out of
daemon's engine sweep; revisit for a Ryzen AI host or documented discrete
R9700 support, not as an R9700 speed optimization today.
