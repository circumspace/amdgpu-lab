#!/usr/bin/env python3
"""Controlled concurrency test for Qwen4 thinking-mode inference.

Sends N synchronized, independent thinking requests per round to the gateway.
Uses qwen4-heretic:private so no tools or server-side web tools are injected.
Each request has a unique nonce to avoid cross-round prefix-cache reuse.
Prints one summary row per concurrency level and can save raw results as JSONL.

Run on the daemon (or against its gateway):

    python3 thinking-concurrency.py --levels 1,2,3,4,5 --rounds 2

The server-side `llm-llama` logs should be consulted afterwards for exact
TTFT/decode rates and observed concurrency.
"""
import argparse
import concurrent.futures
import json
import threading
import time
import urllib.error
import urllib.request
import uuid

PROMPTS = [
    "A shop sells pens in packs of 7 and pencils in packs of 5. A customer "
    "buys 46 items total, using 7 packs. How many packs of each did they buy? "
    "Explain the algebra and verify your answer.",
    "Explain why a quorum-based replicated log must include the current term "
    "in each AppendEntries request. Give a concrete scenario where omitting "
    "it causes a safety violation.",
    "Design an algorithm to find the k most frequent words in a stream of "
    "text using O(k) memory and explain how to handle ties deterministically.",
    "A 4x4 grid has rows, columns, and 2x2 boxes that must each contain 1..4 "
    "once. Given the first row is 1 2 3 4 and the second row begins 3 4, "
    "explain how to complete the puzzle and give a valid grid.",
    "Compare B+ tree and LSM tree write amplification and read amplification "
    "for a write-heavy workload. State assumptions and recommend one.",
]


def post_chat(url, payload, timeout):
    body = json.dumps(payload).encode()
    req = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json"}
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
        elapsed = time.monotonic() - t0
        d = json.loads(raw)
        usage = d.get("usage") or {}
        choice = (d.get("choices") or [{}])[0]
        return {
            "ok": True,
            "id": d.get("id"),
            "wall": elapsed,
            "completion_tokens": usage.get("completion_tokens", 0) or 0,
            "prompt_tokens": usage.get("prompt_tokens", 0) or 0,
            "reasoning_tokens": (
                (usage.get("completion_tokens_details") or {}).get(
                    "reasoning_tokens", 0
                )
                or 0
            ),
            "finish_reason": choice.get("finish_reason"),
        }
    except Exception as e:  # noqa: BLE001
        return {
            "ok": False,
            "error": str(e)[:300],
            "wall": time.monotonic() - t0,
            "completion_tokens": 0,
            "prompt_tokens": 0,
            "reasoning_tokens": 0,
            "finish_reason": None,
        }


def run_level(url, model, n, round_idx, max_tokens, timeout):
    barrier = threading.Barrier(n + 1)
    results = [None] * n

    def worker(i):
        prompt = (
            f"Nonce {uuid.uuid4().hex[:10]}.\n\n"
            + PROMPTS[(i + round_idx) % len(PROMPTS)]
        )
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": 0.0,
            "stream": False,
            "chat_template_kwargs": {"enable_thinking": True},
        }
        barrier.wait()
        r = post_chat(url, payload, timeout)
        r["slot"] = i
        results[i] = r

    threads = [
        threading.Thread(target=worker, args=(i,), daemon=True) for i in range(n)
    ]
    for t in threads:
        t.start()
    time.sleep(0.1)
    barrier.wait()
    t0 = time.monotonic()
    for t in threads:
        t.join()
    wall = time.monotonic() - t0
    return results, wall


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:4000/v1/chat/completions")
    ap.add_argument("--model", default="qwen4-heretic:private")
    ap.add_argument("--levels", default="1,2,3,4,5")
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--max-tokens", type=int, default=768)
    ap.add_argument("--timeout", type=float, default=300.0)
    ap.add_argument("--jsonl", default="")
    args = ap.parse_args()
    levels = [int(x) for x in args.levels.split(",") if x.strip()]
    out = open(args.jsonl, "a") if args.jsonl else None
    print(
        f"model={args.model} levels={levels} rounds={args.rounds} "
        f"max_tokens={args.max_tokens}"
    )
    print(
        "conc round  ok/n  wall_s  sum_tok  agg_tok_s  "
        "med_wall  med_tok  med_reason  finishes"
    )
    for n in levels:
        for r in range(args.rounds):
            results, wall = run_level(
                args.url, args.model, n, r, args.max_tokens, args.timeout
            )
            ok = [x for x in results if x.get("ok")]
            sum_tok = sum(x["completion_tokens"] for x in ok)
            sum_reason = sum(x["reasoning_tokens"] for x in ok)
            walls = sorted(x["wall"] for x in ok)
            toks = sorted(x["completion_tokens"] for x in ok)
            def med(xs):
                if not xs:
                    return 0.0
                m = len(xs) // 2
                return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2
            finishes = {}
            for x in results:
                k = "error" if not x.get("ok") else str(x.get("finish_reason"))
                finishes[k] = finishes.get(k, 0) + 1
            print(
                f"{n:4d} {r:5d}  {len(ok)}/{n}  {wall:7.2f}  {sum_tok:7d}  "
                f"{(sum_tok / wall if wall else 0):9.1f}  "
                f"{med(walls):8.2f}  {med(toks):7.1f}  "
                f"{(sum_reason / len(ok) if ok else 0):9.1f}  {finishes}"
            )
            if out:
                for x in results:
                    x.update({"concurrency": n, "round": r})
                    out.write(json.dumps(x) + "\n")
                out.flush()
    if out:
        out.close()


if __name__ == "__main__":
    main()
