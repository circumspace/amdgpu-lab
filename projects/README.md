# Projects inspected

Verdicts are for the Radeon AI PRO R9700 (gfx1201, planned purchase) unless
noted. "Measured by us" means on the current RDNA2 6700 XT; no new card is in
hand yet.

## Inference runtimes

| Project | What it is | Verdict |
|---|---|---|
| [stew675/llama-cpp-rdna-boosts](https://github.com/stew675/llama-cpp-rdna-boosts) | ROCm/HIP patch series on llama.cpp: adaptive MTP, WMMA flash attention, GDN prefill, BF16 KV, fused MoE, expert cache | **Primary RDNA4 stack, not a back-port.** Per its README, the WMMA flash-attn path, chunked-GDN kernel, k-quant VDR boosts and block 12's internal all-reduce were first built and validated on gfx1201; upstream's RDNA4 WMMA work derives from it, so the fork is ahead, not redundant. Very active (r335, 2026-11-21; open RDNA4 WIP: BF16 dense GEMMs via hipBLASLt #340, hc mixer Q8_0 #344, even FFN tensor split #342). Pin a release and A/B vs matched upstream. On RDNA2 the latest chunk-prefill test improved shallow contexts but regressed at 120k; see [results](../rdna2/benchmarks/qwen36.md#rdna-boosts-fork-latest-matched-upstream-test). |
| [Niko1221/Strata](https://github.com/Niko1221/Strata) | RX 6000 inference engine | On RDNA2, faster than llama.cpp b11865 at Qwen3.8 Q2 generation in one paired test, but slower than production llama.cpp for Qwen3.6. On R9700s, third-party Qwen3.8-Flash-Next IQ3_XXS measured 107-114 tok/s (kr4ckhe4d) but Avalon's author measured 31 tok/s on the same Strata build (UD-IQ4_XS) next to Avalon's 86.6 - setup-dependent. See [Qwen3.8](../rdna2/benchmarks/qwen38.md) and [Qwen3.6](../rdna2/benchmarks/qwen36.md#strata-vs-llamacpp). |
| [overdoingism/llama-Frankenstein](https://github.com/overdoingism/llama-Frankenstein) | Patch stack on rdna-boosts, R9700/gfx1201 only: fp8 prefill attention, `q8_0r` KV with a batch-invariant decode/verify kernel, hipBLASLt fp8 prefill matmuls, own fused GDN chunked kernel, GPU-resident speculative loop (sampling + acceptance on device), int2 draft-head scoring, pinned-memory prompt cache | **The most active R9700-specific performance work (r327, 2026-11-21; J2 v10 2026-11-22).** Qwen3.8-27B UD-Q5_K_M, 131k ctx, DFlash2: prefill 2742 tok/s @32k, decode 63.5 tok/s (71 @8k), with published KLD per lossy part and per-switch env kill switches (`FRANK_ALL=0`). Source-only patches, no binaries; targets dense models (MoE experts stay on rdna-boosts paths). A/B candidate on arrival, one arm above a pinned rdna-boosts baseline. |
| [kr4ckhe4d/local-llm-benchmarks](https://github.com/kr4ckhe4d/local-llm-benchmarks) | Measured llama.cpp benchmarks on RX 9070 XT + R9700 (ROCm 7.2), scripts and raw logs included | **Best external reference numbers for our exact card:** Qwen3.8-27B UD-Q6_K + MTP 57 tok/s (IQ4_XS 71, 85% acceptance); Qwen3.6-35B-A3B UD-Q6_K 72 tok/s and 3,170 tok/s prefill at 128k depth; MoE on two cards +38-183% over CPU offload. Also DFlash2-QAT, TurboQuant KV, Strata IQ3_XXS 107-114 tok/s, and an RDNA4 matvec grid fix worth upstreaming (in its Inkling file). |
| [freriadoc/Avalon](https://github.com/freriadoc/Avalon) | ROCm Flash Next with dynamic GPU expert cache and CPU/GPU overlap | Author tested an RX 7900 XT; **the R9700 is now measured** (by the author, on an older Xeon): 262k context with MTP at 86.6 tok/s, prefill 1,522/1,906/1,803 at 4k/16k/32k; Strata on the same machine 31 tok/s. Caveats: RDNA4 is reported-working, not measured-by-author; the chunked prompt GDN kernel is RDNA3-only. With 32 GB resident weights its cache/overlap work may be moot, but 262k context is its own draw. |
| [aguaishuo/R9700 Vulkan + native vLLM guide](https://github.com/aguaishuo/AMD-Radeon-AI-PRO-R9700-llama-cpp-Vulkan-MTP) | Measurement repo for R9700 inference: llama.cpp Vulkan + MTP/DFlash2 and native Linux vLLM (Radiance) + DFlash, four slots on one card | Two R9700-specific facts worth keeping: `RADV_DEBUG=nocompute` is **essential** for RDNA4 Vulkan performance (Mesa 25.2.8), and native vLLM serves four 160k-slot models from one R9700 with 5-min idle unload (cold reload 178-205 s). Host-migration retest (X99/Xeon) showed 27B perf roughly unchanged. |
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
- **RDNA4 (R9700, gfx1201): track and A/B on arrival.** Explicitly targeted,
  including the RDNA4-only MXFP6/FP8 paths, and it is now the primary card in
  the plan. A ROCm Bonsai path to compare against the RADV Vulkan one and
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

## RDNA2 playground (current 6700 XT, until the R9700 arrives)

The 6700 XT is Navi 22, **gfx1031**. Some of these target Navi 21 (gfx1030) and
won't run unchanged. All single-commit, low-star, self-reported.

| Project | What it is | Runs on the 6700 XT? | Verdict |
|---|---|---|---|
| [leapdragon/rdna2-v620-architecture-guide](https://github.com/leapdragon/rdna2-v620-architecture-guide) | 12-chapter docs-only guide to RDNA2 LLM inference (ISA, ROCm/Triton stack, llama.cpp/vLLM deep dives, gotchas) | Reading, yes | **Read it.** Best background for the inference track. Author measures 27B at 40–50 t/s on 2× V620. Says gfx1031 "largely untested", so numbers don't transfer |
| [FaisalBiyari/vLLM-ALU-RDNA2](https://github.com/FaisalBiyari/vLLM-ALU-RDNA2) | vLLM 0.30 fork adding an RDNA2 attention backend + decode GEMMs | No — gfx1030 (W6800/V620) only, validated on 4-die TP4, fp16 27B | Note for later. Closest thing to working vLLM on RDNA2, but not for this card, and fp16 27B won't fit 12 GB. Revisit if vLLM matters |
| [Maxritz/ROCr-LLM-RDNA2](https://github.com/Maxritz/ROCr-LLM-RDNA2) | From-scratch GGUF engine driving the GPU via raw ROCr/HSA, hand-written gfx1031 kernels, no HIP | **Yes — targets the 6700 XT directly** | **The real playground piece.** ~23 t/s on Llama-1B Q8_0, author estimates a ~380 t/s memory-bound ceiling, gap is host round-trips. Same lesson as Worm: kill the round-trips. Research toy, not a server |
| [RamenFast/bonsai27b-vulkan](https://github.com/RamenFast/bonsai27b-vulkan) | install/run scripts for Ternary Bonsai-27B (1.71 bpw, 7.17 GB) on a llama.cpp fork via Mesa RADV Vulkan | **Yes** | Measured on the 6700 XT: roughly 14 tok/s decode, slower than Qwen; see [results](../rdna2/results/bonsai-vs-qwen.md). |
