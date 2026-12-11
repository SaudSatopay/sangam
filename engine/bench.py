# -*- coding: utf-8 -*-
"""
SANGAM scale benchmark (ALL DATA SYNTHETIC; the timings are real).

Runs the real pipeline (unify -> features -> train + validate -> nightly scoring and routing) on synthetic
worlds of growing size and records wall-clock time and peak memory for each stage. Each size runs in a fresh
process. The account count is set with SANGAM_SCALE (1 = the 2,000-account demo world).

    python engine/bench.py            # scales 1, 2.5, 5, 10  -> engine/bench.json
    python engine/bench.py 1 5 20     # custom scales
"""
from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "bench.json")


def child():
    sys.path.insert(0, HERE)
    import psutil
    proc = psutil.Process()
    peak = [0]

    def mem():
        peak[0] = max(peak[0], proc.memory_info().rss)

    import generate as G
    import sangam as S
    t = {}
    t0 = time.perf_counter()
    D = G.generate(G.SEED); mem()
    t["generate"] = time.perf_counter() - t0
    t1 = time.perf_counter()
    uni = S.unify(D["masters"]); mem()
    t["unify"] = time.perf_counter() - t1
    t1 = time.perf_counter()
    cube = S.Cube(D); org = S.Org(D)
    det = S.DetectorA(cube); mem()
    t["features"] = time.perf_counter() - t1
    t1 = time.perf_counter()
    det.fit(); mem()
    bt = S.backtest(cube, det, org); mem()
    t["train_validate"] = time.perf_counter() - t1
    t1 = time.perf_counter()
    live = S.live_run(D, cube, det, org, bt, uni)
    live = S.simulate_workflow(live, org, D); mem()
    t["nightly_score_route"] = time.perf_counter() - t1
    res = dict(scale=G.SCALE, accounts=int(len(D["accounts"])), division_records=int(len(D["masters"])),
               invoice_lines=int(len(D["tx"])), signals=int(len(D["signals"])),
               scored_rows=int(len(live["df"])), opportunities=int(len(live["final"])),
               reps=int((D["reps"]["role"] == "rep").sum()),
               seconds={k: round(v, 2) for k, v in t.items()},
               pipeline_seconds=round(sum(v for k, v in t.items() if k != "generate"), 2),
               peak_memory_gb=round(peak[0] / 1024 ** 3, 2))
    print("BENCH " + json.dumps(res), flush=True)


def main():
    scales = [float(x) for x in sys.argv[1:]] or [1, 2.5, 5, 10]
    runs = []
    for sc in scales:
        env = dict(os.environ, SANGAM_SCALE=str(sc), PYTHONIOENCODING="utf-8")
        t0 = time.perf_counter()
        out = subprocess.run([sys.executable, __file__, "--child"], env=env, capture_output=True, text=True,
                             encoding="utf-8")
        line = next((l for l in out.stdout.splitlines() if l.startswith("BENCH ")), None)
        if not line:
            print(f"scale {sc} FAILED\n{out.stderr[-2000:]}", flush=True)
            break
        r = json.loads(line[6:])
        runs.append(r)
        print(f"scale {sc:>4}: {r['accounts']:>6,} accounts, pipeline {r['pipeline_seconds']:7.1f}s "
              f"(nightly {r['seconds']['nightly_score_route']:.1f}s), peak {r['peak_memory_gb']} GB "
              f"[{time.perf_counter() - t0:.0f}s wall]", flush=True)
    try:
        import psutil
        ram = round(psutil.virtual_memory().total / 1024 ** 3, 1)
    except Exception:
        ram = None
    cpu = platform.processor()
    if sys.platform == "win32":
        try:
            cpu = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).Name"],
                                 capture_output=True, text=True).stdout.strip() or cpu
        except Exception:
            pass
    data = dict(note="ALL DATA SYNTHETIC; timings are real wall-clock measurements of the full SANGAM pipeline.",
                machine=dict(cpu=cpu, logical_cpus=os.cpu_count(), ram_gb=ram, os=platform.platform(terse=True),
                             python=platform.python_version(), lightgbm_threads=4),
                runs=runs, measured=time.strftime("%Y-%m-%d"))
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    if "--child" in sys.argv:
        child()
    else:
        main()
