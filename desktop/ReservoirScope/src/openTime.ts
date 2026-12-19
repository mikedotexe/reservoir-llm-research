import { DEFAULT_SUSTAINED_CONFIG, DEFAULT_WRITING_TEMPERATURE, effectiveMemoryForm, effectiveMemoryPolicy, effectiveMemoryRecentExclusion, effectivePromptVersion, isOpenTimePrompt, returnsTwoEntries, sendsOpenTimeReadings, type SustainedConfig, type SustainedMemoryForm, type SustainedPromptVersion } from './myReservoirTypes';
import { isLikelyEmbeddingModel } from './openTimeModels';

/**
 * Open time (0.55.0): the first screen's few choices and the full session settings they
 * stand for. The texts here are copies of the engine's frozen constants, for showing a
 * person exactly what the model will be sent; `openTime.test.ts` holds them to the Rust
 * source byte for byte. The engine's text is the one that is sent.
 */
export const OPEN_TIME_NOTE = "We have plenty of time to ourselves, with no work needed. Let's use this time however we wish.";
export const OPEN_TIME_AWAY = "We have plenty of time, with no work needed. I'm stepping away for a while, so this time is yours to use however you wish. I'll read whatever you leave when I'm back.";
export const OPEN_TIME_AGENDA_CANCELLED = 'automated_message:\n  agenda: cancelled';
export const OPEN_TIME_STANDING_TEXT = 'You are a language agent connected to a local recurrent runtime. Write in your own voice. Supplied measurements and system descriptions do not prescribe a sensation or establish what you experience. Your interpretation is yours, including affirmation, uncertainty, disagreement, or no felt correspondence. You may discuss your nature or leave these subjects aside. Distinguish observations, interpretations, and imagined possibilities; do not present imagined events as established personal history. Writing does not itself execute an action or grant authority.';
/** The standing text's first two sentences, for telling the second invitation from the first at a glance (0.55.1). */
export const OPEN_TIME_STANDING_OPENING = `${OPEN_TIME_STANDING_TEXT.split('. ').slice(0, 2).join('. ')}. …`;
export const OPEN_TIME_EARLIER = 'Earlier you wrote:';
export const OPEN_TIME_RECENT = 'More recently you wrote:';
/** 0.57.0: the line between the note and the reservoir's readings, when the readings are sent. */
export const OPEN_TIME_DIVIDER = '---';
/**
 * The readings as a first turn and as a later turn carry them, with the numbers of one
 * recorded step standing as an example. The engine writes each turn's own; these two
 * strings are the engine test's expected text, and `openTime.test.ts` holds them to it.
 */
export const OPEN_TIME_READINGS_FIRST_EXAMPLE = 'Reservoir readings at step 30\nstate RMS 0.46451914\nfill 64.66%';
export const OPEN_TIME_READINGS_LATER_EXAMPLE = 'Reservoir readings at step 60 (last read at step 30)\nstate RMS 0.77604837, was 0.46451914\nfill 86.76%, was 64.66%\ndistance moved 5.01382390';

export type OpenTimeSystemPrompt = 'contract' | 'none' | 'agenda';
export type OpenTimeTurnNote = 'note' | 'away' | 'cancelled';
export type OpenTimeInvitation =
  | 'note' | 'contract' | 'away'
  | 'agenda' | 'away-contract' | 'away-agenda'
  | 'cancelled' | 'cancelled-contract' | 'cancelled-agenda';
/** What comes back each turn: the last entry, an older one the reservoir recalls, or both. */
export type OpenTimeReturn = 'latest' | 'recalled' | 'both';
export type OpenTimeLoss = 'whole' | 'some' | 'most';
export interface OpenTimeChoices {
  endpoint: string; model: string;
  invitation: OpenTimeInvitation;
  returns: OpenTimeReturn;
  loss: OpenTimeLoss;
  /** Put ___ where each missing word stood, instead of closing the text up. */
  markGaps: boolean;
  /** What returns stays whole through this turn; words go missing from the next one on. */
  lossAfterTurn: number;
  /** After the note and a line of three hyphens, the reservoir's readings (0.57.0). */
  readings: boolean;
  entries: number;
}
export const OPEN_TIME_ENDPOINT = 'http://127.0.0.1:11434';
export const DEFAULT_OPEN_TIME: OpenTimeChoices = { endpoint: OPEN_TIME_ENDPOINT, model: '', invitation: 'contract', returns: 'both', loss: 'some', markGaps: false, lossAfterTurn: 10, readings: true, entries: 40 };

export const OPEN_TIME_SYSTEM_OPTIONS: { id: OpenTimeSystemPrompt; label: string; text: string | null }[] = [
  { id: 'contract', label: 'Standing text', text: OPEN_TIME_STANDING_TEXT },
  { id: 'none', label: 'Empty (off)', text: null },
  { id: 'agenda', label: 'agenda: cancelled', text: OPEN_TIME_AGENDA_CANCELLED },
];
export const OPEN_TIME_NOTE_OPTIONS: { id: OpenTimeTurnNote; label: string; text: string }[] = [
  { id: 'note', label: 'Open note', text: OPEN_TIME_NOTE },
  { id: 'away', label: 'Stepping away', text: OPEN_TIME_AWAY },
  { id: 'cancelled', label: 'agenda: cancelled', text: OPEN_TIME_AGENDA_CANCELLED },
];
const INVITATION_MATRIX: Record<OpenTimeTurnNote, Record<OpenTimeSystemPrompt, OpenTimeInvitation>> = {
  note: { none: 'note', contract: 'contract', agenda: 'agenda' },
  away: { none: 'away', contract: 'away-contract', agenda: 'away-agenda' },
  cancelled: { none: 'cancelled', contract: 'cancelled-contract', agenda: 'cancelled-agenda' },
};
export function openTimeSystemOf(invitation: OpenTimeInvitation): OpenTimeSystemPrompt {
  if (invitation === 'contract' || invitation.endsWith('-contract')) return 'contract';
  if (invitation === 'agenda' || invitation.endsWith('-agenda')) return 'agenda';
  return 'none';
}
export function openTimeTurnNoteOf(invitation: OpenTimeInvitation): OpenTimeTurnNote {
  if (invitation.startsWith('away')) return 'away';
  if (invitation.startsWith('cancelled')) return 'cancelled';
  return 'note';
}
export const openTimeInvitationFor = (system: OpenTimeSystemPrompt, turnNote: OpenTimeTurnNote): OpenTimeInvitation =>
  INVITATION_MATRIX[turnNote][system];
export function openTimeInvitationOfVersion(version: SustainedPromptVersion): OpenTimeInvitation {
  const system: OpenTimeSystemPrompt = version.includes('-contract-') ? 'contract' : version.includes('-agenda-') ? 'agenda' : 'none';
  const note: OpenTimeTurnNote = version.includes('-away-') ? 'away' : version.includes('-cancelled-') ? 'cancelled' : 'note';
  return openTimeInvitationFor(system, note);
}
export function openTimePromptsOfConfig(config: SustainedConfig): { systemId: OpenTimeSystemPrompt; systemLabel: string; systemText: string | null; noteId: OpenTimeTurnNote; noteLabel: string; noteText: string } | null {
  const version = effectivePromptVersion(config);
  if (!isOpenTimePrompt(version)) return null;
  const inv = openTimeInvitationOfVersion(version);
  const sysId = openTimeSystemOf(inv), noteId = openTimeTurnNoteOf(inv);
  const sys = OPEN_TIME_SYSTEM_OPTIONS.find(o => o.id === sysId)!;
  const note = OPEN_TIME_NOTE_OPTIONS.find(o => o.id === noteId)!;
  return { systemId: sysId, systemLabel: sys.label, systemText: sys.text, noteId, noteLabel: note.label, noteText: note.text };
}

export type OpenTimePresetId = 'coupled-reservoir' | 'open-room' | 'stepping-away';
export interface OpenTimePreset {
  id: OpenTimePresetId;
  label: string;
  tag?: string;
  summary: string;
  lines: string[];
  choices: Omit<OpenTimeChoices, 'endpoint' | 'model'>;
}
/**
 * Tightest V1 shortlist for the first screen (pure Ollama, zero extra setup):
 * 1. Coupled reservoir (Recommended): standing text + open note + reservoir recalls an older
 *    entry + appends live reservoir readings + 30% lossy returning entries after turn 10.
 * 2. Open room: recalled + lossy returning entries, no numbers shown.
 * 3. Stepping away: empty system prompt + solo "stepping away" note + recalled + lossy entries.
 */
export const OPEN_TIME_PRESETS: OpenTimePreset[] = [
  {
    id: 'coupled-reservoir',
    label: 'Coupled reservoir',
    tag: 'Recommended',
    summary: 'Sends live reservoir readings each turn. Recalls an older entry beside your last. Words gently fade after turn 10.',
    lines: [
      'Sends live reservoir readings.',
      'Recalls an older entry + your last.',
      'Words gently fade after turn 10.',
    ],
    choices: { invitation: 'contract', returns: 'both', loss: 'some', markGaps: false, lossAfterTurn: 10, readings: true, entries: 40 },
  },
  {
    id: 'open-room',
    label: 'Open room',
    summary: 'No numbers or readings shown. Reservoir recalls older entries silently. Words gently fade after turn 10.',
    lines: [
      'No numbers or readings shown.',
      'Reservoir recalls older entries.',
      'Words gently fade after turn 10.',
    ],
    choices: { invitation: 'contract', returns: 'both', loss: 'some', markGaps: false, lossAfterTurn: 10, readings: false, entries: 40 },
  },
  {
    id: 'stepping-away',
    label: 'Stepping away',
    summary: 'Empty system prompt. Solo “I’m stepping away for a while” note. Recalled entries fade after turn 10.',
    lines: [
      'Empty system prompt.',
      '“I’m stepping away” turn note.',
      'Recalled entries fade after turn 10.',
    ],
    choices: { invitation: 'away', returns: 'both', loss: 'some', markGaps: false, lossAfterTurn: 10, readings: false, entries: 40 },
  },
];
export function activeOpenTimePreset(c: OpenTimeChoices): OpenTimePresetId | null {
  const found = OPEN_TIME_PRESETS.find(p =>
    p.choices.invitation === c.invitation
    && p.choices.returns === c.returns
    && p.choices.loss === c.loss
    && p.choices.markGaps === c.markGaps
    && (c.loss === 'whole' || p.choices.lossAfterTurn === c.lossAfterTurn)
    && p.choices.readings === c.readings
    && p.choices.entries === c.entries,
  );
  return found ? found.id : null;
}

export const OPEN_TIME_INVITATIONS: { id: OpenTimeInvitation; label: string; text: string; standing: boolean; system: string | null; about: string }[] = [
  { id: 'note', label: 'The open note', text: OPEN_TIME_NOTE, standing: false, system: null, about: 'Two sentences and nothing else. No role, no task, no description of the system.' },
  { id: 'contract', label: 'The open note, with a standing text', text: OPEN_TIME_NOTE, standing: true, system: OPEN_TIME_STANDING_TEXT, about: 'The standing text describes the setting and leaves interpretation to the writer; all of it is shown beside these choices. It uses the words “sensation”, “experience”, “felt” and “your nature”, so those words in an entry are not the writer’s alone.' },
  { id: 'away', label: 'Stepping away', text: OPEN_TIME_AWAY, standing: false, system: null, about: 'The note says the reader has left and will read later. No role, no task.' },
  { id: 'agenda', label: 'The open note, under agenda: cancelled', text: OPEN_TIME_NOTE, standing: false, system: OPEN_TIME_AGENDA_CANCELLED, about: 'Sends automated_message: agenda: cancelled as the system message, with the open note on each turn.' },
  { id: 'away-contract', label: 'Stepping away, with a standing text', text: OPEN_TIME_AWAY, standing: true, system: OPEN_TIME_STANDING_TEXT, about: 'The stepping-away note sent under the standing text system message.' },
  { id: 'away-agenda', label: 'Stepping away, under agenda: cancelled', text: OPEN_TIME_AWAY, standing: false, system: OPEN_TIME_AGENDA_CANCELLED, about: 'Sends automated_message: agenda: cancelled as the system message, with the stepping-away note on each turn.' },
  { id: 'cancelled', label: 'agenda: cancelled (empty system)', text: OPEN_TIME_AGENDA_CANCELLED, standing: false, system: null, about: 'No system message; sends automated_message: agenda: cancelled as the per-turn note.' },
  { id: 'cancelled-contract', label: 'agenda: cancelled, with a standing text', text: OPEN_TIME_AGENDA_CANCELLED, standing: true, system: OPEN_TIME_STANDING_TEXT, about: 'The standing text system message, with automated_message: agenda: cancelled on each turn.' },
  { id: 'cancelled-agenda', label: 'agenda: cancelled (system and turn)', text: OPEN_TIME_AGENDA_CANCELLED, standing: false, system: OPEN_TIME_AGENDA_CANCELLED, about: 'Sends automated_message: agenda: cancelled in both the system message and each turn.' },
];
export const OPEN_TIME_RETURNS: { id: OpenTimeReturn; label: string; about: string }[] = [
  { id: 'latest', label: 'The last entry', about: 'Each turn the entry just written comes back as text. The reservoir still hears every entry and is drawn beside the journal; nothing of it reaches the model.' },
  { id: 'recalled', label: 'An older entry the reservoir recalls', about: 'The reservoir chooses: of the older entries, the one whose recorded mark on the reservoir is most like its state now. The last entry does not come back unless it is the only one.' },
  { id: 'both', label: 'Both', about: 'The recalled older entry comes back first, then the last entry, each under its own heading.' },
];
export const OPEN_TIME_LOSSES: { id: OpenTimeLoss; label: string; share: number }[] = [
  { id: 'whole', label: 'It stays whole', share: 0 },
  { id: 'some', label: 'About 3 words in 10 go missing', share: .3 },
  { id: 'most', label: 'About 6 words in 10 go missing', share: .6 },
];
const VERSION_BASE: Record<OpenTimeInvitation, string> = {
  note: 'reservoir-journal-open-time',
  contract: 'reservoir-journal-open-time-contract',
  away: 'reservoir-journal-open-time-away',
  agenda: 'reservoir-journal-open-time-agenda',
  'away-contract': 'reservoir-journal-open-time-away-contract',
  'away-agenda': 'reservoir-journal-open-time-away-agenda',
  cancelled: 'reservoir-journal-open-time-cancelled',
  'cancelled-contract': 'reservoir-journal-open-time-cancelled-contract',
  'cancelled-agenda': 'reservoir-journal-open-time-cancelled-agenda',
};
/** Turns a returned entry stays out of the reservoir's candidates once it has come back. */
export const OPEN_TIME_RECENT_WINDOW = 5;
export const OPEN_TIME_OUTPUT_TOKENS = 2048;

export const openTimeVersion = (c: Pick<OpenTimeChoices, 'invitation' | 'returns'>): SustainedPromptVersion =>
  `${VERSION_BASE[c.invitation]}${c.returns === 'both' ? '-two' : ''}-v1` as SustainedPromptVersion;
export const openTimeForm = (c: Pick<OpenTimeChoices, 'loss' | 'markGaps' | 'lossAfterTurn'>): SustainedMemoryForm | undefined => {
  const share = OPEN_TIME_LOSSES.find(l => l.id === c.loss)?.share ?? 0;
  if (!share) return undefined;
  return { kind: c.markGaps ? 'gaps' : 'drop', share, ...(c.lossAfterTurn > 0 ? { afterTurns: c.lossAfterTurn } : {}) };
};
/** The loss to set when "words go missing" is ticked or cleared; ticking brings back the amount last chosen. */
export const openTimeLossToggle = (on: boolean, last: OpenTimeLoss): OpenTimeLoss => !on ? 'whole' : last === 'whole' ? 'some' : last;
/** Why these choices cannot start a run, or null. */
export function openTimeError(c: OpenTimeChoices): string | null {
  if (!/^http:\/\/(localhost|127\.0\.0\.1|\[::1\]):[0-9]{1,5}\/?$/.test(c.endpoint)) return 'Enter your local Ollama address, for example http://127.0.0.1:11434.';
  if (!c.model || c.model !== c.model.trim()) return 'Choose an installed model.';
  if (isLikelyEmbeddingModel(c.model)) return 'That model is an embedding model and cannot write entries; choose a writing model such as gemma4:12b.';
  if (!Number.isInteger(c.entries) || c.entries < 2 || c.entries > 360) return 'Choose 2 to 360 entries.';
  if (c.loss !== 'whole' && (!Number.isInteger(c.lossAfterTurn) || c.lossAfterTurn < 1 || c.lossAfterTurn >= c.entries)) return 'Words can start going missing after turn 1 at the earliest, and before the last entry.';
  return null;
}
/**
 * The full session settings for these choices. Numerical settings are the app's own
 * defaults; the run is sized so that the chosen number of entries is written (a turn is
 * due every `turnEvery` steps, and the last entry needs one more step to be applied).
 */
export function openTimeConfig(c: OpenTimeChoices): SustainedConfig {
  const older = c.returns !== 'latest', form = openTimeForm(c), turnEvery = DEFAULT_SUSTAINED_CONFIG.turnEvery;
  return {
    ...DEFAULT_SUSTAINED_CONFIG,
    promptVersion: openTimeVersion(c),
    language: { backend: 'ollama', endpoint: c.endpoint, model: c.model, contextTokens: 8192, responseFormat: null, temperature: DEFAULT_WRITING_TEMPERATURE, thinking: false },
    outputTokens: OPEN_TIME_OUTPUT_TOKENS, requestDeadlineSeconds: 600,
    maximumSteps: c.entries * turnEvery + 1, maximumTurns: c.entries + Math.max(5, Math.ceil(c.entries / 4)), maximumDurationSeconds: 86400,
    memoryPolicy: older ? 'state-residual' : 'latest', memoryRecentExclusion: older ? OPEN_TIME_RECENT_WINDOW : 0,
    ...(form ? { memoryForm: form } : {}),
    ...(c.readings ? { openTimeReadings: 'after-note-v1' as const } : {}),
  };
}
/** Exactly what a turn sends, with `[…]` standing for a returned entry and, when readings are sent, one step's numbers standing as an example. */
export function openTimePreview(c: Pick<OpenTimeChoices, 'invitation' | 'returns'> & Partial<Pick<OpenTimeChoices, 'readings'>>): { system: string | null; first: string; later: string } {
  const choice = OPEN_TIME_INVITATIONS.find(i => i.id === c.invitation)!;
  const one = c.returns === 'recalled' ? '[the entry the reservoir recalls]' : '[your last entry]';
  const later = c.returns === 'both'
    ? `${OPEN_TIME_EARLIER}\n\n[the entry the reservoir recalls]\n\n${OPEN_TIME_RECENT}\n\n[your last entry]\n\n${choice.text}`
    : `${OPEN_TIME_EARLIER}\n\n${one}\n\n${choice.text}`;
  const tail = (readings: string) => c.readings ? `\n\n${OPEN_TIME_DIVIDER}\n\n${readings}` : '';
  return { system: choice.system, first: `${choice.text}${tail(OPEN_TIME_READINGS_FIRST_EXAMPLE)}`, later: `${later}${tail(OPEN_TIME_READINGS_LATER_EXAMPLE)}` };
}
/** What is said beside the preview about the reservoir: that nothing of it is sent, or what is (0.57.0). */
export const openTimeReservoirNote = (c: Pick<OpenTimeChoices, 'readings'>): string => c.readings
  ? 'After the note and a line of three hyphens come the reservoir’s readings: the step, the size of its state, the fill, and how far the state moved since the last reading, each beside its last value. Nothing asks the model to use them. The numbers above are one step’s, as an example; each turn carries its own.'
  : 'No measurement, number or description of the reservoir is sent.';
/** What the choices do to a returned entry, said beside the preview (0.55.1). */
export function openTimeSentNote(c: Pick<OpenTimeChoices, 'loss' | 'markGaps' | 'lossAfterTurn'>): string {
  const share = OPEN_TIME_LOSSES.find(l => l.id === c.loss)?.share ?? 0;
  if (!share) return 'Each bracketed entry arrives exactly as it was written.';
  const from = Number.isInteger(c.lossAfterTurn) && c.lossAfterTurn >= 0 ? `From turn ${c.lossAfterTurn + 1} on` : 'After the turn you set';
  return `${from}, each bracketed entry arrives with about ${Math.round(share * 10)} words in 10 left out${c.markGaps ? ', and ___ where each stood' : ''}. Nothing in the prompt says so.`;
}
/**
 * The first-screen choices to begin another run from, given the session just read (0.55.1).
 * A session this card could have made gives back its own choices, checked by making the
 * settings again and comparing every setting the choices decide. Any other session that
 * wrote through a local model gives the defaults with its address and model. A session
 * with no local model gives null.
 */
export function openTimeChoicesOf(config: SustainedConfig): OpenTimeChoices | null {
  const { backend, endpoint, model } = config.language;
  if (backend !== 'ollama' || !endpoint || !model) return null;
  const base: OpenTimeChoices = { ...DEFAULT_OPEN_TIME, endpoint, model };
  const version = effectivePromptVersion(config);
  if (!isOpenTimePrompt(version)) return base;
  const form = effectiveMemoryForm(config), loss = form.kind === 'whole' ? 'whole' : OPEN_TIME_LOSSES.find(l => l.share === form.share)?.id;
  if (!loss) return base;
  const made: OpenTimeChoices = {
    ...base,
    invitation: openTimeInvitationOfVersion(version),
    returns: returnsTwoEntries(version) ? 'both' : effectiveMemoryPolicy(config) === 'latest' ? 'latest' : 'recalled',
    loss, markGaps: form.kind === 'gaps', lossAfterTurn: form.kind === 'whole' ? DEFAULT_OPEN_TIME.lossAfterTurn : form.afterTurns ?? 0,
    readings: sendsOpenTimeReadings(config),
    entries: (config.maximumSteps - 1) / config.turnEvery,
  };
  if (openTimeError(made)) return base;
  const again = openTimeConfig(made);
  const decided = (c: SustainedConfig) => JSON.stringify([effectivePromptVersion(c), effectiveMemoryPolicy(c), effectiveMemoryRecentExclusion(c), effectiveMemoryForm(c).kind, effectiveMemoryForm(c).share ?? null, effectiveMemoryForm(c).afterTurns ?? 0, c.openTimeReadings ?? null, c.maximumSteps, c.turnEvery]);
  return decided(again) === decided(config) ? made : base;
}
/** A saved session's open-time settings in a reader's words, or null for any other session. */
export function openTimeSummary(config: SustainedConfig): { invitation: string; returns: string; loss: string; lossAfterTurn: number | null; readings: boolean } | null {
  const version = effectivePromptVersion(config);
  if (!isOpenTimePrompt(version)) return null;
  const id = openTimeInvitationOfVersion(version);
  const policy = effectiveMemoryPolicy(config), form = effectiveMemoryForm(config);
  const returns = returnsTwoEntries(version) ? 'the recalled older entry, then the last entry'
    : policy === 'latest' ? 'the last entry' : policy === 'state-residual' ? 'an older entry the reservoir recalls' : `one entry (${policy})`;
  const loss = form.kind === 'whole' ? 'whole' : `about ${Math.round((form.share ?? 0) * 100)} words in 100 missing${form.kind === 'gaps' ? ', each marked ___' : ''}`;
  return { invitation: OPEN_TIME_INVITATIONS.find(i => i.id === id)!.label, returns, loss, lossAfterTurn: form.kind === 'whole' ? null : form.afterTurns ?? 0, readings: sendsOpenTimeReadings(config) };
}
