#!/bin/bash
set -u
cd ~/llm/eval/swebench
OUT=runs/mini50-r442
mkdir -p $OUT
echo "$(date +%T) checking for active requests"
while :; do
  n=$(curl -s 100.123.43.50:4000/gateway/metrics | awk '/^llm_gateway_requests_in_flight/ {s+=$2} END {print (NR ? s+0 : "down")}')
  [ "$n" = 0 ] && break
  echo "busy ($n in flight), rechecking in 30s"; sleep 30
done
echo "$(date +%T) starting agent on 50 tasks"
.venv/bin/mini-extra swebench --subset MariusHobbhahn/swe-bench-verified-mini --split test \
 -w 1 -o $OUT \
  -c swebench.yaml -c local.yaml
echo "$(date +%T) agent done, evaluating"
export DOCKER_HOST=unix://$XDG_RUNTIME_DIR/podman/podman.sock
.venv/bin/python -m swebench.harness.run_evaluation \
  --dataset_name SWE-bench/SWE-bench_Verified --split test \
  --predictions_path $OUT/preds.json \
  --max_workers 2 --run_id mini50-r442 --report_dir $OUT
echo "$(date +%T) MINI50 DONE"
