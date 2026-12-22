import { useMemo, useState } from 'react';
import type { SustainedJournal } from './myReservoirTypes';
import { PRECISIONS, replayChoices } from './precisionReplay';

export default function PrecisionPanel({ journals, window, onOpen }: {
  journals: Record<string, SustainedJournal>;
  window: number;
  onOpen: (id: string) => void;
}) {
  const [bits, setBits] = useState<typeof PRECISIONS[number]>(4);
  const [selected, setSelected] = useState('');
  const results = useMemo(() => PRECISIONS.map(precision => {
    const result = replayChoices(Object.values(journals), window, precision);
    const changed = result.trials.filter(t => t.rounded !== t.original);
    return { ...result, precision, changed, same: result.trials.length - changed.length };
  }), [journals, window]);
  const { trials, same, changed, uncontested, unverified, missing } = results.find(r => r.precision === bits)!;
  const sample = trials.find(t => t.turn.entryId === selected) ?? changed[0] ?? trials.at(-1);
  const snippet = (id: string) => {
    const text = journals[id].text.trim().replace(/\s+/g, ' ');
    return text.length > 94 ? text.slice(0, 94) + '…' : text;
  };
  return <section className="precision-panel" aria-label="Memory precision replay">
    <div className="studio-caption">Memory replay · read only</div>
    <h2>How much detail does recall need?</h2>
    <p>Round the effect of each entry on the reservoir and ask it to choose again. The writing and the model weights stay untouched.</p>
    {missing > 0 && <p>{missing} comparisons lack saved effects. Reopened runs retain only the last 256 effects.</p>}
    {!sample ? <p role="status">{unverified > 0
      ? 'The saved evidence doesn’t support a verified comparison yet.'
      : 'The first comparison appears when at least two older entries compete. Recent choices sit out for ' + window + ' turns.'}</p>
    : <>
      <div className="precision-bars" role="group" aria-label="Original choices retained at each precision">
        {results.map(r => <button key={r.precision} type="button" aria-pressed={r.precision === bits}
          onClick={() => { setBits(r.precision); setSelected(''); }}>
          <span>{r.precision} bits</span>
          <span className="precision-track" aria-hidden="true"><span style={{ width: (r.trials.length ? r.same / r.trials.length * 100 : 0) + '%' }}/></span>
          <span>{r.same} / {r.trials.length}</span>
        </button>)}
      </div>
      <p aria-live="polite"><strong>{same} of {trials.length} choices held at {bits} bits.</strong> {changed.length ? 'Select a decision to compare the entries.' : 'Every verified choice held.'}</p>
      <div className="precision-compare">
        <label>Decision
          <select value={sample.turn.entryId} onChange={e => setSelected(e.target.value)}>
            {trials.map(t => <option key={t.turn.entryId} value={t.turn.entryId}>Turn {t.turn.turnId} · {t.original === t.rounded ? 'held' : 'changed'}</option>)}
          </select>
        </label>
        <button type="button" onClick={() => onOpen(sample.turn.entryId)}>Read turn {sample.turn.turnId} ↗</button>
      </div>
      <div className="precision-pair">
        {([['Original', sample.original, sample.score], [bits + ' bits', sample.rounded, sample.roundedScore]] as const)
          .map(([name, entry, score]) => <button key={name} type="button" onClick={() => onOpen(entry.entryId)}>
            <strong>{name} · #{entry.turnId}</strong>
            <span>{snippet(entry.entryId)}</span>
            <small>{score === null ? 'No direction · newest eligible entry' : 'Cosine ' + score.toFixed(4)}</small>
          </button>)}
      </div>
    </>}
    <details>
      <summary>Method · {uncontested} uncontested · {unverified} unverified</summary>
      <p>Each test begins with the saved state and actual history. Only applied entries affect later choices. Exclude the latest entry and recently chosen entries. If that leaves no older candidates, all older entries compete.</p>
      <p>Round each effect vector independently to equally spaced levels between its negative and positive peak, including zero. For example, 4 bits uses 15 levels. Project out the latest effect and choose the most aligned older effect. The more recent entry wins a tie. Without a direction the newest eligible entry wins.</p>
      <p>Only choices reproduced at full precision with the same entry and score within 10⁻¹⁰ count. The ledger holds up to 256 effects. Choosing an entry doesn’t mean its words were sent.</p>
    </details>
  </section>;
}
