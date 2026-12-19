import { useId, useState } from 'react';
import { errorText } from './api';
import { activeOpenTimePreset, DEFAULT_OPEN_TIME, OPEN_TIME_INVITATIONS, OPEN_TIME_LOSSES, OPEN_TIME_PRESETS, OPEN_TIME_RETURNS, OPEN_TIME_STANDING_OPENING, openTimeConfig, openTimeError, openTimeLossToggle, openTimePreview, openTimeReservoirNote, openTimeSentNote, type OpenTimeChoices, type OpenTimeLoss } from './openTime';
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
export default function OpenTimeSetup({ disabled, blocked, startNote, initial, onStart, modelsApi }: {
  disabled: boolean;
  /** The choices to begin from, such as those of the run just read; the defaults otherwise. */
  initial?: OpenTimeChoices | null;
  /** Why a new session cannot be created right now, if it cannot. */
  blocked?: string | null;
  /** What pressing the button does, when that is more than creating and starting. */
  startNote?: string;
  onStart: (config: SustainedConfig) => void;
  modelsApi?: InstalledModelsApi;
}) {
  const [choices, setChoices] = useState<OpenTimeChoices>(initial ?? DEFAULT_OPEN_TIME);
  // The amount last chosen, so that clearing the tick and setting it again brings it back.
  const [lastLoss, setLastLoss] = useState<OpenTimeLoss>(initial && initial.loss !== 'whole' ? initial.loss : 'some');
  const [models, setModels] = useState<InstalledModel[] | null>(null), [looking, setLooking] = useState(false), [inventoryError, setInventoryError] = useState('');
  const [fineTuneOpen, setFineTuneOpen] = useState(() => initial ? activeOpenTimePreset(initial) === null : false);
  const id = useId(), patch = (value: Partial<OpenTimeChoices>) => setChoices(current => ({ ...current, ...value }));
  const error = openTimeError(choices), preview = openTimePreview(choices), lossy = choices.loss !== 'whole';
  const presetId = activeOpenTimePreset(choices);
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
    <header>
      <h2 id={`${id}-title`}>Open time</h2>
      <p>A model on this computer is given a short note and time of its own. Each turn, something it wrote before comes back to it. After a while, words go missing from what comes back. A reservoir hears every entry and can recall an older one.</p>
    </header>
    <div className="open-time-columns">
    <div className="open-time-choices">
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
      <legend>2 · Shortlist preset</legend>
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
            <small>{preset.summary}</small>
          </button>
        ))}
      </div>
      <div className="open-time-customize-bar">
        <button
          type="button"
          className="text-button open-time-customize-toggle"
          aria-expanded={fineTuneOpen}
          onClick={() => setFineTuneOpen(open => !open)}
        >
          {fineTuneOpen ? 'Hide note, memory & length settings' : `Customize note, memory & length${presetId === null ? ' · custom' : ''}`}
        </button>
      </div>
    </fieldset>
    <div className="open-time-fine-tune" data-open={fineTuneOpen}>
    <fieldset disabled={disabled}>
      <legend>Note · every turn</legend>
      {OPEN_TIME_INVITATIONS.map(option => <label key={option.id} className="open-time-option">
        <input type="radio" name={`${id}-invitation`} checked={choices.invitation === option.id} onChange={() => patch({ invitation: option.id })}/>
        {/* 0.55.1: each row shows what is its own. The second sends the first's note, so it shows what it adds. */}
        <span><strong>{option.label}</strong>{option.standing
          ? <span className="open-time-adds">The same note, sent under a standing text (a system message) that begins: <q>{OPEN_TIME_STANDING_OPENING}</q></span>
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
    </div>
    <aside className="open-time-preview" aria-labelledby={`${id}-sent`}>
      <h3 id={`${id}-sent`}>Exactly what the model is sent</h3>
      <h4>Standing text (the system message)</h4>
      {preview.system ? <pre tabIndex={0}>{preview.system}</pre> : <p>None.</p>}
      <h4>First turn</h4>
      <pre tabIndex={0}>{preview.first}</pre>
      <h4>Every later turn</h4>
      <pre tabIndex={0}>{preview.later}</pre>
      <p>{openTimeSentNote(choices)} {openTimeReservoirNote(choices)} Each saved entry keeps the exact prompt it was written under.</p>
    </aside>
    <div className="my-reservoir-actions open-time-start">
      <button type="button" className="primary-button" disabled={disabled || !!error || !!blocked} onClick={() => onStart(openTimeConfig(choices))}>Create and start</button>
      <p className="my-reservoir-small" role="status">{blocked || error || startNote || 'Creates the session and starts it. The first entry arrives after 30 steps.'}</p>
    </div>
    </div>
  </section>;
}
