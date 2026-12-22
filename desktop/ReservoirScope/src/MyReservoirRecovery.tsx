import { useEffect, useId, useState } from 'react';
import ProviderPromptEvidence from './ProviderPromptEvidence';
import type { MyReservoirController, MyReservoirState } from './myReservoirController';
import type { SustainedBundleReport, SustainedRecoveryEntry } from './myReservoirTypes';

export function SustainedVerification({ report }: { report: SustainedBundleReport }) {
  return <section><dl className="my-reservoir-data"><dt>Format</dt><dd>{report.format}</dd><dt>Verified step / journals</dt><dd>{report.step} / {report.journalCount}</dd><dt>Committed segments</dt><dd>{report.segmentCount}</dd><dt>Bundle bytes</dt><dd>{report.sizeBytes}</dd></dl><details><summary>File checksums</summary><dl className="my-reservoir-data"><dt>Manifest SHA-256</dt><dd className="my-reservoir-hash">{report.manifestSha256}</dd><dt>Checkpoint SHA-256</dt><dd className="my-reservoir-hash">{report.checkpointSha256}</dd></dl><p className="my-reservoir-small">These checksums identify the saved manifest and checkpoint files.</p></details><p>{report.verification}</p>{report.diagnostics.length > 0 && <ul>{report.diagnostics.map((text, index) => <li key={index}>{text}</li>)}</ul>}</section>;
}
/** A session id made by this app carries its creation time (`sustained-<epoch ms>-<n>`); any other id gives null. */
export function savedRunTime(sessionId: string): Date | null {
  const match = /^sustained-(\d{13})-\d{1,6}$/.exec(sessionId); if (!match) return null;
  const date = new Date(Number(match[1])); return Number.isNaN(date.getTime()) ? null : date;
}
const SAVED_PHASE: Record<string, string> = { ready: 'not started', paused: 'paused', stopped: 'stopped', budgetReached: 'reached its limit', scheduleComplete: 'schedule complete', interrupted: 'interrupted', storageBlocked: 'storage needs attention', attemptBlocked: 'writing needs attention', embeddingBlocked: 'encoding needs attention' };
/** One saved run in a reader's words: how much it holds and how it was left. */
export function savedRunLine(entry: SustainedRecoveryEntry): string {
  const count = entry.journalCount ?? 0, phase = entry.phase === null ? 'unreadable' : SAVED_PHASE[entry.phase] ?? `left ${entry.phase}`;
  return `${count === 0 ? 'no entries yet' : count === 1 ? '1 entry' : `${count} entries`} · ${phase}`;
}
export function formatSavedRunDate(date: Date): string {
  const month = date.getMonth() + 1;
  const day = date.getDate();
  const year = date.getFullYear();
  const h24 = date.getHours();
  const hour = h24 % 12 || 12;
  const minute = String(date.getMinutes()).padStart(2, '0');
  const ampm = h24 >= 12 ? 'pm' : 'am';
  return `${month}/${day}/${year} at ${hour}:${minute} ${ampm}`;
}
export function friendlyRunName(sessionId: string): string {
  const time = savedRunTime(sessionId);
  if (time) return formatSavedRunDate(time);
  const hexRun = /^run-([0-9a-f]{6})[0-9a-f]{10,}$/i.exec(sessionId);
  return hexRun ? `Run · ${hexRun[1]}` : sessionId;
}
const savedRunName = (entry: SustainedRecoveryEntry) => friendlyRunName(entry.sessionId);
const SAVED_RUNS_SHOWN = 3;
/**
 * 0.55.1: the saved runs on this computer, listed as soon as the first screen opens
 * (reading the list starts no work and no model request). Open verifies a run's saved
 * history and restores it held. Inspecting or exporting without restoring stays under
 * "Saved sessions and recovery". Nothing is drawn when there is nothing saved.
 */
export function SavedRuns({ state, controller }: { state: MyReservoirState; controller: MyReservoirController }) {
  const [all, setAll] = useState(false), label = useId(), catalog = state.recovery;
  useEffect(() => { const now = controller.snapshot(); if (!now.recovery && !now.recoveryBusy && !now.recoveryError) void controller.recovery(); }, [controller]);
  const readable = catalog?.entries.filter(entry => entry.generation !== null) ?? [], unreadable = (catalog?.entries.length ?? 0) - readable.length;
  if (!catalog || !catalog.entries.length) return state.recoveryError ? <section className="saved-runs" aria-labelledby={label}><h2 id={label}>Your saved runs</h2><p role="alert" className="my-reservoir-error">{state.recoveryError}</p><div className="my-reservoir-actions"><button disabled={state.recoveryBusy} onClick={() => void controller.recovery()}>Look again</button></div></section> : null;
  const shown = all ? readable : readable.slice(0, SAVED_RUNS_SHOWN);
  return <section className="saved-runs" aria-labelledby={label}>
    <h2 id={label}>Your saved runs <small>{readable.length} on this computer{catalog.complete ? '' : ' shown; more may exist'}</small></h2>
    <ul>{shown.map(entry => <li key={entry.sessionId}>
      <div><strong>{savedRunName(entry)}</strong><span>{savedRunLine(entry)}</span></div>
      <button disabled={state.recoveryBusy || !!state.busy} onClick={() => void controller.open(entry.sessionId)}>Open</button>
    </li>)}</ul>
    {state.recoveryError && <p role="alert" className="my-reservoir-error">{state.recoveryError}</p>}
    <p className="my-reservoir-small">{state.recoveryBusy ? 'Checking the saved history…' : 'Open checks a run’s saved history, then restores it paused. Nothing is sent to a model until you press Resume.'}{unreadable > 0 && ` ${unreadable} more could not be read; see Saved sessions and recovery below.`}{' '}
      {readable.length > SAVED_RUNS_SHOWN && <button type="button" className="text-button" aria-expanded={all} onClick={() => setAll(!all)}>{all ? `Show the latest ${SAVED_RUNS_SHOWN}` : `Show all ${readable.length}`}</button>}</p>
  </section>;
}
export default function MyReservoirRecovery({ state, controller }: { state: MyReservoirState; controller: MyReservoirController }) {
  const [page, setPage] = useState(0), catalog = state.recovery, recovered = state.recovered;
  const current = state.summary, sameOwner = current && recovered && current.sessionId === recovered.manifest.sessionId && current.generation === recovered.manifest.generation;
  const offset = Math.min(page * 20, Math.max(0, Math.ceil((catalog?.entries.length ?? 0) / 20) - 1) * 20), entries = catalog?.entries.slice(offset, offset + 20) ?? [];
  return <details className="my-reservoir-recovery"><summary>Saved sessions and recovery</summary><p>Find a saved session, then verify its history before restoring it. Opening this panel starts no work or model request.</p><p>An inspected export copies only the saved snapshot. Unsaved numerical steps and writing are excluded.</p><div className="my-reservoir-actions"><button disabled={state.recoveryBusy} onClick={() => { setPage(0); void controller.recovery(); }}>{state.recoveryBusy ? 'Finding saved sessions…' : 'Find saved sessions'}</button>{current && <button disabled={state.recoveryBusy || !!state.busy} onClick={() => void controller.inspect(current.sessionId)}>Inspect current saved history</button>}</div>
    {state.recoveryError && <p role="alert" className="my-reservoir-error">{state.recoveryError}</p>}{state.recoveryMessage && <p role="status" className="my-reservoir-message">{state.recoveryMessage}</p>}
    {catalog && <><p>{catalog.entries.length} saved sessions{catalog.complete ? ' found.' : ' shown · list truncated; more sessions may exist.'} Listed sessions are not yet verified. Choose Verify and inspect to check the saved history.</p><ul>{entries.map(entry => <li key={entry.sessionId}><div><strong>{entry.sessionId}</strong><p>{entry.phase ?? 'Phase unavailable'} · observed step {entry.step ?? 'unknown'} · saved through step {entry.durableStep ?? 'unknown'} · {entry.journalCount ?? 'unknown'} journals</p>{entry.diagnostic && <p>{entry.diagnostic}</p>}</div><button disabled={state.recoveryBusy} onClick={() => void controller.inspect(entry.sessionId)}>Verify and inspect</button></li>)}</ul><div className="my-reservoir-actions"><button disabled={offset === 0} onClick={() => setPage(value => Math.max(0, value - 1))}>Previous entries</button><span className="my-reservoir-small">{catalog.entries.length ? `${offset + 1}–${offset + entries.length}` : 'No retained entries'}</span><button disabled={offset + 20 >= catalog.entries.length} onClick={() => setPage(value => value + 1)}>Next entries</button></div></>}
    {recovered && <article className="my-reservoir-journal-detail"><h3>Inspected session · {recovered.manifest.sessionId}</h3><p>Generation {recovered.manifest.generation} · revision {recovered.manifest.revision} · retained phase {recovered.manifest.phase}. This phase is historical metadata, not current execution status.</p>{sameOwner && current.step > recovered.report.step && <p>This inspected bundle ends at step {recovered.report.step}; the current live step is {current.step}. Later numerical steps and writing are not included in this snapshot.</p>}<SustainedVerification report={recovered.report}/><div className="my-reservoir-actions"><button disabled={state.recoveryBusy || !!state.busy} onClick={() => void controller.restore()}>{recovered.manifest.phase === 'scheduleComplete' ? 'Restore for reading' : 'Restore paused'}</button><button disabled={state.recoveryBusy || !!state.busy} onClick={() => void controller.exportRecovery()}>Export inspected bundle…</button></div><p>{recovered.manifest.phase === 'scheduleComplete' ? 'This completed schedule stays complete when restored. Its saved answers and evidence remain available to read and export; restoring does not restart the schedule or send new model requests.' : 'Restoring keeps the session paused. Review any waiting feedback or interrupted writing before choosing Resume; no request is sent automatically.'}</p>{recovered.receivedResponses && <details><summary>Retained responses</summary><p>{recovered.receivedResponses.entries.length} of {recovered.receivedResponses.total} received responses shown{recovered.receivedResponses.truncated ? ' · newest responses only' : ''}. A received response is separate from a saved or applied journal.</p>{recovered.receivedResponses.entries.map(response => <section key={response.attemptId}><h4>Attempt {response.attemptId} · step {response.observedStep}</h4><p>Provider completeness: {String(response.complete)} · stop reason: {response.stopReason ?? 'Not retained'}{response.stopReasonTruncated ? ' (truncated preview; full value retained in bundle)' : ''} · output tokens: {response.tokenCount ?? 'Not retained'}</p><ProviderPromptEvidence value={response.providerPromptEvaluation} contextTokens={recovered.manifest.config.language.contextTokens}/>{response.responseText !== undefined && <details><summary>Received response text{response.responseTextTruncated ? ' · truncated preview' : ''}</summary><pre tabIndex={0} role="region" aria-label={`Received response for attempt ${response.attemptId}`}>{response.responseText}</pre>{response.responseTextTruncated && <p>The full response remains in the verified bundle.</p>}</details>}</section>)}</details>}<details><summary>Checkpoint details</summary><p>These saved checkpoint details are read-only. The export includes the original file and its checksum.</p><pre>{JSON.stringify(recovered.checkpoint, null, 2)}</pre></details></article>}
  </details>;
}
