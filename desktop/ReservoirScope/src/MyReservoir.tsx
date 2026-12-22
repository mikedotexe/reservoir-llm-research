import MyReservoirSonar from './MyReservoirSonar';
import MyReservoirCheckIns from './MyReservoirCheckIns';
import MyReservoirActions from './MyReservoirActions';
import { validAuthoredActionConfig } from './authoredActions';
import { checkInConfigurationError } from './checkInSchedule';
import MyReservoirLimits from './MyReservoirLimits';
import { sessionLimits } from './sustainedLimits';
import { useEffect, useId, useMemo, useRef, useState, useSyncExternalStore, type CSSProperties } from 'react';
import MyReservoirConfig from './MyReservoirConfig';
import MyReservoirVisuals from './MyReservoirVisuals';
import MyReservoirJournals, { type JournalHighlight } from './MyReservoirJournals';
import MyReservoirRecovery, { friendlyRunName, SavedRuns, savedRunLine, SustainedVerification } from './MyReservoirRecovery';
import { readBeneathWriterStatus } from './myReservoirApi';
import { myReservoirController, type MyReservoirController, type MyReservoirState } from './myReservoirController';
import { DEFAULT_SUSTAINED_CONFIG, RESERVOIR_LED, isOpeningOnlyPrompt, isContinuousPrompt, effectivePromptVersion, embeddingConfigurationError, isOpenTimePrompt, validBeneath, validDifferenceControls, validFieldControls, validMemoryForm, validMemoryPolicy, validMemoryRecentExclusion, validOpenTimeReadings, validWritingLimits, effectiveMemoryForm, effectiveMemoryPolicy, effectiveMemoryRecentExclusion, type BeneathWriterStatus, type SustainedConfig, type SustainedSummary } from './myReservoirTypes';
import { matchBeneathTurns } from './beneathMatch';
import { isMetalEndpoint } from './studioSetup';
import PrecisionPanel from './PrecisionPanel';
import OpenTimeSetup from './OpenTimeSetup';
import { isOpeningOnlyNote, openTimeChoicesOf, openTimePromptsOfConfig, openTimeSummary, RESERVOIR_LED_NOTE } from './openTime';
import Progression, { useProgressionRows } from './Progression';
import type { ProgressionRow } from './progressionLoader';
import EntriesStreamPane, { type EntryJumpRequest } from './EntriesStreamPane';
import WriterMemory from './WriterMemory';
import SixReservoirsPanel, { type SixReservoirsData } from './SixReservoirsPanel';
import { DEFAULT_CAMERA } from './types';
import { formatSessionDuration } from './sessionDuration';
import ActivationExperiment from './ActivationExperiment';
import AttentionMemory from './AttentionMemory';
import UiIcon from './UiIcon';
import './myReservoir.css';

const phase = (value: string) => ({ ready: 'Ready · not started', running: 'Running', awaitingLanguage: 'Waiting for writing', waitingForEmbedding: 'Encoding completed writing', embeddingBlocked: 'Encoding needs attention', savingJournal: 'Saving journal', paused: 'Paused', stopped: 'Stopped', budgetReached: 'Run limit reached', scheduleComplete: 'Scheduled conversations complete', storageBlocked: 'Storage needs attention', attemptBlocked: 'Writing needs attention', interrupted: 'Interrupted · review needed' })[value] ?? value;
const bytes = (value: number) => `${(value / 1048576).toFixed(2)} MiB`;
const attentionPhases = new Set(['storageBlocked', 'attemptBlocked', 'embeddingBlocked', 'interrupted', 'budgetReached']);
const settledLimit = (s: SustainedSummary) => ['budgetReached', 'scheduleComplete'].includes(s.phase)
  && !s.pendingLanguage && !s.pendingEmbedding && !s.pendingSave && !s.pendingApplication
  && !s.canRetrySave && !s.canRetryProvider && !s.canRetryEmbedding && !s.canSkipFeedback
  && !s.canPause && s.step === s.durableStep;
const phaseNeedsAttention = (s: SustainedSummary) => attentionPhases.has(s.phase) && !settledLimit(s);
/**
 * 0.55.1: a run with nothing left to write: stopped, settled at a limit, or held with no
 * step or time left (a finished run opened again from the saved runs). Export and
 * setting up another run are offered in the open at that point.
 */
export const runEnded = (s: SustainedSummary) => {
  if (s.phase === 'stopped' || settledLimit(s)) return true;
  const limits = sessionLimits(s), spent = s.step >= limits.maximumSteps || s.elapsedSeconds >= limits.maximumDurationSeconds;
  return s.phase === 'paused' && spent && !s.pendingLanguage && !s.pendingEmbedding && !s.pendingSave && !s.pendingApplication && !s.canPause;
};
/**
 * Creates and starts a run from the first-screen card. A finished run that is not yet
 * stopped is closed first (it stays among the saved runs); a run that can still write is
 * left alone and nothing is created.
 */
export async function startFromCard(controller: MyReservoirController, next: SustainedConfig, stopActive = false): Promise<boolean> {
  const current = controller.snapshot().summary;
  if (current && current.phase !== 'stopped') {
    const canStopFirst = stopActive ? current.canStop : runEnded(current);
    if (!(canStopFirst && await controller.action('stop'))) return false;
  }
  if (!await controller.create(next)) return false;
  return controller.action('start');
}
const unsavedSteps = (step: number, durableStep: number) => step > durableStep ? (step === durableStep + 1 ? `step ${step}` : `steps ${durableStep + 1}–${step}`) : null;
export function MyReservoirBoundary({ state, controller }: { state: MyReservoirState; controller: MyReservoirController }) {
  const s = state.summary; if (!s) return null;
  const pending = s.pendingLanguage, embedding = s.pendingEmbedding;
  const needsAttention = phaseNeedsAttention(s) || s.canRetrySave || s.canRetryProvider || s.canRetryEmbedding || pending?.state === 'blocked' || !!embedding && embedding.state !== 'requesting' && !s.canPause || !!s.pendingApplication && !s.canPause;
  const hasActiveFailure = (attentionPhases.has(s.phase) && s.phase !== 'budgetReached') || s.canRetrySave || s.canRetryProvider || pending?.state === 'blocked' || embedding?.state === 'blocked';
  const currentFailure = embedding?.reason ?? s.diagnostics[s.diagnostics.length - 1];
  const hasBoundary = !!pending || !!embedding || !!s.pendingSave || !!s.pendingApplication || s.canRetrySave || s.canRetryProvider || s.canRetryEmbedding || s.canSkipFeedback;
  return <details className={`my-reservoir-boundary${needsAttention ? ' needs-attention' : ''}`} open={needsAttention}>
    <summary>{s.config.actionMode ? 'Writing, feedback and actions' : 'Writing and feedback'}{needsAttention ? ' · review needed' : ''}</summary>
    {hasBoundary && <h3>{s.pendingSave ? 'Journal save pending' : embedding ? embedding.state === 'requesting' ? 'Encoding completed writing' : 'Completed writing awaiting encoding' : pending?.state === 'blocked' ? 'Writing needs attention' : pending?.state === 'prepared' ? 'Ready to write' : pending ? s.config.language.backend === 'scripted' ? 'Preparing example writing' : 'Local model writing' : s.pendingApplication ? 'Saved feedback waiting' : s.canRetryProvider || s.canSkipFeedback ? 'Writing needs attention' : 'Storage needs attention'}</h3>}
    {hasActiveFailure && currentFailure && <p role="alert" className="my-reservoir-error">{currentFailure}</p>}
    {!hasBoundary && <p>{needsAttention ? 'The session is not advancing. Review its status and saved history before continuing.' : 'No writing needs attention. Saved entries are below.'}</p>}
    {pending && <><p>Observed step {pending.observedStep}. The numerical clock is held; you can keep reading and inspecting.</p><p>{pending.state === 'blocked' ? 'No network request is active. This opportunity has no accepted journal or feedback; it is not automatically retried.' : s.config.language.backend === 'scripted' ? 'This scripted opportunity makes no model request. Pause holds the clock after the current boundary.' : 'Pause requests a held boundary; an already dispatched request may still finish. Stop cancels outstanding work and retains its outcome.'}</p><details><summary>Request details</summary><dl className="my-reservoir-data"><dt>Turn / attempt</dt><dd>{pending.turnId} / {pending.attemptId}</dd><dt>Operation</dt><dd>{pending.operationId}</dd><dt>Configured source</dt><dd>{s.config.language.backend === 'scripted' ? 'Deterministic script · no model request' : `${pending.endpoint} / ${pending.model}`}</dd></dl></details></>}
    {embedding && <section aria-label="Writing retained for encoding"><p>Writing from step {embedding.observedStep}, attempt {embedding.attemptId}, is complete and retained for encoding. It has not become a saved journal or entered numerical feedback.{s.config.actionMode && ' Its action has not been applied.'}</p><p>{embedding.state === 'requesting' ? 'The local embedding request is active. The numerical clock is held while this same response is encoded.' : 'No encoding request is active. Retry encoding uses this exact response without generating new writing.'}</p><details><summary>Retained completed response</summary><pre tabIndex={0} role="region" aria-label="Retained completed response">{embedding.responseText}</pre></details>{s.canSkipFeedback && <p>Skipping keeps the received response in saved history, but excludes it from journal feedback and later prose memory.{s.config.actionMode && ' Its action will remain unapplied.'}</p>}</section>}
    {s.pendingSave && <><p>Writing at step {s.pendingSave.observedStep} is waiting for save confirmation. The save and readback must succeed before its text can enter feedback.</p><details><summary>Pending save details</summary><p className="my-reservoir-hash">{s.pendingSave.entryId}</p></details></>}
    {s.canRetrySave && <button disabled={!!state.busy} onClick={() => void controller.action('retrySave')}>Retry save</button>}
    {s.pendingApplication && <><p>Writing from step {s.pendingApplication.observedStep} is saved and prepared for step {s.pendingApplication.intendedStep}. Pausing preserves it; it has not yet been recorded as applied. Explicitly skipping keeps the text readable and excludes it from feedback and automatic memory.{s.config.actionMode && ' Its action will also remain unapplied.'}</p><details><summary>Saved journal details</summary><p className="my-reservoir-hash">{s.pendingApplication.entryId}</p></details></>}
    {s.canRetryProvider && <><p>A retry is a new writing attempt with a new identity. The earlier failure remains retained.</p><button disabled={!!state.busy} onClick={() => void controller.action('retryProvider')}>Retry as a new attempt</button></>}
    {s.canRetryEmbedding && <button disabled={!!state.busy || embedding?.state === 'requesting'} onClick={() => void controller.action('retryEmbedding')}>Retry encoding</button>}
    {s.canSkipFeedback && <button disabled={!!state.busy} onClick={() => void controller.action('skipFeedback')}>{s.pendingApplication ? 'Skip this saved feedback' : embedding ? 'Skip this retained response' : 'Skip this writing attempt'}</button>}
  </details>;
}
export function MyReservoirStatus({ state, glance = false }: { state: MyReservoirState; glance?: boolean }) {
  const s = state.summary; if (!s) return null;
  const fill = state.frame?.fillPercent;
  const fillAvailable = typeof fill === 'number' && Number.isFinite(fill) && fill >= 0 && fill <= 100;
  if (glance) {
    const modelLabel = s.config.language.backend === 'scripted' ? 'Example writer' : (s.config.language.model || 'Local model');
    return (
      <section className={`my-reservoir-status my-reservoir-status--glance${phaseNeedsAttention(s) ? ' needs-attention' : ''}`} aria-label="Current reservoir session">
        <div className="my-reservoir-status-main">
          <div className="my-reservoir-glance-title">
            <strong>{runEnded(s) ? 'Finished' : phase(s.phase)}</strong>
            <span className="my-reservoir-glance-sub">{modelLabel}</span>
          </div>
          <dl className="my-reservoir-glance-metrics">
            <div className="my-reservoir-current-fill">
              <dt>Sensory fill</dt>
              <dd>{fillAvailable ? `${fill.toFixed(1)}%` : '—'}</dd>
            </div>
            <div>
              <dt>Step</dt>
              <dd>{s.step}</dd>
            </div>
          </dl>
        </div>
        <details className="my-reservoir-status-details">
          <summary>Limits &amp; clocks · {formatSessionDuration(s.elapsedSeconds)}</summary>
          <dl>
            <div><dt>Numerical step</dt><dd>{s.step} / {sessionLimits(s).maximumSteps}</dd></div>
            <div><dt>Saved through step</dt><dd>{s.durableStep}</dd></div>
            <div><dt>Elapsed / limit</dt><dd>{formatSessionDuration(s.elapsedSeconds)} / {formatSessionDuration(sessionLimits(s).maximumDurationSeconds)}</dd></div>
            <div><dt>Attempts / limit</dt><dd>{s.turnCount} / {sessionLimits(s).maximumTurns}</dd></div>
            <div><dt>Storage / budget</dt><dd>{bytes(s.usedBytes)} / {bytes(s.config.storageBudgetBytes)}</dd></div>
          </dl>
        </details>
      </section>
    );
  }
  return <section className={`my-reservoir-status${phaseNeedsAttention(s) ? ' needs-attention' : ''}`} aria-label="Current reservoir session"><div className="my-reservoir-status-main"><div><strong>{phase(s.phase)}</strong>{settledLimit(s) && <p>Saved entries remain available to read and export.</p>}<p>{s.config.language.backend === 'scripted' ? 'Example writing · offline' : `Local model · ${s.config.language.model}`} · journals save automatically</p><p>Live step {s.step}; saved through step {s.durableStep}.</p></div><dl><div className="my-reservoir-current-fill"><dt>Current sensory fill</dt><dd>{fillAvailable ? `${fill.toFixed(2)}%` : 'Unavailable'}</dd></div><div><dt>Saved journals</dt><dd>{s.journalCount}</dd></div><div><dt>Running time / limit</dt><dd>{formatSessionDuration(s.elapsedSeconds)} / {formatSessionDuration(sessionLimits(s).maximumDurationSeconds)}</dd></div><div><dt>Storage / budget</dt><dd>{bytes(s.usedBytes)} / {bytes(s.config.storageBudgetBytes)}</dd></div></dl></div><details className="my-reservoir-status-details"><summary>Session measurements and limits</summary><dl><div><dt>Numerical step</dt><dd>{s.step} / {sessionLimits(s).maximumSteps}</dd></div><div><dt>Saved through step</dt><dd>{s.durableStep}</dd></div><div><dt>Simulated seconds</dt><dd>{s.simulatedTime.toFixed(3)}</dd></div><div><dt>Elapsed / limit seconds</dt><dd>{s.elapsedSeconds.toFixed(1)} / {sessionLimits(s).maximumDurationSeconds}</dd></div><div><dt>Attempts / limit</dt><dd>{s.turnCount} / {sessionLimits(s).maximumTurns}</dd></div></dl><p>{s.checkIns ? 'The scheduled end waits for the final answer’s save and feedback. Step, attempt and storage limits still apply. ' : 'The first duration, step, attempt or storage bound holds the session. '}Writing and saving hold numerical time; running time is a separate clock.</p></details></section>;
}
export function MyReservoirNoteComposer({
  state,
  controller,
  ended,
  onSent,
  onOpenReply,
}: {
  state: MyReservoirState;
  controller: MyReservoirController;
  ended: boolean;
  onSent?: () => void;
  onOpenReply?: (entryId: string) => void;
}) {
  const s = state.summary;
  const [draft, setDraft] = useState('');
  useEffect(() => { setDraft(''); }, [s?.sessionId, s?.generation]);
  if (!s || ended) return null;
  const note = s.customNote ?? null;
  const openingOnly = isOpeningOnlyPrompt(effectivePromptVersion(s.config));
  const beforeOpening = openingOnly && s.turnCount === 0;
  const busy = !!state.busy;
  const submit = async () => {
    const clean = draft.trim();
    if (!clean || busy || note?.status === 'queued' || note?.status === 'writing') return;
    if (await controller.sendNote(clean, !openingOnly)) {
      setDraft('');
      onSent?.();
    }
  };
  const cancelQueued = async () => {
    const restore = note?.prompt ?? '';
    if (await controller.cancelNote() && restore) setDraft(restore);
  };
  return (
    <section className="reservoir-note-composer" aria-label="Send a note">
      <div className="reservoir-note-header">
        <strong>Send a note</strong>
        {note?.status === 'queued' && <span className="reservoir-note-pill" data-status="queued">{beforeOpening ? 'Queued after opening' : 'Queued for next turn'}</span>}
        {note?.status === 'writing' && <span className="reservoir-note-pill" data-status="writing">Sending now{note.turnId ? ` · Turn ${note.turnId}` : ''}</span>}
        {note?.status === 'answered' && <span className="reservoir-note-pill" data-status="answered">Answered{note.turnId ? ` · Turn ${note.turnId}` : ''}</span>}
        {note?.status === 'failed' && <span className="reservoir-note-pill" data-status="failed">Paused · review above</span>}
      </div>
      {note?.status === 'queued' ? (
        <div className="reservoir-note-live" role="status" aria-live="polite">
          <p className="reservoir-note-live-copy">{beforeOpening ? 'Scope sends the invitation first, then your note.' : 'Queued — sends as soon as the current turn finishes, and opens the reply automatically.'}</p>
          <p className="reservoir-note-preview">“{note.prompt}”</p>
          <button type="button" disabled={busy} onClick={() => void cancelQueued()}>Cancel</button>
        </div>
      ) : note?.status === 'writing' ? (
        <div className="reservoir-note-live" role="status" aria-live="polite">
          <p className="reservoir-note-live-copy">Writing reply now — it will open automatically in the reader.</p>
          <p className="reservoir-note-preview">“{note.prompt}”</p>
        </div>
      ) : (
        <>
          {note?.status === 'answered' && (
            <div className="reservoir-note-answered" role="status" aria-live="polite">
              <span>Reply saved{note.turnId ? ` in Turn ${note.turnId}` : ''}{note.entryId && state.journal?.entryId === note.entryId ? ' · showing in reader' : ''}.</span>
              {note.entryId && state.journal?.entryId !== note.entryId && onOpenReply && (
                <button type="button" onClick={() => onOpenReply(note.entryId!)}>Open reply</button>
              )}
            </div>
          )}
          <form className="reservoir-note-form" onSubmit={event => { event.preventDefault(); void submit(); }}>
            <textarea
              rows={1}
              value={draft}
              disabled={busy}
              aria-label="Send a note for the next turn"
              placeholder={beforeOpening ? "Send a note after the opening…" : "Send a note for the next turn…"}
              onChange={event => setDraft(event.target.value)}
              onKeyDown={event => {
                if (event.key === 'Enter' && (event.metaKey || event.ctrlKey)) {
                  event.preventDefault();
                  void submit();
                }
              }}
            />
            <button type="submit" disabled={busy || !draft.trim()}>Send</button>
          </form>
        </>
      )}
    </section>
  );
}
export function MyReservoirPromptsInUse({ config }: { config: SustainedConfig }) {
  const prompts = openTimePromptsOfConfig(config);
  const summary = openTimeSummary(config);
  if (!prompts) return null;
  return (
    <details className="reservoir-prompts-in-use">
      <summary>
        Prompts in use · System: <strong>{prompts.systemLabel}</strong> · Note: <strong>{prompts.noteLabel}</strong>
      </summary>
      <div className="reservoir-prompts-body">
        <h5>System prompt</h5>
        {prompts.systemText ? (
          <pre tabIndex={0}>{prompts.systemText}</pre>
        ) : (
          <p className="my-reservoir-small">None (empty — no system prompt sent).</p>
        )}
        <h5>{isOpeningOnlyNote(prompts.noteId) ? 'Opening only' : 'Configured note'}</h5>
        {prompts.noteText ? <pre tabIndex={0}>{prompts.noteText}</pre> : <p>No automatic note.</p>}
        {isOpeningOnlyNote(prompts.noteId) && <p>Scope adds no further user text unless you send a note.</p>}
        {prompts.noteId === 'prime' && <p>{RESERVOIR_LED_NOTE}</p>}
        {(prompts.noteId === 'learned' || prompts.noteId === 'prime') && <p>After two complete replies, older writing can influence token choices through a temporary learned layer. The last complete reply stays in context while it fits.</p>}
        {summary && (
          <p className="my-reservoir-small">
            {effectiveMemoryForm(config).kind === 'none' ? 'No earlier entry pasted into the request' :
              <>Returns {summary.returns} · {summary.lossAfterTurn === null ? 'whole throughout' : `${summary.loss} after turn ${summary.lossAfterTurn}`}</>}
            {summary.readings ? ' · reservoir readings appended after ---' : ' · no reservoir numbers sent'}.
          </p>
        )}
      </div>
    </details>
  );
}
const DEFAULT_ENTRIES_WIDTH_PCT = 58;
const MIN_ENTRIES_WIDTH_PCT = 34;
const MAX_ENTRIES_WIDTH_PCT = 74;
const clampEntriesWidth = (pct: number) =>
  Math.min(MAX_ENTRIES_WIDTH_PCT, Math.max(MIN_ENTRIES_WIDTH_PCT, Math.round(pct * 10) / 10));
const readInitialEntriesWidth = (): number => {
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      const saved = Number(window.localStorage.getItem('reservoir.entriesWidthPct') ?? DEFAULT_ENTRIES_WIDTH_PCT);
      if (Number.isFinite(saved)) return clampEntriesWidth(saved);
    }
  } catch { /* ignore storage restrictions */ }
  return DEFAULT_ENTRIES_WIDTH_PCT;
};

export default function MyReservoir({
  active,
  controller = myReservoirController,
  deepLinkRoute = null,
  deepLinkRequest = 0,
}: {
  active: boolean;
  controller?: MyReservoirController;
  deepLinkRoute?: string | null;
  deepLinkRequest?: number;
}) {
  const state = useSyncExternalStore(controller.subscribe, controller.snapshot, controller.snapshot);
  const [config, setConfig] = useState<SustainedConfig>({ ...DEFAULT_SUSTAINED_CONFIG, language: { backend: 'scripted' } });
  const [pose, setPose] = useState(DEFAULT_CAMERA), [node, setNode] = useState(0), [tableOnly, setTableOnly] = useState(false);
  const [activationOpen, setActivationOpen] = useState(false);
  const [toolsOpen, setToolsOpen] = useState(false), [preparingFor, setPreparingFor] = useState<string | null>(null), endedLabel = useId();
  const [view, setView] = useState<'progression' | 'replay' | 'state' | 'writer'>('progression');
  const [readerOpen, setReaderOpen] = useState(true);
  const [entriesWidthPct, setEntriesWidthPct] = useState<number>(readInitialEntriesWidth);
  const [draggingSplit, setDraggingSplit] = useState(false);
  const deskRef = useRef<HTMLDivElement>(null);
  const updateEntriesWidth = (pct: number) => {
    const clamped = clampEntriesWidth(pct);
    setEntriesWidthPct(clamped);
    try {
      if (typeof window !== 'undefined' && window.localStorage) {
        window.localStorage.setItem('reservoir.entriesWidthPct', String(clamped));
      }
    } catch { /* ignore */ }
  };
  const [highlight, setHighlight] = useState<JournalHighlight | null>(null);
  const [jumpRequest, setJumpRequest] = useState<EntryJumpRequest | null>(null);
  const [selectedIdLocal, setSelectedIdLocal] = useState<string | null>(null);
  const [showNewRunScreen, setShowNewRunScreen] = useState(false);
  const [runsDrawerOpen, setRunsDrawerOpen] = useState(false);
  const highlightSeq = useRef(0);
  const setup = useRef<HTMLDivElement>(null);
  useEffect(() => { if (preparingFor) setup.current?.scrollIntoView({ block: 'start', behavior: 'smooth' }); }, [preparingFor]);
  const toolsButton = useRef<HTMLButtonElement>(null), toolsId = useId();
  const [blindReadingIdentity, setBlindReadingIdentity] = useState<string | null>(null);
  useEffect(() => { controller.setActive(active); if (active) void controller.connect(); return () => controller.setActive(false); }, [controller, active]);
  const s = state.summary, identity = s ? `${s.sessionId}:${s.generation}` : null, preparing = !!identity && preparingFor === identity, blindReading = !!s && blindReadingIdentity === identity;
  useEffect(() => {
    if (!active) return;
    const now = controller.snapshot();
    if (!now.recovery && !now.recoveryBusy && !now.recoveryError) void controller.recovery();
  }, [active, controller, identity]);
  useEffect(() => {
    if (!active || !deepLinkRoute) return;
    const match = deepLinkRoute.match(/^\/v1\/runs\/([^/]+)(?:\/entries\/([^/]+))?$/);
    if (!match) return;
    const [, targetRunId, targetEntryId] = match;
    let cancelled = false;
    void (async () => {
      if (controller.snapshot().summary?.sessionId !== targetRunId) {
        await controller.connect();
      }
      if (cancelled) return;
      const cur = controller.snapshot().summary;
      if (cur?.sessionId === targetRunId) {
        setPreparingFor(null);
        setShowNewRunScreen(false);
        setRunsDrawerOpen(false);
        setReaderOpen(true);
        if (targetEntryId) {
          setSelectedIdLocal(targetEntryId);
          setJumpRequest({ entryId: targetEntryId, nonce: ++highlightSeq.current, highlightMoment: false });
          void controller.selectJournal(targetEntryId);
        } else if (cur.journalCount > 0 && !controller.snapshot().followLatest) void controller.followLatest();
        return;
      }
      if (!cur || runEnded(cur)) {
        if (cur && cur.phase !== 'stopped' && cur.canStop) await controller.action('stop');
        const ok = await controller.open(targetRunId);
        if (!cancelled && ok) {
          setPreparingFor(null);
          setShowNewRunScreen(false);
          setRunsDrawerOpen(false);
          setReaderOpen(true);
          if (targetEntryId) {
            setSelectedIdLocal(targetEntryId);
            setJumpRequest({ entryId: targetEntryId, nonce: ++highlightSeq.current, highlightMoment: false });
            void controller.selectJournal(targetEntryId);
          }
        }
      }
    })();
    return () => { cancelled = true; };
  }, [active, controller, deepLinkRoute, deepLinkRequest]);
  const openTimeSession = !!s && isOpenTimePrompt(effectivePromptVersion(s.config));
  const progression = useProgressionRows(s, active && openTimeSession && !blindReading);
  const [beneathStatus, setBeneathStatus] = useState<BeneathWriterStatus | null>(null);
  const endpoint = openTimeSession && s?.config.language.backend === 'ollama' ? s.config.language.endpoint : null;
  const writerEndpoint = endpoint && (isMetalEndpoint(endpoint) || s?.config.beneath) ? endpoint : null;
  const paired = useMemo(() => matchBeneathTurns(beneathStatus, progression.journals, s?.config.language.model),
    [beneathStatus, progression.journals, s?.config.language.model]);
  useEffect(() => {
    setBeneathStatus(null);
    if (!active || blindReading || !writerEndpoint) return;
    let live = true, timer: ReturnType<typeof setTimeout> | undefined;
    const poll = async () => {
      const next = await readBeneathWriterStatus(writerEndpoint);
      if (!live) return;
      setBeneathStatus(next);
      timer = setTimeout(poll, 3000);
    };
    void poll();
    return () => { live = false; clearTimeout(timer); };
  }, [active, blindReading, identity, writerEndpoint]);
  useEffect(() => {
    setView('progression');
    setHighlight(null);
    setJumpRequest(null);
    setSelectedIdLocal(null);
    setShowNewRunScreen(false);
    setRunsDrawerOpen(false);
    if (identity && typeof window !== 'undefined') window.scrollTo?.(0, 0);
  }, [identity]);
  useEffect(() => {
    if (state.followLatest) {
      setHighlight(null);
      setSelectedIdLocal(null);
    }
  }, [state.followLatest, state.journal?.entryId]);
  if (!active) return null;
  const busy = !!state.busy, durationValid = Number.isInteger(config.maximumDurationSeconds) && config.maximumDurationSeconds >= 1 && config.maximumDurationSeconds <= 86400, writingValid = validWritingLimits(config), fieldValid = validFieldControls(config), differenceValid = validDifferenceControls(config) && validMemoryPolicy(config) && validMemoryRecentExclusion(config) && validMemoryForm(config) && validOpenTimeReadings(config) && validBeneath(config) && validAuthoredActionConfig(config), scheduleError = checkInConfigurationError(config), embeddingError = embeddingConfigurationError(config), createDisabled = busy || !!embeddingError || !!scheduleError || !durationValid || !writingValid || !fieldValid || !differenceValid || !!s && s.phase !== 'stopped';
  const latest = s && s.journalCount === progression.rows.length ? paired.latest : null;
  const beneathByTurn = paired.matched ? paired.byTurn : undefined;
  const beneathData: SixReservoirsData | null = latest && beneathStatus ? {
    histories: beneathStatus.fills_last_turn_every_fifth ?? [],
    coupling: beneathStatus.coupling ?? 'coupled',
    source: beneathStatus.source ?? 'own',
    intervention: latest.intervention,
    strength: latest.layer_strength,
    maxStrength: beneathStatus.max_strength,
    sources: latest.sources,
    turn: latest.turn,
    engine: latest.engine ?? beneathStatus.engine,
    pushLayer: latest.intervention === 'layers' ? beneathStatus.push_layer : undefined,
    bragg: latest.bragg,
    geometry: beneathStatus.latest_geometry,
    coherence: beneathStatus.latest_geometry?.kuramoto_r,
  } : null;
  const canReplay = !!s && !isContinuousPrompt(effectivePromptVersion(s.config)) && effectiveMemoryPolicy(s.config) === 'state-residual';
  const panel = (view === 'replay' && !canReplay || view === 'writer' && !writerEndpoint) ? 'progression' : view;
  const activeSelectedEntryId = selectedIdLocal ?? state.journal?.entryId ?? null;
  const openEntry = (entryId: string, ordinal: number | null, row?: ProgressionRow) => {
    setReaderOpen(true);
    setSelectedIdLocal(entryId);
    const hasMoment = !!(row && row.matchMarker !== null && row.matchEnd > row.matchStart);
    const nonce = ++highlightSeq.current;
    if (hasMoment && row) {
      setHighlight({ entryId, start: row.matchStart, end: row.matchEnd, marker: row.matchMarker, nonce });
    } else {
      setHighlight(null);
    }
    setJumpRequest({ entryId, nonce, highlightMoment: hasMoment });
    void controller.selectJournal(entryId, ordinal);
  };
  const switchToSavedRun = async (targetSessionId: string) => {
    const cur = controller.snapshot().summary;
    if (cur?.sessionId === targetSessionId) {
      setRunsDrawerOpen(false);
      setShowNewRunScreen(false);
      return;
    }
    if (cur && cur.phase !== 'stopped') {
      if (!cur.canStop || !await controller.action('stop')) return;
    }
    if (await controller.open(targetSessionId)) {
      setRunsDrawerOpen(false);
      setShowNewRunScreen(false);
      void controller.recovery();
    }
  };
  const editor = <><MyReservoirConfig config={config} setConfig={setConfig} disabled={busy}/><div className="my-reservoir-actions"><button className="primary-button" disabled={createDisabled} onClick={() => void controller.create(config)}>Create my reservoir</button><p className="my-reservoir-small">{embeddingError || scheduleError || (!durationValid ? 'Choose a duration from 1 second to 24 hours in Advanced settings.' : !writingValid ? 'Review the writing limits in Advanced settings.' : !fieldValid ? 'Review the sensory noise and feedback scale in Advanced settings.' : s && s.phase !== 'stopped' ? 'Stop the current session before creating another.' : 'Create prepares the session. Choose Start when you are ready.')}</p></div></>;
  const ended = !!s && runEnded(s), closesFirst = ended && s.phase !== 'stopped';
  const sessionBlocks = s && s.phase !== 'stopped' && !ended ? 'Stop the current session before creating another.' : null;
  const startOpenTime = async (next: SustainedConfig, stopActive = false) => {
    setConfig(next);
    if (await startFromCard(controller, next, stopActive)) {
      setPreparingFor(null);
      setShowNewRunScreen(false);
      setRunsDrawerOpen(false);
      void controller.recovery();
      if (typeof window !== 'undefined') window.scrollTo?.(0, 0);
    }
  };
  // Another run begins from the choices of the one just read, so one change and Start is a new arm.
  const openTime = <OpenTimeSetup key={identity ? `setup:${identity}` : 'first'} initial={s ? openTimeChoicesOf(s.config) : null} initialSeed={s?.config.seed} disabled={busy} blocked={sessionBlocks} startNote={closesFirst ? 'Closes the finished run first (it stays in your saved runs), then creates this one and starts it.' : undefined} topRight={!s ? <SavedRuns state={state} controller={controller}/> : undefined} onStart={next => void startOpenTime(next)}/>;
  const activeNeedsStop = !!s && s.phase !== 'stopped' && !ended;
  const newRunSetupScreen = s ? (
    <OpenTimeSetup
      key="new-run-screen"
      initial={openTimeChoicesOf(s.config)}
      initialSeed={s.config.seed}
      disabled={busy}
      blocked={null}
      startLabel={activeNeedsStop ? 'Stop current & start' : 'Start'}
      startNote={activeNeedsStop
        ? 'Stops the current run first (its saved entries stay in Your saved runs), then creates and starts this new run.'
        : closesFirst
          ? 'Closes the finished run first (it stays in your saved runs), then creates this one and starts it.'
          : undefined}
      onStart={next => void startOpenTime(next, true)}
    />
  ) : null;
  const exportBlocked = busy || !!s && (s.canPause || (!!s.pendingLanguage && s.pendingLanguage.state !== 'blocked') || s.pendingEmbedding?.state === 'requesting' || !!s.pendingSave);
  const stopLabel = s && (s.pendingLanguage?.state === 'requesting' && s.config.language.backend === 'ollama' || s.pendingEmbedding?.state === 'requesting') ? 'Cancel request and stop' : 'Stop';
  const sessionTools = !blindReading && s ? <details className="reservoir-session-tools"><summary>More · limits, export, saved sessions and other tools</summary>
    <MyReservoirLimits state={state} controller={controller}/>
    <p className="my-reservoir-small">Requested pace: {s.config.paceMs} ms per step · writing every {s.config.turnEvery} steps</p>
    {s.diagnostics.length > 0 && <details className="my-reservoir-details"><summary>Session messages · {s.diagnostics.length}</summary><ul>{s.diagnostics.map((diagnostic, index) => <li key={index}>{diagnostic}</li>)}</ul></details>}
    {!ended && <div className="my-reservoir-actions"><button disabled={exportBlocked} onClick={() => void controller.export()}>Export saved session…</button><span className="my-reservoir-small">Pause to export, or inspect a saved snapshot below.</span></div>}
    {state.exported && <details className="my-reservoir-details"><summary>Export details · revision {state.exportRevision}</summary><SustainedVerification report={state.exported}/><p>Later session changes are not included in this export.</p></details>}
    <details className="my-reservoir-details"><summary>Session settings and details</summary><dl className="my-reservoir-data"><dt>Session / generation</dt><dd>{s.sessionId} / {s.generation}</dd><dt>Revision</dt><dd>{s.revision}</dd><dt>Saved limit extensions</dt><dd>{s.limitExtensionCount ?? 0}</dd><dt>Exact simulated seconds</dt><dd>{s.simulatedTime}</dd><dt>Exact storage bytes</dt><dd>{s.usedBytes} / {s.config.storageBudgetBytes}</dd></dl><pre>{JSON.stringify(s.config, null, 2)}</pre><p>Original settings. Limits may be extended separately; each change stays in the saved session history. These accepted settings belong to this session. Editing the next-session form cannot change an existing run.</p></details>{ended
      ? <details className="my-reservoir-details"><summary>All settings for another session · every option, and offline example writing</summary>{editor}</details>
      : <details className="my-reservoir-details"><summary>Prepare another session</summary>{openTime}<details className="my-reservoir-details"><summary>All settings</summary>{editor}</details></details>}
    <MyReservoirRecovery state={state} controller={controller}/>
    <details className="activation-entry" onToggle={event => setActivationOpen(event.currentTarget.open)}><summary>Activation experiment · optional</summary>{activationOpen && <ActivationExperiment active={active}/>}</details>
    <AttentionMemory/>
  </details> : null;
  const openTimeLive = openTimeSession && !blindReading;
  const runTitle = s ? friendlyRunName(s.sessionId) : '';
  const isLiveRunning = !!s && (s.phase === 'running' || s.phase === 'awaitingLanguage' || s.pendingLanguage?.state === 'requesting');
  const endpointTag = s?.config.language.backend === 'ollama'
    ? (s.config.language.endpoint?.includes(':11435') ? 'Metal 3-D (:11435)' : 'Ollama (:11434)')
    : 'Offline script';
  const modelTag = s?.config.language.backend === 'scripted' ? 'Example writer' : (s?.config.language.model || 'Local model');
  const readableRuns = state.recovery?.entries.filter(entry => entry.generation !== null) ?? [];
  const otherSavedCount = readableRuns.length;

  return <section className="my-reservoir journal-workspace" data-open-time-live={(openTimeLive && !showNewRunScreen) || undefined}>
    <header className="my-reservoir-heading" data-compact={openTimeLive && readerOpen && !showNewRunScreen ? 'true' : undefined}><div><h1>Reservoir</h1>{!s && <p>A local model, a reservoir, and a journal that develops over time.</p>}</div>
      {s && <div className="my-reservoir-heading-actions">
        {openTimeLive && !readerOpen && !showNewRunScreen && <button type="button" className="reservoir-reader-reopen" onClick={() => setReaderOpen(true)}>Open Entries</button>}
        {!openTimeSession && <button ref={toolsButton} className="reservoir-tools-toggle" aria-expanded={toolsOpen} aria-controls={toolsId} onClick={() => setToolsOpen(!toolsOpen)}><UiIcon name={toolsOpen ? 'close' : 'menu'}/><span>Session controls{phaseNeedsAttention(s) ? ' · review needed' : ''}</span></button>}
      </div>}
    </header>
    {s && !blindReading && (
      <div className="reservoir-run-bar-wrap">
        <div className="reservoir-run-bar" role="navigation" aria-label="Experiment runs">
          <div className="reservoir-run-bar-identity">
            <span className="reservoir-run-dot" data-live={isLiveRunning || undefined} data-ended={ended || undefined} aria-hidden="true" />
            <strong className="reservoir-run-title">{runTitle}</strong>
            <span className="reservoir-run-pill" data-live={isLiveRunning || undefined}>
              {ended ? 'Finished · ' + s.journalCount + ' entries' : s.pendingLanguage?.state === 'requesting'
                ? s.config.promptVersion === RESERVOIR_LED ? `Turn ${s.pendingLanguage.turnId} underway…` : `Writing Turn ${s.pendingLanguage.turnId}…`
                : `${phase(s.phase)} · ${s.journalCount === 1 ? '1 entry' : `${s.journalCount} entries`}`}
            </span>
            <span className="reservoir-run-meta">{modelTag} · {endpointTag}</span>
          </div>
          <div className="reservoir-run-bar-actions">
            {showNewRunScreen ? (
              <button
                type="button"
                className="reservoir-back-to-run"
                onClick={() => setShowNewRunScreen(false)}
              >
                ← Back to current run ({s.journalCount} {s.journalCount === 1 ? 'entry' : 'entries'})
              </button>
            ) : (
              <>
                <button
                  type="button"
                  className="reservoir-saved-runs-toggle"
                  aria-expanded={runsDrawerOpen}
                  onClick={() => {
                    const nextOpen = !runsDrawerOpen;
                    setRunsDrawerOpen(nextOpen);
                    if (nextOpen && !state.recoveryBusy) void controller.recovery();
                  }}
                >
                  Saved runs{otherSavedCount > 0 ? ` (${otherSavedCount})` : ''}
                </button>
                <button
                  type="button"
                  className="primary-button reservoir-new-run-button"
                  onClick={() => {
                    setRunsDrawerOpen(false);
                    setShowNewRunScreen(true);
                    if (!state.recoveryBusy) void controller.recovery();
                    if (typeof window !== 'undefined') window.scrollTo?.(0, 0);
                  }}
                >
                  + New run
                </button>
              </>
            )}
          </div>
        </div>
        {runsDrawerOpen && !showNewRunScreen && (
          <div className="reservoir-runs-drawer" role="region" aria-label="Switch between saved runs">
            <div className="reservoir-runs-drawer-head">
              <strong>Switch experiment run</strong>
              <span>{activeNeedsStop ? 'Switching stops the current run. Saved entries stay on this computer.' : 'Select any saved run to read or resume it.'}</span>
            </div>
            {readableRuns.length > 0 ? (
              <ul className="reservoir-runs-drawer-list">
                {readableRuns.slice(0, 12).map(entry => {
                  const runKey = entry.sessionId;
                  const isCurrent = runKey === s.sessionId;
                  const label = friendlyRunName(runKey);
                  return (
                    <li key={runKey} data-current={isCurrent || undefined}>
                      <div className="reservoir-runs-drawer-info">
                        <strong>{label}</strong>
                        <span>{isCurrent ? `${s.journalCount} entries · viewing now (${phase(s.phase).toLowerCase()})` : savedRunLine(entry)}</span>
                      </div>
                      {isCurrent ? (
                        <span className="reservoir-current-run-tag">Viewing now</span>
                      ) : (
                        <button
                          type="button"
                          disabled={busy || state.recoveryBusy}
                          onClick={() => void switchToSavedRun(entry.sessionId)}
                        >
                          {activeNeedsStop ? 'Stop current & open' : 'Open'}
                        </button>
                      )}
                    </li>
                  );
                })}
              </ul>
            ) : (
              <p className="my-reservoir-small">{state.recoveryBusy ? 'Loading saved runs…' : 'No other saved runs on this computer yet.'}</p>
            )}
          </div>
        )}
      </div>
    )}
    {state.error && <p role="alert" className="my-reservoir-error">{state.error}</p>}
    {s && showNewRunScreen ? (
      <div className="reservoir-new-run-screen">
        {newRunSetupScreen}
        <div className="first-screen-tools">
          <details className="my-reservoir-details my-reservoir-all-settings"><summary>All settings · every option, and offline example writing</summary>{editor}</details>
        </div>
      </div>
    ) : s ? <>
      <div
        ref={deskRef}
        className={openTimeLive ? 'reservoir-desk reservoir-desk--open-time' : 'reservoir-desk'}
        data-reader-open={openTimeLive ? readerOpen : undefined}
        data-dragging={draggingSplit || undefined}
        style={openTimeLive && readerOpen ? ({ '--entries-sidebar-pct': `${entriesWidthPct}%` } as CSSProperties) : undefined}
        key={identity}>
      {openTimeLive ? (
        <>
          <div className="reservoir-center-column">
            <div className="reservoir-control-card reservoir-center-controls">
              <MyReservoirStatus state={state} glance/>
              {!ended && <div className="my-reservoir-actions reservoir-transport">
                <button className="primary-button icon-button" title={s.step === 0 ? 'Start' : 'Resume'} aria-label={s.step === 0 ? 'Start' : 'Resume'} disabled={busy || !s.canStart} onClick={() => void controller.action('start')}><UiIcon name="play"/></button>
                <button className="icon-button" title="Pause" aria-label="Pause" disabled={busy || !s.canPause} onClick={() => void controller.action('pause')}><UiIcon name="pause"/></button>
                <button className="reservoir-stop" title={stopLabel} disabled={busy || !s.canStop} onClick={() => void controller.action('stop')}><UiIcon name="stop"/><span>{stopLabel}</span></button>
              </div>}
              <MyReservoirNoteComposer
                state={state}
                controller={controller}
                ended={ended}
                onSent={() => { setReaderOpen(true); setHighlight(null); }}
                onOpenReply={entryId => openEntry(entryId, null)}
              />
              <MyReservoirPromptsInUse config={s.config}/>
              <MyReservoirBoundary state={state} controller={controller}/>
              {state.message && <p role="status" className="my-reservoir-message">{state.message}</p>}
            </div>
            <div className="studio-views" role="group" aria-label="Journal views">
              <button aria-pressed={panel === 'progression'} onClick={() => setView('progression')}>Progression</button>
              {canReplay && <button aria-pressed={panel === 'replay'} onClick={() => setView('replay')}>Memory replay</button>}
              <button aria-pressed={panel === 'state'} onClick={() => setView('state')}>Reservoir</button>
              {writerEndpoint && <button aria-pressed={panel === 'writer'} onClick={() => setView('writer')}>Writer</button>}
            </div>
            {panel === 'progression' && <Progression summary={s} shared={progression} selectedEntryId={activeSelectedEntryId} onSelect={openEntry} beneathByTurn={beneathByTurn}/>}
            {panel === 'replay' && <>
              {progression.error && <p role="alert" className="my-reservoir-error">{progression.error}</p>}
              {progression.progress && <p role="status">{progression.progress}</p>}
              <PrecisionPanel journals={progression.journals} window={effectiveMemoryRecentExclusion(s.config)}
                onOpen={entryId => openEntry(entryId, progression.rows.find(row => row.entryId === entryId)?.ordinal ?? null)}/>
            </>}
            {panel === 'state' && <div className="reservoir-center-visuals">
              <MyReservoirVisuals summary={s} frame={state.frame} node={node} onNode={setNode} pose={pose} onPose={setPose} tableOnly={tableOnly}/>
              <label className="my-reservoir-graphics-control"><input type="checkbox" checked={tableOnly} onChange={event => setTableOnly(event.target.checked)}/>Use exact values for 3D</label>
            </div>}
            {panel === 'writer' && <div className="studio-writer-evidence">
              <div className="studio-caption">Local writer · {paired.matched} of {s.journalCount} entries matched</div>
              {beneathData ? <>
                <p>Journal #{progression.rows.at(-1)?.turnId} matches writer #{beneathData.turn}. Fills and geometry show the current writer state. Source numbers refer to writer turns.</p>
                <WriterMemory memory={latest?.memory}/>
                <SixReservoirsPanel data={beneathData}/>
              </> : <p>{!s.journalCount ? 'Waiting for a saved reply.' : 'No verified match for the latest reply. The writer may be offline, restarted, or running an older version.'}</p>}
              <p>Matches require the same model, reply digest and seed, with the reply recorded during the request.</p>
            </div>}
            {ended && <section className="run-ended" aria-labelledby={endedLabel}>
              <h2 id={endedLabel}>{s.phase === 'stopped' ? 'This run is stopped' : 'This run has reached its limit'}</h2>
              <p>{s.journalCount === 0 ? 'It saved no entries. It stays on this computer, among your saved runs.' : `Its ${s.journalCount === 1 ? 'one saved entry stays' : `${s.journalCount} saved entries stay`} on this computer, among your saved runs.`}{s.phase !== 'stopped' && ' To let it write more, raise its limits under More.'}</p>
              <div className="my-reservoir-actions">
                <button disabled={exportBlocked} onClick={() => void controller.export()}>Export this run…</button>
                <button aria-expanded={preparing} onClick={() => setPreparingFor(preparing ? null : identity)}>{preparing ? 'Hide the setup' : 'Set up another run'}</button>
              </div>
              {state.exported && <p role="status" className="my-reservoir-small">Exported at revision {state.exportRevision}: verified through step {state.exported.step}, {state.exported.journalCount} entries, {bytes(state.exported.sizeBytes)}. Its checksums are under More.</p>}
              {preparing && <div ref={setup} className="run-ended-setup">{openTime}</div>}
            </section>}
            <MyReservoirCheckIns state={state} controller={controller} onBlindReadingChange={blind => setBlindReadingIdentity(blind ? identity : null)}/>
            {sessionTools}
          </div>
          {readerOpen && (
            <>
              <div
                role="separator"
                aria-orientation="vertical"
                aria-label="Resize Entries sidebar"
                aria-valuenow={Math.round(entriesWidthPct)}
                aria-valuemin={MIN_ENTRIES_WIDTH_PCT}
                aria-valuemax={MAX_ENTRIES_WIDTH_PCT}
                tabIndex={0}
                title="Drag to resize Entries sidebar (double-click to reset)"
                className="reservoir-split-resizer"
                data-dragging={draggingSplit || undefined}
                onDoubleClick={() => updateEntriesWidth(DEFAULT_ENTRIES_WIDTH_PCT)}
                onKeyDown={event => {
                  if (event.key === 'ArrowLeft') {
                    event.preventDefault();
                    updateEntriesWidth(entriesWidthPct + 3);
                  } else if (event.key === 'ArrowRight') {
                    event.preventDefault();
                    updateEntriesWidth(entriesWidthPct - 3);
                  }
                }}
                onPointerDown={event => {
                  const desk = deskRef.current;
                  if (!desk) return;
                  event.preventDefault();
                  event.currentTarget.setPointerCapture?.(event.pointerId);
                  setDraggingSplit(true);
                  const move = (e: PointerEvent) => {
                    const rect = desk.getBoundingClientRect();
                    if (rect.width <= 0) return;
                    const nextPct = ((rect.right - e.clientX) / rect.width) * 100;
                    updateEntriesWidth(nextPct);
                  };
                  const up = () => {
                    setDraggingSplit(false);
                    window.removeEventListener('pointermove', move);
                    window.removeEventListener('pointerup', up);
                    window.removeEventListener('pointercancel', up);
                  };
                  window.addEventListener('pointermove', move);
                  window.addEventListener('pointerup', up);
                  window.addEventListener('pointercancel', up);
                }}
              >
                <span className="reservoir-split-grip" aria-hidden="true" />
              </div>
              <aside className="reservoir-reader-panel" aria-label="Entries">
                <EntriesStreamPane
                  summary={s}
                  rows={progression.rows}
                  journals={progression.journals}
                  beneathByTurn={beneathByTurn}
                  followingLive={state.followLatest}
                  newCount={Math.max(0, s.journalCount - state.seenJournalCount)}
                  selectedEntryId={activeSelectedEntryId}
                  jumpRequest={jumpRequest}
                  openingFolder={state.openingJournalFolder}
                  ended={ended}
                  onFollowLive={() => {
                    setHighlight(null);
                    setSelectedIdLocal(null);
                    void controller.followLatest();
                  }}
                  onPauseFollow={() => controller.pinJournal()}
                  onSelectEntry={row => openEntry(row.entryId, row.ordinal, row)}
                  onOpenFolder={() => void controller.openJournalFolder()}
                />
              </aside>
            </>
          )}
        </>
      ) : (
        <>
          {/* 0.55.1: the outer desk carries the session's identity, so a new session replaces all panes atomically. */}
          <div className="reservoir-reading-column">
            {!blindReading && <MyReservoirJournals state={state} controller={controller} highlight={highlight}/>}
            {!blindReading && ended && <section className="run-ended" aria-labelledby={endedLabel}>
              <h2 id={endedLabel}>{s.phase === 'stopped' ? 'This run is stopped' : 'This run has reached its limit'}</h2>
              <p>{s.journalCount === 0 ? 'It saved no entries. It stays on this computer, among your saved runs.' : `Its ${s.journalCount === 1 ? 'one saved entry stays' : `${s.journalCount} saved entries stay`} on this computer, among your saved runs.`}{s.phase !== 'stopped' && ' To let it write more, raise its limits under More.'}</p>
              <div className="my-reservoir-actions">
                <button disabled={exportBlocked} onClick={() => void controller.export()}>Export this run…</button>
                <button aria-expanded={preparing} onClick={() => setPreparingFor(preparing ? null : identity)}>{preparing ? 'Hide the setup' : 'Set up another run'}</button>
              </div>
              {state.exported && <p role="status" className="my-reservoir-small">Exported at revision {state.exportRevision}: verified through step {state.exported.step}, {state.exported.journalCount} entries, {bytes(state.exported.sizeBytes)}. Its checksums are under More.</p>}
              {preparing && <div ref={setup} className="run-ended-setup">{openTime}</div>}
            </section>}
            <MyReservoirCheckIns state={state} controller={controller} onBlindReadingChange={blind => setBlindReadingIdentity(blind ? identity : null)}/>
            {!blindReading && !openTimeSession && <details className="reservoir-exploration"><summary>Exploration · actions, scans and experiments</summary><MyReservoirActions summary={s}/><MyReservoirSonar summary={s}/></details>}
          </div>
          <aside id={toolsId} className="reservoir-utility" data-open={toolsOpen} aria-label="Session controls and live state" onKeyDown={event => { if (event.key === 'Escape') { setToolsOpen(false); toolsButton.current?.focus({ preventScroll: true }); } }}>
            <div className="reservoir-control-card">
              {!blindReading && <MyReservoirStatus state={state}/>}
              <div className="my-reservoir-actions reservoir-transport">
                <button className="primary-button icon-button" title={s.step === 0 ? 'Start' : 'Resume'} aria-label={s.step === 0 ? 'Start' : 'Resume'} disabled={busy || !s.canStart} onClick={() => void controller.action('start')}><UiIcon name="play"/></button>
                <button className="icon-button" title="Pause" aria-label="Pause" disabled={busy || !s.canPause} onClick={() => void controller.action('pause')}><UiIcon name="pause"/></button>
                <button className="reservoir-stop" title={stopLabel} disabled={busy || !s.canStop} onClick={() => void controller.action('stop')}><UiIcon name="stop"/><span>{stopLabel}</span></button>
              </div>
              {!blindReading && <MyReservoirNoteComposer state={state} controller={controller} ended={ended} onOpenReply={entryId => void controller.selectJournal(entryId)}/>}
              {!blindReading && <MyReservoirBoundary state={state} controller={controller}/>}
              {state.message && <p role="status" className="my-reservoir-message">{state.message}</p>}
            </div>
            {!blindReading && <><MyReservoirVisuals summary={s} frame={state.frame} node={node} onNode={setNode} pose={pose} onPose={setPose} tableOnly={tableOnly}/><label className="my-reservoir-graphics-control"><input type="checkbox" checked={tableOnly} onChange={event => setTableOnly(event.target.checked)}/>Use exact values for 3D</label></>}
          </aside>
        </>
      )}
      </div>
      {!openTimeLive && sessionTools}
    </> : <>{openTime}<div className="first-screen-tools"><details className="my-reservoir-details my-reservoir-all-settings"><summary>All settings · every option, and offline example writing</summary>{editor}</details><MyReservoirRecovery state={state} controller={controller}/><AttentionMemory/></div></>}
  </section>;

}
export function MyReservoirClosePanel({ controller = myReservoirController }: { controller?: MyReservoirController }) {
  const state = useSyncExternalStore(controller.subscribe, controller.snapshot, controller.snapshot), dialog = useRef<HTMLDialogElement>(null), label = useId();
  const s = state.summary, tail = s && unsavedSteps(s.step, s.durableStep);
  useEffect(() => { let disposed = false, stop: (() => void) | undefined; controller.listenClose().then(value => { if (disposed) value(); else stop = value; }).catch(() => {}); return () => { disposed = true; stop?.(); }; }, [controller]);
  useEffect(() => { const element = dialog.current; if (!element) return; if (state.closeRequested && !element.open) element.showModal(); else if (!state.closeRequested && element.open) element.close(); }, [state.closeRequested]);
  return <dialog ref={dialog} className="my-reservoir-close" aria-labelledby={label} onCancel={event => { event.preventDefault(); void controller.returnToApp(); }}><h2 id={label}>Review retained work before quitting</h2><p>Quitting ends execution. Checkpoint and quit requests a final save; a failed save remains visible here. Nothing resumes automatically after relaunch.</p>{state.error && <p role="alert" className="my-reservoir-error">{state.error}</p>}<MyReservoirStatus state={state}/><MyReservoirBoundary state={state} controller={controller}/><MyReservoirRecovery state={state} controller={controller}/>{tail && <p>Discarding may lose unsaved numerical {tail}. The last committed history ends at step {s!.durableStep}.</p>}{(s?.pendingLanguage || s?.pendingEmbedding || s?.pendingSave) && <p>Pending writing may also be lost if it has not been committed. Inspect and export retained history before discarding if you need a copy.</p>}<div className="my-reservoir-actions"><button autoFocus disabled={!!state.busy} onClick={() => void controller.returnToApp()}>Return to app</button><button disabled={!!state.busy} onClick={() => void controller.finishClose(false)}>Checkpoint and quit</button><button disabled={!!state.busy} onClick={() => void controller.finishClose(true)}>Discard unresolved work and quit</button></div><p>Discarding preserves already committed history. It does not confirm a final checkpoint or a saved or applied journal.</p></dialog>;
}
export { MyReservoirClosePanel as SustainedClosePanel };
