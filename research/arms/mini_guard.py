#!/usr/bin/env python3
"""Night guard for experiments sharing a machine with long-running jobs.

Rule agreed with Mike on 2026-12-15 for the Mac Mini: the research runs continue while
the jobs that were on the machine first (its neighbours, named by --neighbour) keep their
CPU; if they stall, stop the runs and unload the model. This applies that rule while nobody
is watching. It samples each neighbour's CPU use and the swap-in rate once a minute. It
acts only when a neighbour that is still alive has had under half a core for --patience
consecutive samples while swap-ins averaged above --swapin MB/s (a stall from memory
pressure). A neighbour that slows without swap-ins, or exits, is logged and left alone:
that is its own business.

Acting means: write STOP into every arm directory given (each arm ends after the request
in flight), stop the watcher so nothing is resumed, pause the app run, wait for requests
to settle, ask Ollama to unload the model, and exit. It never touches the neighbours, the
process named by --also (logged only) or any other client. One status line is logged every --log-every samples as a record
of what the night cost the machine's other work.

Standard library only; macOS (`ps`, `vm_stat`, `sysctl`).
"""
import argparse
import os
import re
import subprocess
import sys
import time


def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout


def seconds(t):
    days = 0
    if "-" in t:
        d, t = t.split("-", 1)
        days = int(d)
    s = 0.0
    for part in t.split(":"):
        s = s * 60 + float(part)
    return days * 86400 + s


def cpu(neighbour, also):
    out = {}
    for line in sh("ps -Ao pid=,time=,comm=").splitlines():
        parts = line.split(None, 2)
        if len(parts) < 3:
            continue
        pid, t, comm = parts
        name = comm.rsplit("/", 1)[-1]
        if name == neighbour:
            out["neighbour:" + pid] = seconds(t)
        elif also and name == also:
            out[also] = out.get(also, 0) + seconds(t)
    return out


def vm():
    s = sh("vm_stat")
    swap = sh("sysctl -n vm.swapusage")
    return {"swapins": int(re.search(r"Swapins:\s+(\d+)", s).group(1)),
            "swapouts": int(re.search(r"Swapouts:\s+(\d+)", s).group(1)),
            "swap_used_gb": float(re.search(r"used = ([\d.]+)M", swap).group(1)) / 1024}


def act(a, log):
    for d in a.arm_dir:
        try:
            open(os.path.join(d, "STOP"), "w").close()
        except OSError as e:
            log(f"could not write STOP in {d}: {e}")
    sh("pkill -f overnight_watch.py")
    if a.run:
        r = subprocess.run([sys.executable, "-m", "reservoir_control", "--instance", a.instance, "--wait",
                            "runs", "pause", a.run], capture_output=True, text=True, cwd=a.root)
        log(f"paused app run {a.run}: exit {r.returncode}")
    time.sleep(a.settle)
    r = subprocess.run([a.ollama, "stop", a.model], capture_output=True, text=True)
    log(f"asked Ollama to unload {a.model}: exit {r.returncode}")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--log", required=True)
    p.add_argument("--arm-dir", nargs="*", default=[])
    p.add_argument("--run", default="")
    p.add_argument("--root", default="/Users/v/other/reservoir-llm-research")
    p.add_argument("--instance", default="research.reservoir.scope.integration")
    p.add_argument("--ollama", default="/Applications/Ollama.app/Contents/Resources/ollama")
    p.add_argument("--model", default="gemma4:31b")
    p.add_argument("--neighbour", required=True, help="process name of the jobs whose CPU the runs must not take")
    p.add_argument("--also", default="", help="another process name whose CPU use is logged and never acted on")
    p.add_argument("--interval", type=float, default=60)
    p.add_argument("--patience", type=int, default=5)
    p.add_argument("--swapin", type=float, default=5.0, help="mean swap-in MB/s that counts as memory pressure")
    p.add_argument("--settle", type=float, default=120)
    p.add_argument("--hours", type=float, default=12)
    p.add_argument("--log-every", type=int, default=10)
    p.add_argument("--dry-run", action="store_true", help="log what would be done; do nothing")
    a = p.parse_args()

    def log(text):
        with open(a.log, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text + "\n")

    log(f"guard started: neighbour {a.neighbour!r} under 0.5 core for {a.patience} samples with swap-in over "
        f"{a.swapin} MB/s stops {len(a.arm_dir)} arms and run {a.run or '(none)'}" + (" [dry run]" if a.dry_run else ""))
    c0, v0, t0 = cpu(a.neighbour, a.also), vm(), time.monotonic()
    low, swapins, n = {}, [], 0
    end = t0 + a.hours * 3600
    while time.monotonic() < end:
        time.sleep(a.interval)
        c1, v1, t1 = cpu(a.neighbour, a.also), vm(), time.monotonic()
        dt = t1 - t0
        cores = {k: (c1[k] - c0[k]) / dt for k in c1 if k in c0}
        swapin = (v1["swapins"] - v0["swapins"]) * 16384 / 1e6 / dt
        swapins = (swapins + [swapin])[-a.patience:]
        for k in [k for k in c0 if k.startswith("neighbour:") and k not in c1]:
            log(f"{k} is no longer running; not acting")
        for k, v in cores.items():
            if k.startswith("neighbour:"):
                low[k] = low.get(k, 0) + 1 if v < 0.5 else 0
        n += 1
        if n % a.log_every == 1:
            log(" ".join(f"{k}={v:.2f}" for k, v in sorted(cores.items())) +
                f" | swap-in {swapin:.1f} MB/s | swap used {v1['swap_used_gb']:.1f} GB")
        stalled = [k for k, count in low.items() if count >= a.patience and k in c1]
        if stalled:
            mean = sum(swapins) / len(swapins)
            if mean > a.swapin:
                log(f"STALL: {stalled} under 0.5 core for {a.patience} samples, mean swap-in {mean:.1f} MB/s")
                if a.dry_run:
                    log("dry run: nothing stopped")
                else:
                    act(a, log)
                return
            if all(low[k] == a.patience for k in stalled):
                log(f"{stalled} slowed without swap-ins (mean {mean:.1f} MB/s); not acting")
        c0, v0, t0 = c1, v1, t1
    log("guard finished its hours")


if __name__ == "__main__":
    main()
