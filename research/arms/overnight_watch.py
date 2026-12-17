#!/usr/bin/env python3
"""Unattended watcher for long laptop-apparatus runs driven through the research API.

Every --interval seconds it reads each named run through `reservoir_control` (the
authenticated loopback API of a running Reservoir Scope research app), appends one JSON
line per run to --log, and applies a declared recovery policy so a recoverable hold does
not end an overnight run:

  a failed save the app offers to retry                              -> retry-save
  a failed or interrupted writing request the app offers to retry    -> retry-writing
  a failed encoding request the app offers to retry                  -> retry-encoding
  phase "interrupted" with nothing to retry (stall watchdog, sleep)  -> resume
  a blocked attempt with no retry left on offer                      -> skip-feedback

The app treats a retry as a single dispatched attempt and leaves the run paused when that
attempt settles, so after one of its own recoveries the watcher also resumes the run once
it has come to rest paused. It never starts a run, never touches a run that is stopped or
finished or that is paused for any other reason, and stops acting on a run after
--max-actions recoveries (it keeps logging). Every action is in the log with the status
that prompted it, so an account of the run can say exactly where the policy intervened. A
run a person pauses stays paused, unless that pause falls between a watcher recovery and
its resume.

This is steward tooling for the isolated laptop apparatus. It contacts only the loopback
research API of the app instance named by --instance and never a model, Astrid or Minime.

Standard library only (Python 3.12+), run from the repository root:
  python3 research/arms/overnight_watch.py --instance research.reservoir.scope.integration \
      --log NEW_FILE.jsonl RUN_ID [RUN_ID ...]
"""

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECKOUT = [ROOT]  # the checkout that holds reservoir_control; --root replaces it
FINISHED = {"budgetReached", "stopped", "scheduleComplete", "completed", "retained"}
BLOCKED = {"attemptBlocked", "embeddingBlocked"}


def ctl(instance, *args, wait=False):
    cmd = [sys.executable, "-m", "reservoir_control", "--instance", instance]
    if wait:
        cmd.append("--wait")
    out = subprocess.run(cmd + list(args), capture_output=True, text=True, cwd=CHECKOUT[0], timeout=900)
    try:
        return json.loads(out.stdout)
    except json.JSONDecodeError:
        return dict(error=(out.stderr or out.stdout)[:400], returncode=out.returncode)


def decide(run, recovering=False):
    summary = run.get("summary") or {}
    phase = run.get("phase")
    if phase in FINISHED:
        return None
    if phase == "paused":
        return "resume" if recovering and summary.get("canStart") else None
    if summary.get("canRetrySave"):
        return "retry-save"
    if summary.get("canRetryProvider"):
        return "retry-writing"
    if summary.get("canRetryEmbedding"):
        return "retry-encoding"
    if phase == "interrupted":
        return "resume"
    if phase in BLOCKED and summary.get("canSkipFeedback"):
        return "skip-feedback"
    return None


def main(a):
    CHECKOUT[0] = a.root
    log = a.log.open("x", encoding="utf8")
    actions = {r: 0 for r in a.runs}
    recovering = {r: r in a.recovering for r in a.runs}
    started = time.monotonic()

    def write(**row):
        row["at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        log.write(json.dumps(row, sort_keys=True) + "\n")
        log.flush()

    while time.monotonic() - started < a.hours * 3600:
        finished = 0
        for run_id in a.runs:
            run = ctl(a.instance, "runs", "get", run_id)
            if "error" in run and "phase" not in run:
                write(run=run_id, unreachable=run)
                continue
            s = run.get("summary") or {}
            pending = s.get("pendingLanguage") or {}
            write(
                run=run_id,
                phase=run.get("phase"),
                step=run.get("step"),
                journals=run.get("journalCount"),
                elapsedSeconds=s.get("elapsedSeconds"),
                turns=s.get("turnCount"),
                usedBytes=s.get("usedBytes"),
                pendingLanguage=pending.get("status") if isinstance(pending, dict) else pending,
                diagnostics=(s.get("diagnostics") or [])[-2:],
            )
            if run.get("phase") in FINISHED:
                finished += 1
                continue
            if run.get("phase") == "running":
                recovering[run_id] = False
            action = decide(run, recovering[run_id])
            if action and actions[run_id] < a.max_actions:
                actions[run_id] += 1
                result = ctl(a.instance, "runs", action, run_id, wait=True)
                recovering[run_id] = action != "resume"
                write(
                    run=run_id,
                    action=action,
                    count=actions[run_id],
                    status=result.get("status"),
                    error=result.get("error"),
                )
        if finished == len(a.runs):
            write(done=True)
            return
        time.sleep(a.interval)
    write(done=False, reason="watch window ended")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("runs", nargs="+")
    p.add_argument("--instance", required=True)
    p.add_argument("--log", required=True, type=Path)
    p.add_argument("--interval", type=float, default=300)
    p.add_argument("--hours", type=float, default=12)
    p.add_argument("--max-actions", type=int, default=24)
    p.add_argument("--recovering", nargs="*", default=[], help="runs already paused after a retry when the watcher starts")
    p.add_argument("--root", type=Path, default=ROOT, help="checkout holding reservoir_control")
    main(p.parse_args())
