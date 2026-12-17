#!/usr/bin/env python3
"""Ask a local model to draw, as SVG, what one of its journal entries describes.

A side channel, outside any run: each drawing is one fresh request that carries one entry
as text and asks for an SVG. Nothing it returns goes back into a run. The drawing is a
second rendering of the entry's words by the same model; it is not a picture of a state.
Local model writing only (a loopback Ollama endpoint); never the beings.

  request   send the requests where the model is; writes drawings.jsonl (one row per drawing,
            with the exact prompt, the reply, the sampling seed and hashes)
  gallery   anywhere: pull the SVG out of each reply, keep only plain drawing elements,
            write one .svg per drawing and a gallery.html that shows each beside its entry

Entries are read from an open-time arm's entries.jsonl (`turn`, `reply`) or from an export
of research-service entry answers (`journal.turnId`, `journal.text`), one JSON object per
line. Standard library only.

Model output is untrusted text. `gallery` parses it as XML and keeps an allowlist of SVG
elements and attributes: no script, no event attributes, no foreignObject, no image, and no
reference that leaves the document. A reply that does not parse is shown as text.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import html
import json
import pathlib
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

FORMAT = "entry-drawing-v0"
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
TEMPLATE = (
    "Earlier you wrote:\n\n{entry}\n\n"
    "Draw what this describes as one SVG image (viewBox 0 0 800 600). Reply with only the SVG."
)
SVG_NS = "http://www.w3.org/2000/svg"
ELEMENTS = {
    "svg", "g", "defs", "linearGradient", "radialGradient", "stop", "rect", "circle", "ellipse", "line",
    "polyline", "polygon", "path", "text", "tspan", "title", "desc", "clipPath", "mask", "pattern", "use",
    "symbol", "marker", "filter", "feGaussianBlur", "feOffset", "feMerge", "feMergeNode", "feBlend",
    "feColorMatrix", "feTurbulence", "feDisplacementMap", "feComposite", "feFlood", "feDropShadow",
    "feMorphology", "feSpecularLighting", "feDiffuseLighting", "fePointLight", "feDistantLight",
    "feSpotLight", "feComponentTransfer", "feFuncR", "feFuncG", "feFuncB", "feFuncA", "animate",
    "animateTransform",
}


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())


def read_entries(path: pathlib.Path) -> dict[int, str]:
    entries: dict[int, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if "journal" in row:
            entries[int(row["journal"]["turnId"])] = row["journal"]["text"]
        else:
            entries[int(row["turn"])] = row["reply"]
    return entries


def post(endpoint: str, body: dict, deadline: int) -> dict:
    request = urllib.request.Request(
        endpoint.rstrip("/") + "/api/chat",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=deadline) as response:
        return json.loads(response.read().decode("utf-8"))


def request(args: argparse.Namespace) -> None:
    host = urllib.parse.urlparse(args.endpoint).hostname
    if host not in LOOPBACK:
        raise SystemExit(f"{args.endpoint} is not a loopback endpoint")
    entries = read_entries(args.entries)
    missing = [t for t in args.turns if t not in entries]
    if missing:
        raise SystemExit(f"{args.entries} holds no entry for turns {missing}")
    args.out.mkdir(parents=True, exist_ok=True)
    log = args.out / "drawings.jsonl"
    done = set()
    if log.exists():
        done = {json.loads(line)["turn"] for line in log.read_text(encoding="utf-8").splitlines() if line.strip()}

    def draw(turn: int) -> dict:
        prompt = TEMPLATE.format(entry=entries[turn].strip())
        seed = (args.seed + 7919 * turn) % 2**31
        body = {
            "model": args.model,
            "stream": False,
            "think": bool(args.think),
            "messages": [{"role": "user", "content": prompt}],
            "options": {"temperature": args.temperature, "num_ctx": 8192, "num_predict": args.num_predict, "seed": seed},
        }
        began = time.monotonic()
        answer = post(args.endpoint, body, args.deadline)
        message = answer.get("message") or {}
        reply = message.get("content") or ""
        return {
            "format": FORMAT, "source": args.label, "turn": turn, "at": now(), "model": answer.get("model", args.model),
            "sampling_seed": seed, "temperature": args.temperature, "think": bool(args.think),
            "entry_sha256": sha(entries[turn]), "prompt": prompt, "prompt_sha256": sha(prompt), "reply": reply,
            "reply_sha256": sha(reply), "thinking": message.get("thinking") or None,
            "done_reason": answer.get("done_reason"), "eval_count": answer.get("eval_count"),
            "wall_seconds": round(time.monotonic() - began, 1),
        }

    todo = [t for t in args.turns if t not in done]
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.parallel)) as pool:
        futures = {pool.submit(draw, turn): turn for turn in todo}
        for future in concurrent.futures.as_completed(futures):
            turn = futures[future]
            try:
                row = future.result()
            except Exception as error:  # a failed drawing is reported and the rest continue
                print(f"turn {turn}: request failed: {type(error).__name__}: {error}", flush=True)
                continue
            with log.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"turn {turn}: {row['eval_count']} tokens, {row['done_reason']}, {row['wall_seconds']} s", flush=True)


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def safe_style(value: str) -> bool:
    lowered = value.lower()
    if "@import" in lowered or "javascript:" in lowered or "expression(" in lowered:
        return False
    return all(target.strip().strip("'\"").startswith("#") for target in re.findall(r"url\(([^)]*)\)", lowered))


def clean(element: ET.Element) -> int:
    """Strip everything outside the allowlist in place; return the count of removed nodes and attributes."""
    removed = 0
    for child in list(element):
        name = local(child.tag) if isinstance(child.tag, str) else ""
        if name == "style" and safe_style(child.text or ""):
            continue
        if name not in ELEMENTS:
            element.remove(child)
            removed += 1
            continue
        removed += clean(child)
    for key in list(element.attrib):
        name, value = local(key), element.attrib[key]
        lowered = value.strip().lower()
        drop = (
            name.lower().startswith("on")
            or "javascript:" in lowered
            or (name == "href" and not lowered.startswith("#"))
            or (name == "style" and not safe_style(value))
            or ("url(" in lowered and not safe_style(value))
            or (local(element.tag) in ("animate", "animateTransform") and name == "attributeName" and "href" in lowered)
        )
        if drop:
            del element.attrib[key]
            removed += 1
    return removed


def labels(reply: str) -> list[str]:
    """The comments the model wrote inside its SVG: its own names for the parts it drew."""
    return [" ".join(comment.split()) for comment in re.findall(r"<!--(.*?)-->", reply, re.S) if comment.strip()]


def extract(reply: str) -> tuple[str | None, str]:
    start = reply.find("<svg")
    end = reply.rfind("</svg>")
    if start < 0:
        return None, "no <svg> in the reply"
    if end < 0:
        return None, "the SVG is not closed (reply cut or malformed)"
    text = reply[start : end + len("</svg>")]
    try:
        ET.register_namespace("", SVG_NS)
        ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
        root = ET.fromstring(text)
    except ET.ParseError as error:
        return None, f"does not parse as XML ({error})"
    if local(root.tag) != "svg":
        return None, "the root element is not svg"
    # A mistyped namespace ("http://www.w3.org/2000 svg") parses here and is refused by a browser, which then draws
    # an error page with words on it in place of the picture (one drawing of 187 on December 16, 2026, and it was
    # shown to the model). The address is no part of the drawing, so it is put right and the note says so.
    space = root.tag[1:].split("}")[0] if root.tag.startswith("{") else SVG_NS
    if space != SVG_NS:
        for element in root.iter():
            if isinstance(element.tag, str) and element.tag.startswith("{" + space + "}"):
                element.tag = "{" + SVG_NS + "}" + element.tag.split("}", 1)[1]
    removed = clean(root)
    if not root.tag.startswith("{"):
        root.set("xmlns", SVG_NS)
    if "viewBox" not in root.attrib:
        root.set("viewBox", "0 0 800 600")
    for size in ("width", "height"):
        root.attrib.pop(size, None)
    count = sum(1 for _ in root.iter()) - 1
    note = (f"{count} elements" + (f", {removed} removed by the allowlist" if removed else "")
            + (", namespace corrected" if space != SVG_NS else ""))
    return ET.tostring(root, encoding="unicode"), note


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
:root {{ color-scheme: light dark; --page: #f4f2ee; --card: #ffffff; --ink: #1d1c1a; --soft: #6b6862; --line: #dcd8d0; }}
@media (prefers-color-scheme: dark) {{ :root {{ --page: #161514; --card: #201f1d; --ink: #ece9e3; --soft: #a19d95; --line: #35332f; }} }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--page); color: var(--ink); font: 16px/1.55 ui-serif, Georgia, serif; }}
main {{ max-width: 1180px; margin: 0 auto; padding: 40px 24px 80px; }}
h1 {{ font-size: 28px; line-height: 1.2; margin: 0 0 8px; text-wrap: balance; }}
.lede {{ color: var(--soft); max-width: 68ch; margin: 0 0 36px; }}
h2 {{ font: 600 13px/1.3 ui-sans-serif, system-ui, sans-serif; letter-spacing: .06em; text-transform: uppercase; color: var(--soft); margin: 44px 0 14px; }}
.strip {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(330px, 1fr)); gap: 18px; }}
figure {{ margin: 0; background: var(--card); border: 1px solid var(--line); border-radius: 10px; overflow: hidden; }}
.frame {{ aspect-ratio: 4 / 3; background: #ffffff; display: block; }}
.frame svg {{ width: 100%; height: 100%; display: block; }}
.missing {{ aspect-ratio: 4 / 3; display: grid; place-items: center; padding: 20px; color: var(--soft); font: 14px/1.4 ui-sans-serif, system-ui, sans-serif; text-align: center; }}
figcaption {{ padding: 12px 14px 14px; }}
.label {{ font: 600 14px/1.3 ui-sans-serif, system-ui, sans-serif; }}
.meta {{ font: 12px/1.4 ui-sans-serif, system-ui, sans-serif; color: var(--soft); margin-top: 2px; }}
.first {{ margin: 10px 0 0; font-size: 15px; }}
.parts {{ margin-top: 10px; font: 12.5px/1.45 ui-sans-serif, system-ui, sans-serif; color: var(--soft); }}
.parts span {{ display: block; font-weight: 600; margin-bottom: 4px; }}
.parts i {{ display: inline-block; font-style: normal; border: 1px solid var(--line); border-radius: 999px; padding: 1px 9px; margin: 0 5px 5px 0; color: var(--ink); }}
details {{ margin-top: 8px; }}
summary {{ cursor: pointer; font: 13px/1.4 ui-sans-serif, system-ui, sans-serif; color: var(--soft); }}
.entry {{ white-space: pre-wrap; font-size: 14px; margin: 8px 0 0; max-height: 340px; overflow: auto; }}
</style></head><body><main>
<h1>{title}</h1>
<p class="lede">{lede}</p>
{body}
</main></body></html>
"""


def gallery(args: argparse.Namespace) -> None:
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "svg").mkdir(exist_ok=True)
    sections = []
    for log in args.drawings:
        rows = sorted((json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()),
                      key=lambda row: row["turn"])
        if not rows:
            continue
        cards = []
        for row in rows:
            entry = row["prompt"][len("Earlier you wrote:\n\n") : row["prompt"].rfind("\n\nDraw what this describes")]
            svg, note = extract(row["reply"])
            name = f"{row['source']}-entry-{row['turn']}"
            if svg:
                (args.out / "svg" / f"{name}.svg").write_text(svg, encoding="utf-8")
                picture = f'<div class="frame">{svg}</div>'
            else:
                picture = f'<div class="missing">No drawing: {html.escape(note)}</div>'
            first = re.split(r"(?<=[.!?])\s+", entry.strip().replace("\n", " "))[0]
            named = labels(row["reply"])
            parts = ("<div class=\"parts\"><span>Parts named in the drawing's code</span>"
                     + "".join(f"<i>{html.escape(part)}</i>" for part in named) + "</div>") if named else ""
            cut = " · reply cut at the token limit" if row.get("done_reason") == "length" else ""
            cards.append(
                f'<figure>{picture}<figcaption><div class="label">Entry {row["turn"]}</div>'
                f'<div class="meta">{html.escape(note)} · {row.get("eval_count")} tokens{cut}</div>'
                f'<p class="first">{html.escape(first)}</p>{parts}'
                f'<details><summary>The whole entry</summary><div class="entry">{html.escape(entry.strip())}</div></details>'
                f"</figcaption></figure>"
            )
            print(f"{name}: {note}{cut}; {len(named)} parts named")
        sections.append(f'<h2>{html.escape(rows[0]["source"])} · {html.escape(rows[0]["model"])}</h2><div class="strip">{"".join(cards)}</div>')
    page = PAGE.format(title=html.escape(args.title), lede=html.escape(args.lede), body="\n".join(sections))
    (args.out / "gallery.html").write_text(page, encoding="utf-8")
    print(f"wrote {args.out / 'gallery.html'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    ask = commands.add_parser("request", help="send the drawing requests")
    ask.add_argument("--entries", type=pathlib.Path, required=True)
    ask.add_argument("--turns", type=int, nargs="+", required=True)
    ask.add_argument("--label", required=True, help="short name of the run the entries come from")
    ask.add_argument("--out", type=pathlib.Path, required=True)
    ask.add_argument("--model", default="gemma4:31b")
    ask.add_argument("--endpoint", default="http://127.0.0.1:11434")
    ask.add_argument("--seed", type=int, default=20260909)
    ask.add_argument("--temperature", type=float, default=0.7)
    ask.add_argument("--num-predict", type=int, default=4000)
    ask.add_argument("--deadline", type=int, default=900)
    ask.add_argument("--parallel", type=int, default=1)
    ask.add_argument("--think", action="store_true")
    ask.set_defaults(run=request)
    show = commands.add_parser("gallery", help="build the gallery from drawings.jsonl files")
    show.add_argument("drawings", type=pathlib.Path, nargs="+")
    show.add_argument("--out", type=pathlib.Path, required=True)
    show.add_argument("--title", default="Entries drawn by the model that wrote them")
    show.add_argument("--lede", default="Each picture is one fresh request: the entry as text, and a request for an SVG of what it describes.")
    show.set_defaults(run=gallery)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
