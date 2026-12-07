# Two-slot "collapse" resolved: prefill starvation — 2026-12-07

Follow-up to [baseline-2026-12-07.md](baseline-2026-12-07.md), which reported
a ~40× decode collapse with two slots at ≥64k occupied depth. Raw records:
`two-slot-collapse-2026-12-07.jsonl`. Harness now records per-request timings
and uses a long generation (≥2048 tokens) for concurrent runs.

## Mechanism

The baseline's needle question produces a **~21-token answer**. With two
slots, the request whose prefill finishes first decodes its entire answer
*while the other slot is still prefilling*. llama.cpp's scheduler interleaves
2048-token prefill chunks with decode steps, so the decoding stream gets
~1–5 tok/s. The server timing block shows it directly: slot 0 `eval time =
6934 ms / 21 tokens (2.88 t/s)` ending exactly as slot 1's 64k prefill is
still at progress 0.28.

Per-request isolation at 64k×2 (short answers) — every variant shows the
same split, so neither speculation nor unified KV is the cause:

| Variant | Decoding during other's prefill | Decoding alone |
|---|---|---|
| spec on, `-kvu` | 2.5 t/s | 74.7 t/s |
| spec on, no `-kvu` | 5.2 t/s | 95.6 t/s |
| spec off, `-kvu` | 1.0 t/s | 41.2 t/s |

The earlier 120k×2 "57.8 tok/s" and 32k×2 "106 tok/s" were timing luck:
prefills short enough or ordered such that the answer escaped the other
slot's prefill window.

## Steady-state dual decode (long generations, 64k×2)

With ~1500-token generations, decode continues past both prefills:

| Variant | Per-stream tok/s | Combined | Recall |
|---|---|---|---|
| spec on, `-kvu`, ub 1024 | 24.6 / 56.5 | ~81 | pass |
| spec on, `-kvu`, ub 256 | 23.4 / 56.0 | ~79 | pass |
| spec on, no `-kvu` | 31.1 / 39.2 | ~70 | pass |
| spec off, `-kvu` | 21.7 / 38.0 | ~60 | pass |

- True dual decode is bandwidth-shared, not pathological: ~80 tok/s combined
  with speculation vs ~60 without — speculation still pays ~1.3× under
  concurrency.
- Per-stream asymmetry (24 vs 56) is the prefill-overlap blend: the stream
  that starts decoding first averages its starved phase into its rate.
- **`-ub 256` does not mitigate starvation** — chunk size is not the lever;
  the scheduler prioritizes completing prefills. Runtime occupancy gating
  (draft/decode only while one request active) is the plan's named mitigation
  and is an engine feature llama.cpp does not expose; Loom/RDNA-FAST-style
  shared-slot scheduling is where to test it.

## What remains true from the baseline

- The combined-capacity thrash near 262k is real and separate: explicit
  `failed to find free space in the KV cache` errors; keep ≥ batch-size
  headroom in the unified pool.
- The swap unload/load OOM race recurred (502s on a model swap); the harness
  now retries once after 15 s. Production impact remains transient.

## Production guidance

Two slots are fine for shallow contexts and short answers. A long prefill in
one slot starves a concurrent decoder to ~1–5 tok/s until it completes —
unavoidable on this engine without occupancy gating. Single-slot production
at 128k is unaffected. Any two-slot promotion needs either gating support or
acceptance of prefill-window latency spikes.
