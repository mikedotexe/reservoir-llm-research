"""Make a private, offline reading copy of Studio's learned writer trace.

Run on the writer JSONL file with the original model directory still available.
There is no model forward pass. Only sampled segments have a writer record.
"""

import argparse
import hashlib
from html import escape
import json
import os
from pathlib import Path

from desktop.ReservoirScope.layer_writer.memory_flow import memory_snapshot

STYLE = """
:root {color-scheme:light dark;--bg:#faf7f0;--ink:#252b29;--rule:#cfcec3;--teal:#11665a;--soft:#61665f}
@media(prefers-color-scheme:dark){:root{--bg:#141e20;--ink:#eee9dc;--soft:#b1bcba;--rule:#34494b;--teal:#86d3c1}}
body{max-width:43rem;margin:auto;padding:clamp(1rem,5vw,4rem);background:var(--bg);color:var(--ink);
font:1rem/1.55 system-ui;overflow-wrap:anywhere}
h1,.page{font-family:Georgia,serif}h1{font-weight:400;line-height:1.1;font-size:clamp(2.4rem,6vw,4rem);margin:.2em 0}
small,summary,a{color:var(--teal)}small{letter-spacing:.11em;text-transform:uppercase}
nav{display:flex;flex-wrap:wrap;gap:.5rem}a{padding:.35rem .7rem;text-decoration:none;border:1px solid var(--rule);border-radius:.3rem}
article{margin:2em 0;padding:2em 0 .4em;border-top:1px solid var(--rule)}
h2{font:500 1.15rem system-ui;margin:0}.page{white-space:pre-wrap;font-size:1.28rem;line-height:1.72}
summary{cursor:pointer;padding:.6rem 0}p{margin:1em 0}aside,details{color:var(--soft);font-size:.95rem}
li{padding:.65em 0;border-top:1px solid var(--rule)}ul{padding:0;list-style:none}
b{color:var(--ink);font-weight:600}q{white-space:pre-wrap}a:hover,summary:hover{text-decoration:underline}
"""


def draws(after, m, decode):
    if "learned_draw_checks" not in m:
        if m.get("learned_examples", 0) < 2:
            return "Too few earlier examples to fit the layer."
        return "No complete paired comparison was recorded."
    n = m["learned_draw_checks"]
    changes = m["learned_draw_changes"]
    if changes and "learned_changed_positions" not in m:
        raise ValueError("Incomplete change receipts")
    items = []
    for pos, sample in zip(m.get("learned_changed_positions", []), after.get("learned_changed_draws", [])):
        lead = sample["lead_ids"]
        if len(lead) != min(pos - 1, 14) or pos > after["tokens"] + int(after["ended_by_eos"]):
            raise ValueError("Misaligned token receipt")
        prefix = decode(lead)
        def piece(key):
            together = decode(lead + [sample[key]])
            if not together.startswith(prefix):
                return escape(decode([sample[key]]))
            return escape(together[len(prefix):])
        items.append(f'<li><small>Draw {pos}</small>　{escape(prefix)}<br>'
                     f'With the layer <b><q>{piece("sampled_id")}</q></b> · '
                     f'Without it <q>{piece("muted_id")}</q></li>')
    top = " Showing the first eight." if changes > 8 else ""
    return (f"{changes} of {n} draws changed with the same prefix, reservoir read and random draw.{top} "
            "A piece can be part of a word or a stop. Only the next choice was replayed."
            f'<ul>{"".join(items)}</ul>')


def render(rows, decode):
    parts = []
    links = []
    name = rows[0]["served_name"]
    for i, record in enumerate(rows, 1):
        text = record["text"]
        m = memory_snapshot(record) or {}
        if (record["turn"] != i or m.get("learned_memory") != 1 or record["served_name"] != name
                or record["model"] != rows[0]["model"]
                or hashlib.sha256(text.encode()).hexdigest() != record["reply_sha256"]):
            raise ValueError("Expected consecutive, matching learned writer responses")
        after = record["underneath"]["after_response"]
        end = "Sampled stop" if after["ended_by_eos"] else "Continues at the next automatic turn"
        note = " · Received a human note" if record["geometry"].get("custom_note_injected") else ""
        links.append(f'<a href="#entry-{i}">{i:02}</a>')
        parts.append(f"""<article id="entry-{i}">
<h2>Entry {i:02}</h2><aside>{after['tokens']} tokens · {end}{note}</aside>
<p class="page">{escape(text)}</p>
<details><summary>What changed at the next word?</summary>
<p>{m['prefix_tokens']} tokens in context · {m['learned_pages']} older pages · {m['learned_examples']} eligible examples</p>
{draws(after, m, decode)}</details></article>""")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline'">
<title>One opening · Reservoir Scope</title><style>{STYLE}</style>
<main><small>Reservoir Scope　/　Learned memory</small><h1>One opening</h1>
<aside>{escape(name)} · {len(rows)} recorded segments. Silent turns leave no prose here.</aside>
<p>“This page is yours, Gemma. There's no need to address anyone or offer help.”</p>
<nav aria-label="Entries">{''.join(links)}</nav>{''.join(parts)}</main></html>"""


def main():
    from tokenizers import Tokenizer

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    rows = [json.loads(line) for line in args.record.read_text().splitlines()]
    if not rows:
        raise ValueError("No written turns")
    tokenizer = Tokenizer.from_file(str(Path(rows[0]["model"]) / "tokenizer.json"))
    page = render(rows, lambda ids: tokenizer.decode(ids, skip_special_tokens=False))
    with args.output.open("x", encoding="utf-8") as f:
        f.write(page)


if __name__ == "__main__":
    main()
