# RDNA4 inference engine — north star

The goal is the best single-user (batch-1) inference on the Radeon AI PRO
R9700 (gfx1201), reusing what the forks already give us. **Not a new engine** —
a curated llama.cpp HIP build whose configuration is chosen by measurement, the
same loop that got RDNA2 far. The engine is the measurement loop; the code is its
search space.

## The ceiling, and the only three levers

Batch-1 decode is memory-bandwidth-bound: the rate is capped by
`~644 GB/s ÷ resident footprint per token`. No engine beats that. The card
trades bandwidth against capacity and software support: ~33% less bandwidth
than the 7900 XTX this plan originally targeted; 32 GB of VRAM may allow
the target model and serving state to remain resident. Measure fit and
headroom. Upstream WMMA/rocWMMA paths target RDNA4. The levers:

1. **Shrink the footprint** (quantization) — raises the ceiling and frees VRAM.
2. **Skip forward passes** (speculative decoding) — fewer target runs per token.
3. **Cut launch/overhead** (kernel fusion, launch geometry, eventually a
   persistent kernel).

Prefill is compute-bound and separate: it wants WMMA and good launch geometry.

## Composition search space (reuse map)

| Dimension | Reuse | New work |
|---|---|---|
| Base engine | upstream llama.cpp, ROCm/HIP backend (all forks derive from it) | settle ROCm vs Vulkan on gfx1201 empirically |
| Weights | IQ4_XS (safe), EXL3 (ExLlamaV3), or rotated low-bit via rock8 | the open rotation-quant pipeline below |
| Low-bit kernels | [rock8](https://github.com/The-Monk/llama.cpp/releases/tag/rock8-v1) Q1_0/Q2_0 SWAR+dp4a; targets gfx1201 explicitly, with RDNA4-only MXFP6/FP8 paths (MIT) — stale since 2026-06-30 | RDNA4 tile/launch tuning |
| Prefill | rdna-boosts' WMMA flash attention and chunked GDN (first built and validated on RDNA4, and ahead of upstream there); rock8 GDN fusion + wide-FWHT blocks; Frankenstein's hipBLASLt fp8 prefill matmuls (R9700-only) | whether upstream's derived WMMA work has caught up to the fork on gfx1201 |
| Speculative | MTP (Qwen3.6 built-in) + ngram-mod (upstream) + DSpark/Markov drafter (rock8 `graft_mtp.py`); DFlash2 (`z-lab/Qwen3.8-27B-DFlash2-GGUF`) — the drafter Frankenstein and kr4ckhe4d measure with on the R9700 | draft depth/acceptance tuning; llama.cpp quantized-target draft divergence (#25618) may bite — verify greedy output |
| KV cache | q4_0 + kv-mean-center (public); or q8_0 | — |
| Serving | llama-swap + the existing gateway | — |

## The novel piece: an open rotation-quant pipeline

Bonsai's quality comes from Hadamard-rotation incoherence quant (QuaRot /
SpinQuant family); prism's quantizer is closed, but the **technique is open**.
QuaRot/SpinQuant use PyTorch to produce Hadamard-basis rotated weights.
Test ROCm/gfx1201 support and memory requirements, then verify whether their
output matches what rock8's AMD kernels consume:

```
Qwen3.6 FP16 → QuaRot/SpinQuant (rotate + calibrate) → rotated low-bit
             → rock8 HIP kernels (gfx1201, if compatible)
```

This is Bonsai-class sub-4-bit **without** the proprietary quantizer. Feasibility
hinges on the rotated-weight format matching rock8's expectation; that's the first
thing to verify in v2. See [../docs/bonsai-method.md](../docs/bonsai-method.md).

## The method: measurement-driven, with RDNA2's guardrails

The config above is a search space, not a plan. Each candidate
(quant × KV type × spec params × WMMA/GDN flags × `--n-cpu-moe`) runs through the
existing harness; the engine is the config that survives. The harness transfers
unchanged — it tests the server through the API, so the architecture is
irrelevant to it: `llm-bench` / `abtest.sh`, the KLD pipeline, SWE-bench-Live.

Acceptance criteria, learned the hard way on RDNA2:

- **Real server, not microbenchmarks.** r126 was +38% on `llama-bench` and
  regressed in the server. Score the running server on real workloads.
- **Score per workload class** — prompt-read, short-write, fresh-code,
  file-rewrite, deep-context — because a change helps one and hurts another
  (ngram-mod: −3–7% fresh code, 3× rewrites).
- **Quality gate is a hard filter**, beside speed: KLD vs baseline +
  recall/mini50/SWE-bench-Live. A fast config that degrades output is rejected.
- **Pin the variables and measure assumptions.** Image by digest, env flags
  explicit. power=high taught us this — it did nothing; assuming would have lied.

RDNA2 *data* does not transfer (rejections don't carry to gfx1201); the *method,
harness, and guardrails* do — which is most of the value. Runs accumulate into
`rdna4/benchmarks/` and `rdna4/results/` so the insight compounds.

## Tiers

- **v1 — baseline candidate.** Upstream HIP + IQ4_XS with `--n-cpu-moe 0`,
  if the model, context and drafter fit with safe headroom. Compare DSpark +
  n-gram, MTP + n-gram, and a pinned rdna-boosts build against upstream.
- **v2 — frontier, medium effort.** QuaRot → rock8 rotated low-bit, freeing VRAM
  for a resident drafter + large KV; GDN fusion for the hybrid layers.
- **v3 — research.** Persistent / megakernel to kill batch-1 launch overhead
  (Worm's lesson); high risk, likely tinygrad not llama.cpp.
  See [../docs/worm.md](../docs/worm.md). tinygrad is also the concrete
  reference for driving gfx1201 without ROCm or Mesa: its AM driver is a
  userspace driver binding a compute queue directly to the MEC (bypassing
  MES), with its own RDNA ISA assembler/disassembler — and it is
  RDNA4-first-class, since tinyboxes ship R9700s and are tinygrad's CI /
  MLPerf platform. Caveats before treating it as a path: it wants the GPU
  exclusively (unload `amdgpu`, or vfio-pci with `iommu=pt`), uses a single
  compute queue, and is deliberately single-tenant — a narrow design, not a
  general driver. Agent-driven kernel search is a demonstrated workflow
  elsewhere (an LLM agent with an optimization skill produced a
  hand-written sm_120a engine at 370-440 tok/s on a 5090 — single-post
  anecdote, no repro); on the R9700 the workflow transfers but the number is
  bandwidth-scaled to roughly a third, and the bar it must beat is already
  measured: vllm-sly-radiance's 154 tok/s single-stream near the 644 GB/s
  ceiling. The backend work does not transfer: sm_120a CUDA becomes
  gfx1201 HIP/ROCm or Vulkan, with tinygrad's assembler and libr4d as
  references for the ISA-level pieces. The workflow is now formalized
  research (KernelAgent, PRAGMA, KernelPro, CuTeGen: agents that read
  Nsight Compute metrics and iterate kernels, measured 1.28×→2.30× from
  profiling feedback alone); SwizzlePerf ran the pattern on AMD MI300X
  via L2-miss reasoning. Nobody has wired rocprof/amd-smi metric semantics
  into one for RDNA4 — an open niche, since PRAGMA's profiler interface is
  pluggable by design and Triton covers AMD codegen.

## Iteration speed on the R9700

Potential iteration-speed gains need measurement on the card:

- The 644 GB/s ceiling and WMMA prefill change the balance of decode vs
  prefill; measure the actual speedup and whether expert offload is still
  needed (32 GB suggests it is not).
- 32 GB may allow two small variants to coexist, but their combined weights,
  KV caches and buffers must fit; the 18 GiB and 22 GiB candidates do not.
  Measure the full footprint before attempting parallel A/B.
- If evaluations are faster, use the time for a fuller suite and more repeats.
- Fixed costs (model swap, scoring, SWE-bench harness, quantizer runs) don't
  scale with the GPU.

## Prerequisites and open questions

- The card (purchase planned, not yet in hand), PSU — see
  [open-questions.md](open-questions.md).
- ROCm vs Vulkan on gfx1201 — expected to favor ROCm on RDNA4, decided by v1
  measurement.
- Whether rdna-boosts' MoE/MTP pieces and rock8 actually win on gfx1201 —
  untested.
- Whether QuaRot's rotated weights load into rock8's kernels — the v2 gate.
- Gated on v1 numbers justifying the v2/v3 effort.
