# R9700 bring-up day report — 2026-12-07

One-day summary: card arrived, production migrated, engine promoted with
evidence. Details and raw data in the linked records; this is the overview.

## What happened

1. **Arrival & fixes.** R9700 enumerated clean (Gen4 x16, 300 W cap,
   31.86 GiB). The old image was gfx1030-only with an HSA override from the
   6700 XT — it core-dumped on the new card. Rebuilt for gfx1201, dropped the
   override, made the production model fully resident. Boot-order race
   (quadlets before tailscale IP) found and gated; verified on an attended
   boot. [first-load.md](first-load.md)
2. **Baseline (step 2).** Single-slot decode 184 / 126.8 / 88.8 / 64.9 tok/s
   at 1k / 32k / 128k / 240k; speculation worth 1.9–2.3×; 262k window fit and
   recall verified. [baseline-2026-12-07.md](baseline-2026-12-07.md)
3. **Two-slot "collapse" investigated.** Short answers decoded inside the
   other slot's prefill at ~2 tok/s — scheduler starvation, not hardware.
   [two-slot-collapse-2026-12-07.md](two-slot-collapse-2026-12-07.md)
4. **A/B (steps 3–4).** rdna-boosts r442 (ROCm 10.2) beat official b13043 and
   Vulkan at every depth: 263.9 / 173.1 / 157.8 / 134.4 tok/s, with *lower*
   draft acceptance — a kernel win. [ab-2026-12-07.md](ab-2026-12-07.md)
5. **Promotion gates.** Greedy outputs byte-identical spec on/off; r442's
   prompt admission + `-ib 256` fixed the starvation (138/130 tok/s per
   stream at 64k×2); mini50 **29/50** vs 27/50 reference, 0 infra failures.
   **r442 promoted to production.**
   [r442-gates-2026-12-07.md](r442-gates-2026-12-07.md)
6. **Side answers.** Qwen4 Q3 fits 262k comfortably (21.3 GiB; 10.7 GiB of
   the model is a host-side lazy embedding table, not GPU weights) — speed
   and quality still unmeasured.
   [qwen4-fit-2026-12-07.md](qwen4-fit-2026-12-07.md)

## Headline comparison vs the 6700 XT

| Metric | 6700 XT | R9700 + r442 |
|---|---|---|
| Fresh decode | 60 tok/s | 264 tok/s |
| Decode at ~128k | 38 tok/s | 158 tok/s |
| Prefill at ~128k | 487 tok/s | 2995 tok/s |
| Two requests, 64k each | 31–33 tok/s each | 130–138 each |
| Short answer during long read | ~4.6 min wait | ~100+ tok/s |
| mini50 | 27/50 | 29/50 |
| Exam pace | ~6.3 min/task | ~2.4 min/task |
| Context | 128k, tight | 262k verified |

## Remaining

- Vision-path check; post-reboot re-verification (kernel 7.3.6 + firmware
  20261124 staged, reboot is user-attended).
- Tuning sweeps (draft depth, `-ub`, KV dtype, −50 mV undervolt) — estimated
  10–30% more at depth, percentages not multipliers.
- Engine/model trials: Loom, Paiton, Qwen3.8-27B Q6, Qwen4 speed retest.
- Optional: r442 two-lane-prefill source build.

Rollback to b11804-gfx1201 remains one config copy + restart away
(procedure in [r442-gates-2026-12-07.md](r442-gates-2026-12-07.md)).
