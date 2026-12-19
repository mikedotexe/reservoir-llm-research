import { Fragment, useEffect, useId, useMemo, useRef, useState } from 'react';
import { errorText } from './api';
import { myReservoirApi } from './myReservoirApi';
import { MARKER_KEYS, MARKER_LABELS, progressionSummary } from './progressionMarkers';
import { ProgressionLoader, type ProgressionRow } from './progressionLoader';
import { effectiveMemoryForm, type BeneathTurnSummary, type MyReservoirApi, type SustainedConfig, type SustainedJournal, type SustainedSummary } from './myReservoirTypes';
import { openTimeSummary } from './openTime';
import { topPushSources } from './sixReservoirsMath';
import './openTime.css';

/** What came back on a turn, in a reader's words. `turnOf` maps an entry to the turn that wrote it. */
export function returnedText(row: ProgressionRow, turnOf: (entryId: string) => number | null): string {
  const r = row.returned;
  if (!r.firstEntryId) return 'nothing yet';
  const turn = (id: string) => { const t = turnOf(id); return t === null ? 'an earlier turn' : `turn ${t}`; };
  const what = r.secondEntryId ? `${turn(r.firstEntryId)} recalled, then ${turn(r.secondEntryId)}`
    : r.recalled ? `${turn(r.firstEntryId)} recalled` : turn(r.firstEntryId);
  const loss = r.words && r.wordsLeftOut !== null ? ` · ${r.wordsLeftOut} of ${r.words} words missing` : ' · whole';
  return what + loss;
}
/** The reservoir at a turn: its recorded fill, and its choice when it recalled. */
export function reservoirText(row: ProgressionRow): string {
  const parts: string[] = [];
  if (row.fillPercent !== null) parts.push(`fill ${row.fillPercent.toFixed(1)}%`);
  if (row.returned.recalled && row.returned.candidates !== null) parts.push(`chose among ${row.returned.candidates}${row.returned.score !== null ? ` · cosine ${row.returned.score.toFixed(2)}` : ''}`);
  return parts.join(' · ') || '—';
}
/** Compact two-line brief for the Progression table's "What had come back" column. */
export function returnedBrief(
  row: ProgressionRow,
  turnOf: (entryId: string) => number | null,
): { primary: string; sub?: string } {
  const r = row.returned;
  if (!r.firstEntryId) return { primary: '—' };
  const turn = (id: string) => {
    const t = turnOf(id);
    return t === null ? 'earlier' : `#${t}`;
  };
  const primary = r.secondEntryId
    ? `${turn(r.firstEntryId)} recalled, ${turn(r.secondEntryId)}`
    : r.recalled
      ? `${turn(r.firstEntryId)} recalled`
      : turn(r.firstEntryId);
  const sub = r.words && r.wordsLeftOut !== null
    ? `${r.wordsLeftOut}/${r.words} missing`
    : 'whole';
  return { primary, sub };
}
/** Compact two-line brief for the Progression table's "Reservoir" column. */
export function reservoirBrief(row: ProgressionRow): { primary: string; sub?: string } {
  if (row.fillPercent === null && !(row.returned.recalled && row.returned.candidates !== null)) {
    return { primary: '—' };
  }
  const primary = row.fillPercent !== null ? `fill ${row.fillPercent.toFixed(1)}%` : '—';
  const sub = row.returned.recalled && row.returned.candidates !== null
    ? `1/${row.returned.candidates}${row.returned.score !== null ? ` · cos ${row.returned.score.toFixed(2)}` : ''}`
    : undefined;
  return { primary, sub };
}
/** What the six reservoirs added beneath the words on this turn, and which older turns made it up. */
export function beneathText(entry?: BeneathTurnSummary | null): string {
  if (!entry) return '—';
  if (!entry.applied && entry.strength <= 0) return 'no push yet';
  const pct = `${(entry.strength * 100).toFixed(1)}%`;
  const madeOf = topPushSources(entry.sources, 3).map(item => `turn ${item.turn} (${item.sharePct}%)`).join(', ');
  if (!entry.applied) return `recorded ${pct} (unapplied)${madeOf ? ` · ${madeOf}` : ''}`;
  return `push ${pct}${madeOf ? ` · ${madeOf}` : ''}`;
}
/**
 * The run read as a sequence (0.55.0): one row per saved entry, with five markers of its
 * wording, a line to read it by, and what had come back to the writer on that turn.
 * Markers are counted from the saved text in the app; no model is asked anything.
 */
export function ProgressionTable({ rows, config, selectedEntryId, onSelect, beneathByTurn }: { rows: ProgressionRow[]; config: SustainedConfig; selectedEntryId?: string | null; onSelect?: (entryId: string, ordinal: number | null, row?: ProgressionRow) => void; beneathByTurn?: Record<number, BeneathTurnSummary> }) {
  const summary = useMemo(() => progressionSummary(rows), [rows]);
  const turns = useMemo(() => new Map(rows.map(row => [row.entryId, row.turnId])), [rows]);
  const form = effectiveMemoryForm(config), after = form.kind === 'whole' ? null : form.afterTurns ?? 0;
  const lossBegins = after === null ? null : rows.find(row => row.turnId > after && row.returned.firstEntryId)?.entryId ?? null;
  const settings = openTimeSummary(config);
  const showBeneath = !!beneathByTurn && Object.keys(beneathByTurn).length > 0;
  return <>
    {settings && <p className="my-reservoir-small open-time-progression-settings">{settings.invitation} · each turn brings back {settings.returns} · {settings.lossAfterTurn === null ? 'whole throughout' : `${settings.loss} after turn ${settings.lossAfterTurn}`}{settings.readings && ' · the reservoir’s readings follow the note'}</p>}
    <ul className="open-time-progression-key">{MARKER_KEYS.map(key => <li key={key} title={MARKER_LABELS[key].long}>
      <span className="open-time-mark" data-on="true" data-kind={key}/>{MARKER_LABELS[key].short}: {summary[key].count} of {rows.length}{summary[key].firstTurn !== null && ` · first at turn ${summary[key].firstTurn}`}
    </li>)}</ul>
    <div className="table-scroll"><table>
      <thead><tr><th scope="col">Turn</th><th scope="col">Markers</th><th scope="col">A line to read it by</th><th scope="col">What had come back</th><th scope="col" title="Recorded at the entry’s writing step. None of it is sent to the model.">Reservoir</th>{showBeneath && <th scope="col" title="Six oscillating reservoirs blending older entries inside the model; never shown on the page.">Beneath</th>}</tr></thead>
      <tbody>{rows.map(row => {
        const lookupTurn = (id: string) => turns.get(id) ?? null;
        const ret = returnedBrief(row, lookupTurn);
        const res = reservoirBrief(row);
        return <Fragment key={row.entryId}>
        {row.entryId === lossBegins && <tr className="open-time-loss-row"><td colSpan={showBeneath ? 6 : 5}>from turn {row.turnId} on, words go missing from what comes back</td></tr>}
        <tr data-loss-begins={row.entryId === lossBegins || undefined} data-selected={row.entryId === selectedEntryId || undefined}>
        <td>{row.turnId}{row.customNote && <span className="open-time-note-tag" title={`Your note: ${row.customNote}`}> · note</span>}</td>
        <td className="open-time-marks">{MARKER_KEYS.map(key => <span key={key} className="open-time-mark" data-kind={key} data-on={row.markers[key]} title={`${MARKER_LABELS[key].short}: ${row.markers[key] ? 'yes' : 'no'}`} role="img" aria-label={`${MARKER_LABELS[key].short}: ${row.markers[key] ? 'yes' : 'no'}`}/>)}</td>
        <td className="open-time-line-cell">{onSelect ? <button type="button" onClick={() => onSelect(row.entryId, row.ordinal, row)} title="Open this entry in the journal">{row.line || '(no text)'}</button> : row.line || '(no text)'}</td>
        <td className="open-time-note" title={returnedText(row, lookupTurn)}>
          <span className="open-time-brief-main">{ret.primary}</span>
          {ret.sub && <span className="open-time-brief-sub">{ret.sub}</span>}
        </td>
        <td className="open-time-note" title={reservoirText(row)}>
          <span className="open-time-brief-main">{res.primary}</span>
          {res.sub && <span className="open-time-brief-sub">{res.sub}</span>}
        </td>
        {showBeneath && <td className="open-time-note">{beneathText(beneathByTurn?.[row.turnId])}</td>}
      </tr></Fragment>;
      })}</tbody>
    </table></div>
    <p className="my-reservoir-small open-time-progression-disclaimer">The marks count wording and nothing more, and a mark’s absence is not a finding. The reservoir column is recorded beside each entry and never sent to the model.</p>
    <details className="open-time-legend"><summary>What each mark and the reservoir column mean</summary><p className="my-reservoir-small">The markers count wording: a question about what to do, a question put to no one, the “I” or the self taken as a word, “I feel” and its kin, and an entry that ends by asking the reader. They are the research probe’s rules, applied to the saved text. They say nothing about what lies behind the words, and a marker’s absence is not a finding. The reservoir column is what was recorded at the entry’s writing step: its sensory fill, and when it recalled an entry, how many it chose among and the cosine between the chosen entry’s recorded effect and its state (under the state-residual rule, its state with the last entry’s push taken out). None of that is sent to the model.</p></details>
  </>;
}
export function useProgressionRows(summary: SustainedSummary | null, enabled: boolean, api: Pick<MyReservoirApi, 'journals' | 'journal'> = myReservoirApi) {
  const loader = useRef<ProgressionLoader | null>(null);
  if (!loader.current) loader.current = new ProgressionLoader(api);
  const [rows, setRows] = useState<ProgressionRow[]>([]), [journals, setJournals] = useState<Record<string, SustainedJournal>>({}), [error, setError] = useState(''), [progress, setProgress] = useState('');
  const identity = summary ? `${summary.sessionId}:${summary.generation}` : '';
  useEffect(() => { setRows([]); setJournals({}); setError(''); setProgress(''); }, [identity]);
  useEffect(() => {
    if (!summary || !enabled || summary.journalCount === 0) return;
    let live = true;
    loader.current!.load(summary, (done, total) => { if (live) setProgress(`Reading entry ${done} of ${total}…`); })
      .then(next => { if (live && next) { setRows(next); setJournals(loader.current!.journalMap()); setError(''); setProgress(''); } })
      .catch(failure => { if (live) { setError(errorText(failure)); setProgress(''); } });
    return () => { live = false; loader.current!.cancel(); };
  }, [identity, enabled, summary?.journalCount]);
  return { rows, journals, error, progress };
}
export default function Progression({ summary, selectedEntryId, onSelect, api = myReservoirApi, shared, beneathByTurn }: { summary: SustainedSummary; selectedEntryId?: string | null; onSelect?: (entryId: string, ordinal: number | null, row?: ProgressionRow) => void; api?: Pick<MyReservoirApi, 'journals' | 'journal'>; shared?: { rows: ProgressionRow[]; journals?: Record<string, SustainedJournal>; error: string; progress: string }; beneathByTurn?: Record<number, BeneathTurnSummary> }) {
  const own = useProgressionRows(summary, !shared, api);
  const { rows, error, progress } = shared ?? own;
  const label = useId();
  // 0.55.1: the run read as a sequence is what the screen is for, so it is not folded away.
  return <section className="open-time-progression" aria-labelledby={label}>
    <h2 id={label}>Progression{rows.length !== summary.journalCount && <> <small>{rows.length} of {summary.journalCount} entries read</small></>}</h2>
    {error && <p role="alert" className="my-reservoir-error">{error}</p>}
    {progress && <p className="my-reservoir-small" role="status">{progress}</p>}
    {rows.length > 0 ? <ProgressionTable rows={rows} config={summary.config} selectedEntryId={selectedEntryId} onSelect={onSelect} beneathByTurn={beneathByTurn}/>
      : <p className="my-reservoir-small">{summary.journalCount ? 'Reading the saved entries…' : 'The first entry appears here once it is saved.'}</p>}
  </section>;
}
