# amdgpu-lab

AMD GPU inference experiments: running local LLMs on Radeon, plus the firmware
and scheduler work around it. The source repository is
[`circumspace/amdgpu-lab`](https://git.circum.space/circumspace/amdgpu-lab).

Hardware-specific material lives under `rdna2/`, `rdna3/` and `rdna4/`;
cross-architecture research sits at the top level. A shared idea or project
does not imply its kernels or benchmark results transfer unchanged.

## Layout

```
rdna2/                 RX 6700 XT (gfx1031) — current host
  specs/               host and card facts
  runs/                Containerfiles and sweep scripts (reproducible)
  benchmarks/          measured numbers
  results/             verdicts and comparisons
rdna3/                 RX 7900 XTX (gfx1100) — historical reference
  benchmarks/          third-party RDNA3 results and estimates
rdna4/                 Radeon AI PRO R9700 (gfx1201) — target card
  specs/               card facts
  bringup.md           ordered bring-up plan for benchmark-host
  expectations.md      pre-arrival per-model predictions, to compare with measurements
  open-questions.md    what's unresolved
projects/              external projects inspected, with a verdict each
firmware/              on-card firmware blocks; imported Astra PSP analysis
docs/                  cross-cutting notes — Worm scheduler, Bonsai method
```

## Status

- **RDNA2 (6700 XT):** production is the heretic
  [Qwen3.6-35B-A3B IQ4_XS](https://huggingface.co/hermeticvm/Qwen3.6-35B-A3B-heretic-MTP-IQ4_XS-GGUF)
  on ROCm with DSpark + n-gram and 64 GiB dual-channel RAM. The
  [Qwen3.6 measurements](rdna2/benchmarks/qwen36.md) cover the RAM upgrade,
  speculation, backend comparisons and the rdna-boosts fork. The
  [Qwen3.8 Flash Next experiment](rdna2/benchmarks/qwen38.md) is not deployed.
  [Qwen4-35B-A3B first trials](rdna2/benchmarks/qwen4.md) (2026-12-04): runs
  correctly with CPU-offloaded experts; prefill at agentic depth is ~3.8×
  slower than production Qwen3.6 — not a production candidate on this card.
  Bonsai 27B fits with 110K context but is slower; see
  [bonsai-vs-qwen.md](rdna2/results/bonsai-vs-qwen.md).
- **RDNA4 (R9700):** arrived 2026-12-07, installed in the daemon; production
  runs on it after a gfx1201 rebuild (the old image was gfx1030-only and its
  `HSA_OVERRIDE_GFX_VERSION` crashed the HSA runtime). Baseline measured:
  [rdna4/benchmarks/baseline-2026-12-07.md](rdna4/benchmarks/baseline-2026-12-07.md)
  — single-slot decode 184 / 126.8 / 88.8 / 64.9 tok/s at 1k / 32k / 128k /
  240k occupied depth, speculation worth 1.9–2.3×, 262k window fit and
  recall verified. Two-slot deep "collapse" resolved as prefill starvation
  ([rdna4/benchmarks/two-slot-collapse-2026-12-07.md](rdna4/benchmarks/two-slot-collapse-2026-12-07.md));
  steady dual decode ~80 tok/s combined at 64k×2, occupancy gating untested.
  Step-3/4 A/B done:
  [rdna4/benchmarks/ab-2026-12-07.md](rdna4/benchmarks/ab-2026-12-07.md) —
  rdna-boosts r442 (ROCm 10.2) wins every depth (263.9 / 173.1 / 157.8 /
  134.4 tok/s); Vulkan competitive at depth but not the promotion path.
  **r442 promoted to production** after passing all gates: greedy sanity,
  concurrency (prompt admission + `-ib 256`), and mini50 29/50 vs the 27/50
  reference ([rdna4/benchmarks/r442-gates-2026-12-07.md](rdna4/benchmarks/r442-gates-2026-12-07.md)).
  Remaining steps per [rdna4/bringup.md](rdna4/bringup.md); engine search
  space in [rdna4/engine-design.md](rdna4/engine-design.md).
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
