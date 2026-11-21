# benchmark-host bring-up plan

Target host: `benchmark-host`. The planned card changed from a used RX 7900
XTX to a new Radeon AI PRO R9700 (RDNA4, gfx1201); the 7900 was never bought.
Specs: [r9700.md](specs/r9700.md).

## Host facts

- Ryzen 5 5600X, MSI B550-A PRO (MS-7C56, BIOS A.I1), bare metal.
- Slot 1: PCIe 4.0 x16 from the CPU. The R9700 is PCIe 5.0 but runs at 4.0
  without loss for inference. PCI_E3: PCIe 3.0 x4 via chipset, disabled when
  M.2_2 is populated. (The board is **not** "2x PCIe 4.0" — an earlier pitch
  draft got this wrong.)
- OS: Omarchy (Arch), bare metal. SDDM/Hyprland disabled to free VRAM.
- Stack: rootless podman quadlets, llama-swap, Python gateway, `llm-llama`.
- Current GPU: RX 6700 XT Red Devil, 12 GB, run as gfx1030. To be sold, not
  kept as a second card.
- RAM: 64 GiB dual-channel at 3200 MT/s, measured 2026-10-28; see
  [RDNA2 Qwen3.6 results](../rdna2/benchmarks/qwen36.md).
- PSU: unknown, unreadable from software. User must read the label: the
  R9700 needs 300 W at one 12V-2×6 connector — a PSU with a native 16-pin or
  a 2×8-pin-to-16-pin adapter on a ≥600 W unit. Not the 800 W+ the 7900 XTX
  would have wanted.

## Before the card arrives

- Read the PSU rating off the label; check for a native 12V-2×6 plug.
- Case clearance is a non-issue now: the R9700 is dual-slot, 267 mm long —
  under half the volume the 7900 XTX check assumed.

## Bring-up, in order

1. Confirm no `HSA_OVERRIDE_GFX_VERSION` is needed: gfx1201 is natively
   supported. Measure VRAM headroom with the intended context, drafter and
   two slots — the old plan assumed 24 GB forced compromises; 32 GB changes
   the fit.
2. Baseline on the official ROCm image. Pin the ROCm runtime version (open
   segfault reports on `hip-runtime-amd` 10.1-2.1).
3. A/B ROCm vs Vulkan — lower stakes than on RDNA3 (ROCm is first-class on
   RDNA4), but still measured, not assumed. Vulkan arm: RDNA4 reportedly
   needs `RADV_DEBUG=nocompute` for performance (aguaishuo, Mesa 25.2.8).
4. Test, each on its own A/B: a pinned rdna-boosts release — **primary**, the
   WMMA flash-attn, chunked-GDN and k-quant VDR work was first built and
   validated on RDNA4 (r335, 2026-11-21); llama-Frankenstein on top of the
   same pinned rdna-boosts baseline (R9700-only patches: fp8 prefill
   attention, hipBLASLt fp8 matmuls, GPU-resident spec loop; source-only,
   [projects/README.md](../projects/README.md) has the measured numbers);
   rock8 (targets gfx1201 incl. MXFP6/FP8, but stale since 2026-06-30);
   ExLlamaV3 + TabbyAPI; SelfRef FP4 (RDNA3 Vulkan fork — only if someone
   shows RDNA4 coverage). For reference rates, kr4ckhe4d/local-llm-benchmarks
   measured the same card: Qwen3.8-27B UD-Q6_K + MTP 57 tok/s.
5. Tune `-ub 2048`, draft depth, KV q8/q4, reasoning-effort medium + budget.
   Note llama.cpp draft-divergence on quantized targets (issue #25618, open):
   sanity-check greedy output against a no-speculation run.
6. Check `power1_cap` reports 300 W and clocks hold under load.
7. Check whether the official image sets `GGML_HIP_ROCWMMA_FATTN`; on RDNA4
   this may already be the default path.
8. Quality checks: recall, mini50, SWE-bench-Live tasks or private PR replays.
   Compare each speed result against the pre-arrival predictions in
   [expectations.md](expectations.md) and correct them where reality differs.

## Target models

Qwen3.8-27B. Prefer a heretic GGUF that keeps the MTP layer (HauhauCS or
cygnal) at Q6_K — at 32 GB the Q6_K (22 GiB) that did not fit the 24 GB plan
becomes the default starting quant; Q5_K_M and IQ4_XS are the headroom
fallbacks. ThinkingCap-Qwen3.8-27B (RCO 4.2bpw) is an alternative. More than
90K compact is realistic now; re-measure instead of carrying the old cap.

Add [DaisyRose-27B](https://huggingface.co/RadixArk/DaisyRose-27B) as a
second candidate: an RL-only Qwen3.8-27B finetune for long-horizon agent
tasks (Terminal Bench 4.1 pass@1 12.0 vs base 5.6). bartowski IQ4_XS (14.3
GiB) fits fully resident with the 0.9 GiB mmproj for vision. Requirements:
llama.cpp build newer than 2026-11-12 (ROCm/HIP Gated DeltaNet state leak,
#29092) and newer than 2026-10-23 (hybrid-arch instant-EOS beyond ~130k
context, #27756); sampling must match the card's published settings
(temperature 1.0, top_p 0.95, top_k 20, min_p 0) in thinking mode.

Production on the 6700 XT uses upstream llama.cpp (`draft-dspark,ngram-mod`,
`n-max 256`). Compare it against the candidate configurations on the R9700.
