#!/usr/bin/env bash
# R9700 bring-up step 3/4 A/B: official ROCm vs rdna-boosts (ROCm 10.2) vs Vulkan.
# Production-matched flags on the production weights; harness sweep per arm.
# Stops llm-llama, restores it on exit. Run on the daemon.
set -uo pipefail
PORT=18200
BASE=http://127.0.0.1:$PORT
OUT="$HOME/llm/sweep/results/ab-$(date +%Y%m%d-%H%M)"
mkdir -p "$OUT"
log(){ printf '\n== %s == %s\n' "$1" "$(date +%H:%M:%S)"; }

systemctl --user stop llm-llama
trap 'log "restart production"; systemctl --user start llm-llama' EXIT
sleep 3

FLAGS="--load-mode none -m /models/Qwen3.6-35B-A3B-heretic-MTP-IQ4_XS.gguf \
--mmproj /models/mmproj-F16.gguf --no-mmproj-offload --image-max-tokens 1024 \
-ngl 99 -t 6 -fa on -c 262144 -ctk q8_0 -ctv q8_0 -b 2048 -ub 1024 \
--reasoning-preserve --reasoning-budget 2048 --cache-ram 6144 \
--spec-type draft-dspark,ngram-mod --spec-ngram-mod-n-max 256 --spec-ngram-mod-n-match 64 \
-md /models/Qwen3.6-35B-A3B-DSpark-Q8_0.gguf -ngld 99 --spec-draft-n-ubatch 256 \
-ctkd q8_0 -ctvd q8_0 -np 1 -kvu -ctxcp 4 --host 0.0.0.0 --port 8080"

run_arm(){
  local name=$1 img=$2; shift 2
  log "arm $name"
  podman rm -f "ab-$name" >/dev/null 2>&1
  podman run -d --name "ab-$name" --device /dev/dri --device /dev/kfd \
    --ulimit memlock=-1:-1 -v "$HOME/llm/models:/models:ro,z" \
    -p "127.0.0.1:$PORT:8080" "$@" --entrypoint /app/llama-server "$img" $FLAGS \
    >"$OUT/$name.container" 2>&1
  local ok=0
  for _ in $(seq 1 120); do
    curl -sf -m 2 "$BASE/health" >/dev/null 2>&1 && { ok=1; break; }
    podman ps -q --filter "name=ab-$name" | grep -q . || break
    sleep 3
  done
  if [ "$ok" != 1 ]; then
    echo "$name FAILED to become healthy"
    podman logs "ab-$name" 2>&1 | tail -20 > "$OUT/$name.faillog"
    podman rm -f "ab-$name" >/dev/null 2>&1
    return
  fi
  podman logs "ab-$name" 2>&1 | head -50 > "$OUT/$name.banner"
  local v
  v=$(cat /sys/class/drm/card1/device/mem_info_vram_used)
  echo "$name load VRAM: $(awk "BEGIN{printf \"%.2f\", $v/1073741824}") GiB"
  python3 "$HOME/llm/sweep/sweep-r9700.py" --url "$BASE" --models "$name" \
    --depths 1024,32768,131072,245760 --out "$OUT/$name" 2>&1 | tee "$OUT/$name.log"
  podman rm -f "ab-$name" >/dev/null 2>&1
}

run_arm official-rocm ghcr.io/ggml-org/llama.cpp:server-rocm
run_arm rdna-boosts-r442 ghcr.io/stew675/llama-cpp-rdna-boosts:rocm-10.2-v18-81a22ceb7-r442
run_arm vulkan ghcr.io/ggml-org/llama.cpp:server-vulkan -e RADV_DEBUG=nocompute

log "A/B DONE: $OUT"
