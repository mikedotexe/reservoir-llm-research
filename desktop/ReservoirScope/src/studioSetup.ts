import { continuousLabel, DEFAULT_OPEN_TIME, isContinuousNote, isOpeningOnlyNote, isMetalEndpoint, OPEN_TIME_ENDPOINT, OPEN_TIME_PRESETS, type OpenTimeChoices, type OpenTimeInvitation, type OpenTimePresetId } from './openTime';
import { isLikelyEmbeddingModel, pickPreferredWriterModel, type InstalledModel } from './openTimeModels';
import type { BeneathWriterStatus } from './myReservoirTypes';

export const METAL_ENDPOINT = 'http://127.0.0.1:11435';
export { isMetalEndpoint } from './openTime';
export const preset = (id: OpenTimePresetId) => OPEN_TIME_PRESETS.find(p => p.id === id)!;

/** A silent opening can establish a session before the writer reports a turn. */
export function writerResetWarning(writer: BeneathWriterStatus | null): string | null {
  const turns = writer?.turns ?? 0;
  if (!turns && !writer?.session) return null;
  const existing = turns ? `${turns} ${turns === 1 ? 'turn' : 'turns'}` : 'an existing session';
  return `The connected writer has ${existing}. Starting a new run requests a reset of its context.`;
}

// A listing confirms an installed model. Only the writer reports its current activity.
export function metalWriterBlock(writer: BeneathWriterStatus | null, model: string, invitation?: OpenTimeInvitation) {
  if (!writer) return { label: 'Unavailable', message: 'Metal writer status is unavailable. Refresh to check again.' };
  if (typeof writer.writing_turn === 'number' && writer.writing_turn > 0) {
    return { label: 'Busy', message: 'The Metal writer is busy. Checking again automatically…' };
  }
  if (writer.writing_turn !== null || typeof writer.served_name !== 'string' || !writer.served_name.trim()) {
    return { label: 'Unverified', message: 'The Metal writer must report its model name and idle status. Refresh after updating the writer.' };
  }
  if (writer.served_name !== model) {
    return { label: 'Model changed', message: `The Metal writer is serving ${writer.served_name}. Refresh and select the model it serves.` };
  }
  const learned = invitation === 'learned' || invitation === 'prime';
  if (learned && writer.engine !== 'chronotope3d') {
    return { label: 'Update writer', message: continuousLabel(invitation) + ' requires the chronotope3d Metal writer. The connected writer does not report that engine.' };
  }
  if (isContinuousNote(invitation) && (writer.model_only_start !== true || writer.model_only_flow !== 1
    || (isOpeningOnlyNote(invitation) && writer.one_invitation !== 1)
    || ((invitation === 'page' || learned) && writer.open_page !== 1)
    || (learned && writer.learned_memory !== 1)
    || (invitation === 'prime' && writer.prime_mover !== 1)
    || !['chronotope3d', 'torus3d'].includes(writer.engine ?? ''))) {
    return { label: 'Update writer', message: continuousLabel(invitation) + ' needs the continuous Metal writer bundled with this version of Reservoir Scope. The connected writer does not report support.' };
  }
  return null;
}

export async function checkMetalAtStart(
  choices: OpenTimeChoices,
  read: (endpoint: string) => Promise<BeneathWriterStatus | null>,
) {
  const writer = await read(choices.endpoint).catch(() => null);
  return { writer, ready: !metalWriterBlock(writer, choices.model, choices.invitation) };
}

export function boundLoss(c: OpenTimeChoices): OpenTimeChoices {
  if (c.loss === 'whole' || c.returns === 'none' || !(c.entries >= 2)) return c;
  const min = c.loss === 'shards' ? 0 : 1;
  return { ...c, lossAfterTurn: Math.max(min, Math.min(c.lossAfterTurn, c.entries - 1)) };
}

export function initialChoices(initial?: OpenTimeChoices | null) {
  const current = initial ?? DEFAULT_OPEN_TIME;
  return isMetalEndpoint(current.endpoint) ? { ...current, returns: 'none' as const, readings: false, loss: 'whole' as const } : current;
}

export function forServer(current: OpenTimeChoices, endpoint: string, id?: OpenTimePresetId): OpenTimeChoices {
  const metal = isMetalEndpoint(endpoint);
  const same = current.endpoint.replace(/\/$/, '') === endpoint.replace(/\/$/, '');
  const next = id ? preset(id).choices
    : metal && !isMetalEndpoint(current.endpoint) ? { ...preset('torus-long-run').choices, entries: current.entries }
    : !metal && isMetalEndpoint(current.endpoint) ? { ...preset('open-room').choices, entries: current.entries }
    : current;
  // Selecting a preset resets optional Continuous overrides, refreshing the same server keeps them.
  return boundLoss({ ...next, endpoint, model: same ? current.model : '' });
}

const modelKey = (url: string) => 'reservoir.openTimeModel.' + url.replace(/\/$/, '');
export function rememberWriter(choices: OpenTimeChoices) {
  try { window.localStorage.setItem(modelKey(choices.endpoint), choices.model); } catch { /* optional preference */ }
}

export function chooseWriter(models: InstalledModel[], current: OpenTimeChoices): string {
  // Never silently replace a writer copied from a previous run.
  if (current.model) return current.model;
  try {
    const stored = window.localStorage.getItem(modelKey(current.endpoint))
      ?? (current.endpoint === OPEN_TIME_ENDPOINT ? window.localStorage.getItem('reservoir.openTimeModel') : null);
    if (stored && !isLikelyEmbeddingModel(stored) && models.some(m => m.name === stored)) return stored;
  } catch { /* optional preference */ }
  return pickPreferredWriterModel(models) ?? '';
}

// A starting point describes the writing conditions. Editing the duration or seed
// doesn't switch paths and a manual server never claims to be the bundled writer.
export function startingPoint(choices: OpenTimeChoices): OpenTimePresetId | null {
  return OPEN_TIME_PRESETS.find(p => {
    const c = p.choices;
    return isMetalEndpoint(choices.endpoint) === isContinuousNote(c.invitation)
      && choices.invitation === c.invitation && choices.returns === c.returns && choices.readings === c.readings
      && (choices.returns === 'none' || (choices.loss === c.loss && choices.lossAfterTurn === c.lossAfterTurn
        && choices.markGaps === c.markGaps));
  })?.id ?? null;
}
