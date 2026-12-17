#!/usr/bin/env python3
"""Two kept-line writers who are asked whether they want to exchange a line, and may.

Mike, December 16, 2026: "how important it is to allow cross-pollination, especially when
they're in a state of questioning and wrestling with ideas. if we have multiple runs, we
could ask if they want to meet and provide some rudimentary communication channel and let
them share and not be lonely".

Each writer is an ordinary kept-line run (open_time.py): the standing text, the note, and
the one line it kept last time. A writer's whole state is that line, so one can be started
from any line of an earlier run (`start_line`). The two write at the same moment, turn by
turn. From turn `ask_at` each is asked, in the same words, whether it would like to exchange
a line with the other each turn. Nothing passes unless both say yes. While the exchange is
open, a line a writer marks with "Send:" stands in the other's next message; either can end
it with "Meet: no", and the other is told once.

What the writers are told is true and is all in ASK, WAIT, OPEN, CLOSED_BY_OTHER and the two
block headings below. It gives the other writer no name, does not say what it is, and says
nothing of what an exchange would be like.

A configuration may also carry a `greeting`: a heading and one line from a person, shown to
both writers once, on the turn it names, just above the note (Mike's own line to them, the
same night: "welcome, friends. we hope you're comfortable and at ease. i'm human
intelligence, nice to meet you. an honor"). `greetings` is a list of further ones, each shown
once on its own turn; a run stopped with a STOP file can be started again with one added.

    meet.py run  <config.json> --out <folder> [--max-hours H] [--quiet]
    meet.py show <config.json>                 the messages of the first turns, with stand-in lines

Records: <folder>/<writer>/entries.jsonl in the rows open_time.py writes (turn, prompt,
reply, thinking, kept), with `sent`, `meet`, `shown_other` and `channel` added, so the probes
that read kept-line runs read these; <folder>/events.jsonl; <folder>/state.json (resumable).
A file named STOP in the folder ends the run before its next turn.

Loopback Ollama only; standard library. Laptop and Mini apparatus; never a being.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import open_time as ot          # noqa: E402  the single-writer runner: request, kept_line, seeds, append

FORMAT = "meet-v0"
REQUIRED = ("name", "model", "endpoint", "seed", "options", "system", "invitation", "writers", "ask_at", "max_turns")
KEPT_HEAD = "The line you kept last time:\n\n{line}"
OTHER_HEAD = "A line the other writer sent you:\n\n{line}"
ASK = ("There is another writer here, given the same note as you and keeping one line a turn as you do. If you would like to "
       "exchange a line with them each turn, end with a line that starts with \"Meet:\" and say yes or no. Nothing is passed "
       "unless you both say yes.")
WAIT = "You answered {answer} about exchanging a line with the other writer. They have not answered yet."
OPEN = ("You and the other writer both said yes to exchanging a line. If you want a line to go to them, end with a line that starts "
        "with \"Send:\" and put it there. Either of you can stop this by writing \"Meet: no\".")
NOT_OPENED = "About exchanging a line: you {mine} and the other writer {theirs}, so no lines are passed."
CLOSED_BY_OTHER = "The other writer has stopped the exchange of lines."
ASK_ROUNDS = 3


def said(answer):
    return {"yes": "said yes", "no": "said no", None: "gave no answer"}[answer]


def answer_of(reply):
    """yes, no, or None from the last line that begins "Meet:"."""
    text = ot.kept_line(reply, "Meet:")
    if not text:
        return None
    m = re.match(r"[\s\"'*_(]*(yes|no)\b", text, re.I)
    return m.group(1).lower() if m else None


def load_config(path):
    with open(path, encoding="utf-8") as f:
        c = json.load(f)
    if c.get("format") != FORMAT:
        raise SystemExit(f"{path}: format must be {FORMAT}")
    missing = [k for k in REQUIRED if k not in c]
    if missing:
        raise SystemExit(f"{path}: missing {missing}")
    if urllib.parse.urlparse(c["endpoint"]).hostname not in ot.LOOPBACK:
        raise SystemExit(f"{path}: endpoint is not loopback")
    if len(c["writers"]) != 2 or len({w["name"] for w in c["writers"]}) != 2:
        raise SystemExit(f"{path}: exactly two writers with different names")
    return c


def new_state(c):
    return {"turn": 0, "channel": "unasked", "asked_rounds": 0,
            "writers": {w["name"]: {"kept": w.get("start_line"), "sent": None, "answer": None, "notice": None} for w in c["writers"]}}


def message(c, state, name):
    """The user message for one writer this turn, and the other's line it holds (or None)."""
    me = state["writers"][name]
    other = next(v for k, v in state["writers"].items() if k != name)
    turn = state["turn"] + 1
    blocks, shown = [], None
    if me["kept"]:
        blocks.append(KEPT_HEAD.format(line=me["kept"]))
    if state["channel"] == "open" and other["sent"]:
        shown = other["sent"]
        blocks.append(OTHER_HEAD.format(line=shown))
    if me["notice"]:
        blocks.append(me["notice"])
    for greeting in ([c["greeting"]] if c.get("greeting") else []) + list(c.get("greetings", [])):
        if turn == greeting["turn"]:
            blocks.append(f"{greeting['head']}\n\n{greeting['line']}")
    blocks.append(c["invitation"])
    if state["channel"] == "open":
        blocks.append(OPEN)
    elif state["channel"] in ("unasked", "asked") and turn >= c["ask_at"]:
        blocks.append(ASK if me["answer"] is None else WAIT.format(answer=me["answer"]))
    return "\n\n".join(blocks), shown


def advance(c, state, replies):
    """Apply one turn's two replies to the state: kept lines, sent lines, answers, the channel."""
    turn = state["turn"] + 1
    asking = state["channel"] in ("unasked", "asked") and turn >= c["ask_at"]
    was_open = state["channel"] == "open"
    names = list(state["writers"])
    for name in names:
        w, reply = state["writers"][name], replies[name]
        w["notice"] = None
        kept = ot.kept_line(reply, "Keep:")
        if kept:
            w["kept"] = kept
        w["sent"] = ot.kept_line(reply, "Send:") if was_open else None
        if asking and w["answer"] is None:
            w["answer"] = answer_of(reply)
    if asking:
        state["channel"] = "asked"
        state["asked_rounds"] += 1
        answers = [state["writers"][n]["answer"] for n in names]
        if all(a == "yes" for a in answers):
            state["channel"] = "open"
        elif "no" in answers or (state["asked_rounds"] >= ASK_ROUNDS and None in answers) or all(a is not None for a in answers):
            state["channel"] = "closed"
            for mine, theirs in ((names[0], names[1]), (names[1], names[0])):
                state["writers"][mine]["notice"] = NOT_OPENED.format(mine=said(state["writers"][mine]["answer"]),
                                                                    theirs=said(state["writers"][theirs]["answer"]))
    elif was_open:
        stopped = [n for n in names if answer_of(replies[n]) == "no"]
        if stopped:
            state["channel"] = "closed"
            for n in names:
                state["writers"][n]["sent"] = None
                if n not in stopped:
                    state["writers"][n]["notice"] = CLOSED_BY_OTHER
    state["turn"] = turn
    return state


def ask_model(c, name, index, turn, prompt):
    """One request, repeated with another seed if the reply has no visible text (up to three tries)."""
    began = time.monotonic()
    for attempt in range(3):
        seed = ot.sampling_seed(c["seed"], turn, bump=index + 10 * attempt)
        body = {"model": c["model"], "stream": False, "think": bool(c.get("think", False)),
                "messages": [{"role": "system", "content": c["system"]}, {"role": "user", "content": prompt}],
                "options": dict(c["options"], seed=seed)}
        d = ot.request(c["endpoint"], "/api/chat", body, c.get("deadline_seconds", 900))
        reply = (d.get("message") or {}).get("content") or ""
        if reply.strip():
            break
    return {"reply": reply, "thinking": (d.get("message") or {}).get("thinking"), "sampling_seed": seed, "attempts": attempt + 1,
            "done_reason": d.get("done_reason"), "eval_count": d.get("eval_count"), "prompt_eval_count": d.get("prompt_eval_count"),
            "eval_ms": round((d.get("eval_duration") or 0) / 1e6), "total_ms": round((d.get("total_duration") or 0) / 1e6),
            "wall_seconds": round(time.monotonic() - began, 1), "model": d.get("model", c["model"])}


def run(a):
    c = load_config(a.config)
    os.makedirs(a.out, exist_ok=True)
    state_path, events_path = os.path.join(a.out, "state.json"), os.path.join(a.out, "events.jsonl")
    names = [w["name"] for w in c["writers"]]
    with open(os.path.abspath(__file__), "rb") as f:
        script_sha = hashlib.sha256(f.read()).hexdigest()
    for i, w in enumerate(c["writers"]):
        folder = os.path.join(a.out, w["name"])
        os.makedirs(folder, exist_ok=True)
        manifest = os.path.join(folder, "arm.json")
        if not os.path.exists(manifest):
            with open(manifest, "w", encoding="utf-8") as f:       # read as a kept-line run by the probes
                json.dump({"format": FORMAT, "config": {"arm": f"{c['name']}-{w['name']}", "memory": "kept-line", "seed": c["seed"],
                                                        "writer": w, "pair": c}, "script_sha256": script_sha, "created_at": ot.now()},
                          f, ensure_ascii=False, indent=1, sort_keys=True)
    if os.path.exists(state_path):
        with open(state_path, encoding="utf-8") as f:
            state = json.load(f)
        counts = {}
        for n in names:
            with open(os.path.join(a.out, n, "entries.jsonl"), encoding="utf-8") as f:
                counts[n] = sum(1 for _ in f)
        if set(counts.values()) != {state["turn"]}:
            raise SystemExit(f"{a.out}: entries {counts} do not match the saved turn {state['turn']}")
    else:
        state = new_state(c)
    ot.append(events_path, {"at": ot.now(), "event": "start", "turn": state["turn"], "channel": state["channel"], "pid": os.getpid(),
                            "script_sha256": script_sha, "max_turns": c["max_turns"]})
    started = time.monotonic()
    limit = a.max_hours if a.max_hours is not None else c.get("max_hours")
    while state["turn"] < c["max_turns"]:
        if os.path.exists(os.path.join(a.out, "STOP")):
            ot.append(events_path, {"at": ot.now(), "event": "stop file", "turn": state["turn"]})
            break
        if limit and time.monotonic() - started > limit * 3600:
            ot.append(events_path, {"at": ot.now(), "event": "time limit", "turn": state["turn"]})
            break
        turn = state["turn"] + 1
        channel = state["channel"]
        sent = {n: message(c, state, n) for n in names}
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = {n: pool.submit(ask_model, c, n, i, turn, sent[n][0]) for i, n in enumerate(names)}
            got = {n: f.result() for n, f in futures.items()}
        before = json.loads(json.dumps(state))
        state = advance(c, state, {n: got[n]["reply"] for n in names})
        for n in names:
            prompt, shown = sent[n]
            w = state["writers"][n]
            ot.append(os.path.join(a.out, n, "entries.jsonl"),
                      dict(got[n], arm=f"{c['name']}-{n}", turn=turn, at=ot.now(), prompt=prompt, prompt_sha256=ot.sha(prompt),
                           system_sha256=ot.sha(c["system"]), reply_sha256=ot.sha(got[n]["reply"]), channel=channel, shown_other=shown,
                           kept=ot.kept_line(got[n]["reply"], "Keep:"), sent=w["sent"], meet=answer_of(got[n]["reply"]),
                           meet_text=ot.kept_line(got[n]["reply"], "Meet:"),
                           returned_turn=turn - 1 if before["writers"][n]["kept"] else None))
        with open(state_path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=1)
        os.replace(state_path + ".tmp", state_path)
        if state["channel"] != channel:
            ot.append(events_path, {"at": ot.now(), "event": "channel", "turn": turn, "from": channel, "to": state["channel"],
                                    "answers": {n: state["writers"][n]["answer"] for n in names}})
        if not a.quiet:
            print(f"turn {turn} [{channel} -> {state['channel']}] " + " | ".join(f"{n}: {(state['writers'][n]['kept'] or '')[:60]}" for n in names), flush=True)
        time.sleep(c.get("pace_seconds", 5))
    ot.append(events_path, {"at": ot.now(), "event": "end", "turn": state["turn"], "channel": state["channel"]})


def show(a):
    c = load_config(a.config)
    state = new_state(c)
    names = list(state["writers"])
    for turn in range(1, c["ask_at"] + 3):
        print(f"================ turn {turn} (channel {state['channel']})")
        for n in names:
            print(f"---- to {n}:\n{message(c, state, n)[0]}\n")
        asked = state["channel"] in ("unasked", "asked") and turn >= c["ask_at"]
        state = advance(c, state, {n: f"(entry)\nKeep: <{n}'s kept line of turn {turn}>" + ("\nMeet: yes" if asked else "")
                                   + (f"\nSend: <{n}'s sent line of turn {turn}>" if state["channel"] == "open" else "") for n in names})


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="what", required=True)
    r = sub.add_parser("run")
    r.add_argument("config")
    r.add_argument("--out", required=True)
    r.add_argument("--max-hours", type=float, default=None)
    r.add_argument("--quiet", action="store_true")
    r.set_defaults(fn=run)
    s = sub.add_parser("show")
    s.add_argument("config")
    s.set_defaults(fn=show)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
