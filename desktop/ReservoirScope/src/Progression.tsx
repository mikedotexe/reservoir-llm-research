import { Fragment, useEffect, useId, useMemo, useRef, useState } from 'react';
import { errorText } from './api';
import { myReservoirApi } from './myReservoirApi';
import { MARKER_KEYS, MARKER_LABELS, progressionSummary } from './progressionMarkers';
import { continuousWriter, ProgressionLoader, type ProgressionRow } from './progressionLoader';
import { isContinuousPrompt, RESERVOIR_LED, effectiveMemoryForm, type BeneathTurnSummary, type MyReservoirApi, type SustainedConfig, type SustainedJournal, type SustainedSummary } from './myReservoirTypes';
import { openTimeSummary } from './openTime';
import { topPushSources } from './sixReservoirsMath';
import './openTime.css';

/** This describes the app request. A saved choice need not supply any words. */
function priorText(row: ProgressionRow, turnOf: (entryId: string) => number | null, compact: boolean) {
  const r = row.returned;
  const turn = (id: string) => {
    const t = turnOf(id);
    return t === null ? 'earlier entry' : compact ? `#${t}` : `turn ${t}`;
  };
  if (!r.firstEntryId) {
    if (r.selectedOnly) return { primary: 'No excerpt sent', sub: `${turn(r.selectedOnly)} selected` };
    return { primary: row.turnId === 1 ? 'Opening' : 'No excerpt sent' };
  }
  const primary = r.secondEntryId ? `${turn(r.firstEntryId)} + ${turn(r.secondEntryId)}` : turn(r.firstEntryId);
  const sub = r.excerpt ?? (r.words !== null && r.wordsLeftOut !== null
    ? compact ? `${r.wordsLeftOut}/${r.words} omitted` : `${r.wordsLeftOut} of ${r.words} words omitted`
    : 'whole');
  return { primary, sub };
}
export function returnedText(row: ProgressionRow, turnOf: (entryId: string) => number | null): string {
  const { primary, sub } = priorText(row, turnOf, false);
  return [primary, sub].filter(Boolean).join(' · ');
}
export function returnedBrief(row: ProgressionRow, turnOf: (entryId: string) => number | null) {
  return priorText(row, turnOf, true);
}
/** The reservoir's choice is evidence even when the request omitted that choice. */
export function reservoirText(row: ProgressionRow): string {
  const parts: string[] = [];
  if (row.fillPercent !== null) parts.push(`fill ${row.fillPercent.toFixed(1)}%`);
  if ((row.returned.recalled || row.returned.selectedOnly) && row.returned.candidates !== null) parts.push(`chose among ${row.returned.candidates}${row.returned.score !== null ? ` · cosine ${row.returned.score.toFixed(2)}` : ''}`);
  return parts.join(' · ') || '—';
}
/** Compact two-line brief for the Progression table's "Reservoir" column. */
export function reservoirBrief(row: ProgressionRow): { primary: string; sub?: string } {
  const primary = row.fillPercent !== null ? `fill ${row.fillPercent.toFixed(1)}%` : '—';
  const sub = (row.returned.recalled || row.returned.selectedOnly) && row.returned.candidates !== null
    ? `1/${row.returned.candidates}${row.returned.score !== null ? ` · cos ${row.returned.score.toFixed(2)}` : ''}`
    : undefined;
  return { primary, sub };
}
/** What the six reservoirs or 3-D Spatial Hippocampus added beneath the words on this turn. */
export function beneathText(entry?: BeneathTurnSummary | null): string {
  if (!entry) return '—';
  const parts: string[] = [];
  if (entry.intervention === 'output') parts.push('output crystal');
  else if (entry.intervention === 'layers') {
    parts.push(entry.layer_strength === undefined ? 'layer push' : `peak layer push ${(entry.layer_strength * 100).toFixed(1)}%`);
  } else if (entry.intervention === 'none') parts.push('no crystal or layer adjustment recorded');
  else parts.push(entry.strength > 0 ? `nominal ${(entry.strength * 100).toFixed(1)}% · mode unknown` : 'mode unknown');
  const sources = topPushSources(entry.sources, 3).map(item => `writer turn ${item.turn} (${item.sharePct}%)`);
  if (sources.length) parts.push(sources.join(', '));
  if (entry.bragg?.active && entry.bragg.top_turn !== null) parts.push(`Bragg → writer turn ${entry.bragg.top_turn} (${entry.bragg.resonance.toFixed(2)})`);
  const recon = entry.geometry?.last_reconsolidation;
  if (recon?.reconsolidated === true) parts.push(`Re-brightened writer turn ${recon.breath}`);
  const rest = entry.geometry?.last_rest;
  if (rest?.rested) parts.push(`rested ${rest.rest_ticks}t`);
  const act = entry.action?.kind;
  if (act && !['disabled', 'implicit_none', 'none'].includes(act)) parts.push(`ACT ${act.toUpperCase()}`);
  return parts.join(' · ');
}
/**
 * The run read as a sequence (0.55.0): one row per saved entry, with five markers of its
 * wording, a line to read it by, and prior text present in the app request.
 * Markers are counted from the saved text in the app; no model is asked anything.
 */
export function ProgressionTable({ rows, config, selectedEntryId, onSelect, beneathByTurn }: { rows: ProgressionRow[]; config: SustainedConfig; selectedEntryId?: string | null; onSelect?: (entryId: string, ordinal: number | null, row?: ProgressionRow) => void; beneathByTurn?: Record<number, BeneathTurnSummary> }) {
  const summary = useMemo(() => progressionSummary(rows), [rows]);
  const turns = useMemo(() => new Map(rows.map(row => [row.entryId, row.turnId])), [rows]);
  const form = effectiveMemoryForm(config);
  const lossBegins = rows.find(row => (row.returned.wordsLeftOut ?? 0) > 0)?.entryId;
  const settings = openTimeSummary(config);
  const plainReading = isContinuousPrompt(config.promptVersion);
  const showBeneath = !!beneathByTurn && Object.keys(beneathByTurn).length > 0;
  const continuous = Object.values(beneathByTurn ?? {}).some(continuousWriter);
  return <>
    {settings && <p className="my-reservoir-small open-time-progression-settings">
      {settings.invitation} · {form.kind === 'none'
        ? `No prior text in requests${form.afterTurns ? ` after turn ${form.afterTurns}` : ''}`
        : `Request setting · ${settings.returns} · ${settings.lossAfterTurn === null ? 'whole' : `${settings.loss} after turn ${settings.lossAfterTurn}`}`}
      {settings.readings && ' · the reservoir’s readings follow the note'}
    </p>}
    {continuous && <p className="my-reservoir-small">The continuous writer keeps its own context. It skips automatic entry text in the app’s requests.</p>}
    {!plainReading && <ul className="open-time-progression-key">{MARKER_KEYS.map(key => <li key={key} title={MARKER_LABELS[key].long}>
      <span className="open-time-mark" data-on="true" data-kind={key}/>{MARKER_LABELS[key].short}: {summary[key].count} of {rows.length}{summary[key].firstTurn !== null && ` · first at turn ${summary[key].firstTurn}`}
    </li>)}</ul>}
    <div className="table-scroll"><table>
      <thead><tr><th scope="col">Turn</th>{!plainReading && <th scope="col">Markers</th>}<th scope="col">{plainReading ? 'Opening words' : 'A line to read it by'}</th><th scope="col">Prior text in request</th><th scope="col" title="Fill and entry selection at the writing step.">Reservoir</th>{showBeneath && <th scope="col" title="Matched writer records. Source numbers refer to writer turns.">Beneath</th>}</tr></thead>
      <tbody>{rows.map(row => {
        const lookupTurn = (id: string) => turns.get(id) ?? null;
        const ret = returnedBrief(row, lookupTurn);
        const res = reservoirBrief(row);
        return <Fragment key={row.entryId}>
        {row.entryId === lossBegins && <tr className="open-time-loss-row"><td colSpan={showBeneath ? 6 : 5}>First recorded omission of words · turn {row.turnId}</td></tr>}
        <tr
          data-loss-begins={row.entryId === lossBegins || undefined}
          data-selected={row.entryId === selectedEntryId || undefined}
          onClick={onSelect ? event => {
            if ((event.target as HTMLElement | null)?.closest('button, a, summary')) return;
            onSelect(row.entryId, row.ordinal, row);
          } : undefined}
        >
        <td>{row.turnId}{row.customNote && <span className="open-time-note-tag" title={`Your note: ${row.customNote}`}> · note</span>}</td>
        {!plainReading && <td className="open-time-marks">{MARKER_KEYS.map(key => <span key={key} className="open-time-mark" data-kind={key} data-on={row.markers[key]} title={`${MARKER_LABELS[key].short}: ${row.markers[key] ? 'yes' : 'no'}`} role="img" aria-label={`${MARKER_LABELS[key].short}: ${row.markers[key] ? 'yes' : 'no'}`}/>)}</td>}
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
    {!plainReading && <><p className="my-reservoir-small open-time-progression-disclaimer">The marks count wording. The request column shows what Scope included, and “selected” identifies a choice kept out of the prompt.</p>
    <details className="open-time-legend"><summary>What each mark and the reservoir column mean</summary><p className="my-reservoir-small">The markers flag questions about what to do, questions put to no one, mentions of the “I” or the self as a word, “I feel” and its variants, and entries ending with a question for the reader. They say nothing about what lies behind the words. The reservoir column records sensory fill. For an older choice it also shows the candidate count and the cosine between the entry’s recorded effect and the current state. The state-residual rule removes the latest entry’s effect first. A saved request alone cannot establish which tokens reached the model.</p></details></>}
  </>;
}
export function useProgressionRows(summary: SustainedSummary | null, enabled: boolean, api: Pick<MyReservoirApi, 'journals' | 'journal'> = myReservoirApi) {
  const loader = useRef<ProgressionLoader | null>(null);
  if (!loader.current) loader.current = new ProgressionLoader(api);
  const [rows, setRows] = useState<ProgressionRow[]>([]), [journals, setJournals] = useState<Record<string, SustainedJournal>>({}), [error, setError] = useState(''), [progress, setProgress] = useState('');
  const identity = summary ? `${summary.sessionId}:${summary.generation}` : '';
  const [loadedIdentity, setLoadedIdentity] = useState(identity);
  useEffect(() => { setLoadedIdentity(identity); setRows([]); setJournals({}); setError(''); setProgress(''); }, [identity]);
  useEffect(() => {
    if (!summary || !enabled || summary.journalCount === 0) return;
    let live = true;
    loader.current!.load(summary, (done, total) => { if (live) setProgress(`Reading entry ${done} of ${total}…`); })
      .then(next => { if (live && next) { setRows(next); setJournals(loader.current!.journalMap()); setError(''); setProgress(''); } })
      .catch(failure => { if (live) { setError(errorText(failure)); setProgress(''); } });
    return () => { live = false; loader.current!.cancel(); };
  }, [identity, enabled, summary?.journalCount, summary?.pendingApplication?.entryId]);
  if (identity !== loadedIdentity || !summary?.journalCount) return { rows: [], journals: {}, error: '', progress: '' };
  return { rows, journals, error, progress };
}
export default function Progression({ summary, selectedEntryId, onSelect, api = myReservoirApi, shared, beneathByTurn }: { summary: SustainedSummary; selectedEntryId?: string | null; onSelect?: (entryId: string, ordinal: number | null, row?: ProgressionRow) => void; api?: Pick<MyReservoirApi, 'journals' | 'journal'>; shared?: { rows: ProgressionRow[]; journals?: Record<string, SustainedJournal>; error: string; progress: string }; beneathByTurn?: Record<number, BeneathTurnSummary> }) {
  const own = useProgressionRows(summary, !shared, api);
  const quiet = summary.config.promptVersion === RESERVOIR_LED ? summary.quietWindowTurns : undefined;
  const { rows, error, progress } = shared ?? own;
  const label = useId();
  // 0.55.1: the run read as a sequence is what the screen is for, so it is not folded away.
  return <section className="open-time-progression" aria-labelledby={label}>
    <h2 id={label}>Progression{rows.length !== summary.journalCount && <> <small>{rows.length} of {summary.journalCount} entries read</small></>}</h2>
    {error && <p role="alert" className="my-reservoir-error">{error}</p>}
    {progress && <p className="my-reservoir-small" role="status">{progress}</p>}
    {!!quiet?.length && <details className="writer-memory">
      <summary>{quiet.length === 1 ? '1 quiet window' : quiet.length + ' quiet windows'} without a model call</summary>
      <p>The reservoir did not trigger a reply on {quiet.length === 1 ? 'turn' : 'turns'} {quiet.join(', ')}. Scope saved no entry.</p>
    </details>}
    {!!summary.emptyStopTurns?.length && <details className="writer-memory">
      <summary>{summary.emptyStopTurns.length === 1 ? '1 turn' : summary.emptyStopTurns.length + ' turns'} ended before the first token</summary>
      <p>The writer sampled a stop before producing text. Scope saved no entry for {summary.emptyStopTurns.length === 1 ? 'turn' : 'turns'} {summary.emptyStopTurns.join(', ')}.</p>
    </details>}
    {rows.length > 0 ? <ProgressionTable rows={rows} config={summary.config} selectedEntryId={selectedEntryId} onSelect={onSelect} beneathByTurn={beneathByTurn}/>
      : <p className="my-reservoir-small">{summary.journalCount ? 'Reading the saved entries…' : summary.emptyStopTurns?.length || quiet?.length ? 'No written entries.' : 'The first entry appears here once it is saved.'}</p>}
  </section>;
}
