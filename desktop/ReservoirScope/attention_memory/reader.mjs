// node attention_memory/reader.mjs INPUT.json OUTPUT.html [--check]
// Standalone export. The optional DOM checks use jsdom, never a model or a service.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { resolve } from 'node:path';

const [, , input, output, check, ...rest] = process.argv;
if (!input || !output || rest.length || (check && check !== '--check')) {
  throw new Error('Usage: node attention_memory/reader.mjs INPUT.json OUTPUT.html [--check]');
}
assert.notEqual(resolve(input), resolve(output), 'Use a separate output file');
const run = JSON.parse(readFileSync(input, 'utf8'), (key, value, context) =>
  key === 'seed' && typeof value === 'number' && !Number.isSafeInteger(value)
    ? context.source : value
);
assert.equal(run.format, 'scope-attention-memory-v1');
const { seed, weight, writer, embedder } = run.config;
assert(Number.isFinite(weight) && weight >= 0 && weight <= 1, 'Invalid attention weight');
const labels = {
  semantic: 'Meaning only',
  hybrid: 'Meaning + reservoir',
  direct: 'Meaning + raw trace',
  sham: 'Meaning + reassigned traces',
};
const names = Object.keys(labels);

// Keep only fields used by the reader. Local paths, full embeddings and token arrays stay out.
function entry(row, index, arm) {
  const { id, text, seed, prompt, trace, selected_id, choice } = row;
  assert.equal(id, index + 1, 'Expected consecutive entry numbers');
  assert.equal(typeof text, 'string');
  assert.equal(typeof prompt, 'string');
  assert(Array.isArray(trace) && trace.length === 8 && trace.every(row =>
    Array.isArray(row) && row.length === 4 && row.every(Number.isFinite)), 'Expected 8 × 4 trace');
  const item = { id, text, seed, prompt, trace };
  if (Array.isArray(row.tokens)) {
    item.length = row.tokens.length;
    item.capped = row.stopped === false;
  }
  if (typeof row.rendered_prompt === 'string') item.rendered = row.rendered_prompt;
  if (!arm) return item;
  const { query_id, candidates } = choice;
  assert.equal(query_id, id - 1, 'Decision must use the preceding entry');
  assert.equal(selected_id, choice[arm + '_id'], 'Wrong choice for this arm');
  const ids = new Set(candidates.map(c => c.id));
  assert.equal(ids.size, candidates.length, 'Duplicate candidate');
  for (const n of ids) assert(Number.isInteger(n) && n > 0 && n < query_id, 'Invalid candidate');
  const picks = names.map(name => choice[name + '_id']);
  assert(picks.every(p => ids.has(p)), 'Unknown selection');
  const scores = candidates.map(({ id, semantic, attention, hybrid, sham, direct, sham_source_id }) => {
    assert([semantic, attention, hybrid, direct, sham].every(Number.isFinite), 'Missing score');
    assert(ids.has(sham_source_id), 'Unknown trace source');
    return { id, semantic, attention, hybrid, sham, direct, sham_source_id };
  });
  return { ...item, selected_id, query_id, picks, scores: scores.sort((a, b) =>
    b[arm] - a[arm] || b.id - a.id) };
}
const warmup = run.warmup.map((r, i) => entry(r, i));
const turns = run.arms.semantic.length;
assert(turns > 0 && warmup.length >= 2, 'Expected a shared opening and at least one turn');
const arms = {};
for (const name of names) {
  assert.equal(run.arms[name].length, turns, 'Expected matching turn counts');
  arms[name] = run.arms[name].map((r, i) => entry(r, warmup.length + i, name));
}
// Keep the semantic path's texts, embeddings and query fixed. After replay
// each recorded component score is independent of the other eligible IDs.
const swaps = [];
for (let i = 1; i < turns; i++) {
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const x = run.arms.semantic[i - 1], y = run.arms.hybrid[i - 1];
  if (x.text !== y.text || !same(x.embedding, y.embedding) || !same(x.trace, y.trace)) continue;
  const base = arms.semantic[i], donor = arms.hybrid[i];
  const other = new Map(donor.scores.map(c => [c.id, c.attention]));
  const pool = base.scores.filter(c => other.has(c.id)).map(c => ({
    id: c.id, original: c.hybrid,
    swapped: (1 - weight) * c.semantic + weight * other.get(c.id)
  }));
  if (pool.some(c => Math.abs(c.original - c.swapped) > 1e-12)) swaps.push({ i, pool });
}
const data = { labels, seed, weight, writer, embedder, warmup, arms, swaps };

function page() {
  'use strict';
  const $ = id => document.getElementById(id);
  const { labels, seed, weight, writer, embedder, warmup, arms, swaps } = JSON.parse($('record').textContent);
  const names = Object.keys(labels);
  const count = arms.semantic.length;
  const history = Object.fromEntries(names.map(name => [name, [...warmup, ...arms[name]]]));
  const sides = [$('left'), $('right')];
  const previous = (arm, item) => history[arm][item.selected_id - 1];
  const node = (tag, text, className) => {
    const e = document.createElement(tag);
    if (text !== undefined) e.textContent = text;
    if (className) e.className = className;
    return e;
  };
  const button = (parent, text, action) => {
    const b = node('button', text);
    b.onclick = action;
    parent.append(b);
    return b;
  };
  $('setup').textContent = [writer, embedder, 'Seed ' + seed,
    +(weight * 100).toFixed(2) + '% attention weight'].join('   ·   ');
  const opening = $('opening');
  opening.querySelector('summary').textContent = 'Read the ' + warmup.length + ' shared starting entries';
  for (const e of warmup) {
    const d = node('details');
    d.append(node('summary', 'Entry ' + e.id + ' · exact user prompt'), node('pre', e.prompt));
    opening.append(d, node('p', e.text, 'passage'));
    if (e.capped) opening.append(node('p', e.length + ' tokens · capped', 'note'));
  }
  for (const select of sides) {
    for (const name of names) select.add(new Option(labels[name], name));
  }

  const max = [...warmup, ...Object.values(arms).flat()].reduce((m, e) =>
    Math.max(m, ...e.trace.flat().map(Math.abs)), 0);
  function trace(item) {
    const table = node('table', undefined, 'trace');
    table.append(node('caption', 'Entry ' + item.id + ' · attention to the opening token pairs'));
    const row = table.insertRow();
    for (const label of ['Tokens', 1, 2, 3, 4, 5, 6, 7, 8]) row.append(node('th', label));
    for (let i = 0; i < 4; i++) {
      const tr = table.insertRow();
      tr.append(node('th', (2 * i + 1) + '–' + (2 * i + 2)));
      for (const frame of item.trace) {
        const x = frame[i], cell = tr.insertCell();
        cell.textContent = x === 0 ? '·' : (x > 0 ? '+' : '−') + (Math.abs(x) * 100).toFixed(2);
        cell.title = String(x * 100) + ' percentage points';
        const rgb = x >= 0 ? '60,174,242' : '252,173,82';
        cell.style.backgroundColor = 'rgba(' + rgb + ',' + (max ? 0.56 * Math.abs(x) / max : 0) + ')';
      }
    }
    return table;
  }

  function evidence(panel, arm, item) {
    const entries = history[arm];
    const query = entries[item.query_id - 1];
    const summary = panel.querySelector('.decision');
    summary.textContent = 'How entry ' + query.id + ' selected entry ' + item.selected_id;
    const box = panel.querySelector('.scores');
    box.replaceChildren(node('h4', 'Query · entry ' + query.id), node('p', query.text, 'passage'), trace(query));
    box.append(node('p', 'Columns 1–8 follow the writing over time. Blue shows more attention to a token pair than predicted, amber less. Values are percentage points.', 'note'));
    box.append(node('h4', 'Winners in this history'),
      node('p', item.picks.map((id, i) => labels[names[i]] + ' → ' + id).join('   ·   ')));
    const table = node('table', undefined, 'ranking');
    table.append(node('caption', 'Choose an eligible entry to inspect its text and trace.'));
    const row = table.insertRow();
    for (const title of ['Entry', 'Meaning', 'Trace', 'Hybrid', 'Direct', 'Sham', 'From']) row.append(node('th', title));
    const preview = node('div');
    function inspect(id) {
      const e = entries[id - 1];
      preview.replaceChildren(node('h4', 'Candidate · entry ' + id), node('p', e.text, 'passage'), trace(e));
      for (const b of table.querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.textContent === String(id)));
    }
    for (const c of item.scores) {
      const tr = table.insertRow();
      if (c.id === item.selected_id) tr.className = 'winner';
      button(tr.insertCell(), c.id, () => inspect(c.id));
      for (const key of ['semantic', 'attention', 'hybrid', 'direct', 'sham']) {
        const cell = tr.insertCell();
        cell.textContent = c[key].toFixed(3);
        cell.title = String(c[key]);
        if (key === arm) cell.className = 'active';
      }
      tr.insertCell().textContent = c.sham_source_id;
    }
    inspect(item.selected_id);
    const scroller = node('div', undefined, 'scroll');
    scroller.append(table);
    box.append(scroller, node('p', 'Sorted by the active rule. Trace is reservoir similarity. From identifies the donor entry for the sham score. Hover for full precision.', 'note'), preview);
  }

  let index;
  const panels = Array.from(document.querySelectorAll('.panel'));
  function draw(next) {
    index = next;
    const [a, b] = sides.map(s => s.value);
    const rows = [arms[a][index], arms[b][index]];
    const memories = [previous(a, rows[0]), previous(b, rows[1])];
    const match = (x, y) => x === y ? 'Same' : 'Different';
    $('turn').textContent = 'Entry ' + rows[0].id;
    $('status').textContent = [match(memories[0].text, memories[1].text) + ' memory text',
      match(rows[0].text, rows[1].text) + ' writing',
      rows[0].seed === rows[1].seed ? 'Seed ' + rows[0].seed : 'Different seeds'].join('   ·   ');
    $('prev').disabled = !index;
    $('next').disabled = index === count - 1;
    for (const [i, b] of Array.from($('steps').children).entries()) {
      if (index === i) b.setAttribute('aria-current', 'step');
      else b.removeAttribute('aria-current');
    }
    panels.forEach((panel, i) => {
      const r = rows[i], arm = sides[i].value;
      panel.querySelector('.path').textContent = labels[arm];
      panel.querySelector('.returned').textContent = 'Returned · entry ' + r.selected_id;
      panel.querySelector('blockquote').textContent = memories[i].text;
      panel.querySelector('.written').textContent = r.text;
      panel.querySelector('.length').textContent = r.length ?
        r.length + ' tokens' + (r.capped ? ' · reached the writing limit' : '') : '';
      panel.querySelector('pre').textContent = r.prompt;
      panel.querySelector('.rendered').hidden = !r.rendered;
      panel.querySelector('.rendered pre').textContent = r.rendered ?? '';
      evidence(panel, arm, r);
    });
    try { window.history.replaceState(null, '', '#' + rows[0].id + '/' + a + '/' + b); } catch {}
  }

  function compare(next) {
    const [a, b] = sides.map(s => s.value);
    $('steps').replaceChildren();
    const changes = [];
    let different = 0;
    arms[a].forEach((r, i) => {
      const other = arms[b][i];
      const changed = previous(a, r).text !== previous(b, other).text;
      if (changed) changes.push(i);
      if (r.text !== other.text) different++;
      const step = button($('steps'), r.id, () => draw(i));
      if (changed) step.className = 'changed';
      const hint = 'Entry ' + r.id + (changed ? ', different memories' : ', same memory');
      step.setAttribute('aria-label', hint);
      step.title = hint;
    });
    $('total').textContent = 'Different memory text on ' + changes.length + '/' + count +
      ' turns · different writing on ' + different + '/' + count;
    const changedWithin = arms.hybrid.filter(r => r.picks[0] !== r.selected_id).length;
    $('within').textContent = 'When scored on the hybrid path’s own history, adding the reservoir changed the winner on ' +
      changedWithin + '/' + count + ' turns.';
    $('jump').disabled = !changes.length;
    $('jump').onclick = () => draw(changes[0]);
    draw(next >= 0 && next < count ? next : changes[0] ?? 0);
  }
  if (swaps.length) {
    $('swap').hidden = false;
    for (const {i, pool} of swaps) {
      const target = node('div');
      $('swap').append(target);
      target.append(node('h4','Before entry ' + arms.semantic[i].id + ' · same latest writing and trace'));
      const controls = node('div', undefined, 'flex');
      const result = node('p');
      result.setAttribute('aria-live','polite');
      const memory = node('blockquote');
      const choose = id => {
        const score = c => c.id === id ? c.swapped : c.original;
        const top = [...pool].sort((a,b) => score(b) - score(a) || b.id - a.id);
        const winner = top[0];
        result.textContent = 'Return entry ' + winner.id + ' · score ' + score(winner).toFixed(4) +
          (top[1] ? ' · runner-up ' + top[1].id + ' at ' + score(top[1]).toFixed(4) : '');
        memory.textContent = history.semantic[winner.id - 1].text;
        for (const control of controls.children) control.setAttribute('aria-pressed',String(+control.dataset.id === id));
      };
      for (const id of [0,...pool.filter(c => Math.abs(c.original - c.swapped) > 1e-12).map(c => c.id).sort((a,b)=>a-b)]) {
        const b = button(controls,id ? 'Swap trace ' + id : 'Original traces',() => choose(id));
        b.dataset.id = id;
      }
      target.append(controls,result,memory);
      choose(0);
    }
  }
  for (const [i, side] of sides.entries()) side.onchange = () => {
    if (sides[1 - i].value === side.value) sides[1 - i].value = side.dataset.was;
    for (const s of sides) s.dataset.was = s.value;
    compare(index);
  };
  $('prev').onclick = () => draw(index - 1);
  $('next').onclick = () => draw(index + 1);
  function open() {
    const [id, a, b] = location.hash.slice(1).split('/');
    const valid = names.includes(a) && names.includes(b) && a !== b;
    sides[0].value = valid ? a : 'semantic';
    sides[1].value = valid ? b : 'hybrid';
    for (const s of sides) s.dataset.was = s.value;
    compare(Number.isInteger(+id) ? Number(id) - warmup.length - 1 : -1);
  }
  window.addEventListener('hashchange', open);
  open();
}

const shell = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Which entry came back? · Reservoir Scope</title>
<style>
:root{color-scheme:light dark;--bg:#f6f8fa;--ink:#142c43;--muted:#48647c;--paper:#fff;--line:#ccd9e4;--accent:#095f9c;--soft:#eaf4fc;--warm:#97551a;font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:var(--ink);background:var(--bg)}
@media(prefers-color-scheme:dark){:root{--bg:#0e1824;--ink:#e3edf7;--muted:#a5bfd6;--paper:#142536;--line:#304c63;--accent:#86cafa;--soft:#1b354e;--warm:#f4bc76}}
*{box-sizing:border-box}body{max-width:1200px;margin:auto;padding:32px clamp(14px,4vw,48px);overflow-wrap:anywhere}
p,h1,h2,h3,h4,blockquote,pre{margin:0}header{display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;align-items:baseline;font-size:.82rem;color:var(--muted)}
small,h4{font-size:.75rem;letter-spacing:.1em;font-weight:680;text-transform:uppercase;color:var(--accent)}
h1{font:normal clamp(2rem,5vw,3.5rem)/1.1 Georgia,serif;letter-spacing:-.03em;margin:.45em 0 .15em}
h2{font-size:1.5rem;letter-spacing:-.025em}h3{font-size:1.08rem}h4{margin:15px 0 6px}
main{margin:24px 0 14px;padding-top:18px;border-top:1px solid var(--line)}
.note,footer,.scores{color:var(--muted);font-size:.86rem}details{margin-top:14px}summary{color:var(--accent);font-weight:600;cursor:pointer;font-size:.89rem}
details[open]>summary{margin-bottom:9px}.guide p+p{margin-top:6px}.guide{max-width:80ch}
button,select{font:inherit;cursor:pointer;color:var(--ink);background:var(--paper);border:1px solid var(--line);border-radius:5px;min-height:35px;padding:5px 10px}
button:disabled{opacity:.45;cursor:default}button:hover:enabled,select:hover{border-color:var(--accent)}:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
.flex{display:flex;flex-wrap:wrap;align-items:center;gap:9px;justify-content:space-between}
nav label{display:flex;align-items:center;gap:10px;font-size:.87rem;color:var(--muted)}
#steps{display:flex;gap:5px;flex-wrap:wrap;margin:10px 0}
#steps button{min-width:37px;position:relative;font-variant-numeric:tabular-nums}
#steps .changed::after{content:"";position:absolute;bottom:2px;left:calc(50% - 2px);border:2px solid currentColor;border-radius:100%}
#steps [aria-current]{background:var(--accent);color:var(--paper);border-color:var(--accent)}
#jump{font-size:.82rem;padding:0 8px;min-height:30px}#current{margin:22px 0 12px}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;align-items:start}
.panel{padding:clamp(14px,2vw,24px);background:var(--paper);border:1px solid var(--line);border-radius:8px}
.panel h3{padding-bottom:12px;border-bottom:1px solid var(--line)}
blockquote,.passage,.written,pre{white-space:pre-wrap;unicode-bidi:plaintext}
blockquote,.passage{font-size:.97rem;line-height:1.6;color:var(--ink)}
blockquote{padding:10px 14px;background:var(--soft);border-left:3px solid var(--accent)}
.written{font:1.32rem/1.55 Georgia,serif;margin-bottom:20px}
pre{font: .84rem/1.65 ui-monospace,monospace;background:var(--bg);padding:13px;border-radius:4px;max-height:23rem;overflow:auto}
.panel details{padding-top:12px;border-top:1px solid var(--line)}
.scroll{overflow:auto;max-height:21rem}
table{border-collapse:collapse;width:100%;margin:10px 0;font-size:.78rem;color:var(--ink);font-variant-numeric:tabular-nums;white-space:nowrap}
caption{text-align:left;white-space:normal;line-height:1.6;color:var(--muted);margin:6px 0}
th,td{text-align:right;padding:5px 4px;border-bottom:1px solid var(--line)}
th{font-size:.75rem}td button{font-size:.8rem;padding:2px 9px;min-height:28px}
button[aria-pressed=true]{background:var(--ink);color:var(--paper)}
.active{color:var(--accent);font-weight:650}.winner{background:var(--soft)}
.trace{table-layout:fixed;font-size:clamp(.58rem,1.05vw,.76rem)}
.trace th,.trace td{padding:5px 0;text-align:center}
.trace th:first-child{width:44px}
#swap{margin:20px 0;padding:16px;border-left:3px solid var(--accent);background:var(--paper)}
#swap .flex{margin:12px 0}
#swap blockquote{margin:8px 0 0}
@media(max-width:880px){.grid{grid-template-columns:1fr}.trace{font-size:clamp(.58rem,2.5vw,.8rem)}}
@media(max-width:480px){.trace{font-size:.64rem}nav label,nav select{width:100%}.trace th:first-child{width:39px}}
</style>
</head>
<body>
<header><small>Reservoir Scope · Attention memory</small><span id="setup"></span></header>
<h1>Which entry came back?</h1>
<p>One earlier passage enters the writer’s prompt. Follow what changes when attention helps select it.</p>
<details class="guide"><summary>How to read the experiment</summary>
<p><b>Meaning only</b> compares the latest entry with older ones by embedding similarity. <b>Meaning + reservoir</b> adds the similarity of their reservoir states across eight windows.</p>
<p><b>Meaning + raw trace</b> blends in the same measurements directly. <b>Meaning + reassigned traces</b> shifts the trace assignment among eligible memories as a control.</p>
<p>Each trace describes how later tokens attended to four pairs of opening tokens in the same entry. At each position the comparison uses the most likely token after exactly the same preceding text. We subtract its attention shares from the sampled token’s shares, then average across each window. Shares are relative to the opening eight tokens.</p>
<p>When two paths share a prompt and a seed, they reuse the same generated entry. The scores stay outside the writing prompt. The measurement concerns attention weights and cannot establish subjective surprise.</p>
</details>
<details class="guide" id="opening"><summary>Shared entries</summary></details>
<section id="swap" class="guide" hidden>
<h3>Change just one earlier trace</h3>
<p>When the same writing reappears on two paths, we can hold its query fixed. Here the reservoir rule scores the meaning-only history, using only entries eligible on both paths. Replace one older trace with its counterpart from the hybrid path. Text and embeddings stay fixed. This exploratory replay makes no new writing.</p>
</section>
<main>
<nav class="flex" aria-label="Compare paths">
<label>Left <select id="left"></select></label>
<label>Right <select id="right"></select></label>
<button id="jump">First different memory</button>
</nav>
<div id="steps" role="group" aria-label="Entry number"></div>
<p class="note"><strong id="total"></strong> · Dots mark different memories.</p>
<p class="note">The counts compare exact text. After the paths split, the same entry number can refer to different passages.</p>
<p class="note" id="within"></p>
<div class="flex" id="current">
<div><h2 id="turn"></h2><p class="note" id="status" aria-live="polite"></p></div>
<div><button id="prev">← Previous</button> <button id="next">Next →</button></div>
</div>
<div class="grid">` + `
<article class="panel">
<h3 class="path"></h3>
<h4 class="returned"></h4>
<blockquote></blockquote>
<h4>New writing</h4>
<p class="written"></p>
<p class="length note"></p>
<details><summary>Exact user prompt</summary><pre></pre>
<details class="rendered"><summary>Including chat template</summary><pre></pre></details></details>
<details><summary class="decision"></summary><div class="scores"></div></details>
</article>`.repeat(2) + `</div>
</main>
<footer>This offline page contains the writing and prompts for one experiment. Each path develops its own history. Counts describe this run only.</footer>
<noscript>Enable JavaScript to compare the saved passages.</noscript>
<script type="application/json" id="record">` + JSON.stringify(data).replaceAll('<', '\\u003c') +
  '</script><script>(' + page.toString() + ')()</script></body></html>\n';

if (check) {
  const { JSDOM, VirtualConsole } = createRequire(import.meta.url)('jsdom');
  const errors = [];
  const virtualConsole = new VirtualConsole();
  virtualConsole.on('jsdomError', err => errors.push(err));
  const { window } = new JSDOM(shell, { runScripts: 'dangerously', virtualConsole,
    url: 'file:///reader.html#' + (warmup.length + 1) + '/semantic/hybrid' });
  const doc = window.document;
  const $ = id => doc.getElementById(id);
  assert.equal(doc.querySelectorAll('script').length, 2);
  assert.equal($('steps').children.length, turns);
  assert.equal($('swap').hidden, !swaps.length);
  for (const [i, group] of [...$('swap').querySelectorAll('.flex')].entries()) {
    for (const control of group.children) {
      control.click();
      assert.equal(control.getAttribute('aria-pressed'),'true');
      const score = c => c.id === +control.dataset.id ? c.swapped : c.original;
      const best = [...swaps[i].pool].sort((a,b) => score(b)-score(a) || b.id-a.id)[0];
      const history = [...warmup,...arms.semantic];
      assert.equal(group.parentElement.querySelector('blockquote').textContent, history[best.id-1].text);
    }
  }
  for (const [i, arm] of names.entries()) {
    const side = $(i % 2 ? 'right' : 'left');
    const panel = doc.querySelectorAll('.panel')[i % 2];
    side.value = arm;
    side.dispatchEvent(new window.Event('change'));
    const history = [...warmup, ...arms[arm]];
    for (const [t, r] of arms[arm].entries()) {
      $('steps').children[t].click();
      assert.equal(panel.querySelector('.written').textContent, r.text);
      assert.equal(panel.querySelector('pre').textContent, r.prompt);
      assert.equal(panel.querySelector('blockquote').textContent, history[r.selected_id - 1].text);
      assert.equal(panel.querySelectorAll('.trace td').length, 64);
      assert.equal(panel.querySelectorAll('.ranking button').length, r.scores.length);
      const candidate = panel.querySelector('.ranking tr:last-child button');
      candidate.click();
      assert.equal(panel.querySelector('.scores div:last-child .passage').textContent,
        history[+candidate.textContent - 1].text);
    }
  }
  assert.equal($('next').disabled, true);
  if (turns > 1) {
    $('prev').click();
    assert.equal($('turn').textContent, 'Entry ' + (warmup.length + turns - 1));
  }
  assert.deepEqual(errors, []);
  window.close();
  console.log('Verified ' + turns + ' turns across ' + names.length + ' paths.');
}
writeFileSync(output, shell, { mode: 0o600 });
console.log('Wrote ' + output);
