import { useEffect, useId, useState, type ReactNode } from 'react';
import { errorText } from './api';
import { activeOpenTimePreset, DEFAULT_OPEN_TIME, OPEN_TIME_AGENDA_CANCELLED, OPEN_TIME_INVITATIONS, OPEN_TIME_LOSSES, OPEN_TIME_NOTE_OPTIONS, OPEN_TIME_PRESETS, OPEN_TIME_RETURNS, OPEN_TIME_STANDING_OPENING, OPEN_TIME_SYSTEM_OPTIONS, openTimeConfig, openTimeError, openTimeInvitationFor, openTimeLossToggle, openTimePreview, openTimeReservoirNote, openTimeSentNote, openTimeSystemOf, openTimeTurnNoteOf, type OpenTimeChoices, type OpenTimeLoss } from './openTime';
import { isLikelyEmbeddingModel, listInstalledModels, modelLabel, pickPreferredWriterModel, type InstalledModel, type InstalledModelsApi } from './openTimeModels';
import type { SustainedConfig } from './myReservoirTypes';
import './openTime.css';

/**
 * The first screen (0.55.0): a model, a note, what comes back, what happens to it, and
 * how long. Everything else keeps the app's defaults and stays editable under
 * "All settings". Nothing contacts the local server until a button is pressed.
 * 0.55.1: exactly what the model is sent stands beside the choices and follows them.
 * 0.57.0: two things are a tick each: words going missing from what comes back, and the
 * reservoir's readings sent after the note.
 */
const LAST_MODEL_KEY = 'reservoir.openTimeModel';
function readRememberedModel(): string {
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      const saved = window.localStorage.getItem(LAST_MODEL_KEY)?.trim() ?? '';
      if (saved && !isLikelyEmbeddingModel(saved)) return saved;
    }
  } catch { /* ignore */ }
  return '';
}
function rememberModel(model: string) {
  try {
    if (typeof window !== 'undefined' && window.localStorage && model.trim() && !isLikelyEmbeddingModel(model.trim())) {
      window.localStorage.setItem(LAST_MODEL_KEY, model.trim());
    }
  } catch { /* ignore */ }
}

export default function OpenTimeSetup({ disabled, blocked, startNote, initial, onStart, modelsApi, topRight }: {
  disabled: boolean;
  /** The choices to begin from, such as those of the run just read; the defaults otherwise. */
  initial?: OpenTimeChoices | null;
  /** Why a new session cannot be created right now, if it cannot. */
  blocked?: string | null;
  /** What pressing the button does, when that is more than creating and starting. */
  startNote?: string;
  onStart: (config: SustainedConfig) => void;
  modelsApi?: InstalledModelsApi;
  /** Optional upper-right companion slot on the landing screen (e.g. Your saved runs). */
  topRight?: ReactNode;
}) {
  const [choices, setChoices] = useState<OpenTimeChoices>(() => {
    if (initial) return initial;
    const remembered = readRememberedModel();
    return remembered ? { ...DEFAULT_OPEN_TIME, model: remembered } : DEFAULT_OPEN_TIME;
  });
  // The amount last chosen, so that clearing the tick and setting it again brings it back.
  const [lastLoss, setLastLoss] = useState<OpenTimeLoss>(initial && initial.loss !== 'whole' ? initial.loss : 'some');
  const [models, setModels] = useState<InstalledModel[] | null>(null), [looking, setLooking] = useState(false), [inventoryError, setInventoryError] = useState('');
  const [fineTuneOpen, setFineTuneOpen] = useState(() => initial ? activeOpenTimePreset(initial) === null : false);
  const id = useId();
  const patch = (value: Partial<OpenTimeChoices>) => setChoices(current => {
    const next = { ...current, ...value };
    if (value.model !== undefined && value.model.trim()) rememberModel(value.model);
    return next;
  });
  const error = openTimeError(choices), preview = openTimePreview(choices), lossy = choices.loss !== 'whole';
  const presetId = activeOpenTimePreset(choices);
  const systemId = openTimeSystemOf(choices.invitation), turnNoteId = openTimeTurnNoteOf(choices.invitation);
  // Silently query local Ollama on mount so an installed model is ready and Start is enabled immediately.
  useEffect(() => {
    let alive = true;
    listInstalledModels(choices.endpoint, modelsApi)
      .then(found => {
        if (!alive || !found.length) return;
        setModels(found);
        setChoices(current => {
          const currentOk = current.model && found.some(m => m.name === current.model && !isLikelyEmbeddingModel(m.name));
          if (currentOk) return current;
          const remembered = readRememberedModel();
          const rememberedOk = remembered && found.some(m => m.name === remembered && !isLikelyEmbeddingModel(m.name));
          const chosenModel = rememberedOk ? remembered : pickPreferredWriterModel(found);
          if (!chosenModel) return current;
          rememberModel(chosenModel);
          return { ...current, model: chosenModel };
        });
      })
      .catch(() => { /* stay quiet until user explicitly clicks Find installed models */ });
    return () => { alive = false; };
  }, []);
  const find = async () => {
    setLooking(true); setInventoryError('');
    try {
      const found = await listInstalledModels(choices.endpoint, modelsApi);
      setModels(found);
      if (!found.length) {
        setInventoryError('The server answered, but no model is installed. Pull one with Ollama first (for example: ollama pull gemma4:12b).');
      } else {
        const currentOk = found.some(m => m.name === choices.model && !isLikelyEmbeddingModel(m.name));
        if (!currentOk) {
          const preferred = pickPreferredWriterModel(found);
          if (preferred) patch({ model: preferred });
          else setInventoryError('Only embedding models were found on this server. Pull a writing model first (for example: ollama pull gemma4:12b).');
        }
      }
    } catch (failure) { setModels(null); setInventoryError(errorText(failure)); }
    finally { setLooking(false); }
  };
  const minutes = Math.round(choices.entries * 30 / 60);
  return <section className="open-time-setup" aria-labelledby={`${id}-title`}>
    <div className="open-time-columns">
    <div className="open-time-choices">
    <header className="open-time-header">
      <h2 id={`${id}-title`}>Open time</h2>
      <p>A model on this computer is given a short note and time of its own. Each turn, something it wrote before comes back to it. After a while, words go missing from what comes back. A reservoir hears every entry and can recall an older one.</p>
    </header>
    <fieldset disabled={disabled}>
      <legend>1 · The model</legend>
      <div className="open-time-model">
        <label>Local Ollama address<input value={choices.endpoint} spellCheck={false} autoComplete="off" onChange={event => { setModels(null); patch({ endpoint: event.target.value }); }}/></label>
        <button type="button" disabled={looking} onClick={() => void find()}>{looking ? 'Looking…' : 'Find installed models'}</button>
        {models?.length
          ? <label>Model<select value={choices.model} onChange={event => patch({ model: event.target.value })}>{models.map(m => <option key={m.name} value={m.name}>{modelLabel(m)}</option>)}</select></label>
          : <label>Model · exact name<input value={choices.model} placeholder="gemma4:12b" spellCheck={false} autoComplete="off" onChange={event => patch({ model: event.target.value })}/></label>}
      </div>
      {inventoryError && <p role="alert" className="my-reservoir-error">{inventoryError}</p>}
      <p className="my-reservoir-small">Finding models reads the local server’s list. It starts nothing, downloads nothing and generates no text. Pick a model that writes; an embedding model in the list cannot.</p>
    </fieldset>
    <fieldset disabled={disabled} className="open-time-presets-fieldset">
      <legend>2 · Shortlist &amp; prompt toggles</legend>
      <div className="open-time-presets" role="group" aria-label="Open time presets">
        {OPEN_TIME_PRESETS.map(preset => (
          <button
            key={preset.id}
            type="button"
            className="open-time-preset"
            aria-pressed={presetId === preset.id}
            onClick={() => {
              if (preset.choices.loss !== 'whole') setLastLoss(preset.choices.loss);
              patch(preset.choices);
            }}
          >
            <span className="open-time-preset-head">
              <strong>{preset.label}</strong>
              {preset.tag && <span className="open-time-preset-tag">{preset.tag}</span>}
            </span>
            <span className="open-time-preset-lines">
              {preset.lines.map(line => (
                <span key={line}>{line}</span>
              ))}
            </span>
          </button>
        ))}
      </div>
      <div className="open-time-toggles" aria-label="Point-and-click prompt and coupling toggles">
        <div className="open-time-toggle-row" role="group" aria-label="System prompt">
          <span className="open-time-toggle-label">System prompt</span>
          <div className="open-time-pill-group">
            {OPEN_TIME_SYSTEM_OPTIONS.map(opt => (
              <button
                key={opt.id}
                type="button"
                className="open-time-pill"
                aria-pressed={systemId === opt.id}
                onClick={() => patch({ invitation: openTimeInvitationFor(opt.id, turnNoteId) })}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
        <div className="open-time-toggle-row" role="group" aria-label="Turn note">
          <span className="open-time-toggle-label">Turn note</span>
          <div className="open-time-pill-group">
            {OPEN_TIME_NOTE_OPTIONS.map(opt => (
              <button
                key={opt.id}
                type="button"
                className="open-time-pill"
                aria-pressed={turnNoteId === opt.id}
                onClick={() => patch({ invitation: openTimeInvitationFor(systemId, opt.id) })}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
        <div className="open-time-toggle-row" role="group" aria-label="Coupling and returning entries">
          <span className="open-time-toggle-label">Coupling</span>
          <div className="open-time-pill-group">
            <button
              type="button"
              className="open-time-pill"
              aria-pressed={choices.readings}
              onClick={() => patch({ readings: !choices.readings })}
            >
              {choices.readings ? '✓ ' : ''}Reservoir readings
            </button>
            <button
              type="button"
              className="open-time-pill"
              aria-pressed={lossy}
              onClick={() => patch({ loss: openTimeLossToggle(!lossy, lastLoss) })}
            >
              {lossy ? '✓ ' : ''}Lossy prior entries
            </button>
          </div>
        </div>
      </div>
      <div className="open-time-customize-bar">
        <button
          type="button"
          className="text-button open-time-customize-toggle"
          aria-expanded={fineTuneOpen}
          onClick={() => setFineTuneOpen(open => !open)}
        >
          {fineTuneOpen ? 'Hide memory, gap & length options' : `Memory, gap & length options · ${choices.entries} entries${presetId === null ? ' · custom' : ''}`}
        </button>
      </div>
    </fieldset>
    <div className="open-time-fine-tune" data-open={fineTuneOpen}>
    <fieldset disabled={disabled}>
      <legend>Note · every turn</legend>
      {OPEN_TIME_INVITATIONS.map(option => <label key={option.id} className="open-time-option">
        <input type="radio" name={`${id}-invitation`} checked={choices.invitation === option.id} onChange={() => patch({ invitation: option.id })}/>
        {/* 0.55.1: each row shows what is its own. The second sends the first's note, so it shows what it adds. */}
        <span><strong>{option.label}</strong>{option.id === 'contract'
          ? <span className="open-time-adds">The same note, sent under a standing text (a system message) that begins: <q>{OPEN_TIME_STANDING_OPENING}</q></span>
          : option.system === OPEN_TIME_AGENDA_CANCELLED
          ? <span className="open-time-adds">Sent under system message <code>automated_message: agenda: cancelled</code> · turn note: <q>{option.text}</q></span>
          : <q>{option.text}</q>}<small>{option.about}</small></span>
      </label>)}
      <label className="open-time-option open-time-tick">
        <input type="checkbox" checked={choices.readings} onChange={event => patch({ readings: event.target.checked })}/>
        <span><strong>Then the reservoir’s readings</strong><small>After the note comes a line of three hyphens, then a few short lines of numbers from the reservoir. The note still comes first, and nothing asks the model to use the numbers. Left clear, nothing of the reservoir is sent.</small></span>
      </label>
    </fieldset>
    <fieldset disabled={disabled}>
      <legend>3 · What comes back each turn</legend>
      {OPEN_TIME_RETURNS.map(option => <label key={option.id} className="open-time-option">
        <input type="radio" name={`${id}-returns`} checked={choices.returns === option.id} onChange={() => patch({ returns: option.id })}/>
        <span><strong>{option.label}</strong><small>{option.about}</small></span>
      </label>)}
    </fieldset>
    <fieldset disabled={disabled}>
      <legend>4 · What happens to it</legend>
      <label className="open-time-option open-time-tick">
        <input type="checkbox" checked={lossy} onChange={event => patch({ loss: openTimeLossToggle(event.target.checked, lastLoss) })}/>
        <span><strong>Words go missing from it</strong><small>Left clear, every entry comes back exactly as it was written.</small></span>
      </label>
      {lossy && <div className="open-time-row">{OPEN_TIME_LOSSES.filter(option => option.id !== 'whole').map(option => <label key={option.id} className="open-time-chip">
        <input type="radio" name={`${id}-loss`} checked={choices.loss === option.id} onChange={() => { setLastLoss(option.id); patch({ loss: option.id }); }}/>{option.label}
      </label>)}</div>}
      {lossy && <div className="open-time-row">
        <label className="open-time-inline">starting after turn<input type="number" min={1} max={359} step={1} value={Number.isFinite(choices.lossAfterTurn) ? choices.lossAfterTurn : ''} onChange={event => patch({ lossAfterTurn: event.target.value === '' ? Number.NaN : Number(event.target.value) })}/></label>
        <label className="open-time-chip"><input type="checkbox" checked={choices.markGaps} onChange={event => patch({ markGaps: event.target.checked })}/>Leave ___ where each word was</label>
      </div>}
      {lossy && <p className="my-reservoir-small">Until then every entry comes back as written. After it, each word is left out by chance, a different draw every turn. Nothing tells the model that words are missing.</p>}
    </fieldset>
    <fieldset disabled={disabled}>
      <legend>How long</legend>
      <label className="open-time-inline">Entries to write<input type="number" min={2} max={360} step={1} value={Number.isFinite(choices.entries) ? choices.entries : ''} onChange={event => patch({ entries: event.target.value === '' ? Number.NaN : Number(event.target.value) })}/></label>
      <p className="my-reservoir-small">An entry is due every 30 reservoir steps, one step a second: about {Number.isFinite(minutes) ? minutes : '…'} minutes of reservoir time, plus the time the model takes to write.</p>
    </fieldset>
    </div>
    <div className="my-reservoir-actions open-time-start">
      <button type="button" className="primary-button" disabled={disabled || !!error || !!blocked} onClick={() => { rememberModel(choices.model); onStart(openTimeConfig(choices)); }}>Start</button>
      <p className="my-reservoir-small" role="status">{blocked || error || startNote || 'First entry writes after 30 reservoir steps.'}</p>
    </div>
    </div>
    <div className="open-time-right-rail">
      {topRight}
      <aside className="open-time-preview" aria-labelledby={`${id}-sent`}>
        <h3 id={`${id}-sent`}>Exactly what the model is sent</h3>
        <h4>System prompt (standing text)</h4>
        {preview.system ? <pre tabIndex={0}>{preview.system}</pre> : <p>None (empty — no system prompt sent).</p>}
        <h4>First turn</h4>
        <pre tabIndex={0}>{preview.first}</pre>
        <h4>Every later turn</h4>
        <pre tabIndex={0}>{preview.later}</pre>
        <p>{openTimeSentNote(choices)} {openTimeReservoirNote(choices)} Each saved entry keeps the exact prompt it was written under.</p>
      </aside>
    </div>
    </div>
  </section>;
}
