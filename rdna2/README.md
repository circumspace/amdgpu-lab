# RDNA2 (RX 6700 XT) — historical archive

The RX 6700 XT (Navi 22, gfx1031, 12 GB) was the card before the R9700
arrived on 2026-12-07. These notes are kept for method, history and
reproducibility; RDNA2 results do not transfer to RDNA4. Current work is in
[`../rdna4/`](../rdna4/) and the [R9700 overview](../README.md).

## Contents

- [Host and card specs](specs/benchmark-host-6700xt.md)
- **Benchmarks:**
  - [Qwen3.6-35B-A3B Heretic IQ4_XS](benchmarks/qwen36.md) — final 6700 XT configurations, RAM upgrade, ROCm/Vulkan/Strata comparisons
  - [Qwen3.8 Flash Next](benchmarks/qwen38.md) — Q2 CPU-offloaded trial
  - [Qwen4-35B-A3B](benchmarks/qwen4.md) — first trials on the 6700 XT
  - [Bonsai-27B](benchmarks/bonsai.md) — Vulkan/RADV ternary quant
  - [Measured baselines](benchmarks/baselines.md)
- [Bonsai 27B versus Qwen3.6-35B-A3B Heretic IQ4_XS](results/bonsai-vs-qwen.md)
- [RDNA2 project notes](projects.md)
- `runs/` — sweep scripts and Containerfile from this period
