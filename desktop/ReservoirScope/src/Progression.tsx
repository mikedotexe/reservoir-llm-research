import { useEffect, useMemo, useRef, useState } from 'react';
import { errorText } from './api';
import { myReservoirApi } from './myReservoirApi';
import { MARKER_KEYS, MARKER_LABELS, progressionSummary } from './progressionMarkers';
import { ProgressionLoader, type ProgressionRow } from './progressionLoader';
import { effectiveMemoryForm, type MyReservoirApi, type SustainedConfig, type SustainedSummary } from './myReservoirTypes';
import { openTimeSummary } from './openTime';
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
/**
 * The run read as a sequence (0.55.0): one row per saved entry, with five markers of its
 * wording, a line to read it by, and what had come back to the writer on that turn.
 * Markers are counted from the saved text in the app; no model is asked anything.
 */
export function ProgressionTable({ rows, config, selectedEntryId, onSelect }: { rows: ProgressionRow[]; config: SustainedConfig; selectedEntryId?: string | null; onSelect?: (entryId: string) => void }) {
  const summary = useMemo(() => progressionSummary(rows), [rows]);
  const turns = useMemo(() => new Map(rows.map(row => [row.entryId, row.turnId])), [rows]);
  const form = effectiveMemoryForm(config), after = form.kind === 'whole' ? null : form.afterTurns ?? 0;
  const lossBegins = after === null ? null : rows.find(row => row.turnId > after && row.returned.firstEntryId)?.entryId ?? null;
  const settings = openTimeSummary(config);
  return <>
    {settings && <p className="my-reservoir-small">{settings.invitation} · each turn brings back {settings.returns} · {settings.lossAfterTurn === null ? 'whole throughout' : `${settings.loss} after turn ${settings.lossAfterTurn}`}</p>}
    <ul className="open-time-progression-key">{MARKER_KEYS.map(key => <li key={key} title={MARKER_LABELS[key].long}>
      <span className="open-time-mark" data-on="true" data-kind={key}/>{MARKER_LABELS[key].short}: {summary[key].count} of {rows.length}{summary[key].firstTurn !== null && ` · first at turn ${summary[key].firstTurn}`}
    </li>)}</ul>
    <div className="table-scroll"><table>
      <thead><tr><th scope="col">Turn</th><th scope="col">Markers</th><th scope="col">A line to read it by</th><th scope="col">What had come back</th></tr></thead>
      <tbody>{rows.map(row => <tr key={row.entryId} data-loss-begins={row.entryId === lossBegins || undefined} data-selected={row.entryId === selectedEntryId || undefined}>
        <td>{row.turnId}{row.entryId === lossBegins && <div className="open-time-note">words start going missing</div>}</td>
        <td className="open-time-marks">{MARKER_KEYS.map(key => <span key={key} className="open-time-mark" data-kind={key} data-on={row.markers[key]} title={`${MARKER_LABELS[key].short}: ${row.markers[key] ? 'yes' : 'no'}`} role="img" aria-label={`${MARKER_LABELS[key].short}: ${row.markers[key] ? 'yes' : 'no'}`}/>)}</td>
        <td>{onSelect ? <button type="button" onClick={() => onSelect(row.entryId)} title="Open this entry in the journal">{row.line || '(no text)'}</button> : row.line || '(no text)'}</td>
        <td className="open-time-note">{returnedText(row, id => turns.get(id) ?? null)}</td>
      </tr>)}</tbody>
    </table></div>
    <p className="my-reservoir-small">The markers count wording: a question about what to do, a question put to no one, the “I” or the self taken as a word, “I feel” and its kin, and an entry that ends by asking the reader. They are the research probe’s rules, applied to the saved text. They say nothing about what lies behind the words, and a marker’s absence is not a finding.</p>
  </>;
}
export default function Progression({ summary, selectedEntryId, onSelect, api = myReservoirApi }: { summary: SustainedSummary; selectedEntryId?: string | null; onSelect?: (entryId: string) => void; api?: Pick<MyReservoirApi, 'journals' | 'journal'> }) {
  const loader = useRef<ProgressionLoader | null>(null);
  if (!loader.current) loader.current = new ProgressionLoader(api);
  const [rows, setRows] = useState<ProgressionRow[]>([]), [open, setOpen] = useState(true), [error, setError] = useState(''), [progress, setProgress] = useState('');
  const identity = `${summary.sessionId}:${summary.generation}`;
  useEffect(() => { setRows([]); setError(''); }, [identity]);
  useEffect(() => {
    if (!open || summary.journalCount === 0) return;
    let live = true;
    loader.current!.load(summary, (done, total) => { if (live) setProgress(`Reading entry ${done} of ${total}…`); })
      .then(next => { if (live && next) { setRows(next); setError(''); setProgress(''); } })
      .catch(failure => { if (live) { setError(errorText(failure)); setProgress(''); } });
    return () => { live = false; loader.current!.cancel(); };
  }, [identity, summary.journalCount, open]);
  return <details className="open-time-progression" open={open} onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>Progression · {rows.length} of {summary.journalCount} entries read</summary>
    {error && <p role="alert" className="my-reservoir-error">{error}</p>}
    {progress && <p className="my-reservoir-small" role="status">{progress}</p>}
    {rows.length > 0 ? <ProgressionTable rows={rows} config={summary.config} selectedEntryId={selectedEntryId} onSelect={onSelect}/>
      : <p className="my-reservoir-small">{summary.journalCount ? 'Reading the saved entries…' : 'The first entry appears here once it is saved.'}</p>}
  </details>;
}
