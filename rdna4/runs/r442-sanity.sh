#!/usr/bin/env bash
# r442 promotion gates, part 1: greedy spec-on/off sanity + starvation probe
# across --interactive-batch-size settings + long-gen two-slot at the best ib.
# Stops llm-llama, restores on exit. Run on the daemon.
set -uo pipefail
IMG=ghcr.io/stew675/llama-cpp-rdna-boosts:rocm-10.2-v18-81a22ceb7-r442
PORT=18200; BASE=http://127.0.0.1:$PORT
OUT="$HOME/llm/sweep/results/r442-sanity-$(date +%Y%m%d-%H%M)"
mkdir -p "$OUT"
systemctl --user stop llm-llama
trap 'systemctl --user start llm-llama' EXIT
sleep 3
COMMON="--load-mode none -m /models/Qwen3.6-35B-A3B-heretic-MTP-IQ4_XS.gguf \
--mmproj /models/mmproj-F16.gguf --no-mmproj-offload --image-max-tokens 1024 \
-ngl 99 -t 6 -fa on -c 262144 -ctk q8_0 -ctv q8_0 -b 2048 -ub 1024 \
--reasoning-preserve --reasoning-budget 2048 --cache-ram 6144 -kvu -ctxcp 4 \
--host 0.0.0.0 --port 8080"
SPEC="--spec-type draft-dspark,ngram-mod --spec-ngram-mod-n-max 256 \
--spec-ngram-mod-n-match 64 -md /models/Qwen3.6-35B-A3B-DSpark-Q8_0.gguf \
-ngld 99 --spec-draft-n-ubatch 256 -ctkd q8_0 -ctvd q8_0"

start(){ local n=$1; shift
  podman rm -f "ab-$n" >/dev/null 2>&1
  podman run -d --name "ab-$n" --device /dev/dri --device /dev/kfd \
    --ulimit memlock=-1:-1 -v "$HOME/llm/models:/models:ro,z" \
    -p "127.0.0.1:$PORT:8080" --entrypoint /app/llama-server "$IMG" $COMMON "$@" >/dev/null
  for _ in $(seq 1 120); do
    curl -sf -m 2 "$BASE/health" >/dev/null 2>&1 && return 0
    podman ps -q --filter "name=ab-$n" | grep -q . || return 1
    sleep 3
  done; return 1; }
stop(){ podman rm -f "ab-$1" >/dev/null 2>&1; }

greedy(){
  local p
  for p in "What is 17 times 23? Answer with just the number." \
           "Write a Python function that merges two sorted lists into one sorted list. Code only." \
           "Explain in two sentences why the sky is blue."; do
    curl -sS -m 300 "$BASE/v1/chat/completions" -H 'Content-Type: application/json' \
      -d "$(python3 -c "import json,sys; print(json.dumps({'model':'g','messages':[{'role':'user','content':sys.argv[1]}],'max_tokens':300,'temperature':0,'chat_template_kwargs':{'enable_thinking':False}}))" "$p")"
    echo
  done > "$OUT/greedy-$1.jsonl"
}

echo "== greedy spec-on =="
if start gspec -np 1 $SPEC; then greedy spec-on; else echo "gspec FAILED"; fi
stop gspec
echo "== greedy spec-off =="
if start gnospec -np 1; then greedy spec-off; else echo "gnospec FAILED"; fi
stop gnospec
python3 - "$OUT" <<'EOF'
import json, sys, pathlib
out = pathlib.Path(sys.argv[1])
a = [json.loads(l) for l in (out/"greedy-spec-on.jsonl").read_text().splitlines() if l.strip()]
b = [json.loads(l) for l in (out/"greedy-spec-off.jsonl").read_text().splitlines() if l.strip()]
for i, (x, y) in enumerate(zip(a, b)):
    cx = x["choices"][0]["message"].get("content") or ""
    cy = y["choices"][0]["message"].get("content") or ""
    if cx == cy:
        print(f"prompt{i}: IDENTICAL ({len(cx)} chars)")
    else:
        j = next((k for k in range(min(len(cx), len(cy))) if cx[k] != cy[k]),
                 min(len(cx), len(cy)))
        print(f"prompt{i}: DIVERGES at char {j}:")
        print(f"  on : {cx[max(0,j-30):j+60]!r}")
        print(f"  off: {cy[max(0,j-30):j+60]!r}")
EOF

for IB in default 256 64; do
  echo "== starvation probe ib=$IB =="
  extra=()
  [ "$IB" != default ] && extra=(-ib "$IB")
  if start "sib$IB" -np 2 $SPEC "${extra[@]}"; then
    python3 "$HOME/llm/sweep/starvation-probe.py" probe | tee "$OUT/starve-ib$IB.txt"
  else echo "sib$IB FAILED"; fi
  stop "sib$IB"
done

echo "== long-gen two-slot ib=64 =="
if start lg64 -np 2 $SPEC -ib 64; then
  python3 "$HOME/llm/sweep/sweep-r9700.py" --url "$BASE" --models r442-ib64 \
    --depths 65536 --concurrent 2 --out "$OUT/longgen-ib64" 2>&1 | grep -E "depth|WARNING"
else echo "lg64 FAILED"; fi
stop lg64
echo "== DONE $OUT =="
