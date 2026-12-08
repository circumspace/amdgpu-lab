# Projects inspected

Verdicts target the Radeon AI PRO R9700 (gfx1201) unless noted. It arrived on
2026-12-07; measurements on the earlier RDNA2 6700 XT and other people's
hardware are identified separately. See [R9700 results](../rdna4/benchmarks/r9700.md).

## Inference runtimes

| Project | What it is | Verdict |
|---|---|---|
| [stew675/llama-cpp-rdna-boosts](https://github.com/stew675/llama-cpp-rdna-boosts) | ROCm/HIP patch series on llama.cpp: adaptive MTP, WMMA flash attention, GDN prefill, BF16 KV, fused MoE, expert cache | **Current R9700 stack.** r442 was measured against official ROCm and Vulkan builds on Qwen3.6 and is used for Qwen4; see [R9700 results](../rdna4/benchmarks/r9700.md). The Qwen3.6 A/B changed both build and runtime and used short answers, so it does not isolate a kernel gain. On RDNA2 the chunk-prefill test improved shallow contexts but regressed at 120k; see [results](../rdna2/benchmarks/qwen36.md#rdna-boosts-fork-latest-matched-upstream-test). |
| [Niko1221/Strata](https://github.com/Niko1221/Strata) | RX 6000 inference engine | On RDNA2, faster than llama.cpp b11865 at Qwen3.8 Q2 generation in one paired test, but slower than the then-production llama.cpp for Qwen3.6. On R9700s, third-party Qwen3.8-Flash-Next IQ3_XXS measured 107–114 tok/s (kr4ckhe4d); a different user reported 31 tok/s on an older Xeon with UD-IQ4_XS, next to Avalon's 86.6. Setup-dependent. See [Qwen3.8](../rdna2/benchmarks/qwen38.md) and [Qwen3.6](../rdna2/benchmarks/qwen36.md#strata-vs-llamacpp). |
| [overdoingism/llama-Frankenstein](https://github.com/overdoingism/llama-Frankenstein) | Patch stack on rdna-boosts, R9700/gfx1201 only: fp8 prefill attention, `q8_0r` KV, hipBLASLt fp8 prefill matmuls, fused GDN and GPU-resident speculative loop | R9700-specific work, last reviewed at r327 (2026-11-21). The author reports Qwen3.8-27B UD-Q5_K_M at 2,742 tok/s prompt reading at 32k and 63.5 tok/s decode, with KLD per lossy part. Source-only patches; a candidate to compare against pinned rdna-boosts. |
| [kr4ckhe4d/local-llm-benchmarks](https://github.com/kr4ckhe4d/local-llm-benchmarks) | Measured llama.cpp benchmarks on RX 9070 XT + R9700 (ROCm 7.2), scripts and raw logs included | **Best external reference numbers for our exact card:** Qwen3.8-27B UD-Q6_K + MTP 57 tok/s (IQ4_XS 71, 85% acceptance); Qwen3.6-35B-A3B UD-Q6_K 72 tok/s and 3,170 tok/s prefill at 128k depth; MoE on two cards +38-183% over CPU offload. Also DFlash2-QAT, TurboQuant KV, Strata IQ3_XXS 107-114 tok/s, and an RDNA4 matvec grid fix worth upstreaming (in its Inkling file). |
| [freriadoc/Avalon](https://github.com/freriadoc/Avalon) | ROCm Flash Next with dynamic GPU expert cache and CPU/GPU overlap | The author measured an RX 7900 XT; an R9700 user on an older Xeon reported 86.6 tok/s at 262k configured context and prefill 1,522/1,906/1,803 at 4k/16k/32k. These are external results, not our measurements. The chunked prompt GDN kernel is RDNA3-only. |
| [aguaishuo/R9700 Vulkan + native vLLM guide](https://github.com/aguaishuo/AMD-Radeon-AI-PRO-R9700-llama-cpp-Vulkan-MTP) | Measurement repo for R9700 inference: llama.cpp Vulkan + MTP/DFlash2 and native Linux vLLM (Radiance) + DFlash, four slots on one card | The author reported `RADV_DEBUG=nocompute` as important on Mesa 25.2.8; our Mesa 26.3.1 deprecates that name in favor of `RADV_QUEUE_DISABLE=compute`. The guide reports four 160k-slot models with idle unload, not four concurrently loaded models. |
| [abhinand5/vllm-redshift](https://github.com/abhinand5/vllm-redshift) | Patched vLLM ports for one R9700, one model at a time; pip ROCm 10.0 (TheRock), no system ROCm | Inkling-2-Mini NVFP4/MXFP8: **87 tok/s with DSpark, 70 without** (llama.cpp Q8: 31), 196k context, two concurrent 94k prompts at 69 tok/s. Useful detail: `GPU_MAX_HW_QUEUES=2` on RDNA4 removes ~15 us HIP-graph gaps, 38 to 60 tok/s alone. Single-card, so the RDNA4 TP=2 deadlock (vllm#40980) does not apply. |
| [Newaiguy/NInfer-HIP](https://github.com/Newaiguy/NInfer-HIP) | Pure HIP/C++ engine for RDNA4 on Windows: 262k context via a KV-memory scheme (sink + resident window + host archiving + query-scored recall), MTP, vision, OpenAI server | Windows and 16 GB focused, so not our path; the KV-memory architecture is the interesting part (192-261k context inside 16 GB, matching llama.cpp+kvmem accuracy 8/8 in its own comparison). |
| [SelfRef/llama.cpp-rdna](https://github.com/SelfRef/llama.cpp-rdna) | Vulkan fork for RDNA3/3.5 with its own FP4 quant (ROCmFP4-FAST), unreadable by stock llama.cpp | Untested. Best published numbers, but one maintainer, +4.3% perplexity. RDNA4 coverage unknown; one comparison later, not the base |
| slavap / C2fifield rdna-boosts forks | Mirror forks; C2fifield re-enables mixed-quant KV | Untested, no reason over stew675 |
| nasone32/llama.cpp-RDNA3-7900xtx-opt | Unmerged PRs + older rdna-boosts, two-card focus | Skip. Stale since 2026-09-10 |
| salvatoretrimarchi/llama.cpp_build_7900XTX | Tuned build for Qwen3.6-27B IQ4_XS, no speculation | Reference only |
| lemonade-sdk/llamacpp-rocm | Prebuilt ROCm llama.cpp builds | Untested, KV-savings claim weakly sourced |
| [kamm3r/exl3-rdna3-recipe](https://github.com/kamm3r/exl3-rdna3-recipe) | ExLlamaV3 1.6.3 ROCm wheels + TabbyAPI, no patches | RDNA3 reference only; confirm gfx1201 support and compatible wheels before comparing on the R9700. Needs a glibc container; second stack |
| tinygrad | Drives AMD without ROCm; tinybox used 6× 7900 XTX | Not benchmark-host's server: no OpenAI server for quantized GGUF / Qwen MoE. Experiment only |
| vLLM on ROCm | Runs, but AMD tuning targets MI300; poor GGUF | Upstream: not pursued. RDNA4 TP=2 has open deadlock vllm#40980. Single-card RDNA4 works via the patched ports (see vllm-redshift above) |
| syv-ai/HyperQwen | vLLM 0.31 for Qwen3.8-27B on one 24 GB NVIDIA | Rejected for AMD (CUDA-only). Became the case for a 3090 |
| stable-diffusion.cpp (leejet) | Vulkan + ROCm image gen | Untested. Needs the LLM unloaded on 12 GB |
| ik_llama.cpp | CPU-held experts | RDNA2-only interest; ROCm unsupported |
| EAGLE-4 | Speculative decoding | Rejected: needs SGLang/vLLM, MI355X/B300 only, source-available |

### rock8 — the AMD/ROCm path for Bonsai low-bit

[The-Monk/llama.cpp rock8-v1](https://github.com/The-Monk/llama.cpp/releases/tag/rock8-v1)
is an all-AMD RDNA HIP fork that ports the Bonsai low-bit stack the prism fork
only ships for CUDA/Metal: Q1_0/Q2_0 SWAR+dp4a decode kernels, a gated-delta-net
DPP wave reduction, RDNA4-only MXFP6/FP8 paths, and `tools/graft_mtp.py` to graft
an MTP head onto a Bonsai target. Source-only (build `-DGGML_HIP=ON`, ROCm clang).

- **Targets gfx1030;gfx1100;gfx1151;gfx1201** (RDNA2/3/3.5/4). This is the real
  AMD-native Bonsai path — it corrects the earlier "kernels are CUDA/Metal only"
  read (see [../docs/bonsai-method.md](../docs/bonsai-method.md)).
- **RDNA4 (R9700, gfx1201): track and A/B.** Explicitly targeted,
  including the RDNA4-only MXFP6/FP8 paths. A ROCm Bonsai path to compare
  against the RADV Vulkan one and
  against the IQ4_XS MoE. Caveat: the repo has had no commits since
  2026-06-30 and no release after rock8-v1 (2026-08-16), so expect a rebase
  onto a current llama.cpp as the first task.
- **RDNA2 (6700 XT, gfx1031): uncertain.** gfx1031 is **not** in the target list
  (gfx1030 is); "gfx103x" support is implied, not confirmed. May need gfx1031
  added or the gfx1030 override. And the gains are mostly prefill/spec — decode
  on a dense 27B stays bandwidth-bound, so it likely won't beat the MoE Qwen as a
  daily driver.
- Correctness quoted: Bonsai-27B Q2_0 g128 PPL 10.1465. Hackathon-stage, no
  prebuilt binaries. **MIT** — the LICENSE is kept at the `rock8-v1` tag (ggml
  authors); new kernels default to MIT, and any ported from Bonsai's Apache-2.0
  code are permissively compatible.

## Firmware and scheduling

| Project | What it is | Verdict |
|---|---|---|
| tinygrad Worm | Persistent GPU scheduler, tested on 96-CU 7900 XTX | Research reference; R9700 has 64 CUs. See [../docs/worm.md](../docs/worm.md) |
| PSP reimplementation | Run our own code on the Platform Security Processor | Long bet; precondition for replacing any on-card firmware. See [../firmware/README.md](../firmware/README.md) |
| Zagitta/gpu-unlock | Firmware unlock | Doesn't apply: the R9700 *is* the unlocked AI PRO variant of the 9070 XT, at its rated 300 W cap |

## RDNA2 playground (former 6700 XT)

The 6700 XT is Navi 22, **gfx1031**. Some of these target Navi 21 (gfx1030) and
won't run unchanged. All single-commit, low-star, self-reported.

| Project | What it is | Runs on the 6700 XT? | Verdict |
|---|---|---|---|
| [leapdragon/rdna2-v620-architecture-guide](https://github.com/leapdragon/rdna2-v620-architecture-guide) | 12-chapter docs-only guide to RDNA2 LLM inference (ISA, ROCm/Triton stack, llama.cpp/vLLM deep dives, gotchas) | Reading, yes | **Read it.** Best background for the inference track. Author measures 27B at 40–50 t/s on 2× V620. Says gfx1031 "largely untested", so numbers don't transfer |
| [FaisalBiyari/vLLM-ALU-RDNA2](https://github.com/FaisalBiyari/vLLM-ALU-RDNA2) | vLLM 0.30 fork adding an RDNA2 attention backend + decode GEMMs | No — gfx1030 (W6800/V620) only, validated on 4-die TP4, fp16 27B | Note for later. Closest thing to working vLLM on RDNA2, but not for this card, and fp16 27B won't fit 12 GB. Revisit if vLLM matters |
| [Maxritz/ROCr-LLM-RDNA2](https://github.com/Maxritz/ROCr-LLM-RDNA2) | From-scratch GGUF engine driving the GPU via raw ROCr/HSA, hand-written gfx1031 kernels, no HIP | **Yes — targets the 6700 XT directly** | **The real playground piece.** ~23 t/s on Llama-1B Q8_0, author estimates a ~380 t/s memory-bound ceiling, gap is host round-trips. Same lesson as Worm: kill the round-trips. Research toy, not a server |
| [RamenFast/bonsai27b-vulkan](https://github.com/RamenFast/bonsai27b-vulkan) | install/run scripts for Ternary Bonsai-27B (1.71 bpw, 7.17 GB) on a llama.cpp fork via Mesa RADV Vulkan | **Yes** | Measured on the 6700 XT: roughly 14 tok/s decode, slower than Qwen; see [results](../rdna2/results/bonsai-vs-qwen.md). |
