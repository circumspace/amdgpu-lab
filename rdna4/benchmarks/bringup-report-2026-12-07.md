# R9700 bring-up day report — 2026-12-07

One-day summary: card arrived, Qwen3.6-35B-A3B Heretic IQ4_XS was baseline-tested, and rdna-boosts r442 was promoted with evidence. Details and raw data in the linked records; this is the overview.

## What happened

1. **Arrival & fixes.** R9700 enumerated clean (Gen4 x16, 300 W cap,
   31.86 GiB). The old image was gfx1030-only with an HSA override from the
   6700 XT — it core-dumped on the new card. Rebuilt for gfx1201, dropped the
   override and removed the CPU-expert setting for the text model. Boot-order race
   (quadlets before tailscale IP) found and gated; verified on an attended
   boot. [first-load.md](first-load.md)
2. **Baseline (step 2).** Single-slot server decode rates for 20–22-token
   answers were 184 / 126.8 / 88.8 / 64.9 tok/s at 1k / 32k / 128k / 240k.
   A 262144-token configuration loaded and one needle was recalled at
   245802 prompt tokens; this is not a broad recall test.
   [baseline](baseline-2026-12-07.md)
3. **Two-slot investigation.** Short answers sometimes decoded during another
   prefill at ~2 tok/s. [Details](two-slot-collapse-2026-12-07.md)
4. **A/B (steps 3–4).** r442 led these short-answer samples at every
   depth; different builds and ROCm runtimes prevent isolating the cause.
   [A/B](ab-2026-12-07.md)
5. **Initial checks and soak.** Three greedy comparisons matched; two 17-token
   answers at 64k×2 on `-ib 256` reported 138/130 tok/s per-request decode.
   mini50 resolved 29/50 vs a historical 27/50, with one grading error;
   this small comparison cannot rule out quality regression. r442 was
   deployed for the user-approved soak. [Details](r442-gates-2026-12-07.md)
6. **Side answers.** Qwen4 Q3 loaded at 262k (21.3 GiB; its 10.7 GiB lazy
   embedding table is host-side). Drafter-inclusive fit was estimated, not
   measured; speed and quality were not measured in that fit test.
   [qwen4-fit-2026-12-07.md](qwen4-fit-2026-12-07.md)

## Historical comparison vs the 6700 XT

The old 6700 XT reference was 60–67 tok/s fresh code, 38 tok/s decode
and 487 tok/s prefill after about 117k tokens. The r442 128k needle run
reported 158 tok/s decode and 2995 tok/s prefill, but generated only
22 tokens and used a different prompt and stack. Do not treat the ratio as
a general coding-workload speedup.

The live configuration inspected on 2026-12-07 preloads Qwen4; Qwen3.6
remains available at 131072 context with one slot. The 262144 context was
a separate sweep, not the Qwen3.6-35B-A3B Heretic IQ4_XS 131072-token serving setting.

## Remaining

- Vision-path check; post-boot re-verification when an attended boot is
  appropriate (the encrypted host requires physical unlock).
- Broader draft-depth and KV tuning, including sampled and concurrent
  workloads; the short Qwen4 trials are in [r9700.md](r9700.md).
  The proposed −50 mV undervolt is untested; address the 110 °C sampled
  junction temperature before sustained high-power tests.
- Engine/model trials: Loom, Paiton and Qwen3.8-27B Q6.
- Optional: r442 two-lane-prefill source build.

Rollback to b11804-gfx1201 remains one config copy + restart away
(procedure in [r442-gates-2026-12-07.md](r442-gates-2026-12-07.md)).
