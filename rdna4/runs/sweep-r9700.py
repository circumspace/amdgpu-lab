#!/usr/bin/env python3
"""R9700 production-baseline sweep (bringup.md step 2/6/8).

Runs on the daemon against llama-swap (127.0.0.1:8081). Sweep model entries
(sweep262, sweep262-nospec, sweep262-np2; see sweep-models.yaml) use the
production image and weights; only context/speculation/slots differ.
llama-swap swaps models on demand, so production stays configured throughout;
a final tiny request reloads it.

Per run: occupied depth via deterministic filler + needle, greedy decode,
timings from the server, sysfs telemetry (VRAM/power/temp/clock) sampled
during the request, and a needle-recall check.

Usage:
  python3 sweep-r9700.py                          # full default sweep
  python3 sweep-r9700.py --models sweep262 --depths 1024,32768 --gen 128
  python3 sweep-r9700.py --models sweep262-np2 --depths 1024,32768,131072 --concurrent 2
"""
import argparse
import glob
import json
import pathlib
import sys
import threading
import time
import urllib.request

FILLER = (
    "The quick brown fox jumps over the lazy dog while the engineer reads "
    "the scheduler log and notes that persistent kernels keep the command "
    "processor busy across dispatch boundaries. "
)
NEEDLE = "The secret passcode is R97-{tag}."
QUESTION = (
    "\n\nQuestion: What is the secret passcode mentioned above? "
    "Answer with just the passcode.\nAnswer:"
)
LONG_QUESTION = (
    "\n\nQuestion: What is the secret passcode mentioned above? State it in "
    "the first sentence, then write a detailed 1500-word technical essay "
    "about persistent GPU kernels, covering scheduling, memory residency "
    "and command processors.\nAnswer:"
)


def post(url, payload, timeout):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def calibrate(base, model, timeout):
    """Tokens-per-char of FILLER via two probes; template overhead cancels.
    llama-swap does not proxy /tokenize, so depth is set by char count and
    the actual prompt_tokens of every run is recorded from its timings."""
    def probe(reps):
        text = FILLER * reps
        r = post(base + "/v1/chat/completions", {
            "model": model,
            "messages": [{"role": "user", "content": text}],
            "max_tokens": 1, "temperature": 0,
            "chat_template_kwargs": {"enable_thinking": False}}, timeout)
        return len(text), r["timings"]["prompt_n"]
    l1, n1 = probe(5)
    l2, n2 = probe(25)
    return (n2 - n1) / (l2 - l1)


def build_prompt(target, tag, tpc, question=QUESTION):
    """Filler + needle at ~10% + question, sized to ~target prompt tokens."""
    needle = NEEDLE.format(tag=tag)
    need = max(target - (len(question) + len(needle)) * tpc, len(FILLER) * tpc)
    body = (FILLER * (int(need / tpc / len(FILLER)) + 1))[: int(need / tpc)]
    cut = len(body) // 10
    return body[:cut] + needle + " " + body[cut:] + question, needle


class Telemetry:
    def __init__(self, card):
        d = pathlib.Path(card)
        self.vram = d / "mem_info_vram_used"
        hw = sorted(glob.glob(str(d / "hwmon/hwmon*")))
        self.power = None
        self.temp = None
        for h in hw:
            p = pathlib.Path(h)
            if (p / "power1_average").exists():
                self.power = p / "power1_average"
            elif (p / "power1_input").exists() and self.power is None:
                self.power = p / "power1_input"
            if (p / "temp1_input").exists():
                self.temp = p / "temp1_input"
        self.sclk = d / "pp_dpm_sclk"
        self.samples = []
        self._stop = threading.Event()
        self._thread = None

    def _read(self, p, default=0):
        try:
            return int(p.read_text().strip())
        except (OSError, ValueError):
            return default

    def _loop(self):
        while not self._stop.is_set():
            clk = 0
            try:
                for line in self.sclk.read_text().splitlines():
                    if "*" in line:
                        tok = line.split(":")[1].strip().split()[0]
                        clk = int("".join(c for c in tok if c.isdigit()))
            except (OSError, ValueError, IndexError):
                pass
            self.samples.append((
                self._read(self.vram), self._read(self.power),
                self._read(self.temp), clk))
            self._stop.wait(2)

    def __enter__(self):
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join(timeout=5)

    def peaks(self):
        if not self.samples:
            return {}
        v = max(s[0] for s in self.samples)
        return {
            "vram_peak_gib": round(v / 2**30, 2),
            "power_max_w": round(max(s[1] for s in self.samples) / 1e6, 1),
            "temp_max_c": round(max(s[2] for s in self.samples) / 1000, 1),
            "clk_max_mhz": max(s[3] for s in self.samples),
        }


def find_card():
    for dev in sorted(glob.glob("/sys/class/drm/card[0-9]/device")):
        try:
            total = int((pathlib.Path(dev) / "mem_info_vram_total").read_text())
            if total > 30 * 2**30:
                return dev
        except (OSError, ValueError):
            continue
    sys.exit("no >30 GiB AMD card found; pass --card")


def run_one(base, model, depth, gen, concurrent, card, timeout, tpc):
    tag = f"{int(time.time())}-{depth}"
    # Concurrent runs need a long generation: a short answer decodes entirely
    # inside the other slot's prefill and measures starvation, not dual decode.
    question = LONG_QUESTION if concurrent > 1 else QUESTION
    if concurrent > 1:
        gen = max(gen, 2048)
    prompt, needle = build_prompt(depth, tag, tpc, question)
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": gen, "temperature": 0,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    results = [None] * concurrent
    walls = [0.0] * concurrent

    def worker(i):
        t0 = time.monotonic()
        for attempt in range(2):
            try:
                results[i] = post(base + "/v1/chat/completions", payload, timeout)
                break
            except Exception as e:  # noqa: BLE001 - record, don't abort sweep
                # 502 = llama-swap unload/load race; one delayed retry.
                if attempt == 0 and "502" in str(e):
                    time.sleep(15)
                    continue
                results[i] = {"error": str(e)}
                break
        walls[i] = time.monotonic() - t0

    with Telemetry(card) as tel:
        threads = [threading.Thread(target=worker, args=(i,))
                   for i in range(concurrent)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "model": model,
           "depth_target": depth, "concurrent": concurrent,
           "telemetry": tel.peaks()}
    ok = [r for r in results if r and "error" not in r]
    rec["errors"] = [r["error"] for r in results if r and "error" in r]
    if ok:
        t = ok[0]["timings"]
        rec.update({
            "prompt_tokens": t["prompt_n"],
            "gen_tokens": sum(r["timings"]["predicted_n"] for r in ok),
            "prefill_tps": round(t["prompt_per_second"], 1),
            "decode_tps": round(t["predicted_per_second"], 1),
            "draft_n": t.get("draft_n"), "draft_accepted": t.get("draft_n_accepted"),
            "wall_s": round(max(walls), 2),
            "aggregate_tps": (round(
                sum(r["timings"]["predicted_n"] for r in ok) / max(walls), 1)
                if concurrent > 1 else None),
        })
        passcode = needle.split("is ")[1].rstrip(".")
        rec["recall_ok"] = all(
            passcode in (r["choices"][0]["message"].get("content") or "")
            for r in ok)
        rec["per_request"] = [
            {"decode_tps": round(r["timings"]["predicted_per_second"], 1),
             "prompt_tokens": r["timings"]["prompt_n"],
             "gen_tokens": r["timings"]["predicted_n"],
             "draft_n": r["timings"].get("draft_n"),
             "draft_accepted": r["timings"].get("draft_n_accepted"),
             "wall_s": round(walls[i], 2)}
            for i, r in enumerate(results) if r and "error" not in r]
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8081")
    ap.add_argument("--models", default="sweep262,sweep262-nospec")
    ap.add_argument("--depths", default="1024,32768,131072,245760")
    ap.add_argument("--gen", type=int, default=256)
    ap.add_argument("--concurrent", type=int, default=1)
    ap.add_argument("--card", default=None)
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    base = args.url.rstrip("/")
    card = args.card or find_card()
    depths = [int(d) for d in args.depths.split(",")]
    out = pathlib.Path(args.out or pathlib.Path.home() / "llm/sweep/results"
                       / time.strftime("%Y%m%d-%H%M%S"))
    out.mkdir(parents=True, exist_ok=True)
    jsonl = (out / "runs.jsonl").open("a")
    rows = []
    try:
        for model in args.models.split(","):
            print(f"== {model}: warmup (triggers load) ==", flush=True)
            t0 = time.monotonic()
            with Telemetry(card) as tel:
                post(base + "/v1/chat/completions", {
                    "model": model,
                    "messages": [{"role": "user", "content": "Reply: OK"}],
                    "max_tokens": 8, "temperature": 0,
                    "chat_template_kwargs": {"enable_thinking": False}},
                    args.timeout)
            print(f"   load+warmup {time.monotonic()-t0:.1f}s, "
                  f"VRAM {tel.peaks().get('vram_peak_gib')} GiB", flush=True)
            tpc = calibrate(base, model, args.timeout)
            print(f"   calibration: {tpc:.4f} tokens/char", flush=True)
            for depth in depths:
                rec = run_one(base, model, depth, args.gen,
                              args.concurrent, card, args.timeout, tpc)
                jsonl.write(json.dumps(rec) + "\n")
                jsonl.flush()
                rows.append(rec)
                print(f"   depth {depth}: prefill {rec.get('prefill_tps')} t/s, "
                      f"decode {rec.get('decode_tps')} t/s, "
                      f"agg {rec.get('aggregate_tps') or '—'} t/s, "
                      f"recall {rec.get('recall_ok')}, "
                      f"VRAM {rec['telemetry'].get('vram_peak_gib')} GiB, "
                      f"{rec.get('wall_s')}s"
                      + (f" ERRORS {rec['errors']}" if rec.get("errors") else ""),
                      flush=True)
    finally:
        jsonl.close()
        print("== reloading production qwen3.6 ==", flush=True)
        try:
            post(base + "/v1/chat/completions", {
                "model": "qwen3.6",
                "messages": [{"role": "user", "content": "Reply: OK"}],
                "max_tokens": 8, "temperature": 0}, 600)
            print("   production reloaded", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"   WARNING: production reload failed: {e}", flush=True)
    md = ["| model | depth | prompt tok | prefill t/s | decode t/s | agg t/s "
          "| draft acc | recall | VRAM GiB | W | °C | MHz | wall s |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        acc = (f"{r['draft_accepted']}/{r['draft_n']}"
               if r.get("draft_n") else "—")
        t = r["telemetry"]
        md.append(f"| {r['model']} | {r['depth_target']} | {r.get('prompt_tokens','?')} "
                  f"| {r.get('prefill_tps','?')} | {r.get('decode_tps','?')} "
                  f"| {r.get('aggregate_tps') or '—'} | {acc} | {r.get('recall_ok','?')} "
                  f"| {t.get('vram_peak_gib','?')} | {t.get('power_max_w','?')} "
                  f"| {t.get('temp_max_c','?')} | {t.get('clk_max_mhz','?')} "
                  f"| {r.get('wall_s','?')} |")
    (out / "summary.md").write_text("\n".join(md) + "\n")
    print(f"\nresults: {out}/runs.jsonl, {out}/summary.md")


if __name__ == "__main__":
    main()
