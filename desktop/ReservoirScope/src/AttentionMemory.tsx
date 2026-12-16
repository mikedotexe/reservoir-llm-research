import { useState } from 'react';
import { conditions, readComparison, type Arm, type Comparison } from './attentionMemoryRecord';
import './attentionMemory.css';

const alternatives = ['hybrid', 'direct', 'sham'] as const;
const method = {
  hybrid: 'The reservoir compares how attention changed across each entry.',
  direct: 'The raw comparison uses the attention changes directly, without running them through the reservoir.',
  sham: 'The control gives each eligible entry the next candidate’s attention trace, wrapping at the end.',
};

export function TurnComparison({ run }: { run: Comparison }) {
  const [turn, setTurn] = useState(0);
  const [other, setOther] = useState<typeof alternatives[number]>('hybrid');
  const count = run.paths.semantic.length;
  if (!count) return <p role="status">Seed {run.seed} has five starting entries. Load an updated file after the first matched turn.</p>;
  const left = run.paths.semantic[turn], right = run.paths[other][turn];
  function reading(arm: Arm) {
    const entry = run.paths[arm][turn];
    return <article key={arm + turn} aria-label={conditions[arm]}>
      <h3>{conditions[arm]}</h3>
      <h4>Returned entry {entry.selected}</h4>
      <div className="attention-excerpt" dir="auto">{entry.earlier}</div>
      <h4>New entry {entry.query + 1}{!entry.stopped && ' · token limit reached'}</h4>
      <div className="attention-prose" dir="auto">{entry.text}</div>
      <details><summary>Selection evidence and user prompt</summary>
        <p>Entry {entry.query} guided this search. The selected entry scored {entry.score.toFixed(4)}.
          {' '}Meaning alone would select entry {entry.semanticPick} in this history.</p>
        <pre tabIndex={0}>{entry.prompt}</pre>
      </details>
    </article>;
  }
  return <>
    <div className="my-reservoir-actions">
      <label>Compare meaning alone with{' '}
        <select value={other} onChange={event => setOther(event.target.value as typeof other)}>
          {alternatives.map(key => <option key={key} value={key}>{conditions[key]}</option>)}
        </select>
      </label>
      <button disabled={!turn} onClick={() => setTurn(turn - 1)}>Earlier turn</button>
      <strong>Turn {turn + 1} of {count}</strong>
      <button disabled={turn + 1 === count} onClick={() => setTurn(turn + 1)}>Later turn</button>
      <span>Seed {run.seed}{count < run.planned && ' · partial run'}</span>
    </div>
    <p>{method[other]} Its weight is {Number((run.weight * 100).toFixed(2))}%. The writer receives a fixed invitation and one earlier entry. Scores and measurements stay outside the prompt.</p>
    <p role="status">Turn {turn + 1} · {left.earlier === right.earlier ? 'Same returned text' : 'Different returned texts'} · {left.text === right.text ? 'Same new writing' : 'Different new writing'}</p>
    <div className="attention-columns">{reading('semantic')}{reading(other)}</div>
  </>;
}

export default function AttentionMemory() {
  const [run, setRun] = useState<Comparison>();
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  async function load(file: File) {
    setRun(undefined);
    setFailed(false);
    setLoading(true);
    try { setRun(await readComparison(file)); }
    catch { setFailed(true); }
    finally { setLoading(false); }
  }
  return <details className="reservoir-session-tools attention-memory">
    <summary>Attention memory · compare a saved experiment</summary>
    <p>Choose a journal JSON from the attention memory runner. This local reader checks the comparison structure and displays recorded scores. It starts no model and leaves your session untouched.</p>
    <div className="my-reservoir-actions">
      <label>Experiment file · up to 32 MiB{' '}
        <input type="file" accept=".json,application/json" disabled={loading} onChange={event => {
          const file = event.target.files?.[0];
          event.target.value = '';
          if (file) void load(file);
        }}/>
      </label>
      {run && <button onClick={() => setRun(undefined)}>Clear comparison</button>}
    </div>
    {loading && <p role="status">Reading experiment…</p>}
    {failed && <p role="alert">Cannot read this file. Choose an attention memory v1 journal JSON up to 32 MiB.</p>}
    {run && <TurnComparison run={run}/>}
  </details>;
}
