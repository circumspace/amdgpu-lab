# Open questions

- **Card purchase.** The 7900 XTX plan is replaced: a new Radeon AI PRO
  R9700 (RDNA4, gfx1201, 32 GB) at $1,299, see [specs/r9700.md](specs/r9700.md).
  A second is a separate decision.
- **PSU rating.** Must be read off the hardware: the R9700 needs 300 W on one
  12V-2×6 connector — much less than the 7900 XTX's 800 W+ guidance.
- **Full GPU residency.** Qwen3.6 IQ4_XS is ~18 GB, so 32 GB should hold
  weights, 128k context, the drafter, two slots and safe headroom all at once
  — the RDNA2 constraint list mostly evaporates. Measure, don't assume: the
  RDNA2 experience is that margins mispredict load peaks.
- **ROCm vs Vulkan on gfx1201.** ROCm is officially supported on this exact
  card and upstream HIP ships WMMA FA for RDNA4, so the RDNA3 conflict is
  expected to resolve toward ROCm — but it still gets its own A/B.
- **RDNA boosts on RDNA4.** The fork's WMMA flash-attn, chunked-GDN and
  k-quant VDR work was first built and validated on RDNA4, and upstream's
  RDNA4 WMMA derives from it — the fork is the primary stack, not a back-port
  (r335, 2026-11-21, still active). A/B a pinned release against matched
  upstream. See [Qwen3.6 results](../rdna2/benchmarks/qwen36.md) for the
  RDNA2 method, and llama-Frankenstein as the measured add-on layer above it
  (see [../projects/README.md](../projects/README.md)).
- **Speculation on RDNA4.** Re-test DSpark and n-gram draft lengths and MTP.
  Seven-token DSpark drafts lost on RDNA2 and the published RDNA3 result went
  the other way; nothing transfers. Quantized-target draft divergence
  (llama.cpp #25618) may bite here — verify greedy correctness without drafts.
- **Qwen3.8 Flash Next.** Retest VRAM, speed, tools, vision and broader agent
  quality. The [RDNA2 trial](../rdna2/benchmarks/qwen38.md) used a Q2 model
  with CPU-offloaded experts and has only small quality samples. On 32 GB the
  serving shape changes completely; the RDNA2 flags are a starting point only.
- **DaisyRose-27B.** New candidate (see [bringup.md](bringup.md)): needs a
  post-2026-11-12 llama.cpp build for the HIP Gated DeltaNet state leak, and
  the published thinking-mode sampling. Validate agent quality at IQ4 before
  trusting the BF16 benchmark delta.

The second RAM DIMM was installed: the 2026-10-28 measurements used 64 GiB
dual-channel at 3200 MT/s. The pending r123 plan is superseded by the measured
r126 and later matched-upstream comparisons; their RDNA2 verdicts are not a
substitute for an RDNA4 test.
