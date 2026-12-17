# R9700 quick start

This is the shortest known path to serving **Qwen4-35B-A3B** on one 32 GB
Radeon AI PRO R9700 (gfx1201). It describes the current production stack:
the patched Radiance 2.5.0 build from
[Spizzerp/qwen4-35b-a3b-r9700-radiance](https://github.com/Spizzerp/qwen4-35b-a3b-r9700-radiance)
with the davetha IQ4R-V4-DFlash2 model.

> **Do not simply pull the newest Radiance image.** On gfx1201, Radiance
> 2.10.1 currently fails to load IQR trellis MoE models (upstream issues
> #1343/#1361/#1340), and 2.9.0 has an open gfx1201 long-prefill memory-fault
> report (#1381). The measured working path here is the patched 2.5.0 build.
> See the [IQR-V4 1215 smoke test](benchmarks/r9700.md#iqr-v4-1215-pack-smoke-test-2026-12-17).

## What you need

- **Card:** Radeon AI PRO R9700, 32 GB, gfx1201. Keep the display on the iGPU
  or another GPU; the server takes about 29–31 GiB of the 31.86 GiB usable
  VRAM. One card, one model at a time.
- **Linux:** `amdgpu` driver with native gfx1201 support. Do **not** set
  `HSA_OVERRIDE_GFX_VERSION`; this card needs no override.
  Our daemon runs Omarchy with Linux 7.2.15, a Ryzen 5 5600X, 62 GiB RAM and
  Podman 6.2.1. The build was also tested by its author on kernel 7.2.
- **Memory:** about 24 GiB of free system RAM beside other workloads. The
  n-gram/embedding tables are pinned in host RAM (~23 GiB); the rest of the
  model and KV cache sit on the card.
- **Disk:** ~43 GB for the model file, plus about 70 GB of temporary build
  space if you build the patched image locally. The finished image is ~1.2 GB.
- **Containers:** Docker with buildx (rootless works) or Podman, able to pass
  `/dev/kfd` and `/dev/dri` to the container with the seccomp profile from the
  patched build. The patched build allows the `io_uring` and NUMA calls needed
  by disk/host-memory reads.

## 1. Build and run the patched Radiance image

The build script clones Radiance 2.5.0, applies the six R9700 patches, builds,
and checks the tree hash:

```bash
git clone https://github.com/Spizzerp/qwen4-35b-a3b-r9700-radiance
cd qwen4-35b-a3b-r9700-radiance
./build.sh
```

The patched build is unofficial and experimental; the [upstream
repository](https://github.com/Spizzerp/qwen4-35b-a3b-r9700-radiance)
documents the six patches, the measured speedups and the launcher options.

## 2. Download the model

```bash
hf download davetha/Qwen4-35B-A3B-Radiance-IQ4R-V4-DFlash2 \
  qwen4-35b-a3b-iq4r-v4-df2.rad \
  --local-dir ~/models/radiance
```

- Source: [davetha/Qwen4-35B-A3B-Radiance-IQ4R-V4-DFlash2](https://huggingface.co/davetha/Qwen4-35B-A3B-Radiance-IQ4R-V4-DFlash2)
- File: `qwen4-35b-a3b-iq4r-v4-df2.rad`, 42,790,420,480 bytes (42.8 GB),
  SHA-256 prefix `4c352ed3…24d1`.
- This is a lossy four-bit conversion of
  [Qwen/Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B) with
  RadixArk's DFlash2 drafter merged in, not the original BF16 weights.

## 3. Start it

From the patched-build checkout:

```bash
MODEL_DIR=~/models/radiance ./run.sh
```

The launcher starts an OpenAI-compatible server on
`http://127.0.0.1:18999` with model name `qwen4`. Wait for
`GET /health` to return 200, then smoke-test:

```bash
curl -s http://127.0.0.1:18999/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "qwen4",
    "messages": [{"role": "user", "content": "Reply with OK"}],
    "max_tokens": 32,
    "temperature": 0
  }'
```

Stop it with `docker stop -t 60 radiance-qwen4` (or `podman stop -t 60 radiance-qwen4`).

## Current daemon configuration

The daemon uses the same patched image with a launcher-injected port. Its model
settings raise the context window to 262,144 with four sequence slots and
160 MiB of GPU headroom; the standalone equivalent is:

```yaml
server:
  host: 127.0.0.1
  port: 18999
memory:
  gpu-headroom-mib: 160
models:
  qwen4:
    aliases: [qwen4-35b-a3b, rad-qwen4]
    model: /models/qwen4-35b-a3b-iq4r-v4-df2.rad
    tp: 1
    max-num-seqs: 4
    max-model-len: 262144
    kv-cache-dtype: i8
    num-speculative-tokens: 15
    draft-window: adaptive
    draft-short-from: 1
    draft-hybrid: on
    draft-hybrid-agree: 1
    checkpoint-draft-window: true
```

At 262,144 tokens with four sequences the card is nearly full — the measured
near-limit probe held about 31.33 GiB VRAM, leaving 160 MiB headroom and
~97 MiB for step staging. Do not add a second model or raise this without
lowering context, sequence count or KV precision. See the
[256k context bump](benchmarks/r9700.md#256k-context-bump-on-radiance-stock-qwen4-35b-a3b-2026-12-14).

## What to expect

- **Best default balance on one R9700:** Qwen4-35B-A3B, stock, IQ4R-V4-DFlash2
  on the patched Radiance 2.5.0 build. It runs at roughly 350 output / 8,252
  input tok/s in the recorded agent run and fits four sequence slots at
  262,144 context.
- **Quality is close, not settled:** on SWE-bench Verified Mini it scored
  45/50, two tasks behind the tied leaders (Swift Q4_K_XL without LoRA and
  the uncensored Radiance pack, both 47/50). The sample is one 50-task run;
  see [Current production set and why](../README.md#current-production-set-and-why).
- **Uncensored is on demand, not default:** the uncensored Radiance pack is
  `davetha/Qwen4-35B-A3B-Uncensored-Radiance-IQ4R-V4-DFlash2` (42.73 GB).
  It scored 47/50 but took about twice the wall time and still had 3/100
  refusals in preflight.
- **Thermals/power:** expect 104–105 °C sampled junction and ~300 W during
  sustained agent work in this host. Those are maxima from recorded runs, not
  a guarantee. Provide adequate airflow and measure your own card.
- **Do not confuse newer things with better support:** Ram-expert offload and
  higher-quant Radiance packs are noted as untested/parked in
  [open questions](open-questions.md).

## Related reading

- [R9700 specifications](specs/r9700.md)
- [Arrival and first-load notes](benchmarks/first-load.md)
- [R9700 benchmark index](benchmarks/README.md)
- [Full results log](benchmarks/r9700.md)
- [Known issues and next experiments](open-questions.md)
