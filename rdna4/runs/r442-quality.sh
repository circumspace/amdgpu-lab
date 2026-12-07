#!/usr/bin/env bash
# r442 quality gate: SWE-bench Verified Mini against a dedicated r442 server.
# Usage: r442-quality.sh <run-name> [instance-filter-regex]
# Stops llm-llama for the duration (GPU is exclusive), restores on exit.
# ~5 h for 50 tasks; pass a filter (e.g. the quick12 ids) for a short run.
set -uo pipefail
NAME=${1:?run name required}
FILTER=${2:-}
IMG=ghcr.io/stew675/llama-cpp-rdna-boosts:rocm-10.2-v18-81a22ceb7-r442
PORT=18200
cd "$HOME/llm/eval/swebench"
OUT=runs/$NAME
mkdir -p "$OUT"

systemctl --user stop llm-llama
trap 'systemctl --user start llm-llama' EXIT
sleep 3
podman rm -f qeval >/dev/null 2>&1
podman run -d --name qeval --device /dev/dri --device /dev/kfd \
  --ulimit memlock=-1:-1 -v "$HOME/llm/models:/models:ro,z" \
  -p "127.0.0.1:$PORT:8080" --entrypoint /app/llama-server "$IMG" \
  --load-mode none -m /models/Qwen3.6-35B-A3B-heretic-MTP-IQ4_XS.gguf \
  --mmproj /models/mmproj-F16.gguf --no-mmproj-offload --image-max-tokens 1024 \
  -ngl 99 -t 6 -fa on --jinja -c 131072 -ctk q8_0 -ctv q8_0 -b 2048 -ub 1024 \
  --reasoning-preserve --reasoning-budget 2048 --cache-ram 6144 \
  --spec-type draft-dspark,ngram-mod --spec-ngram-mod-n-max 256 \
  --spec-ngram-mod-n-match 64 -md /models/Qwen3.6-35B-A3B-DSpark-Q8_0.gguf \
  -ngld 99 --spec-draft-n-ubatch 256 -ctkd q8_0 -ctvd q8_0 \
  -np 1 -kvu -ctxcp 4 -ib 256 --host 0.0.0.0 --port 8080 >"$OUT/server.log" 2>&1
ok=0
for _ in $(seq 1 120); do
  curl -sf -m 2 "http://127.0.0.1:$PORT/health" >/dev/null 2>&1 && { ok=1; break; }
  podman ps -q --filter name=qeval | grep -q . || break
  sleep 3
done
[ "$ok" = 1 ] || { echo "r442 server failed to start"; tail -20 "$OUT/server.log"; exit 1; }

echo "$(date +%T) starting agent ($NAME)"
.venv/bin/mini-extra swebench --subset MariusHobbhahn/swe-bench-verified-mini --split test \
  ${FILTER:+--filter "$FILTER"} -w 1 -o "$OUT" -c swebench.yaml -c local-r442.yaml
echo "$(date +%T) agent done, grading"
DOCKER_HOST=unix://$XDG_RUNTIME_DIR/podman/podman.sock .venv/bin/python -m swebench.harness.run_evaluation \
  --dataset_name SWE-bench/SWE-bench_Verified --split test \
  --predictions_path "$OUT/preds.json" --max_workers 2 --run_id "$NAME" --report_dir "$OUT"
podman rm -f qeval >/dev/null 2>&1
echo "$(date +%T) QUALITY DONE $NAME"
