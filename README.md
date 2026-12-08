# amdgpu-lab

AMD GPU inference experiments: running local LLMs on Radeon, plus the firmware
and scheduler work around it. The source repository is
[`circumspace/amdgpu-lab`](https://git.circum.space/circumspace/amdgpu-lab).

Hardware-specific material lives under `rdna2/`, `rdna3/` and `rdna4/`;
cross-architecture research sits at the top level. A shared idea or project
does not imply its kernels or benchmark results transfer unchanged.

## Layout

```
rdna2/                 RX 6700 XT (gfx1031) — previous card
  specs/               host and card facts
  runs/                Containerfiles and sweep scripts (reproducible)
  benchmarks/          measured numbers
  results/             verdicts and comparisons
rdna3/                 RX 7900 XTX (gfx1100) — historical reference
  benchmarks/          third-party RDNA3 results and estimates
rdna4/                 Radeon AI PRO R9700 (gfx1201) — current card
  specs/               card facts
  bringup.md           ordered bring-up plan for benchmark-host
  expectations.md      pre-arrival per-model predictions, to compare with measurements
  open-questions.md    what's unresolved
projects/              external projects inspected, with a verdict each
firmware/              on-card firmware blocks; imported Astra PSP analysis
docs/                  cross-cutting notes — Worm scheduler, Bonsai method
```

## Status

- **RDNA2 (6700 XT):** the former production model was heretic
  [Qwen3.6-35B-A3B IQ4_XS](https://huggingface.co/hermeticvm/Qwen3.6-35B-A3B-heretic-MTP-IQ4_XS-GGUF)
  on ROCm with DSpark + n-gram and 64 GiB dual-channel RAM.
  [Qwen3.6 measurements](rdna2/benchmarks/qwen36.md) cover the RAM upgrade,
  speculation and backend comparisons. [Qwen4 first trials](rdna2/benchmarks/qwen4.md)
  were slower at long prompts on this card; [Bonsai 27B](rdna2/results/bonsai-vs-qwen.md)
  fit but generated more slowly.
- **RDNA4 (R9700):** installed on daemon on 2026-12-07. The default is now
  Qwen4-35B-A3B Heretic IQ4_XS with rdna-boosts r442, f16 KV and fixed
  two-token MTP drafts, 128k context and one request at a time. The V2
  refusal-reduction adapter is an on-demand trial, not the default.
  [Recorded R9700 results](rdna4/benchmarks/r9700.md) cover the Qwen3.6
  baseline, Qwen4 tuning and Vulkan trial. The Qwen3.6 r442 run passed its
  recorded mini50 and limited greedy and concurrency checks, but the
  short-answer A/B rates are not a full production-quality evaluation.
  A sustained trial reached the GPU's reported 110°C junction limit.
  Remaining work is in [rdna4/bringup.md](rdna4/bringup.md).
- **RDNA3 (7900 XTX):** never purchased; its [third-party benchmarks](rdna3/benchmarks/third-party.md)
  and the explicitly identified firmware and scheduler research remain
  references, not R9700 measurements.
## For AI models
- Probe the LLM inference stack at `../../circumspace/infrastructure/daemon/llm/` (gateway, swap scheduler, benchmarks); check current inference config in `../../circumspace/infrastructure/inventory/fra6.yaml#offsite.daemon`.

## Two tracks

1. **Inference** — get the best local LLM out of each card (llama.cpp forks,
   ExLlamaV3, tinygrad, vLLM). See `projects/` and the per-arch `benchmarks/`.
2. **Firmware and scheduling** — the longer bet: tinygrad's Worm persistent
   scheduler and reimplementing on-card firmware (PSP code execution is the
   gate). See `docs/worm.md` and `firmware/`.
