import { useId, useState } from 'react';
import { errorText } from './api';
import { DEFAULT_OPEN_TIME, OPEN_TIME_INVITATIONS, OPEN_TIME_LOSSES, OPEN_TIME_RETURNS, openTimeConfig, openTimeError, openTimePreview, type OpenTimeChoices } from './openTime';
import { listInstalledModels, modelLabel, type InstalledModel, type InstalledModelsApi } from './openTimeModels';
import type { SustainedConfig } from './myReservoirTypes';
import './openTime.css';

/**
 * The first screen (0.55.0): a model, a note, what comes back, what happens to it, and
 * how long. Everything else keeps the app's defaults and stays editable under
 * "All settings". Nothing contacts the local server until a button is pressed.
 */
export default function OpenTimeSetup({ disabled, blocked, onStart, modelsApi }: {
  disabled: boolean;
  /** Why a new session cannot be created right now, if it cannot. */
  blocked?: string | null;
  onStart: (config: SustainedConfig) => void;
  modelsApi?: InstalledModelsApi;
}) {
  const [choices, setChoices] = useState<OpenTimeChoices>(DEFAULT_OPEN_TIME);
  const [models, setModels] = useState<InstalledModel[] | null>(null), [looking, setLooking] = useState(false), [inventoryError, setInventoryError] = useState('');
  const id = useId(), patch = (value: Partial<OpenTimeChoices>) => setChoices(current => ({ ...current, ...value }));
  const error = openTimeError(choices), preview = openTimePreview(choices), lossy = choices.loss !== 'whole';
  const find = async () => {
    setLooking(true); setInventoryError('');
    try {
      const found = await listInstalledModels(choices.endpoint, modelsApi);
      setModels(found);
      if (found.length && !found.some(m => m.name === choices.model)) patch({ model: found[0].name });
      if (!found.length) setInventoryError('The server answered, but no model is installed. Install one with Ollama first.');
    } catch (failure) { setModels(null); setInventoryError(errorText(failure)); }
    finally { setLooking(false); }
  };
  const minutes = Math.round(choices.entries * 30 / 60);
  return <section className="open-time-setup" aria-labelledby={`${id}-title`}>
    <header>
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
    <fieldset disabled={disabled}>
      <legend>2 · The note it is given, every turn</legend>
      {OPEN_TIME_INVITATIONS.map(option => <label key={option.id} className="open-time-option">
        <input type="radio" name={`${id}-invitation`} checked={choices.invitation === option.id} onChange={() => patch({ invitation: option.id })}/>
        <span><strong>{option.label}</strong><q>{option.text}</q><small>{option.about}</small></span>
      </label>)}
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
      <div className="open-time-row">{OPEN_TIME_LOSSES.map(option => <label key={option.id} className="open-time-chip">
        <input type="radio" name={`${id}-loss`} checked={choices.loss === option.id} onChange={() => patch({ loss: option.id })}/>{option.label}
      </label>)}</div>
      {lossy && <div className="open-time-row">
        <label className="open-time-inline">starting after turn<input type="number" min={1} max={359} step={1} value={Number.isFinite(choices.lossAfterTurn) ? choices.lossAfterTurn : ''} onChange={event => patch({ lossAfterTurn: event.target.value === '' ? Number.NaN : Number(event.target.value) })}/></label>
        <label className="open-time-chip"><input type="checkbox" checked={choices.markGaps} onChange={event => patch({ markGaps: event.target.checked })}/>Leave ___ where each word was</label>
      </div>}
      <p className="my-reservoir-small">{lossy ? 'Until then every entry comes back as written. After it, each word is left out by chance, a different draw every turn. Nothing tells the model that words are missing.' : 'Every entry comes back exactly as it was written.'}</p>
    </fieldset>
    <fieldset disabled={disabled}>
      <legend>5 · How long</legend>
      <label className="open-time-inline">Entries to write<input type="number" min={2} max={360} step={1} value={Number.isFinite(choices.entries) ? choices.entries : ''} onChange={event => patch({ entries: event.target.value === '' ? Number.NaN : Number(event.target.value) })}/></label>
      <p className="my-reservoir-small">An entry is due every 30 reservoir steps, one step a second: about {Number.isFinite(minutes) ? minutes : '…'} minutes of reservoir time, plus the time the model takes to write.</p>
    </fieldset>
    <div className="my-reservoir-actions">
      <button type="button" className="primary-button" disabled={disabled || !!error || !!blocked} onClick={() => onStart(openTimeConfig(choices))}>Create and start</button>
      <p className="my-reservoir-small" role="status">{blocked || error || 'Creates the session and starts it. The first entry arrives after 30 steps.'}</p>
    </div>
    <details className="open-time-preview">
      <summary>Exactly what the model is sent</summary>
      <h3>Standing text (the system message)</h3>
      {preview.system ? <pre tabIndex={0}>{preview.system}</pre> : <p>None.</p>}
      <h3>First turn</h3>
      <pre tabIndex={0}>{preview.first}</pre>
      <h3>Every later turn</h3>
      <pre tabIndex={0}>{preview.later}</pre>
      <p>No measurement, number or description of the reservoir is sent. With words missing, the bracketed text arrives thinned and is not labelled as such. Each saved entry keeps the exact prompt it was written under.</p>
    </details>
  </section>;
}
