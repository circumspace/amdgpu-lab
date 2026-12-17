# Expectations written before the card arrives

Predictions from 2026-11-21, before purchase, to compare against measured
reality during bring-up. Anchored on external measurements: kr4ckhe4d
(9070 XT + R9700, ROCm 7.2), llama-Frankenstein (R9700), Avalon (author-run
R9700), Strata. The predictions below are historical, not current findings;
the measured section records what the samples can and cannot establish.

## The card's arithmetic

Decode ceiling is ~644 GB/s ÷ resident GiB per token: a dense 27B at
UD-Q6_K (~22 GiB) tops out ~29 tok/s bare, at IQ4_XS (~14 GiB) ~45. The
measured numbers above the ceiling are speculation multiplying from there.
The 15-16 tok/s dense wall of RDNA2 was CPU-expert reads, not the card — it
disappears regardless of engine.

## Per-model predictions

| Model | Fit | Decode, single user | Prefill | Basis |
|---|---|---|---|---|
| Qwen3.8-27B UD-Q6_K + MTP/DFlash2 | ~22 GiB + KV + drafter, fits | 55-75 tok/s (measured 57-71 externally) | 2700-2900 tok/s (measured) | kr4ckhe4d, Frankenstein |
| Qwen3.8-27B on stock upstream, no/failing speculation | fits | 30-45 tok/s (predicted) | ~1000-2000 (predicted) | ceiling math; RDNA3 reported 41.7 at IQ4_XS |
| Qwen3.8 Flash Next MoE, IQ3-class | fits easily | 90-130 tok/s (predicted; Strata measured 107-114 at IQ3_XXS) | high | kr4ckhe4d/Strata |
| DaisyRose-27B IQ4_XS + MTP | 14.3 GiB + mmproj, fits | 55-70 with MTP, ~40 bare (predicted) | like Qwen3.8 (predicted) | same footprint as Qwen3.8-27B |
| Qwen3.6-35B-A3B Heretic IQ4_XS | ~18 GiB fully resident, fits | 90-130 tok/s vs 62 today (predicted; 72 measured at UD-Q6_K) | 3000+ vs ~840 (predicted; 3170 measured) | kr4ckhe4d |
| Nemotron 3.5 Lightning 30B-A3B Q8_0 + MTP | fits | 167 tok/s (measured) | cheap | kr4ckhe4d |
| Gemma 4 26B-A4B Q4 + MTP | fits | 143 tok/s claimed, author retracted the row — unverified | – | kr4ckhe4d |
| Inkling-2-Mini | fits, quality unclear | 31-54 tok/s | – | kr4ckhe4d, vllm-redshift |
| GLM-4.7-Flash 30B-A3B | fits | 75 empty, prefill collapses to 154 at 128k — dropped by its author | – | kr4ckhe4d |
| 70B dense, any 100B+ MoE | does not fit | – | – | weights alone exceed 32 GB |

## Conditions that move the numbers

- The dense 55-75 tok/s band needs rdna-boosts + Frankenstein/DFlash2; stock
  upstream sits at 30-45 until the bring-up A/Bs finish. Budget weeks, not days.
- Frankenstein's numbers are Qwen3.8-27B-specific (its DFlash2 drafter, fp8
  dense tricks); do not extrapolate to MoE models.
- Two slots cost ~40-50% each (31-33 vs 62 today). Residency removes the
  long-prompt starvation, not the concurrency cost.
- One resident model: 18 GiB + 22 GiB do not co-exist; llama-swap still swaps.
- Qwen3.6-35B-A3B has 262,144 native context. An R9700 owner reports
  running Q4_K_M at near 256k using llama.cpp Vulkan and f16 KV, without
  host-archived KV, though offload was inferred and the run awaits
  re-verification after a RAM stability problem. Fit and quality for our
  heretic IQ4_XS, q8 KV, DSpark and two slots remain unmeasured; see
  [bringup.md](bringup.md).
- Host RAM speed stops mattering once nothing is offloaded; PCIe 4.0 vs 5.0
  is irrelevant at batch 1.
- First Qwen4-35B-A3B trials on the 6700 XT (2026-12-04,
  [qwen4.md](../rdna2/benchmarks/qwen4.md)): heretic IQ4_XS is the fastest
  decoder measured of the four quants tried (16 tok/s with CPU-offloaded
  experts), Vulkan beat day-0 ROCm ~2× on the QSA/GDN graph, fixed-depth MTP
  loses outside copy-heavy work, and the 128k q8_0-KV window fits alongside
  offloaded experts. On the R9700, full expert residency removes the
  prefill-at-depth bottleneck (125 tok/s at 108k on the 6700 XT is the
  offload cost, not a model limit).

## Quality comparison

Qwen3.8-27B beats Qwen3.6-35B-A3B on every coding benchmark (vendor-reported):

| Benchmark | Qwen3.6-35B-A3B | Qwen3.8-27B | Delta |
|---|---|---|---|
| SWE-bench Pro | 49.5–53.5% | **61.7%** | +12 pts |
| LiveCodeBench v6 | 80.4% | **90.3%** | +10 pts |
| Terminal-Bench | 51.5 (v2.0) | **73.0 (v2.1)** | +21 (diff version) |

Quantization quality plateau on Qwen3.8-27B is real — Q5, Q6, and Q8 cluster within noise on MBPP+ (56.9–59.3%). The Q4 penalty is ~2 points on MBPP+, modest relative to the ~10-point advantage over Qwen3.6. On HumanEval+ (164 problems) differences across all quants are within sampling noise.

For context headroom on 32 GB: Qwen3.8-27B dense at Q4_K_M uses ~16.5 GB, leaving ~15.5 GB for KV cache and overhead — enough for 128K with q8_0 KV or 256K+ with q4_0 KV. The MoE Qwen3.6-35B-A3B at Q4_K_M takes ~22 GB, leaving only ~10 GB for context.

## Comparison checklist for bring-up week

This is a comparison checklist, not execution order. Follow
[bringup.md](bringup.md): resident Qwen3.6-35B-A3B Heretic IQ4_XS first, stock ROCm vs
Vulkan, pinned rdna-boosts, then Loom before the remaining engine/model trials.

1. Stock upstream, Qwen3.8-27B UD-Q6_K, no speculation: 30-45 tok/s, or the
   ceiling arithmetic is wrong somewhere.
2. Pinned rdna-boosts + DFlash2, same model: 55-75 tok/s; KLD sanity against
   a no-speculation run (quantized-target draft divergence, llama.cpp #25618).
3. Frankenstein arm on the same baseline: 63+ at 32k depth; recompute the
   published KLD before trusting any switch default.
4. Qwen3.6 heretic IQ4_XS fully resident: ≥90 tok/s single user, 3,000+
   prefill; whether Qwen3.6-35B-A3B Heretic IQ4_XS becomes the default rides on this number.
5. Two-slot concurrency: expect ~40-50% each, record whether a 100k+ prompt
   in one slot still starves the other.

## Measured 2026-12-07 — Qwen3.6-35B-A3B Heretic IQ4_XS baseline

[benchmarks/baseline-2026-12-07.md](benchmarks/baseline-2026-12-07.md):
single-slot decode 184 / 126.8 / 88.8 / 64.9 tok/s at 1k / 32k / 128k / 240k;
the 90–130 prediction was depth-unspecified and holds at 32k, shallow beat
it. Prefill 3000+ held to 32k, then 2234 / 1526 at 128k / 240k. The
1.9–2.3× spec gains are from short needle answers, not sustained decode.
Two-slot per-request rates also include scheduling overlap and cannot be
added to establish aggregate throughput; see
[benchmarks/two-slot-collapse-2026-12-07.md](benchmarks/two-slot-collapse-2026-12-07.md).
A 262144-token configuration loaded and one needle was recalled at 245802
prompt tokens; broader long-context recall and quality remain open.

Step-3/4 A/B same day ([benchmarks/ab-2026-12-07.md](benchmarks/ab-2026-12-07.md)):
rdna-boosts v18-r442 on ROCm 10.2 led these short-answer samples at every
depth (263.9 / 173.1 / 157.8 / 134.4 tok/s at 1k / 32k / 128k / 240k),
despite lower draft acceptance. Builds and runtimes differ, so the results do
not isolate the cause. Vulkan was competitive in some decode samples; these
are not sustained workload or backend-wide rankings.

Quality sample (2026-12-07): mini50 on r442 **29/50** vs the historical
27/50 reference, with 0 infra failures but one grading error. This small
comparison does not establish equivalence or rule out regression. See
[benchmarks/r442-gates-2026-12-07.md](benchmarks/r442-gates-2026-12-07.md).
