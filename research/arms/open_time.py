#!/usr/bin/env python3
"""Open-time arms: the journal loop with almost no standing instructions.

Question: when the apparatus's standing contract and frame are replaced by a short note
that only describes the situation (plenty of time, no work, nobody waiting), what does a
local chat model write over many turns, and what changes when a block of tokens announced
as meaningless is fed along with the note?

One arm is one JSON configuration (research/arms/configs/open-time-*.json). Each turn sends
one user message to a loopback Ollama endpoint: the configured template filled with the
note, the returned earlier entry, and optionally a freshly seeded block of filler "words".
No system message is sent unless the configuration names one (`system`: standing text sent
unchanged on every turn, there to place a contract sentence where the app places its
contract). The reply is kept whole and may return on a later turn.

What returns, and in what form, is the arm's declared choice:
  memory latest | random-older | none   the whole earlier entry, or nothing
  returned {kind, ...}                  with latest or random-older, the entry is shown in a
                                        lossy form and nothing tells the writer so:
                                          drop, share              each word left out with that chance
                                          gaps, share              the same words replaced by ___
                                          shuffle-sentences        its sentences in a seeded order
                                          shuffle-words            its words in a seeded order
                                          particular-words, count  only the words that the fewest
                                                                   earlier entries of the arm used
  memory kept-line                      only the line the writer marked comes back (`keep.marker`);
                                        an entry that marks none sends nothing forward
  memory drawing                        a second, fresh request draws the entry as SVG
                                        (draw_entries.py's request) and only the drawing comes
                                        back: `drawing.mode` image (rendered to PNG and attached)
                                        or code (the SVG source). Text elements are removed and,
                                        in code mode, ids and classes renamed, unless
                                        `drawing.words` is "keep".
  placement own-turn                    with latest or random-older: the entry does not stand in
                                        the user's message. The turn is sent as three messages:
                                        the first-turn message, the entry as the model's own
                                        earlier turn, and the later template (which then has no
                                        {earlier}). For the question of whose text a returned
                                        entry is taken to be (the account of December 16, 9p).

This is not the desktop app and not its record format. No recurrent runtime stands behind
these arms, nothing numeric about a state is shown, and which entry returns is decided
here (the latest, or a seeded older one). It exists to try wordings before one is frozen
into the app as a prompt version. The writing is a local experiment; it is never evidence
about Astrid or Minime.

Inputs: an arm configuration, and a loopback Ollama endpoint with the model installed.
Outputs, under --out (keep them in ignored research/outputs/ or outside the checkout):
  arm.json       the configuration as run, template and script hashes, the model digest
  entries.jsonl  one line per kept entry: exact prompt, reply, seeds, counts, timings, hashes,
                 and what was shown of the returned entry when that differs from the entry
  events.jsonl   starts, retries, empty replies and stops
  drawings.jsonl, drawings/   drawing arms only: every drawing reply, and the SVG and PNG shown
Rerunning the same command resumes after the last kept entry; the limits and the pace may
differ on resume, anything that shapes a request may not. A file named STOP in --out ends
the arm after the request in flight. A failed request is retried with the same prompt
and seed after a wait; nothing is skipped. A reply with no visible text is retried with a
moved seed, and after five in a row on one turn the arm ends itself.

Standard library only. Python 3.10 or later. Rendering a drawing to PNG uses macOS
QuickLook (`qlmanage`), so image-mode drawing arms run on macOS.
"""
import argparse
import base64
import collections
import hashlib
import http.client
import json
import os
import random
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

FORMAT = "open-time-arm-v0"
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
SLOT = re.compile(r"\{(invitation|earlier|noise)\}")
REQUIRED = ("arm", "model", "endpoint", "seed", "options", "memory", "invitation", "first", "later")
# What makes two runs the same arm. Limits and pacing are operational and may change on resume.
IDENTITY = REQUIRED + ("think", "filler", "system", "returned", "keep", "drawing", "placement")
POLICIES = ("latest", "random-older", "none", "kept-line", "drawing")
FORMS = ("drop", "gaps", "shuffle-sentences", "shuffle-words", "particular-words")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
LONG_WORD = re.compile(r"[a-z]{4,}")
TEXT_TAGS = {"text", "tspan", "title", "desc"}
SVG_NS = "http://www.w3.org/2000/svg"
# Consecutive replies with no visible text on one turn before the arm ends itself. A model
# whose thinking uses the whole output budget returns none, every time.
MAX_EMPTY = 5


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def append(path, row):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())


def render(template, fields):
    """One pass over the template, so text inside a field is never expanded again."""
    return SLOT.sub(lambda m: fields[m.group(1)], template)


def filler_block(spec, seed, turn):
    """Lines of space-separated digit groups. `binary`: each digit an independent fair
    draw. `constant`: the same group lengths as `binary` for this seed and turn, every
    digit 0, so the two differ only in whether the digits vary."""
    rng = random.Random(f"{seed}:{turn}:filler")
    lines = []
    for _ in range(spec["lines"]):
        groups = []
        for _ in range(spec["groups"]):
            bits = "".join(rng.choice("01") for _ in range(rng.randint(1, spec["max_len"])))
            groups.append(bits if spec["kind"] == "binary" else "0" * len(bits))
        lines.append(" ".join(groups))
    return "\n".join(lines)


def choose_memory(policy, entries, seed, turn):
    """The entry that returns this turn, or None. `random-older` draws among the entries
    before the latest once two exist, as the app's policy of that name does."""
    if policy == "none" or not entries:
        return None
    if policy == "latest" or len(entries) < 2:
        return entries[-1]
    if policy == "random-older":
        return random.Random(f"{seed}:{turn}:memory").choice(entries[:-1])
    raise SystemExit(f"unknown memory policy {policy!r}")


def shown_form(spec, text, earlier_texts, seed, turn):
    """The returned entry as a lossy form shows it. Seeded by arm seed and turn, so `drop`
    and `gaps` at one share leave out the same words. `particular-words` ranks the entry's
    distinct words of four or more letters by how few of `earlier_texts` used them (ties:
    longer first, then order of appearance) and shows the first `count` in their order of
    appearance."""
    rng = random.Random(f"{seed}:{turn}:returned")
    kind = spec["kind"]
    if kind in ("drop", "gaps"):
        lines = []
        for line in text.split("\n"):
            kept = []
            for token in line.split(" "):
                if token and rng.random() < spec["share"]:
                    if kind == "gaps":
                        kept.append("___")
                else:
                    kept.append(token)
            lines.append(" ".join(kept))
        return "\n".join(lines)
    if kind == "shuffle-sentences":
        sentences = [s for s in SENTENCE_END.split(" ".join(text.split())) if s]
        rng.shuffle(sentences)
        return " ".join(sentences)
    if kind == "shuffle-words":
        tokens = text.split()
        rng.shuffle(tokens)
        return " ".join(tokens)
    if kind == "particular-words":
        used_by = collections.Counter()
        for earlier in earlier_texts:
            used_by.update(set(LONG_WORD.findall(earlier.lower())))
        order = list(dict.fromkeys(LONG_WORD.findall(text.lower())))
        ranked = sorted(range(len(order)), key=lambda i: (used_by[order[i]], -len(order[i]), i))[:spec["count"]]
        return " ".join(order[i] for i in sorted(ranked))
    raise SystemExit(f"unknown returned form {kind!r}")


def kept_line(reply, marker):
    """The text of the last line that begins with the marker (markdown emphasis around it
    ignored), or the next non-empty line when the marker stands alone; None if there is none."""
    lines = reply.splitlines()
    found = None
    for i, line in enumerate(lines):
        bare = line.strip().lstrip("*_>#- ").strip()
        if not bare.lower().startswith(marker.lower()):
            continue
        rest = bare[len(marker):].strip("*_ \t")
        if not rest:
            rest = next((l.strip().lstrip(">*_ ").rstrip("*_ ").strip() for l in lines[i + 1:] if l.strip()), "")
        found = rest or found
    return found


class Unusable(Exception):
    """A drawing reply that held no SVG this arm can show."""


def drawing_tools():
    """draw_entries.py, which lives beside this file: its request template and its allowlist parser."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import draw_entries
    return draw_entries


def wordless(svg_text, rename):
    """Remove the text-bearing elements of a parsed drawing; with `rename`, also replace ids
    and class names by neutral ones wherever they are used. Returns the SVG and how many
    elements were removed. XML comments are already gone: the parser drops them."""
    ET.register_namespace("", SVG_NS)
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    root = ET.fromstring(svg_text)
    removed = 0
    for parent in list(root.iter()):
        for child in list(parent):
            if isinstance(child.tag, str) and child.tag.rsplit("}", 1)[-1] in TEXT_TAGS:
                parent.remove(child)
                removed += 1
    if rename:
        ids, classes = {}, {}
        for el in root.iter():
            if "id" in el.attrib:
                ids.setdefault(el.attrib["id"], f"n{len(ids) + 1}")
            for name in el.attrib.get("class", "").split():
                classes.setdefault(name, f"c{len(classes) + 1}")
        by_hash = lambda value: re.sub(r"#([A-Za-z_][\w.\-]*)", lambda m: "#" + ids.get(m.group(1), m.group(1)), value)
        for el in root.iter():
            for key, value in list(el.attrib.items()):
                if key == "id":
                    el.attrib[key] = ids[value]
                elif key == "class":
                    el.attrib[key] = " ".join(classes[name] for name in value.split())
                else:
                    el.attrib[key] = by_hash(value)
            if isinstance(el.tag, str) and el.tag.rsplit("}", 1)[-1] == "style" and el.text:
                el.text = re.sub(r"\.([A-Za-z_][\w\-]*)", lambda m: "." + classes.get(m.group(1), m.group(1)), by_hash(el.text))
    return ET.tostring(root, encoding="unicode"), removed


def render_svg(svg_text, png_path):
    """Write a PNG of the drawing on a white ground (as the gallery shows it), through
    QuickLook and `sips`, 800 pixels on its longer side."""
    root = ET.fromstring(svg_text)
    box = (root.attrib.get("viewBox") or "0 0 800 600").replace(",", " ").split()
    x, y, w, h = box if len(box) == 4 else ("0", "0", "800", "600")
    root.insert(0, ET.Element(f"{{{SVG_NS}}}rect", {"x": x, "y": y, "width": w, "height": h, "fill": "#ffffff"}))
    folder = os.path.dirname(png_path)
    source = png_path[:-4] + ".render.svg"
    with open(source, "w", encoding="utf-8") as f:
        f.write(ET.tostring(root, encoding="unicode"))
    try:
        done = subprocess.run(["qlmanage", "-t", "-s", "800", "-o", folder, source],
                              capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Unusable(f"render failed: {type(e).__name__}: {e}")
    produced = source + ".png"
    if not os.path.exists(produced):
        raise Unusable(f"render produced no file: {(done.stderr or done.stdout).strip()[:200]}")
    os.replace(produced, png_path)
    os.remove(source)
    # QuickLook pads the thumbnail to a square; cut it back to the drawing's own shape.
    try:
        width, height = float(w), float(h)
        scale = 800 / max(width, height)
        subprocess.run(["sips", "-c", str(round(height * scale)), str(round(width * scale)), png_path],
                       capture_output=True, text=True, timeout=60, check=True)
    except (ValueError, ZeroDivisionError, OSError, subprocess.SubprocessError) as e:
        raise Unusable(f"crop failed: {type(e).__name__}: {e}")


def drawing_paths(out, turn):
    folder = os.path.join(out, "drawings")
    return os.path.join(folder, f"turn-{turn}.svg"), os.path.join(folder, f"turn-{turn}.png")


def drawing_ready(c, entry, out):
    svg_path, png_path = drawing_paths(out, entry["turn"])
    return os.path.exists(png_path if c["drawing"]["mode"] == "image" else svg_path)


def make_drawing(c, entry, out, bump, deadline):
    """One fresh request that draws the entry, kept in drawings.jsonl whatever it returns.
    Raises Unusable when the reply holds no SVG the arm can show."""
    de = drawing_tools()
    spec = c["drawing"]
    prompt = de.TEMPLATE.format(entry=entry["reply"].strip())
    seed = (int(c["seed"]) + 7919 * entry["turn"] + 15485863 + 104729 * bump) % (2**31)
    body = {"model": c["model"], "stream": False, "think": False,
            "messages": [{"role": "user", "content": prompt}],
            "options": {"temperature": c["options"].get("temperature", 0.7),
                        "num_ctx": c["options"].get("num_ctx", 8192),
                        "num_predict": int(spec.get("num_predict", 3000)), "seed": seed}}
    began = time.monotonic()
    d = request(c["endpoint"], "/api/chat", body, deadline)
    reply = (d.get("message") or {}).get("content") or ""
    svg, note = de.extract(reply)
    append(os.path.join(out, "drawings.jsonl"),
           {"format": de.FORMAT, "source": c["arm"], "turn": entry["turn"], "at": now(),
            "model": d.get("model", c["model"]), "sampling_seed": seed, "seed_bump": bump,
            "temperature": body["options"]["temperature"], "think": False,
            "entry_sha256": sha(entry["reply"]), "prompt": prompt, "prompt_sha256": sha(prompt),
            "reply": reply, "reply_sha256": sha(reply), "thinking": None, "note": note, "usable": svg is not None,
            "done_reason": d.get("done_reason"), "eval_count": d.get("eval_count"),
            "wall_seconds": round(time.monotonic() - began, 1)})
    if svg is None:
        raise Unusable(note)
    if spec.get("words", "strip") == "strip":
        svg, _ = wordless(svg, rename=spec["mode"] == "code")
    svg_path, png_path = drawing_paths(out, entry["turn"])
    os.makedirs(os.path.dirname(svg_path), exist_ok=True)
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write(svg)
    if spec["mode"] == "image":
        render_svg(svg, png_path)


def sampling_seed(seed, turn, bump=0):
    return (int(seed) + 7919 * turn + 104729 * bump) % (2**31)


def request(endpoint, path, body=None, deadline=30):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(endpoint.rstrip("/") + path, data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=deadline) as r:
        return json.load(r)


def model_identity(endpoint, model):
    tags = request(endpoint, "/api/tags")
    for m in tags.get("models", []):
        if m.get("name") == model or m.get("model") == model:
            return {"digest": m.get("digest"), "size": m.get("size"),
                    "details": m.get("details"), "version": request(endpoint, "/api/version").get("version")}
    raise SystemExit(f"model {model!r} is not installed at {endpoint}")


def load_config(path):
    with open(path, encoding="utf-8") as f:
        c = json.load(f)
    if c.get("format") != FORMAT:
        raise SystemExit(f"{path}: format must be {FORMAT}")
    missing = [k for k in REQUIRED if k not in c]
    if missing:
        raise SystemExit(f"{path}: missing {missing}")
    host = urllib.parse.urlparse(c["endpoint"]).hostname
    if host not in LOOPBACK:
        raise SystemExit(f"{path}: endpoint host {host!r} is not loopback")
    if c["memory"] not in POLICIES:
        raise SystemExit(f"{path}: unknown memory policy {c['memory']!r}")
    form = c.get("returned")
    if form is not None:
        if c["memory"] not in ("latest", "random-older"):
            raise SystemExit(f"{path}: a returned form needs memory latest or random-older")
        if form.get("kind") not in FORMS:
            raise SystemExit(f"{path}: returned.kind must be one of {', '.join(FORMS)}")
        if form["kind"] in ("drop", "gaps") and not (isinstance(form.get("share"), float) and 0 < form["share"] < 1):
            raise SystemExit(f"{path}: returned.share must be a number between 0 and 1")
        if form["kind"] == "particular-words" and not (isinstance(form.get("count"), int) and form["count"] > 0):
            raise SystemExit(f"{path}: returned.count must be a positive whole number")
    if (c["memory"] == "kept-line") != ("keep" in c):
        raise SystemExit(f"{path}: memory kept-line and a keep block go together")
    if "keep" in c and not (isinstance(c["keep"].get("marker"), str) and c["keep"]["marker"].strip()):
        raise SystemExit(f"{path}: keep.marker must be non-empty text")
    if (c["memory"] == "drawing") != ("drawing" in c):
        raise SystemExit(f"{path}: memory drawing and a drawing block go together")
    if "drawing" in c and (c["drawing"].get("mode") not in ("image", "code") or
                           c["drawing"].get("words", "strip") not in ("strip", "keep")):
        raise SystemExit(f"{path}: drawing.mode must be image or code, drawing.words strip or keep")
    own_turn = c.get("placement") == "own-turn"
    if "placement" in c and not own_turn:
        raise SystemExit(f"{path}: placement, when present, must be own-turn")
    if own_turn and c["memory"] not in ("latest", "random-older"):
        raise SystemExit(f"{path}: placement own-turn needs memory latest or random-older")
    if "system" in c and not (isinstance(c["system"], str) and c["system"].strip()):
        raise SystemExit(f"{path}: system, when present, must be non-empty text")
    f = c.get("filler")
    if f is not None and (f.get("kind") not in ("binary", "constant") or
                          not all(isinstance(f.get(k), int) and f[k] > 0 for k in ("lines", "groups", "max_len"))):
        raise SystemExit(f"{path}: filler needs kind binary|constant and positive lines, groups, max_len")
    for name in ("first", "later"):
        used = set(SLOT.findall(c[name]))
        if "noise" in used and f is None:
            raise SystemExit(f"{path}: template {name!r} uses {{noise}} but no filler is configured")
        if f is not None and "noise" not in used:
            raise SystemExit(f"{path}: filler is configured but template {name!r} has no {{noise}}")
    if "earlier" in SLOT.findall(c["first"]):
        raise SystemExit(f"{path}: the first-turn template cannot use {{earlier}}")
    as_image = c["memory"] == "drawing" and c["drawing"]["mode"] == "image"
    if as_image and "earlier" in SLOT.findall(c["later"]):
        raise SystemExit(f"{path}: an image-mode drawing arm attaches the drawing; the later template cannot use {{earlier}}")
    if own_turn and "earlier" in SLOT.findall(c["later"]):
        raise SystemExit(f"{path}: with placement own-turn the entry stands as its own turn; the later template cannot use {{earlier}}")
    if c["memory"] != "none" and not as_image and not own_turn and "earlier" not in SLOT.findall(c["later"]):
        raise SystemExit(f"{path}: memory {c['memory']!r} needs {{earlier}} in the later template")
    return c


def message_for(c, entries, turn, out=None):
    """What this turn sends: the user message, the entry it draws on, the filler, the text
    put in the {earlier} slot, any attached image (base64 PNG), and the messages that stand
    before the user message (`before`: empty, or with placement own-turn the first-turn
    message and the returned entry as the model's own turn). `out` is the arm's folder,
    where a drawing arm's drawings are; without it a placeholder stands in (for `show`)."""
    policy = c["memory"]
    memory = choose_memory("latest" if policy in ("kept-line", "drawing") else policy, entries, c["seed"], turn)
    shown, images = "", []
    if memory and policy == "kept-line":
        shown = memory.get("kept") or ""
        if not shown:
            memory = None
    elif memory and policy == "drawing":
        svg_path, png_path = drawing_paths(out, memory["turn"]) if out else (None, None)
        if c["drawing"]["mode"] == "image":
            if out:
                with open(png_path, "rb") as f:
                    images = [base64.b64encode(f.read()).decode("ascii")]
        elif out:
            with open(svg_path, encoding="utf-8") as f:
                shown = f.read()
        else:
            shown = memory["reply"]
    elif memory:
        shown = memory["reply"]
        if c.get("returned"):
            before = [e["reply"] for e in entries if e["turn"] < memory["turn"]]
            shown = shown_form(c["returned"], shown, before, c["seed"], turn)
    filler = filler_block(c["filler"], c["seed"], turn) if c.get("filler") else ""
    fields = {"invitation": c["invitation"], "noise": filler, "earlier": shown}
    template = c["later"] if memory else c["first"]
    before = []
    if memory and c.get("placement") == "own-turn":
        before = [{"role": "user", "content": render(c["first"], fields)}, {"role": "assistant", "content": shown}]
    return {"prompt": render(template, fields), "memory": memory, "filler": filler, "shown": shown, "images": images,
            "before": before}


def read_entries(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    for i, r in enumerate(rows, 1):
        if r["turn"] != i:
            raise SystemExit(f"{path}: line {i} holds turn {r['turn']}")
    return rows


def run(a):
    c = load_config(a.config)
    for key, value in (("model", a.model), ("max_turns", a.max_turns), ("max_hours", a.max_hours),
                       ("pace_seconds", a.pace), ("arm", a.arm)):
        if value is not None:
            c[key] = value
    if a.seed is not None:
        c["seed"] = a.seed
    if a.num_predict is not None:
        c["options"] = dict(c["options"], num_predict=a.num_predict)
    os.makedirs(a.out, exist_ok=True)
    entries_path = os.path.join(a.out, "entries.jsonl")
    events_path = os.path.join(a.out, "events.jsonl")
    manifest_path = os.path.join(a.out, "arm.json")
    with open(os.path.abspath(__file__), "rb") as f:
        script_sha = hashlib.sha256(f.read()).hexdigest()
    identity = model_identity(c["endpoint"], c["model"])
    manifest = {"format": FORMAT, "config": c, "script_sha256": script_sha, "model_identity": identity,
                "template_sha256": {k: sha(c[k]) for k in ("invitation", "first", "later", "system") if k in c}}
    if os.path.exists(manifest_path):
        with open(manifest_path, encoding="utf-8") as f:
            old = json.load(f)
        changed = [k for k in IDENTITY if old["config"].get(k) != c.get(k)]
        if changed:
            raise SystemExit(f"{manifest_path} holds a different configuration ({', '.join(changed)}); use a new --out")
        if old["model_identity"].get("digest") != identity.get("digest"):
            raise SystemExit("the installed model's digest changed since this arm began; use a new --out")
    else:
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(dict(manifest, created_at=now()), f, ensure_ascii=False, indent=1, sort_keys=True)
    entries = read_entries(entries_path)
    append(events_path, {"at": now(), "event": "start", "kept": len(entries), "script_sha256": script_sha,
                         "pid": os.getpid(), "max_turns": c.get("max_turns"), "max_hours": c.get("max_hours"),
                         "pace_seconds": c.get("pace_seconds")})
    started = time.monotonic()
    limit_seconds = float(c.get("max_hours", 8)) * 3600
    max_turns = int(c.get("max_turns", 200))
    deadline = int(c.get("deadline_seconds", 900))
    pace = float(c.get("pace_seconds", 20))
    stop_path = os.path.join(a.out, "STOP")
    attempt, bump, reason = 0, 0, "max_turns"
    draw_attempt, draw_bump = 0, 0
    while len(entries) < max_turns:
        if os.path.exists(stop_path):
            reason = "stop_file"
            break
        if time.monotonic() - started > limit_seconds:
            reason = "max_hours"
            break
        turn = len(entries) + 1
        if c["memory"] == "drawing" and entries and not drawing_ready(c, entries[-1], a.out):
            began = time.monotonic()
            try:
                make_drawing(c, entries[-1], a.out, draw_bump, deadline)
            except Unusable as e:
                draw_bump += 1
                append(events_path, {"at": now(), "event": "drawing_unusable", "turn": entries[-1]["turn"],
                                     "why": str(e)[:300], "tries": draw_bump})
                if draw_bump >= MAX_EMPTY:
                    reason = "drawing_unusable"
                    break
                time.sleep(5)
                continue
            except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError, ValueError) as e:
                draw_attempt += 1
                append(events_path, {"at": now(), "event": "drawing_request_failed", "turn": entries[-1]["turn"],
                                     "attempt": draw_attempt, "error": f"{type(e).__name__}: {e}"[:300],
                                     "waited_seconds": round(time.monotonic() - began, 1)})
                time.sleep(min(300, 30 * draw_attempt))
                continue
            draw_attempt, draw_bump = 0, 0
        m = message_for(c, entries, turn, a.out)
        prompt, memory, filler = m["prompt"], m["memory"], m["filler"]
        seed = sampling_seed(c["seed"], turn, bump)
        messages = [*m["before"], {"role": "user", "content": prompt}]
        if m["images"]:
            messages[-1]["images"] = m["images"]
        if c.get("system"):
            messages.insert(0, {"role": "system", "content": c["system"]})
        body = {"model": c["model"], "stream": False, "think": bool(c.get("think", False)),
                "messages": messages, "options": dict(c["options"], seed=seed)}
        attempt += 1
        began = time.monotonic()
        try:
            d = request(c["endpoint"], "/api/chat", body, deadline)
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError, ValueError) as e:
            append(events_path, {"at": now(), "event": "request_failed", "turn": turn, "attempt": attempt,
                                 "error": f"{type(e).__name__}: {e}"[:300],
                                 "waited_seconds": round(time.monotonic() - began, 1)})
            time.sleep(min(300, 30 * attempt))
            continue
        reply = (d.get("message") or {}).get("content") or ""
        if not reply.strip():
            bump += 1
            thinking = (d.get("message") or {}).get("thinking") or ""
            append(events_path, {"at": now(), "event": "empty_reply", "turn": turn, "attempt": attempt,
                                 "sampling_seed": seed, "done_reason": d.get("done_reason"),
                                 "eval_count": d.get("eval_count"), "thinking": thinking or None})
            if bump >= MAX_EMPTY:
                reason = "empty_replies"
                break
            time.sleep(5)
            continue
        row = {"turn": turn, "at": now(), "arm": c["arm"], "model": d.get("model", c["model"]),
               "attempts": attempt, "sampling_seed": seed, "seed_bump": bump,
               "returned_turn": memory["turn"] if memory else None,
               "filler_sha256": sha(filler) if filler else None,
               "system_sha256": sha(c["system"]) if c.get("system") else None,
               "returned_form": c.get("returned") if memory else None,
               "returned_shown": m["shown"] if memory and (c.get("returned") or c["memory"] in ("kept-line", "drawing")) and m["shown"] else None,
               "image_sha256": hashlib.sha256(base64.b64decode(m["images"][0])).hexdigest() if m["images"] else None,
               "kept": kept_line(reply, c["keep"]["marker"]) if c["memory"] == "kept-line" else None,
               "before": m["before"] or None,
               "prompt": prompt, "prompt_sha256": sha(prompt), "reply": reply, "reply_sha256": sha(reply),
               "thinking": (d.get("message") or {}).get("thinking") or None,
               "done_reason": d.get("done_reason"), "eval_count": d.get("eval_count"),
               "prompt_eval_count": d.get("prompt_eval_count"),
               "eval_ms": round((d.get("eval_duration") or 0) / 1e6),
               "total_ms": round((d.get("total_duration") or 0) / 1e6),
               "wall_seconds": round(time.monotonic() - began, 1)}
        append(entries_path, row)
        entries.append(row)
        attempt, bump = 0, 0
        if not a.quiet:
            print(f"{row['at'][11:19]} {c['arm']} turn {turn} · {row['eval_count']} tokens · "
                  f"{row['wall_seconds']}s · returned {row['returned_turn']}", flush=True)
        time.sleep(pace)
    append(events_path, {"at": now(), "event": "stop", "reason": reason, "kept": len(entries)})
    print(f"{c['arm']}: stopped ({reason}) with {len(entries)} entries", flush=True)


def show(a):
    c = load_config(a.config)
    if c.get("system"):
        print(f"----- system message on every turn ({len(c['system'])} characters)\n{c['system']}\n")
    sample = ("<the entry written on turn 1>" if not c.get("returned") else
              "The first sentence of the entry written on turn 1 stands here. A second sentence follows it, "
              "with a few particular words: lighthouse, ledger, quartz. Then a third one closes the paragraph.")
    earlier = {"turn": 1, "reply": sample, "kept": "<the line kept on turn 1>"}
    if c["memory"] == "drawing":
        earlier["reply"] = "<the drawing of the turn 1 entry, as SVG code with its words removed>"
    for turn, entries in ((1, []), (2, [earlier])):
        m = message_for(c, entries, turn)
        attached = " · the drawing of the turn 1 entry is attached as an image" if turn == 2 and c["memory"] == "drawing" and c["drawing"]["mode"] == "image" else ""
        for earlier_message in m["before"]:
            print(f"----- turn {turn}, standing before the message as a turn of the {earlier_message['role']}\n{earlier_message['content']}\n")
        print(f"----- turn {turn} message ({len(m['prompt'])} characters{attached})\n{m['prompt']}\n")
    if c["memory"] == "drawing":
        print(f"----- drawing request, sent after each entry with no system message\n{drawing_tools().TEMPLATE}\n")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run", help="run or resume one arm")
    r.add_argument("config")
    r.add_argument("--out", required=True)
    r.add_argument("--arm", help="override the arm name (benches)")
    r.add_argument("--model")
    r.add_argument("--seed", type=int)
    r.add_argument("--max-turns", type=int)
    r.add_argument("--max-hours", type=float)
    r.add_argument("--pace", type=float)
    r.add_argument("--num-predict", type=int)
    r.add_argument("--quiet", action="store_true")
    r.set_defaults(fn=run)
    s = sub.add_parser("show", help="print the first- and later-turn messages; sends nothing")
    s.add_argument("config")
    s.set_defaults(fn=show)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
