#!/usr/bin/env python3
"""Make a page that replays an entry at the pace of the model's own hesitation.

Question (the horizon conversation of December 16, 2026): the hesitation before each token
is a list of numbers nobody can read; which sense should it go to? This page gives it to
time and to the ear. Each piece of the text appears after a pause as long as the model was
undecided before it (the entropy of its next-token distribution, in bits), with a soft tick
whose pitch rises with that hesitation and a low tone that follows its running mean. The
pauses are not how long the model took: it writes every token at the same speed.

    hesitation_player.py --out <private dir> --look <result.json of left_off_look.py>::<label>
                         [--rows <a native_memory.py .jsonl>::<label prefix>::<how many>] ...

Rows need `pieces` and `hesitation`. Writes <out>/index.html, one self-contained file that
asks nothing of the network. Standard library only. Laptop apparatus writing; never the beings'.
"""
import argparse
import html
import json
import os

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hesitation player</title>
<style>
:root { --bg:#faf8f3; --ink:#23211d; --dim:#7b756b; --line:#dcd6ca; --mark: 199, 84, 21; }
@media (prefers-color-scheme: dark) { :root { --bg:#15161a; --ink:#e8e5de; --dim:#9b968c; --line:#2d2f35; --mark: 240, 138, 62; } }
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--ink); font: 19px/1.65 "Iowan Old Style", Georgia, serif; }
main { max-width: 46rem; margin: 0 auto; padding: 2rem 1.25rem 30vh; }
h1 { font: 600 1.3rem/1.3 system-ui, sans-serif; margin: 0 0 .5rem; }
.note { font: .92rem/1.5 system-ui, sans-serif; color: var(--dim); margin: 0 0 1rem; }
.bar { position: sticky; top: 0; z-index: 2; background: var(--bg); border-bottom: 1px solid var(--line);
       padding: .7rem 0 .2rem; font: .9rem/1.2 system-ui, sans-serif; }
.row { display: flex; flex-wrap: wrap; gap: .6rem 1rem; align-items: center; }
button, select { font: inherit; color: inherit; background: transparent; border: 1px solid var(--line);
       border-radius: .45rem; padding: .4rem .9rem; cursor: pointer; }
button:focus-visible, select:focus-visible, input:focus-visible { outline: 2px solid rgb(var(--mark)); outline-offset: 2px; }
select { max-width: 22rem; }
label { display: inline-flex; align-items: center; gap: .4rem; color: var(--dim); }
canvas { display: block; width: 100%; height: 70px; margin: .5rem 0 0; cursor: pointer; }
#meter { font: .85rem/1.2 ui-monospace, Menlo, monospace; color: var(--dim); margin: .35rem 0 0; min-height: 1.1rem; }
#about { font: .92rem/1.5 system-ui, sans-serif; color: var(--dim); margin: 1rem 0; }
#text { white-space: pre-wrap; }
#text span { border-radius: 3px; }
</style></head>
<body><main>
<h1>Hearing a model hesitate</h1>
<p class="note">A local model wrote each entry below. Before every piece of a word it was more or less undecided about
what came next, and that is a number: 0 bits when only one continuation was live, 1 bit for a coin flip between two,
4 bits for about sixteen. Here the number becomes time and sound. Each piece waits as long as the model was undecided
before it, ticks higher the more undecided it was, and leaves a mark that deep. The low tone follows the running
average. None of this is how long the model took: it writes every piece at the same speed.</p>
<div class="bar">
  <div class="row">
    <button id="play">Play</button><button id="again">Start over</button>
    <label>entry <select id="which"></select></label>
    <label>speed <input id="speed" type="range" min="0.4" max="4" step="0.1" value="1"></label>
    <label><input id="pace" type="checkbox" checked> wait by hesitation</label>
    <label><input id="sound" type="checkbox" checked> sound</label>
  </div>
  <canvas id="chart" aria-label="hesitation before each piece of the entry; click to move"></canvas>
  <div id="meter"></div>
</div>
<p id="about"></p>
<div id="text" aria-live="off"></div>
</main>
<script>
const ENTRIES = __DATA__;
const $ = id => document.getElementById(id);
const mark = getComputedStyle(document.documentElement).getPropertyValue('--mark').trim();
let entry = ENTRIES[0], at = 0, playing = false, timer = null, audio = null, drone = null, running = 0;
ENTRIES.forEach((e, i) => { const o = document.createElement('option'); o.value = i; o.textContent = e.label; $('which').appendChild(o); });

function draw() {
  const c = $('chart'), r = window.devicePixelRatio || 1, w = c.clientWidth, h = c.clientHeight;
  c.width = w * r; c.height = h * r;
  const g = c.getContext('2d'); g.scale(r, r); g.clearRect(0, 0, w, h);
  const n = entry.h.length, top = Math.max(4.5, ...entry.h), step = w / n;
  for (let i = 0; i < n; i++) {
    const y = entry.h[i] / top * (h - 4);
    g.fillStyle = `rgba(${mark}, ${i < at ? 0.95 : 0.28})`;
    g.fillRect(i * step, h - y - 1, Math.max(1, step - 0.5), y + 1);
  }
}
function show(i) {
  const s = document.createElement('span'), v = entry.h[i];
  s.textContent = entry.pieces[i];
  s.style.backgroundColor = `rgba(${mark}, ${Math.min(0.6, v / 7.5).toFixed(3)})`;
  s.title = `${v.toFixed(2)} bits`;
  $('text').appendChild(s);
  $('meter').textContent = `piece ${i + 1} of ${entry.h.length} · ${v.toFixed(2)} bits · about ${Math.max(1, Math.round(2 ** v))} live ways to go on`;
}
function tick(v) {
  if (!audio || !$('sound').checked) return;
  const t = audio.currentTime, o = audio.createOscillator(), g = audio.createGain();
  o.type = 'sine'; o.frequency.value = 170 * 2 ** (v / 2);
  g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.05 + 0.02 * Math.min(v, 4), t + 0.006);
  g.gain.exponentialRampToValueAtTime(0.0001, t + 0.09 + 0.03 * Math.min(v, 4));
  o.connect(g).connect(audio.destination); o.start(t); o.stop(t + 0.3);
  running += (v - running) / 30;
  if (drone) {
    drone.gain.gain.setTargetAtTime($('sound').checked ? 0.012 + 0.03 * Math.min(running, 2) : 0, t, 0.4);
    drone.filter.frequency.setTargetAtTime(160 + 500 * Math.min(running, 2.5), t, 0.4);
  }
}
function startAudio() {
  if (audio) { audio.resume(); return; }
  const A = window.AudioContext || window.webkitAudioContext; if (!A) return;
  audio = new A();
  const gain = audio.createGain(), filter = audio.createBiquadFilter();
  gain.gain.value = 0; filter.type = 'lowpass'; filter.frequency.value = 200;
  for (const f of [82.4, 123.5, 164.8]) { const o = audio.createOscillator(); o.type = 'sawtooth'; o.frequency.value = f; o.connect(filter); o.start(); }
  filter.connect(gain).connect(audio.destination); drone = { gain, filter };
}
function wait(i) {
  const v = entry.h[i], speed = parseFloat($('speed').value);
  return ($('pace').checked ? 45 + 260 * v : 110) / speed;
}
function next() {
  if (!playing) return;
  if (at >= entry.h.length) { stop(); $('play').textContent = 'Play'; return; }
  timer = setTimeout(() => { show(at); tick(entry.h[at]); at++; draw(); next(); }, wait(at));
}
function stop() { playing = false; clearTimeout(timer); if (drone) drone.gain.gain.setTargetAtTime(0, audio.currentTime, 0.2); }
function reset(to = 0) {
  stop(); $('text').textContent = ''; at = 0; running = 0;
  for (let i = 0; i < to; i++) show(i);
  at = to; $('play').textContent = 'Play'; draw();
  $('about').textContent = entry.about;
  if (!to) $('meter').textContent = `${entry.h.length} pieces · mean ${(entry.h.reduce((a, b) => a + b, 0) / entry.h.length).toFixed(2)} bits`;
}
$('play').onclick = () => {
  if (playing) { stop(); $('play').textContent = 'Play'; return; }
  if (at >= entry.h.length) reset();
  startAudio(); playing = true; $('play').textContent = 'Pause'; next();
};
$('again').onclick = () => reset();
$('which').onchange = e => { entry = ENTRIES[+e.target.value]; reset(); };
$('chart').onclick = e => { const was = playing; reset(Math.floor(e.offsetX / $('chart').clientWidth * entry.h.length)); if (was) $('play').click(); };
window.onresize = draw;
reset();
</script></body></html>
"""


def from_look(path, label):
    r = json.load(open(path, encoding="utf-8"))
    return {"label": label, "about": f"{len(r['trace'])} pieces, stopped by a token limit.",
            "pieces": [t["piece"] for t in r["trace"]], "h": [t["hesitation_bits"] for t in r["trace"]]}


def from_rows(path, prefix, limit):
    out = []
    for line in open(path, encoding="utf-8"):
        if not line.strip():
            continue
        r = json.loads(line)
        if not r.get("pieces") or len(r["pieces"]) != len(r.get("hesitation") or []):
            continue
        what = [str(r[k]) for k in ("arm", "turn", "page", "condition", "source", "strength") if r.get(k) not in (None, "")]
        out.append({"label": f"{prefix} · {' · '.join(what)}"[:90],
                    "about": f"{len(r['pieces'])} pieces; mean hesitation {r.get('hesitation_mean')} bits.",
                    "pieces": r["pieces"], "h": r["hesitation"]})
        if len(out) >= limit:
            break
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--out", required=True)
    p.add_argument("--look", action="append", default=[], help="<result.json>::<label>")
    p.add_argument("--rows", action="append", default=[], help="<file.jsonl>::<label prefix>::<how many>")
    a = p.parse_args()
    entries = []
    for spec in a.look:
        path, label = spec.split("::", 1)
        entries.append(from_look(path, label))
    for spec in a.rows:
        path, prefix, limit = spec.split("::")
        entries += from_rows(path, prefix, int(limit))
    if not entries:
        raise SystemExit("nothing to play: give --look or --rows")
    os.makedirs(a.out, exist_ok=True)
    data = json.dumps(entries, ensure_ascii=False).replace("</", "<\\/")
    with open(os.path.join(a.out, "index.html"), "w", encoding="utf-8") as f:
        f.write(PAGE.replace("__DATA__", data))
    print(f"wrote {os.path.join(a.out, 'index.html')}: {len(entries)} entries, "
          f"{sum(len(e['h']) for e in entries)} pieces; first label: {html.escape(entries[0]['label'])}")


if __name__ == "__main__":
    main()
