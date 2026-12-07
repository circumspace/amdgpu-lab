# R9700 arrival and first load — 2026-12-07

Arrival-day smoke run. Not a baseline: trivial prompts, one slot, warm page
cache. The ordered bring-up plan in [../bringup.md](../bringup.md) governs the
real measurements; this records what changed to make the card serve at all.

## Card state at arrival

- Navi 48 [1002:7550→7551] rev c0 enumerated as `2d:00.0`, amdgpu bound; only
  a benign RAS note in the kernel log (`GECC is disabled`).
- PCIe link: 32.0 GT/s (Gen4) × 16, as expected for the 4.0 slot.
- `power1_cap` = 300 W as shipped.
- VRAM total: 34,208,743,424 B ≈ 31.9 GiB.
- sclk table tops at 2350 MHz; idle 500 MHz.

## What had to change (production stack, not a benchmark build)

The daemon's self-built image (then `localhost/llm-swap:262-b11804-pr30220`,
llama.cpp `c7fc5094` + pr-30220 patch on `rocm/dev-ubuntu-24.04:7.2.1`)
compiled HIP code objects for **gfx1030 only**, and the quadlet carried
`HSA_OVERRIDE_GFX_VERSION=10.3.0` from the 6700 XT. On the R9700 that loaded
RDNA3 code objects onto a gfx1201 device: `llama-server` core-dumped in
`libhsa-runtime64` before finishing model load. Removal of the override alone
would not have helped — there were no gfx1201 objects to load.

Changes, with `.pre-r9700` backups in the same directories:

1. `Containerfile`: `ROCM_DOCKER_ARCH` `gfx1030` → `gfx1201` (same commit,
   same patch, same ROCm 7.2.1 base — runtime enumerates
   `amdgcn-amd-amdhsa--gfx1201`; its rocBLAS has no gfx1201 Tensile libraries,
   which ggml-HIP does not need).
2. `llm-llama.container`: dropped `HSA_OVERRIDE_GFX_VERSION` entirely —
   gfx1201 is natively supported, as the spec sheet said.
3. `config.yaml` qwen3.6: dropped `--n-cpu-moe 24` — the 12 GB card forced
   experts into system RAM; the 32 GB card does not. Everything else
   (131072 ctx, q8_0 KV, DSpark + ngram-mod, `-ctxcp 4`) unchanged.

Separately, all three quadlets deadlocked at the first reboot because they
started before tailscale had the IP up (gateway publishes on 100.123.43.50).
Fixed with `ExecStartPre` gates (gateway: tailscale address present;
swap-build: DNS up) and verified on the attended boot at 12:57: all services
auto-started, zero bind errors. A ~90 s boot stall remains from podman's
network-online helper because `NetworkManager-wait-online.service` is masked.

Provenance: the rebuilt image is tagged
`localhost/llm-swap:262-b11804-pr30220-gfx1201`; the previous gfx1030 build is
kept as `…-pr30220-gfx1030` for rollback, and the ambiguous untagged name was
removed.

## First load

Model load completed in ~4 s from a warm page cache. Then, greedy
(`temperature: 0`), single slot, q8_0 KV, 131072 context, DSpark + ngram-mod
drafting, everything resident on the GPU:

| Run | Prompt | Decode | Draft acceptance |
|---|---|---|---|
| 16-token smoke | 17 tok | 148.3 tok/s | 11/11 |
| 17 × 23 sanity | 5 tok | 199.6 tok/s | 316/369 (86%) |
| Gateway end-to-end | 436 tok | 184.5 tok/s | 11/12 |

Prefill on the tiny prompts is meaningless (70–116 tok/s); the 436-token
gateway request prefilled at 2295 tok/s.

Sanity: the arithmetic answer was **391** and the reasoning text is coherent
English — no garbage-output pathology. The empty-content first result was the
32-token cap being consumed by the reasoning budget, not a bad build.

Telemetry sampled during the burst: 20.7 GiB VRAM at load (≈11 GiB headroom
with the 128k context and drafter in), 2104 MHz observed clock, 36 °C, 58 W
at burst start — sustained power and thermal behavior under real load are not
yet measured.

## Against the pre-arrival predictions

Short-context decode came in at ~148–200 tok/s against the daemon's
production reference of 60–67 tok/s on the 6700 XT — the guaranteed
2.5–3.5× resident-decode win from [../expectations.md](../expectations.md)
looks right at the shallow end, with 100%/86% draft acceptance. The deep
depths (32k/128k/256k), slot sweeps, and the per-backend A/Bs are the actual
step-2/3 baseline and are still pending.
