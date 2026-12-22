import { useEffect, useId, useRef, useState, type ReactNode } from 'react';
import { isTauri } from '@tauri-apps/api/core';
import { errorText } from './api';
import { readBeneathWriterStatus, startBeneathWriter } from './myReservoirApi';
import { isContinuousNote, isOpeningOnlyNote, OPENING_NOTES, OPEN_TIME_ENDPOINT, OPEN_TIME_LOSSES, OPEN_TIME_NOTE_OPTIONS, OPEN_TIME_PRESETS, OPEN_TIME_SYSTEM_OPTIONS, RESERVOIR_LED_NOTE, openTimeConditions, openTimeConfig, openTimeError, openTimeInvitationFor, openTimePreview, openTimeSystemOf, openTimeTurnNoteOf, type OpenTimeChoices, type OpenTimePreset, type OpenTimePresetId } from './openTime';
import { isLikelyEmbeddingModel, listInstalledModels, modelLabel, type InstalledModel, type InstalledModelsApi } from './openTimeModels';
import { DEFAULT_SUSTAINED_CONFIG, ONE_INVITATION_LIMIT, type BeneathWriterStatus, type SustainedConfig } from './myReservoirTypes';
import { formatSessionDuration } from './sessionDuration';
import { boundLoss, checkMetalAtStart, chooseWriter, forServer, initialChoices, isMetalEndpoint, METAL_ENDPOINT, metalWriterBlock, rememberWriter, startingPoint, writerResetWarning } from './studioSetup';
import './openTime.css';

const paths: Record<OpenTimePresetId, [string, string]> = {
  'torus-long-run': ['Continuous', 'No opening note'],
  'one-invitation': ['One invitation', 'This time is yours.'],
  'open-page': ['Open page', 'No audience needed'],
  'learned-memory': ['Learned memory', 'Open page + learning'],
  prime: ['Reservoir-led', 'Activity opens a turn'],
  'open-room': ['Open room', 'Older entry · 30% loss'],
  'stepping-away': ['Fragments', 'Prose only · 68% loss'],
  'coupled-reservoir': ['Coupled reservoir', 'Two entries + readings'],
};
const returns = { none: 'No earlier text', latest: 'Last entry', recalled: 'Older recall', both: 'Recall + last' };
const levels = { whole: 'Whole', some: 'Lose 30%', most: 'Lose 60%', shards: 'Fragments · 68%' };
const numberValue = (n: number) => Number.isFinite(n) ? n : '';

// A schematic of how prior writing returns, never simulated observations.
function ReturnDiagram({ preset }: { preset: OpenTimePreset }) {
  const { id: mode, choices } = preset;
  const continuous = isContinuousNote(choices.invitation);
  return <svg viewBox="0 0 116 34" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.4">
    <path d="M6 26 H110" strokeOpacity=".32"/>
    {mode === 'prime' ? <path d="M6 26 C16 26 15 8 24 8 S34 26 40 26 S62 22 76 26 C90 30 88 4 97 4 S103 26 110 26"/>
      : continuous ? <path d="M6 26 C14 26 14 9 23 9 S32 26 40 26 S49 9 58 9 S67 26 76 26 S85 9 94 9 S102 26 110 26"/>
      : <path d="M6 26 Q58 -16 110 26" strokeDasharray={mode === 'stepping-away' ? '3 5' : undefined}/>}
    {mode === 'learned-memory' && <path d="M6 26 Q41 -19 76 26 M40 26 Q75 -19 110 26" strokeDasharray="3 3" strokeOpacity=".8"/>}
    {mode === 'coupled-reservoir' && <path d="M76 26 Q93 2 110 26"/>}
    {isOpeningOnlyNote(choices.invitation) && <circle cx="6" cy="26" r="5.5" strokeOpacity=".8"/>}
    {[6, 40, 76, 110].map(x => <circle key={x} cx={x} cy="26" r="3" fill={x === 110 ? 'currentColor' : 'var(--surface)'}/>)}
  </svg>;
}

function Preview({ choices, writer }: { choices: OpenTimeChoices; writer: BeneathWriterStatus | null }) {
  const [later, setLater] = useState(false);
  const metal = isMetalEndpoint(choices.endpoint);
  const openingOnly = isOpeningOnlyNote(choices.invitation) ? OPENING_NOTES[choices.invitation] : null;
  const prime = choices.invitation === 'prime';
  const learned = choices.invitation === 'learned' || prime;
  const singleShard = choices.loss === 'shards' && choices.returns === 'both';
  const preview = openTimePreview(singleShard ? { ...choices, returns: 'recalled' } : choices);
  const [opening, readings] = preview.first.split('\n\n---\n\n');
  const continuous = writer?.engine === 'chronotope3d' || writer?.engine === 'torus3d';
  const loss = OPEN_TIME_LOSSES.find(l => l.id === choices.loss)!;
  return <aside className="open-time-preview" aria-label="Prompt preview">
    <div className="studio-caption">Prompt preview</div>
    <div className="studio-switch" role="group" aria-label="Preview turn">
      <button type="button" aria-pressed={!later} onClick={() => setLater(false)}>Opening</button>
      <button type="button" aria-pressed={later} onClick={() => setLater(true)}>Later turns</button>
    </div>
    {preview.system && <details><summary>System message</summary><pre tabIndex={0}>{preview.system}</pre></details>}
    {choices.invitation === 'empty' || (openingOnly && later)
      ? <p className="studio-quote">{later ? 'The writer continues from its own context. A note arrives only if you send one.' : 'Only the model’s turn header. No task, invitation or suggested commands.'}</p>
      : later && metal && continuous
      ? <p className="studio-quote">The writer continues from its cached context.</p>
      : <pre tabIndex={0} className="studio-quote" data-template={later && choices.returns !== 'none'}>{later ? preview.later : opening}</pre>}
    {openingOnly && !later && <p>Scope sends this once. Later turns add no user message unless you send a note.</p>}
    {prime && <p>{RESERVOIR_LED_NOTE}</p>}
    {!later && readings && <div className="studio-readings">{'---\n' + readings}</div>}
    {choices.readings && <p>Example readings are shown here. Each request uses its own measurements.</p>}
    {later && singleShard && <p>After word loss begins, only the first slot returns as fragments.</p>}
    <dl>
      <div><dt>System</dt><dd>{OPEN_TIME_SYSTEM_OPTIONS.find(o => o.id === openTimeSystemOf(choices.invitation))!.label}</dd></div>
      <div><dt>Earlier text</dt><dd>{learned ? 'Last complete reply' : openingOnly ? 'Kept verbatim while it fits' : returns[choices.returns]}</dd></div>
      {choices.returns !== 'none' && <div><dt>Word loss</dt><dd>{!loss.share ? 'None' : Math.round(loss.share * 100) + '% target ' + (choices.lossAfterTurn === 0 ? 'from the first return' : 'after turn ' + (numberValue(choices.lossAfterTurn) || '…'))}</dd></div>}
      {learned && <div><dt>Older pages</dt><dd>Learned associations</dd></div>}
      {openingOnly && <div><dt>Context window</dt><dd>8,192 tokens</dd></div>}
      <div><dt>Readings</dt><dd>{choices.readings ? 'After the note' : 'Omitted'}</dd></div>
    </dl>
    <p>{learned ? 'The writer keeps the opening, its last complete reply with any attached note, and any unfinished reply while they fit. After two complete replies, a temporary layer can use older writing to shift the odds of the next token. Scope sends no automatic excerpts.'
      : openingOnly ? 'Earlier text stays in order while it fits. When the context fills, the writer can lose older turns or part of a long reply. Scope sends no automatic excerpts.'
      : isContinuousNote(choices.invitation) ? 'The app schedules time. If the writer stops before the first token, the turn passes without an entry. Memory can still affect later writing.'
      : metal ? continuous ? 'Continuous writer · ' + writer.engine + '. The opening sets the thread. The app adds no past entries or numerical readings.' : 'The app requests no pasted entries or readings. Continuity depends on the connected writer.'
      : 'This is the app’s request template. Open a saved entry to inspect its actual prompt.'}</p>
    {openingOnly && <div className="studio-invitation"><strong>{openingOnly.label} · Experimental</strong>
      {prime ? <p>Each opportunity counts toward the run length, including quiet windows. When called, the writer can still stop before the first token.</p>
        : <p>The writer can stop at any time. A single token counts as a turn. Silence counts too, without adding an entry.</p>}
      <p>At {ONE_INVITATION_LIMIT.toLocaleString('en-US')} tokens, Scope saves the entry and marks the limit. The next turn can pick up mid-reply unless you send a note.</p>
    </div>}
    {!isContinuousNote(choices.invitation) && choices.returns !== 'latest' && <div className="studio-invitation"><strong>What survives rounding?</strong><p>{choices.entries < 9 ? 'Try 20 entries to allow time for multiple older entries to compete.' : 'After older entries compete, try Memory replay. Compare the same choice at five precisions without another model call.'}</p></div>}
  </aside>;
}

export default function OpenTimeSetup({ disabled, blocked, startNote, startLabel = 'Start', initial, initialSeed, onStart, modelsApi, topRight }: {
  disabled: boolean; initial?: OpenTimeChoices | null; initialSeed?: string; blocked?: string | null;
  startNote?: string; startLabel?: string; onStart: (config: SustainedConfig) => void;
  modelsApi?: InstalledModelsApi; topRight?: ReactNode;
}) {
  const [choices, setChoices] = useState(() => initialChoices(initial));
  const [seed, setSeed] = useState(initialSeed ?? DEFAULT_SUSTAINED_CONFIG.seed);
  const [models, setModels] = useState<InstalledModel[]>([]);
  const [writer, setWriter] = useState<BeneathWriterStatus | null>(null);
  const [busy, setBusy] = useState<'checking' | 'starting' | 'verifying' | null>(null);
  const [failure, setFailure] = useState('');
  const [manual, setManual] = useState(false);
  const epoch = useRef(0), edited = useRef(false);
  const id = useId(), metal = isMetalEndpoint(choices.endpoint);
  const verifyMetal = metal && isTauri() && !modelsApi;
  const locked = disabled || busy === 'verifying';
  const patch = (value: Partial<OpenTimeChoices>, constrain = false) => {
    edited.current = true;
    setChoices(current => constrain ? boundLoss({ ...current, ...value }) : { ...current, ...value });
  };

  // One owner for lookup, startup and refresh. A stale response cannot switch servers,
  // change the model or overwrite edits while the operator is setting up a run.
  const inspect = async (target: OpenTimeChoices, mode: 'discover' | 'start' | 'refresh' = 'refresh') => {
    const token = ++epoch.current;
    setBusy(mode === 'start' ? 'starting' : 'checking');
    setFailure(''); setWriter(null); setModels([]);
    try {
      if (mode === 'start') await startBeneathWriter(target.endpoint);
      if (token !== epoch.current) return;
      let found: InstalledModel[] | undefined;
      if (mode === 'discover') {
        const available = await listInstalledModels(METAL_ENDPOINT, modelsApi).catch(() => []);
        if (token !== epoch.current) return;
        if (!edited.current && available.some(m => !isLikelyEmbeddingModel(m.name))) {
          target = { ...forServer(target, METAL_ENDPOINT), entries: 20 };
          setChoices(target);
          found = available;
        }
      }
      found ??= await listInstalledModels(target.endpoint, modelsApi);
      if (token !== epoch.current) return;
      const writers = found.filter(m => !isLikelyEmbeddingModel(m.name));
      setModels(writers);
      if (!writers.length) setFailure('This server lists no writing models.');
      setChoices(current => current.endpoint === target.endpoint ? { ...current, model: chooseWriter(writers, current) } : current);
      if (isMetalEndpoint(target.endpoint) && !modelsApi) {
        const status = await readBeneathWriterStatus(target.endpoint);
        if (epoch.current === token) setWriter(status);
      }
    } catch (reason) {
      if (token === epoch.current) setFailure(errorText(reason));
    } finally {
      if (token === epoch.current) setBusy(null);
    }
  };
  useEffect(() => {
    if (modelsApi || isTauri()) void inspect(choices, initial ? 'refresh' : 'discover');
    return () => { ++epoch.current; };
  }, []);

  // A writer that was already generating when setup opened can become ready
  // without a manual refresh. This never starts a writer.
  useEffect(() => {
    if (!writer?.writing_turn || !metal) return;
    const timer = setTimeout(() => void inspect(choices), 5000);
    return () => clearTimeout(timer);
  }, [writer, metal, choices.endpoint]);

  const select = (endpoint: string, path?: OpenTimePresetId) => {
    const next = forServer(choices, endpoint, path);
    edited.current = true;
    setChoices(next); setManual(false);
    if (next.endpoint !== choices.endpoint && (modelsApi || isTauri())) void inspect(next);
  };
  const system = openTimeSystemOf(choices.invitation), note = openTimeTurnNoteOf(choices.invitation);
  const continuous = isContinuousNote(note);
  const prime = note === 'prime';
  const lengthLabel = prime ? 'Opportunities' : continuous ? 'Scheduled turns' : 'Entries to write';
  const { turnEvery, temperature, maximumSteps, pacedSeconds } = openTimeConditions(choices);
  const runNote = continuous
    ? `First turn at step ${turnEvery}. ${maximumSteps} steps including one final step for feedback. At ${formatSessionDuration(DEFAULT_SUSTAINED_CONFIG.paceMs / 1000)} per step, allow about ${formatSessionDuration(pacedSeconds)} plus writing and saving, up to 24 hours.`
    : `${choices.entries * turnEvery / 60} min of reservoir time, plus writing. The first turn is due at step ${turnEvery}.`;
  const missing = models.length > 0 && !models.some(m => m.name === choices.model);
  const error = openTimeError(choices) || (!/^(0|[1-9]\d{0,19})$/.test(seed) || BigInt(seed) > 18446744073709551615n ? 'Use an unsigned 64-bit integer for the seed.' : null)
    || (missing ? 'Select a model served at this address.' : null);
  const presetId = startingPoint(choices);
  const canLaunch = verifyMetal && !models.length;
  const writerBlock = verifyMetal && !busy && !failure ? metalWriterBlock(writer, choices.model, choices.invitation) : null;
  const resetWarning = writerBlock ? null : writerResetWarning(writer);
  const lossy = choices.loss !== 'whole' && choices.returns !== 'none';
  const status = busy === 'starting' ? 'Loading Metal…' : busy ? 'Checking…' : failure ? 'Unavailable'
    : writerBlock?.label ?? (models.length ? 'Connected' : 'Manual');
  const startDisabled = disabled || !!busy || !!error || !!blocked || (!!failure && metal) || !!writerBlock;
  useEffect(() => {
    if (busy === 'verifying' && (disabled || blocked)) {
      ++epoch.current;
      setBusy(null);
    }
  }, [disabled, blocked, busy]);

  const start = async () => {
    if (startDisabled) return;
    if (verifyMetal) {
      // Creating a run asks the shared writer to reset. Discovery may be stale.
      const token = ++epoch.current;
      setBusy('verifying');
      const fresh = await checkMetalAtStart(choices, readBeneathWriterStatus);
      if (token !== epoch.current) return;
      setWriter(fresh.writer);
      setBusy(null);
      if (!fresh.ready) return;
    }
    rememberWriter(choices);
    onStart({ ...openTimeConfig(choices), seed });
  };
  return <section className="open-time-setup" aria-labelledby={id + '-title'}>
    <div className="open-time-columns">
      <div className="open-time-choices">
        <header className="studio-heading">
          <h2 id={id + '-title'}>Open time</h2>
          <span data-ready={status === 'Connected'}>{status}</span>
        </header>
        <fieldset disabled={locked || busy === 'starting'}>
          <legend>Local writer</legend>
          <div className="studio-writer">
            <div className="studio-switch" role="group" aria-label="Local server">
              <button type="button" aria-pressed={metal} onClick={() => select(METAL_ENDPOINT)}>Metal</button>
              <button type="button" aria-pressed={!metal} onClick={() => select(OPEN_TIME_ENDPOINT)}>Ollama</button>
            </div>
            {models.length ? <select aria-label="Writing model" value={choices.model} onChange={e => patch({ model: e.target.value })}>
              {missing && <option value={choices.model} disabled>{choices.model} · unavailable</option>}
              {models.map(m => <option key={m.name} value={m.name}>{modelLabel(m)}</option>)}
            </select> : <input aria-label="Model · exact name" placeholder={metal ? 'Metal model name' : 'Exact model name'} value={choices.model} spellCheck={false} onChange={e => patch({ model: e.target.value })}/>}
            <button type="button" disabled={!!busy} onClick={() => void inspect(choices)}>Refresh</button>
          </div>
          <button type="button" className="studio-link" aria-expanded={manual} onClick={() => setManual(!manual)}>{choices.endpoint || 'Local address'} · {manual ? 'Done' : 'Edit'}</button>
          {manual && <label>Local address<input value={choices.endpoint} spellCheck={false} onChange={e => {
            ++epoch.current; edited.current = true; setBusy(null); setWriter(null); setModels([]); setFailure('');
            setChoices(forServer(choices, e.target.value));
          }}/></label>}
          {canLaunch && !busy && <div className="studio-connect"><button type="button" onClick={() => void inspect(choices, 'start')}>Start Metal writer</button><p>Loads local weights and may download missing files.</p></div>}
          {busy === 'starting' && <p role="status">Starting the local writer and checking its calibration. This can take several minutes.</p>}
          {failure && <p role="alert" className="studio-warning">{failure}</p>}
          {resetWarning && <p className="studio-warning">{resetWarning}</p>}
        </fieldset>
        <fieldset disabled={locked || busy === 'starting'}>
          <legend>Starting points</legend>
          <div className="studio-paths">
            {OPEN_TIME_PRESETS.map(p => <button key={p.id} type="button" data-metal={isContinuousNote(p.choices.invitation)} aria-pressed={presetId === p.id}
              title={p.id === 'prime' ? p.summary : p.choices.entries + (isContinuousNote(p.choices.invitation) ? ' turns · Metal' : ' entries · Ollama')}
              onClick={() => select(p.preferredEndpoint ?? choices.endpoint, p.id)}>
              <ReturnDiagram preset={p}/><strong>{paths[p.id][0]}</strong><small>{paths[p.id][1]}</small>
              <span className="studio-server">{isContinuousNote(p.choices.invitation) ? 'Metal' : 'Ollama'} · {p.choices.entries} {p.id === 'prime' ? 'opportunities' : isContinuousNote(p.choices.invitation) ? 'turns' : 'entries'}</span>
            </button>)}
          </div>
        </fieldset>
        <fieldset disabled={locked}>
          <legend>Writing conditions</legend>
          <div className="studio-pair">
            <label>Opening note<select value={note} onChange={e => patch({ invitation: openTimeInvitationFor(system, e.target.value as typeof note) })}>
              {OPEN_TIME_NOTE_OPTIONS.filter(o => metal || !isContinuousNote(o.id)).map(opt => <option key={opt.id} value={opt.id}>{opt.label}</option>)}
            </select></label>
            <label>System message<select disabled={continuous} value={system} onChange={e => patch({ invitation: openTimeInvitationFor(e.target.value as typeof system, note) })}>
              {OPEN_TIME_SYSTEM_OPTIONS.map(opt => <option key={opt.id} value={opt.id}>{opt.label}</option>)}
            </select></label>
            {continuous && <>
              <label>{prime ? 'Steps per opportunity' : 'Reservoir steps per turn'}<input type="number" min={1} max={1800} value={numberValue(turnEvery)} onChange={e => patch({ turnEvery: e.target.valueAsNumber })}/></label>
              <label>Temperature<input type="number" min={0} max={2} step="any" value={numberValue(temperature)} onChange={e => patch({ temperature: e.target.valueAsNumber })}/></label>
            </>}
            {!metal && <>
              <label>Earlier text<select value={choices.returns} onChange={e => patch({ returns: e.target.value as typeof choices.returns }, true)}>
                {Object.entries(returns).map(([key, title]) => <option key={key} value={key}>{title}</option>)}
              </select></label>
              <label>Fidelity<select value={choices.returns === 'none' ? 'whole' : choices.loss} disabled={choices.returns === 'none'}
                onChange={e => patch({ loss: e.target.value as typeof choices.loss }, true)}>
                {Object.entries(levels).map(([key, title]) => <option key={key} value={key}>{title}</option>)}
              </select></label>
              {lossy && <label>Keep whole through turn<input type="number" min={choices.loss === 'shards' ? 0 : 1} max={choices.entries - 1} value={numberValue(choices.lossAfterTurn)} onChange={e => patch({ lossAfterTurn: e.target.valueAsNumber })}/></label>}
              <div className="studio-ticks">
                <label><input type="checkbox" checked={choices.readings} onChange={e => patch({ readings: e.target.checked })}/>Include readings</label>
                {lossy && choices.loss !== 'shards' && <label><input type="checkbox" checked={choices.markGaps} onChange={e => patch({ markGaps: e.target.checked })}/>Mark gaps with ___</label>}
              </div>
            </>}
          </div>
          {continuous && <p>Temperature 0 picks the most likely token. At 1, the writer samples without rescaling the scores.</p>}
        </fieldset>
        <fieldset disabled={locked}>
          <legend>Run length</legend>
          <div className="studio-length">
            <div className="studio-switch" role="group" aria-label={continuous ? lengthLabel : 'Entry count'}>
              {[note === 'learned' || prime ? 12 : isOpeningOnlyNote(note) ? 8 : 5, 20, 40, 180].map(n => <button type="button" key={n} aria-pressed={choices.entries === n}
                onClick={() => patch({ entries: n }, true)}>{n}</button>)}
            </div>
            <label>{lengthLabel}<input type="number" min={2} max={360} value={numberValue(choices.entries)} onChange={e => patch({ entries: e.target.valueAsNumber }, true)}/></label>
            <label>Seed<input inputMode="numeric" value={seed} onChange={e => { edited.current = true; setSeed(e.target.value); }}/></label>
          </div>
          {(note === 'learned' || prime) && choices.entries === 2 && <p>Two turns can only warm up the layer. It takes at least a third turn to see it in use.</p>}
          {continuous && startNote && !error && <p>{runNote}</p>}
        </fieldset>
        <div className="open-time-start">
          <button type="button" className="primary-button" disabled={startDisabled} onClick={() => void start()}>{startLabel}</button>
          <p role="status">{blocked || (busy === 'verifying' ? 'Checking the Metal writer before starting…' : writerBlock?.message) || error || startNote || runNote}</p>
        </div>
      </div>
      <div className="open-time-right-rail"><Preview key={choices.invitation} choices={choices} writer={writer}/>{topRight}</div>
    </div>
  </section>;
}
