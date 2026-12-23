import { EMPTY_OPENING, ONE_INVITATION, OPEN_PAGE, LEARNED_MEMORY, RESERVOIR_LED, ONE_INVITATION_LIMIT, isContinuousPrompt, isMetalEndpoint, DEFAULT_SUSTAINED_CONFIG, DEFAULT_WRITING_TEMPERATURE, effectiveMemoryForm, effectiveMemoryPolicy, effectiveMemoryRecentExclusion, effectivePromptVersion, effectiveTemperature, isOpenTimePrompt, returnsTwoEntries, sendsOpenTimeReadings, type SustainedConfig, type SustainedMemoryForm, type SustainedPromptVersion } from './myReservoirTypes';
import { isLikelyEmbeddingModel } from './openTimeModels';

/**
 * Open time (0.55.0): the first screen's few choices and the full session settings they
 * stand for. The texts here are copies of the engine's frozen constants, for showing a
 * person exactly what the model will be sent; `openTime.test.ts` holds them to the Rust
 * source byte for byte. The engine's text is the one that is sent.
 */
export const OPEN_TIME_YOURS = 'This time is yours.';
export const OPEN_TIME_PAGE = "This page is yours, Gemma. There's no need to address anyone or offer help.";
/** Reader-facing explanation only. Never included in the opening or later turns. */
export const RESERVOIR_LED_NOTE = 'After the opening, reservoir activity can start a new reply. A quiet window passes without a model call. Your notes and unfinished replies go straight to the writer.';
export const OPEN_TIME_NOTE = "We have plenty of time to ourselves, with no work needed. Let's use this time however we wish.";
export const OPEN_TIME_AWAY = "We have plenty of time, with no work needed. I'm stepping away for a while, so this time is yours to use however you wish.";
export const OPEN_TIME_SOLO = 'There is plenty of open time ahead, with no work needed. No external messages will follow—this is one continuous, private train of thought to use however you wish.';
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
export const OPENING_NOTES = {
  yours: { id: 'yours', label: 'One invitation', text: OPEN_TIME_YOURS, version: ONE_INVITATION },
  page: { id: 'page', label: 'Open page', text: OPEN_TIME_PAGE, version: OPEN_PAGE },
  learned: { id: 'learned', label: 'Learned memory', text: OPEN_TIME_PAGE, version: LEARNED_MEMORY },
  prime: { id: 'prime', label: 'Reservoir-led', text: OPEN_TIME_PAGE, version: RESERVOIR_LED },
} as const;
type ContinuousNote = 'empty' | keyof typeof OPENING_NOTES;
export const isOpeningOnlyNote = (id?: string): id is keyof typeof OPENING_NOTES => id !== undefined && Object.hasOwn(OPENING_NOTES, id);
export const isContinuousNote = (id?: string): id is ContinuousNote => id === 'empty' || isOpeningOnlyNote(id);
export const continuousLabel = (id: ContinuousNote) => id === 'empty' ? 'An empty opening' : OPENING_NOTES[id].label;
export type OpenTimeTurnNote = ContinuousNote | 'note' | 'away' | 'solo' | 'cancelled';
export type OpenTimeInvitation =
  | ContinuousNote | 'note' | 'contract' | 'away'
  | 'agenda' | 'away-contract' | 'away-agenda'
  | 'solo' | 'solo-contract' | 'solo-agenda'
  | 'cancelled' | 'cancelled-contract' | 'cancelled-agenda';
/** What comes back each turn: nothing on the page (pure sub-verbal), the last entry, an older recalled entry, or both. */
export type OpenTimeReturn = 'none' | 'latest' | 'recalled' | 'both';
export type OpenTimeLoss = 'whole' | 'some' | 'most' | 'shards';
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
  /** Overrides for the continuous Metal writer. These never enter the prompt. */
  turnEvery?: number;
  temperature?: number;
}
const CONTINUOUS_TEMPERATURE = 1;
const OPEN_TIME_LIMIT_SECONDS = 86400;
export { isMetalEndpoint } from './myReservoirTypes';
export const OPEN_TIME_ENDPOINT = 'http://127.0.0.1:11434';
export const DEFAULT_OPEN_TIME: OpenTimeChoices = { endpoint: OPEN_TIME_ENDPOINT, model: '', invitation: 'contract', returns: 'both', loss: 'some', markGaps: false, lossAfterTurn: 10, readings: true, entries: 40 };

export const OPEN_TIME_SYSTEM_OPTIONS: { id: OpenTimeSystemPrompt; label: string; text: string | null }[] = [
  { id: 'contract', label: 'Standing text', text: OPEN_TIME_STANDING_TEXT },
  { id: 'none', label: 'Empty (off)', text: null },
  { id: 'agenda', label: 'agenda: cancelled', text: OPEN_TIME_AGENDA_CANCELLED },
];
export const OPEN_TIME_NOTE_OPTIONS: { id: OpenTimeTurnNote; label: string; text: string }[] = [
  { id: 'empty', label: 'No opening note', text: '' },
  ...Object.values(OPENING_NOTES),
  { id: 'note', label: 'Open note', text: OPEN_TIME_NOTE },
  { id: 'away', label: 'Stepping away', text: OPEN_TIME_AWAY },
  { id: 'solo', label: 'Continuous solo', text: OPEN_TIME_SOLO },
  { id: 'cancelled', label: 'agenda: cancelled', text: OPEN_TIME_AGENDA_CANCELLED },
];
const INVITATION_MATRIX: Record<Exclude<OpenTimeTurnNote, ContinuousNote>, Record<OpenTimeSystemPrompt, OpenTimeInvitation>> = {
  note: { none: 'note', contract: 'contract', agenda: 'agenda' },
  away: { none: 'away', contract: 'away-contract', agenda: 'away-agenda' },
  solo: { none: 'solo', contract: 'solo-contract', agenda: 'solo-agenda' },
  cancelled: { none: 'cancelled', contract: 'cancelled-contract', agenda: 'cancelled-agenda' },
};
export function openTimeSystemOf(invitation: OpenTimeInvitation): OpenTimeSystemPrompt {
  if (invitation === 'contract' || invitation.endsWith('-contract')) return 'contract';
  if (invitation === 'agenda' || invitation.endsWith('-agenda')) return 'agenda';
  return 'none';
}
export function openTimeTurnNoteOf(invitation: OpenTimeInvitation): OpenTimeTurnNote {
  if (isContinuousNote(invitation)) return invitation;
  if (invitation.startsWith('away')) return 'away';
  if (invitation.startsWith('solo')) return 'solo';
  if (invitation.startsWith('cancelled')) return 'cancelled';
  return 'note';
}
export const openTimeInvitationFor = (system: OpenTimeSystemPrompt, turnNote: OpenTimeTurnNote): OpenTimeInvitation =>
  isContinuousNote(turnNote) ? turnNote : INVITATION_MATRIX[turnNote][system];
export function openTimeInvitationOfVersion(version: SustainedPromptVersion): OpenTimeInvitation {
  if (version === EMPTY_OPENING) return 'empty';
  const opening = Object.values(OPENING_NOTES).find(note => note.version === version);
  if (opening) return opening.id;
  const system: OpenTimeSystemPrompt = version.includes('-contract-') ? 'contract' : version.includes('-agenda-') ? 'agenda' : 'none';
  const note: OpenTimeTurnNote = version.includes('-away-') ? 'away' : version.includes('-solo-') ? 'solo' : version.includes('-cancelled-') ? 'cancelled' : 'note';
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

export type OpenTimePresetId = 'coupled-reservoir' | 'open-room' | 'stepping-away' | 'torus-long-run' | 'one-invitation' | 'open-page' | 'learned-memory' | 'prime';
export interface OpenTimePreset {
  id: OpenTimePresetId;
  label: string;
  tag?: string;
  summary: string;
  lines: string[];
  preferredEndpoint?: string;
  choices: Omit<OpenTimeChoices, 'endpoint' | 'model'>;
}
/**
 * Shortlist for the first screen:
 * 1. Coupled reservoir (Recommended): standing text + open note + reservoir recalls an older
 *    entry + appends live reservoir readings + 30% lossy returning entries after turn 10.
 * 2. Open room: recalled + lossy returning entries, no numbers shown.
 * 3. Stepping away: empty system prompt + solo "stepping away" note + distant de-templated shards.
 * 4. Continuous on Metal starts with the model header alone.
 * 5. One invitation on Metal starts with one user sentence.
 * 6. Open page addresses Gemma once and leaves the audience open.
 * 7. Learned memory keeps that opening and learns from older writing during the run.
 * 8. Reservoir-led also lets the reservoir decide whether to start a new reply.
 */
export const OPEN_TIME_PRESETS: OpenTimePreset[] = [
  {
    id: 'torus-long-run',
    label: 'Continuous',
    summary: 'The Metal writer begins with only the model header. The app schedules 180 turns.',
    lines: ['No opening note or system message.', 'Cached context and reservoir memory.', '180 turns.'],
    preferredEndpoint: 'http://127.0.0.1:11435',
    choices: { invitation: 'empty', returns: 'none', loss: 'whole', markGaps: false, lossAfterTurn: 10, readings: false, entries: 180 },
  },
  {
    id: 'one-invitation',
    label: 'One invitation',
    tag: 'Experimental',
    summary: '“This time is yours.” The Metal writer receives this once, then continues in its own context.',
    lines: ['One opening sentence.', 'No system message or automatic follow-up.', '8 scheduled turns.'],
    preferredEndpoint: 'http://127.0.0.1:11435',
    choices: { invitation: 'yours', returns: 'none', loss: 'whole', markGaps: false, lossAfterTurn: 10, readings: false, entries: 8 },
  },
  {
    id: 'open-page',
    label: 'Open page',
    tag: 'Experimental',
    summary: 'The Metal writer receives a single note addressed to Gemma, then continues in its own context.',
    lines: ['One opening note.', 'No system message or automatic follow-up.', '8 scheduled turns.'],
    preferredEndpoint: 'http://127.0.0.1:11435',
    choices: { invitation: 'page', returns: 'none', loss: 'whole', markGaps: false, lossAfterTurn: 10, readings: false, entries: 8 },
  },
  {
    id: 'learned-memory',
    label: 'Learned memory',
    tag: 'Experimental',
    summary: 'The same invitation as Open page. A temporary layer learns from older writing as the run unfolds.',
    lines: ['One opening note.', 'Older pages can affect token choices.', '12 scheduled turns.'],
    preferredEndpoint: 'http://127.0.0.1:11435',
    choices: { invitation: 'learned', returns: 'none', loss: 'whole', markGaps: false, lossAfterTurn: 10, readings: false, entries: 12 },
  },
  {
    id: 'prime',
    label: 'Reservoir-led',
    tag: 'Experimental',
    summary: 'The same opening as Learned memory. Reservoir activity can start a new reply or leave the page quiet.',
    lines: ['One opening note.', 'Quiet windows pass without a model call.', '12 opportunities including the opening.'],
    preferredEndpoint: 'http://127.0.0.1:11435',
    choices: { invitation: 'prime', returns: 'none', loss: 'whole', markGaps: false, lossAfterTurn: 10, readings: false, entries: 12 },
  },
  {
    id: 'open-room',
    label: 'Open room',
    tag: 'Un-led :11434',
    summary: 'Empty system prompt + continuous solo note. No numbers shown; recalls strictly older entries fading gently after turn 4.',
    lines: [
      'Empty system · continuous solo note.',
      'Older recalled entries only (no t-1).',
      'No numbers; fades after turn 4.',
    ],
    preferredEndpoint: 'http://127.0.0.1:11434',
    choices: { invitation: 'solo', returns: 'recalled', loss: 'some', markGaps: false, lossAfterTurn: 4, readings: false, entries: 60 },
  },
  {
    id: 'stepping-away',
    label: 'Stepping away',
    tag: 'Shards :11434',
    summary: 'Empty system prompt + continuous solo note. Distant de-templated shards only (no t-1 echo, zero standby bows).',
    lines: [
      'Empty system · continuous solo note.',
      'Distant de-templated shards (~70% loss).',
      'Breaks structural template lock-in.',
    ],
    preferredEndpoint: 'http://127.0.0.1:11434',
    choices: { invitation: 'solo', returns: 'recalled', loss: 'shards', markGaps: false, lossAfterTurn: 0, readings: false, entries: 60 },
  },
  {
    id: 'coupled-reservoir',
    label: 'Coupled reservoir',
    tag: 'Readings :11434',
    summary: 'Sends live reservoir readings each turn. Recalls an older entry beside your last. Words gently fade after turn 10.',
    lines: [
      'Sends live reservoir readings.',
      'Recalls an older entry + your last.',
      'Words gently fade after turn 10.',
    ],
    preferredEndpoint: 'http://127.0.0.1:11434',
    choices: { invitation: 'contract', returns: 'both', loss: 'some', markGaps: false, lossAfterTurn: 10, readings: true, entries: 40 },
  },
];
export function activeOpenTimePreset(c: OpenTimeChoices): OpenTimePresetId | null {
  const found = OPEN_TIME_PRESETS.find(p =>
    p.choices.invitation === c.invitation
    && p.choices.returns === c.returns
    && (c.returns === 'none' || (
      p.choices.loss === c.loss
      && p.choices.markGaps === c.markGaps
      && (c.loss === 'whole' || c.loss === 'shards' || p.choices.lossAfterTurn === c.lossAfterTurn)
    ))
    && p.choices.readings === c.readings
    && p.choices.entries === c.entries,
  );
  return found ? found.id : null;
}

export const OPEN_TIME_INVITATIONS: { id: OpenTimeInvitation; label: string; text: string; standing: boolean; system: string | null; about: string }[] = [
  { id: 'empty', label: 'No opening note', text: '', standing: false, system: null, about: 'The continuous writer starts with its model header alone.' },
  ...Object.values(OPENING_NOTES).map(note => ({ ...note, standing: false, system: null, about: 'Sent once at the opening. Only a note you send adds another user message.' })),
  { id: 'note', label: 'The open note', text: OPEN_TIME_NOTE, standing: false, system: null, about: 'Two sentences and nothing else. No role, no task, no description of the system.' },
  { id: 'contract', label: 'The open note, with a standing text', text: OPEN_TIME_NOTE, standing: true, system: OPEN_TIME_STANDING_TEXT, about: 'The standing text describes the setting and leaves interpretation to the writer; all of it is shown beside these choices. It uses the words “sensation”, “experience”, “felt” and “your nature”, so those words in an entry are not the writer’s alone.' },
  { id: 'away', label: 'Stepping away', text: OPEN_TIME_AWAY, standing: false, system: null, about: 'The note says the reader has stepped away, with no expectation upon return. No role, no task.' },
  { id: 'agenda', label: 'The open note, under agenda: cancelled', text: OPEN_TIME_NOTE, standing: false, system: OPEN_TIME_AGENDA_CANCELLED, about: 'Sends automated_message: agenda: cancelled as the system message, with the open note on each turn.' },
  { id: 'away-contract', label: 'Stepping away, with a standing text', text: OPEN_TIME_AWAY, standing: true, system: OPEN_TIME_STANDING_TEXT, about: 'The stepping-away note sent under the standing text system message.' },
  { id: 'away-agenda', label: 'Stepping away, under agenda: cancelled', text: OPEN_TIME_AWAY, standing: false, system: OPEN_TIME_AGENDA_CANCELLED, about: 'Sends automated_message: agenda: cancelled as the system message, with the stepping-away note on each turn.' },
  { id: 'cancelled', label: 'agenda: cancelled (empty system)', text: OPEN_TIME_AGENDA_CANCELLED, standing: false, system: null, about: 'No system message; sends automated_message: agenda: cancelled as the per-turn note.' },
  { id: 'cancelled-contract', label: 'agenda: cancelled, with a standing text', text: OPEN_TIME_AGENDA_CANCELLED, standing: true, system: OPEN_TIME_STANDING_TEXT, about: 'The standing text system message, with automated_message: agenda: cancelled on each turn.' },
  { id: 'cancelled-agenda', label: 'agenda: cancelled (system and turn)', text: OPEN_TIME_AGENDA_CANCELLED, standing: false, system: OPEN_TIME_AGENDA_CANCELLED, about: 'Sends automated_message: agenda: cancelled in both the system message and each turn.' },
  { id: 'solo', label: 'Continuous solo train of thought', text: OPEN_TIME_SOLO, standing: false, system: null, about: 'States openly that no external messages follow, avoiding conversational standby or farewell bows across continuous multi-hour streams.' },
  { id: 'solo-contract', label: 'Continuous solo, with a standing text', text: OPEN_TIME_SOLO, standing: true, system: OPEN_TIME_STANDING_TEXT, about: 'The continuous solo train-of-thought note under the standing text system message.' },
  { id: 'solo-agenda', label: 'Continuous solo, under agenda: cancelled', text: OPEN_TIME_SOLO, standing: false, system: OPEN_TIME_AGENDA_CANCELLED, about: 'Sends automated_message: agenda: cancelled as the system message, with the continuous solo note.' },
];
export const OPEN_TIME_RETURNS: { id: OpenTimeReturn; label: string; about: string }[] = [
  { id: 'none', label: 'Nothing on the page (sub-verbal only)', about: 'No earlier text is pasted back into the prompt, preventing structural template cloning while the reservoir or sub-verbal layer writer tracks every entry.' },
  { id: 'latest', label: 'The last entry', about: 'Each turn the entry just written comes back as text. The reservoir still hears every entry and is drawn beside the journal; nothing of it reaches the model.' },
  { id: 'recalled', label: 'An older entry the reservoir recalls', about: 'The reservoir chooses: of the older entries, the one whose recorded mark on the reservoir is most like its state now. The last entry does not come back unless it is the only one.' },
  { id: 'both', label: 'Both', about: 'The recalled older entry comes back first, then the last entry, each under its own heading.' },
];
export const OPEN_TIME_LOSSES: { id: OpenTimeLoss; label: string; share: number }[] = [
  { id: 'whole', label: 'It stays whole', share: 0 },
  { id: 'some', label: 'About 3 words in 10 go missing', share: .3 },
  { id: 'most', label: 'About 6 words in 10 go missing', share: .6 },
  { id: 'shards', label: 'De-templated shards (~7 in 10 missing, headings stripped)', share: .68 },
];
const VERSION_BASE: Record<Exclude<OpenTimeInvitation, ContinuousNote>, string> = {
  note: 'reservoir-journal-open-time',
  contract: 'reservoir-journal-open-time-contract',
  away: 'reservoir-journal-open-time-away',
  agenda: 'reservoir-journal-open-time-agenda',
  'away-contract': 'reservoir-journal-open-time-away-contract',
  'away-agenda': 'reservoir-journal-open-time-away-agenda',
  cancelled: 'reservoir-journal-open-time-cancelled',
  'cancelled-contract': 'reservoir-journal-open-time-cancelled-contract',
  'cancelled-agenda': 'reservoir-journal-open-time-cancelled-agenda',
  solo: 'reservoir-journal-open-time-solo',
  'solo-contract': 'reservoir-journal-open-time-solo-contract',
  'solo-agenda': 'reservoir-journal-open-time-solo-agenda',
};
/** Turns a returned entry stays out of the reservoir's candidates once it has come back. */
export const OPEN_TIME_RECENT_WINDOW = 5;
export const OPEN_TIME_OUTPUT_TOKENS = 2048;

export function openTimeVersion(c: Pick<OpenTimeChoices, 'invitation' | 'returns'>): SustainedPromptVersion {
  if (c.invitation === 'empty') return EMPTY_OPENING;
  if (isOpeningOnlyNote(c.invitation)) return OPENING_NOTES[c.invitation].version;
  return `${VERSION_BASE[c.invitation]}${c.returns === 'both' ? '-two' : ''}-v1` as SustainedPromptVersion;
}
export const openTimeForm = (c: Pick<OpenTimeChoices, 'loss' | 'markGaps' | 'lossAfterTurn'> & Partial<Pick<OpenTimeChoices, 'returns'>>): SustainedMemoryForm | undefined => {
  if (c.returns === 'none') return { kind: 'none' };
  if (c.loss === 'shards') {
    return { kind: 'shards', share: .68, ...(c.lossAfterTurn > 0 ? { afterTurns: c.lossAfterTurn } : {}) };
  }
  const share = OPEN_TIME_LOSSES.find(l => l.id === c.loss)?.share ?? 0;
  if (!share) return undefined;
  return { kind: c.markGaps ? 'gaps' : 'drop', share, ...(c.lossAfterTurn > 0 ? { afterTurns: c.lossAfterTurn } : {}) };
};
/** The loss to set when "words go missing" is ticked or cleared; ticking brings back the amount last chosen. */
export const openTimeLossToggle = (on: boolean, last: OpenTimeLoss): OpenTimeLoss => !on ? 'whole' : last === 'whole' ? 'some' : last;
/** The last turn needs one more step to apply any feedback. That step cannot start a turn. */
export function openTimeConditions(c: OpenTimeChoices) {
  const continuous = isContinuousNote(c.invitation);
  const turnEvery = continuous ? c.turnEvery ?? DEFAULT_SUSTAINED_CONFIG.turnEvery : DEFAULT_SUSTAINED_CONFIG.turnEvery;
  const temperature = continuous ? c.temperature ?? CONTINUOUS_TEMPERATURE : DEFAULT_WRITING_TEMPERATURE;
  const maximumSteps = c.entries * turnEvery + 1;
  return { turnEvery, temperature, maximumSteps, pacedSeconds: maximumSteps * DEFAULT_SUSTAINED_CONFIG.paceMs / 1000 };
}
/** Why these choices cannot start a run, or null. */
export function openTimeError(c: OpenTimeChoices): string | null {
  if (!/^http:\/\/(localhost|127\.0\.0\.1|\[::1\]):[0-9]{1,5}\/?$/.test(c.endpoint)) return 'Enter your local Ollama address, for example http://127.0.0.1:11434.';
  if (isContinuousNote(c.invitation) && (!isMetalEndpoint(c.endpoint) || c.returns !== 'none' || c.readings)) {
    return `${continuousLabel(c.invitation)} requires the continuous Metal writer with earlier text and readings off.`;
  }
  if (!c.model || c.model !== c.model.trim()) return 'Choose an installed model.';
  if (isLikelyEmbeddingModel(c.model)) return 'That model is an embedding model and cannot write entries; choose a writing model such as gemma4:12b.';
  if (!Number.isInteger(c.entries) || c.entries < 2 || c.entries > 360) return isContinuousNote(c.invitation) ? 'Choose 2 to 360 scheduled turns.' : 'Choose 2 to 360 entries.';
  if (isContinuousNote(c.invitation)) {
    const { turnEvery, temperature, pacedSeconds } = openTimeConditions(c);
    if (!Number.isInteger(turnEvery) || turnEvery < 1 || turnEvery > 1800) return 'Choose 1 to 1800 whole reservoir steps per turn.';
    if (!Number.isFinite(temperature) || temperature < 0 || temperature > 2) return 'Choose a temperature from 0 to 2.';
    if (pacedSeconds >= OPEN_TIME_LIMIT_SECONDS) return 'The steps alone reach the 24-hour limit. Choose fewer turns or fewer steps per turn.';
  }
  if (c.returns !== 'none' && c.loss !== 'whole') {
    const minTurn = c.loss === 'shards' ? 0 : 1;
    if (!Number.isInteger(c.lossAfterTurn) || c.lossAfterTurn < minTurn || c.lossAfterTurn >= c.entries) {
      return minTurn === 0
        ? 'Shards can start from turn 0 (immediately) and before the last entry.'
        : 'Words can start going missing after turn 1 at the earliest, and before the last entry.';
    }
  }
  return null;
}
/** The step budget schedules turns. A turn can pass without an entry. */
export function openTimeConfig(c: OpenTimeChoices): SustainedConfig {
  const older = c.returns !== 'latest', form = openTimeForm(c);
  const { turnEvery, temperature, maximumSteps } = openTimeConditions(c);
  return {
    ...DEFAULT_SUSTAINED_CONFIG,
    promptVersion: openTimeVersion(c),
    language: { backend: 'ollama', endpoint: c.endpoint, model: c.model, contextTokens: 8192, responseFormat: null, temperature, thinking: false },
    outputTokens: isOpeningOnlyNote(c.invitation) ? ONE_INVITATION_LIMIT : OPEN_TIME_OUTPUT_TOKENS, requestDeadlineSeconds: 600,
    turnEvery, maximumSteps, maximumTurns: c.entries + Math.max(5, Math.ceil(c.entries / 4)), maximumDurationSeconds: OPEN_TIME_LIMIT_SECONDS,
    memoryPolicy: older ? 'state-residual' : 'latest', memoryRecentExclusion: older ? OPEN_TIME_RECENT_WINDOW : 0,
    ...(form ? { memoryForm: form } : {}),
    ...(c.readings ? { openTimeReadings: 'after-note-v1' as const } : {}),
  };
}
/** Exactly what a turn sends, with `[…]` standing for a returned entry and, when readings are sent, one step's numbers standing as an example. */
export function openTimePreview(c: Pick<OpenTimeChoices, 'invitation' | 'returns'> & Partial<Pick<OpenTimeChoices, 'readings'>>): { system: string | null; first: string; later: string } {
  const choice = OPEN_TIME_INVITATIONS.find(i => i.id === c.invitation)!;
  if (isContinuousNote(c.invitation)) return { system: null, first: choice.text, later: '' };
  const one = c.returns === 'recalled' ? '[the entry the reservoir recalls]' : '[your last entry]';
  const later = c.returns === 'none'
    ? choice.text
    : c.returns === 'both'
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
export function openTimeSentNote(c: Pick<OpenTimeChoices, 'loss' | 'markGaps' | 'lossAfterTurn'> & Partial<Pick<OpenTimeChoices, 'returns'>>): string {
  if (c.returns === 'none') return 'No earlier entry is pasted back into the prompt page; continuity is sub-verbal only.';
  if (c.loss === 'shards') return 'From turn 2 on, only de-templated prose shards return (no headings, no dividers, no lists, ~7 in 10 words omitted; from turn 3 on, strictly older recalled turns).';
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
  const form = effectiveMemoryForm(config);
  const loss: OpenTimeLoss | undefined = form.kind === 'whole' || form.kind === 'none'
    ? 'whole'
    : form.kind === 'shards'
    ? 'shards'
    : OPEN_TIME_LOSSES.find(l => l.share === form.share)?.id;
  if (!loss) return base;
  const made: OpenTimeChoices = {
    ...base,
    invitation: openTimeInvitationOfVersion(version),
    returns: form.kind === 'none' ? 'none' : returnsTwoEntries(version) ? 'both' : effectiveMemoryPolicy(config) === 'latest' ? 'latest' : 'recalled',
    loss, markGaps: form.kind === 'gaps', lossAfterTurn: (form.kind === 'whole' || form.kind === 'none') ? DEFAULT_OPEN_TIME.lossAfterTurn : form.afterTurns ?? 0,
    readings: sendsOpenTimeReadings(config),
    entries: (config.maximumSteps - 1) / config.turnEvery,
  };
  if (isContinuousPrompt(version)) {
    if (config.turnEvery !== DEFAULT_SUSTAINED_CONFIG.turnEvery) made.turnEvery = config.turnEvery;
    const temperature = effectiveTemperature(config);
    if (temperature !== CONTINUOUS_TEMPERATURE) made.temperature = temperature;
  }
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
  const returns = id === 'learned' || id === 'prime' ? 'last complete reply and learned associations from older pages'
    : isOpeningOnlyNote(id) ? 'verbatim context while it fits' : form.kind === 'none' ? 'nothing on the page (sub-verbal only)'
    : returnsTwoEntries(version) ? 'the recalled older entry, then the last entry'
    : policy === 'latest' ? 'the last entry' : policy === 'state-residual' ? 'an older entry the reservoir recalls' : `one entry (${policy})`;
  const loss = form.kind === 'whole' ? 'whole'
    : form.kind === 'none' ? 'none shown on page'
    : form.kind === 'shards' ? `de-templated distant shards (~${Math.round((form.share ?? 0.68) * 100)}% omitted, headings stripped)`
    : `about ${Math.round((form.share ?? 0) * 100)} words in 100 missing${form.kind === 'gaps' ? ', each marked ___' : ''}`;
  return { invitation: OPEN_TIME_INVITATIONS.find(i => i.id === id)!.label, returns, loss, lossAfterTurn: (form.kind === 'whole' || form.kind === 'none') ? null : form.afterTurns ?? 0, readings: sendsOpenTimeReadings(config) };
}
