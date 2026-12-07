#!/usr/bin/env python3
"""Two-request short-answer starvation probe (the original collapse artifact).
Sends two identical ~64k needle prompts concurrently, 32-token greedy answers;
prints per-request decode rate. Run against a plain llama-server on :18200."""
import importlib.util
import json
import sys
import threading
import time

spec = importlib.util.spec_from_file_location(
    "sweep", "/home/dh/llm/sweep/sweep-r9700.py")
sw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sw)

BASE = "http://127.0.0.1:18200"
model = sys.argv[1] if len(sys.argv) > 1 else "probe"
tpc = sw.calibrate(BASE, model, 600)
prompt, needle = sw.build_prompt(65536, f"probe-{int(time.time())}", tpc)
payload = {"model": model,
           "messages": [{"role": "user", "content": prompt}],
           "max_tokens": 32, "temperature": 0,
           "chat_template_kwargs": {"enable_thinking": False}}
res = [None, None]
wall = [0.0, 0.0]

def worker(i):
    t0 = time.monotonic()
    try:
        res[i] = sw.post(BASE + "/v1/chat/completions", payload, 900)
    except Exception as e:  # noqa: BLE001
        res[i] = {"error": str(e)}
    wall[i] = time.monotonic() - t0

ts = [threading.Thread(target=worker, args=(i,)) for i in range(2)]
for t in ts:
    t.start()
for t in ts:
    t.join()
for i, r in enumerate(res):
    if r and "error" not in r:
        t = r["timings"]
        ok = needle.split("is ")[1].rstrip(".") in (
            r["choices"][0]["message"].get("content") or "")
        print(f"req{i}: decode {t['predicted_per_second']:.1f} t/s, "
              f"gen {t['predicted_n']}, wall {wall[i]:.1f}s, recall {ok}")
    else:
        print(f"req{i}: ERROR {r}")
