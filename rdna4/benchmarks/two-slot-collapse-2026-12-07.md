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

## Long-generation two-request samples (64k×2)

With ~1500-token generations, decode continues past both prefills:

| Variant | Per-stream decode tok/s | Output tok/s over wall time | Recall |
|---|---|---|---|
| spec on, `-kvu`, ub 1024 | 24.6 / 56.5 | 34.5 | pass |
| spec on, `-kvu`, ub 256 | 23.4 / 56.0 | 32.0 | pass |
| spec on, no `-kvu` | 31.1 / 39.2 | 36.6 | pass |
| spec off, `-kvu` | 21.7 / 38.0 | 31.8 | pass |

- Server-reported per-stream decode rates include different overlap phases;
  their sum is not measured simultaneous throughput. Wall rates divide total
  generated tokens by the longest request wall time, including prefill.
- Per-stream asymmetry is consistent with the earlier decoder averaging its
  starved phase into its rate.
- `-ub 256` did not mitigate starvation in this probe. Other schedulers and
  arrival patterns require separate measurement.

## What remains true from the baseline

- The combined-capacity thrash near 262k is real and separate: explicit
  `failed to find free space in the KV cache` errors; keep ≥ batch-size
  headroom in the unified pool.
- The swap unload/load OOM race recurred (502s on a model swap); the harness
  now retries once after 15 s. Impact on the Qwen3.6-35B-A3B Heretic IQ4_XS service remains transient.

## Historical baseline guidance

These results describe b11804, not the later r442 deployment. A concurrent
long prefill caused severe decode starvation in the observed baseline
probes; see the later [r442 probes](r442-gates-2026-12-07.md) for a
different scheduler. Neither sample establishes behavior for all workloads.
