# Qwen4-35B-A3B on the 6700 XT

Recorded 2026-12-04 (day of release) on benchmark-host, RX 6700 XT 12 GiB,
64 GiB dual-channel DDR4-3200. llama.cpp release builds: Vulkan b12977 and
b12994 (identical numbers within noise), ROCm 10.0 b12992. Qwen4 support
landed upstream that day ([#33626](https://github.com/ggml-org/llama.cpp/pull/33626),
release v1.1.1); every build used here is b12969 or newer, the requirement
stated by the quant cards.

Raw logs and probes: `~/llm/eval/results/qwen4-*` on benchmark-host. Model
files verified by SHA-256 against the quantizers' published sums; the
heretic SMX3_XL quant was dropped before verification: the publisher
re-uploaded the file after release (new size 30,902,775,424 and hash
`034db47f…`, replacing 30,759,407,232 / `b1e8d3f7…`), so our day-one fetch
scripts verified against a stale hash and every attempt "failed" — the
downloads themselves were fine. Dropped with the card trials; no SMX3
numbers.

## Models tested

| File | Verifier | Contents |
|---|---|---|
| bartowski IQ4_XS (32.2 GB) | SHA-256 OK | MTP layers embedded |
| bartowski Q3_K_M (29.7 GB) | SHA-256 OK | MTP layers embedded |
| synthetic0x heretic IQ4_XS (33.6 GB) | SHA-256 OK | MTP shipped separately (not embedded) |
| synthetic0x heretic Q3_K_M (29.0 GB) | SHA-256 OK | MTP shipped separately (not embedded) |

Heretic = 3-pass biprojected abliteration; publisher-reported KL 0.0408 vs
stock at BF16 and a −9-point GPQA drop. Our runs cannot confirm or refute
the quality claims; they measured speed and a rewrite probe.

## Configuration

All runs: `--load-mode mmap --lazy-mode auto -ngl 99 -ot '\.ffn_.*_exps\.=CPU'
-c 32768 -ctk q8_0 -ctv q8_0 -b 1024 -ub 512 -t 6 -np 1 -fa on --jinja`
unless stated. The `-ot` override keeps routed experts in system RAM; with
`-ngl 99` and no override, llama.cpp's fit check reduces to the same split
(attention, DeltaNet, shared experts on GPU; ~28 GB of routed experts cannot
fit 12 GiB VRAM). Peak VRAM ~11.5 GiB, ~508 MiB free. Text-only; no mmproj.

Probes: 52-token essay prompt, 30k filler prompt, 80-function Python rewrite
(copy-heavy), and marker-recall at depth (a unique line buried in filler).

## Decode and prefill (32k context, single slot)

| Model | Backend | Decode fresh | Decode deep 30k | Prefill 30k | Prefill rewrite 1.5k |
|---|---|---:|---:|---:|---:|
| Heretic IQ4_XS | Vulkan b12994 | **16.0** | 16.0 | 567 | 427 |
| Stock IQ4_XS | Vulkan b12994 | 14.0 | 13.6 | 591 | 426 |
| Stock IQ4_XS + MTP n=3 | Vulkan b12994 | 13.7 | 12.8 | 514 | **382** (decode rewrite **19.4**) |
| Heretic Q3_K_M | Vulkan b12977 | 21.9 | — | — | 170 |
| Heretic Q3_K_M | ROCm b12992 | 11.7 | 12.0 | 53.6 | 63.4 |

Reading:

- **Heretic IQ4_XS was the best all-round IQ4_XS decoder** in these probes
  (+14–18% over stock on the same backend/config). Heretic Q3_K_M was faster
  on the shallow Vulkan probe, but its deep result was not measured.
- **Vulkan beat ROCm on the Heretic Q3_K_M probes** (21.9 vs 11.7 tok/s
  shallow); the two arms also used different builds, and no IQ4_XS ROCm arm
  is shown here. The later R9700 results are in
  [r9700.md](../../rdna4/benchmarks/r9700.md).
- b12977 vs b12994 Vulkan: no measurable difference.

## MTP speculative decoding (stock IQ4_XS, draft n=3)

| Probe | Acceptance | Decode | vs no-MTP |
|---|---:|---:|---:|
| fresh | 398/901 (44%) | 13.7 | −2% |
| deep 30k | 386/935 (41%) | 12.8 | −6% |
| rewrite | 487/635 (77%) | 19.4 | **+38%** |

Same shape as Qwen3.6: speculation pays on copy-heavy output, loses on
open-ended generation. With DSpark+n-gram already the Qwen3.6-35B-A3B Heretic IQ4_XS default pattern,
MTP-at-fixed-depth is not a deployment candidate here. `draft-mtp-adaptive`
(the fixed-depth acceptance decay documented in
[ggml-org/llama.cpp#27210](https://github.com/ggml-org/llama.cpp/discussions/27210))
is untested on this card; at 60K a fixed depth-3 dropped to 0.27 acceptance
on a 16 GB RDNA3 card, so adaptive depth matters for long-context agentic
use. Heretic files need the separate drafter file via `-md` (fetching;
untested).

## Long context (heretic IQ4_XS, 128k window)

| Probe | Prompt | Prefill | Decode |
|---|---:|---:|---:|
| Marker at 52.9k | 52,868 tok | 191.6 | 11.9 |
| Marker at 108k | 108,068 tok | **124.6** | 11.4 |

Marker recalled verbatim at both depths (Qwen4's hybrid DeltaNet+QSA attention
working as designed). Prefill degrades hard with depth: 567 tok/s (shallow
30k in a 32k window) → 125 tok/s at 108k. Against Qwen3.6-35B-A3B Heretic IQ4_XS at 117k
(461–493 tok/s), **Qwen4 reads ~3.8× slower at that depth** — 14.4 min
to first token on a 108k agent turn versus ~4 min. Decode decay is mild
(16.0 shallow → 11.4 at 108k, −29%; Qwen3.6 dropped 62 → 30).

## Verdict

Qwen4-35B-A3B runs correctly on the 6700 XT with CPU-offloaded experts and is
a curiosity here, not a deployment candidate: prefill at agentic depth is
~3.8× slower than the deployed Qwen3.6-35B-A3B Heretic IQ4_XS, and decode (16 tok/s heretic
IQ4_XS) is a quarter of Qwen3.6-35B-A3B Heretic IQ4_XS's 62. The interesting questions it answers
for the R9700 bring-up:

1. Heretic IQ4_XS is the right first quant to try on 32 GB (best decode of
   the four files measured, and full expert residency may lift prefill too).
2. Vulkan-first for Qwen4 on RDNA until a post-day-0 ROCm build proves otherwise.
3. MTP fixed-depth: not worth a slot; test `draft-mtp-adaptive` or n-gram.
4. The 128k window works with q8_0 KV in 12 GiB alongside offloaded experts.

## Trial failures (for the record)

- gpuexps (2026-12-04 19:19): server reached ready, then no probes, no VRAM
  capture; coincided with monitoring breakage on our side. Redone as
  gpuexps2 (211508) with a VRAM guard — clean run, same numbers as `-ot`.
- rewrite probe in qwen4-trial (181823): probe-construction bug sent no code;
  the model correctly replied "no code provided". Isolated re-run (183412)
  superseded it.
- 110k marker: two attempts rejected with HTTP 400 (filler arithmetic sent
  220k tokens > 131k window). Third attempt: 108,068 tokens, clean run.
