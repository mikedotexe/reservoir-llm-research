import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { DEFAULT_OPEN_TIME, isContinuousNote, OPEN_TIME_YOURS, OPEN_TIME_PAGE, openTimeChoicesOf, OPEN_TIME_AGENDA_CANCELLED, OPEN_TIME_AWAY, OPEN_TIME_EARLIER, OPEN_TIME_INVITATIONS, OPEN_TIME_NOTE, OPEN_TIME_RECENT, OPEN_TIME_RETURNS, OPEN_TIME_SOLO, OPEN_TIME_STANDING_TEXT, openTimeConfig, openTimeError, openTimeForm, openTimeInvitationFor, openTimePreview, openTimePromptsOfConfig, openTimeSummary, openTimeSystemOf, openTimeTurnNoteOf, openTimeVersion, type OpenTimeChoices } from './openTime';
import { EMPTY_OPENING, ONE_INVITATION, OPEN_PAGE, LEARNED_MEMORY, RESERVOIR_LED, validOpenTimeReadings, OPEN_TIME_PROMPT_VERSIONS, isOpenTimePrompt, isSustainedPromptVersion, returnsTwoEntries, validDifferenceControls, validFieldControls, validMemoryForm, validMemoryPolicy, validMemoryRecentExclusion, validWritingLimits, DEFAULT_SUSTAINED_CONFIG } from './myReservoirTypes';

const rust = readFileSync(fileURLToPath(new URL('../crates/reservoir-core/src/sustained.rs', import.meta.url)), 'utf8');
/** A frozen engine constant, read from the Rust source with its escapes resolved. */
function engineText(name: string): string {
  const match = new RegExp(`pub const ${name}: &str =\\s*"((?:[^"\\\\]|\\\\.)*)";`).exec(rust);
  if (!match) throw new Error(`${name} is not in the engine source`);
  return JSON.parse(`"${match[1]}"`) as string;
}
const chosen = (value: Partial<OpenTimeChoices> = {}): OpenTimeChoices => ({ ...DEFAULT_OPEN_TIME, model: 'gemma4:12b', ...value });
/** The settings shared with the host's tests: Rust decodes and validates each of these. */
const FIXTURE = fileURLToPath(new URL('./openTimeConfigs.fixture.json', import.meta.url));
const FIXTURE_CHOICES: OpenTimeChoices[] = [
  chosen(),
  chosen({ invitation: 'note', returns: 'latest', loss: 'whole', readings: false }),
  chosen({ invitation: 'contract', returns: 'recalled', loss: 'most', markGaps: true, lossAfterTurn: 4, readings: false, entries: 14 }),
  chosen({ invitation: 'away', returns: 'both', loss: 'some', markGaps: true, lossAfterTurn: 1, readings: false, entries: 2 }),
  chosen({ invitation: 'away', returns: 'latest', loss: 'most', readings: false, entries: 360, lossAfterTurn: 359 }),
  chosen({ invitation: 'note', returns: 'both', loss: 'whole', readings: false, entries: 60 }),
  // 0.57.0: the reservoir's readings after the note, with and without words going missing.
  chosen({ invitation: 'away', returns: 'latest', loss: 'whole', readings: true, entries: 12 }),
  // 0.58.0: agenda: cancelled as system prompt and as turn note.
  chosen({ invitation: 'agenda', returns: 'both', loss: 'some', readings: false, entries: 20 }),
  chosen({ invitation: 'cancelled', returns: 'both', loss: 'some', readings: false, entries: 20 }),
];

describe('open time: the texts shown to a person are the engine’s', () => {
  it('holds each copied text to the Rust constant byte for byte', () => {
    expect(OPEN_TIME_YOURS).toBe(engineText('OPEN_TIME_YOURS_V1'));
    expect(OPEN_TIME_PAGE).toBe(engineText('OPEN_TIME_PAGE_V1'));
    expect(OPEN_TIME_NOTE).toBe(engineText('OPEN_TIME_NOTE_V1'));
    expect(OPEN_TIME_AWAY).toBe(engineText('OPEN_TIME_AWAY_V1'));
    expect(OPEN_TIME_SOLO).toBe(engineText('OPEN_TIME_SOLO_V1'));
    expect(OPEN_TIME_AGENDA_CANCELLED).toBe(engineText('OPEN_TIME_AGENDA_CANCELLED_V1'));
    expect(OPEN_TIME_STANDING_TEXT).toBe(engineText('PLAIN_CONTRACT_V1'));
    expect(OPEN_TIME_EARLIER).toBe(engineText('OPEN_TIME_EARLIER'));
    expect(OPEN_TIME_RECENT).toBe(engineText('OPEN_TIME_RECENT'));
  });
  it('previews the first and later turns as the engine builds them', () => {
    expect(openTimePreview({ invitation: 'note', returns: 'latest' })).toEqual({ system: null, first: OPEN_TIME_NOTE, later: `Earlier you wrote:\n\n[your last entry]\n\n${OPEN_TIME_NOTE}` });
    expect(openTimePreview({ invitation: 'away', returns: 'recalled' }).later).toBe(`Earlier you wrote:\n\n[the entry the reservoir recalls]\n\n${OPEN_TIME_AWAY}`);
    const both = openTimePreview({ invitation: 'contract', returns: 'both' });
    expect(both.system).toBe(OPEN_TIME_STANDING_TEXT);
    expect(both.later).toBe(`Earlier you wrote:\n\n[the entry the reservoir recalls]\n\nMore recently you wrote:\n\n[your last entry]\n\n${OPEN_TIME_NOTE}`);
    const agendaSys = openTimePreview({ invitation: 'agenda', returns: 'both' });
    expect(agendaSys.system).toBe(OPEN_TIME_AGENDA_CANCELLED);
    expect(agendaSys.first).toBe(OPEN_TIME_NOTE);
    const cancelledNote = openTimePreview({ invitation: 'cancelled', returns: 'latest' });
    expect(cancelledNote).toEqual({ system: null, first: OPEN_TIME_AGENDA_CANCELLED, later: `Earlier you wrote:\n\n[your last entry]\n\n${OPEN_TIME_AGENDA_CANCELLED}` });
  });
  it('sends nothing that names an inner life outside the standing text, which is labelled', () => {
    const family = /conscious|introspect|sentien|\baware|qualia|\bsouls?\b|experienc|sensation|\bfe(el|lt)|nature/i;
    for (const text of [OPEN_TIME_YOURS, OPEN_TIME_PAGE, OPEN_TIME_NOTE, OPEN_TIME_AWAY, OPEN_TIME_SOLO, OPEN_TIME_AGENDA_CANCELLED, OPEN_TIME_EARLIER, OPEN_TIME_RECENT]) expect(text).not.toMatch(family);
    expect(OPEN_TIME_STANDING_TEXT).toMatch(family);
    expect(OPEN_TIME_INVITATIONS.find(i => i.id === 'contract')!.about).toContain('not the writer’s alone');
  });
});

describe('open time: a few choices become full session settings', () => {
  it('names one engine version for each invitation and return', () => {
    const seen = new Set<string>();
    for (const invitation of OPEN_TIME_INVITATIONS) for (const returns of OPEN_TIME_RETURNS) {
      if (isContinuousNote(invitation.id) && returns.id !== 'none') continue;
      const version = openTimeVersion({ invitation: invitation.id, returns: returns.id });
      seen.add(version);
      expect(isOpenTimePrompt(version)).toBe(true); expect(isSustainedPromptVersion(version)).toBe(true);
      expect(returnsTwoEntries(version)).toBe(returns.id === 'both');
      expect(rust).toContain(`#[serde(rename = "${version}")]`);
    }
    expect([...seen].sort()).toEqual([...OPEN_TIME_PROMPT_VERSIONS].sort());
    expect(isOpenTimePrompt('reservoir-journal-v8')).toBe(false);
  });
  it.each([
    { invitation: 'yours', promptVersion: ONE_INVITATION, first: 'This time is yours.', label: 'One invitation' },
    { invitation: 'page', promptVersion: OPEN_PAGE, first: "This page is yours, Gemma. There's no need to address anyone or offer help.", label: 'Open page' },
    { invitation: 'learned', promptVersion: LEARNED_MEMORY, first: OPEN_TIME_PAGE, label: 'Learned memory' },
    { invitation: 'prime', promptVersion: RESERVOIR_LED, first: OPEN_TIME_PAGE, label: 'Reservoir-led' },
  ] as const)('sends just the opening for $label and preserves the schedule on repeat', ({ invitation, promptVersion, first, label }) => {
    const c = chosen({ invitation, endpoint: 'http://127.0.0.1:11435', returns: 'none', readings: false, loss: 'whole', entries: 8 });
    expect(openTimeError(c)).toBeNull();
    expect(openTimePreview(c)).toEqual({ first, later: '', system: null });
    const config = openTimeConfig(c);
    expect(config).toMatchObject({
      promptVersion, outputTokens: 1024, maximumSteps: 241, turnEvery: 30,
      language: { contextTokens: 8192, temperature: 1, thinking: false }, memoryForm: { kind: 'none' },
    });
    expect(config.checkInSchedule).toBeUndefined();
    expect(config.openTimeReadings).toBeUndefined();
    expect(openTimeChoicesOf(config)).toEqual(c);
    const custom = { ...c, temperature: 0, turnEvery: 1 };
    expect(openTimeChoicesOf(openTimeConfig(custom))).toEqual(custom);
    expect(openTimePromptsOfConfig(config)).toMatchObject({ noteId: invitation, noteText: first, systemText: null });
    expect(openTimeSummary(config)).toMatchObject({
      invitation: label,
      returns: invitation === 'learned' || invitation === 'prime' ? 'last complete reply and learned associations from older pages' : 'verbatim context while it fits',
    });
    expect(validWritingLimits(config) && validMemoryForm(config) && validOpenTimeReadings(config)).toBe(true);
    expect(validWritingLimits({ ...config, outputTokens: 1025 })).toBe(false);
    expect(validMemoryForm({ ...config, memoryForm: undefined })).toBe(false);
    expect(validOpenTimeReadings({ ...config, openTimeReadings: 'after-note-v1' })).toBe(false);
    expect(openTimeError({ ...c, readings: true })).toBeTruthy();
    expect(openTimeError({ ...c, returns: 'latest' })).toBeTruthy();
    expect(openTimeError({ ...c, endpoint: DEFAULT_OPEN_TIME.endpoint })).toBeTruthy();
    expect(openTimeError({ ...c, turnEvery: 0 })).toBeTruthy();
    expect(openTimeError({ ...c, temperature: 3 })).toBeTruthy();
  });
  it('preserves an empty continuous opening through preview, configuration and a repeat run', () => {
    const c = chosen({ invitation: 'empty', endpoint: 'http://127.0.0.1:11435', returns: 'none', readings: false, loss: 'whole' });
    expect(openTimeError(c)).toBeNull();
    expect(openTimePreview(c)).toEqual({ first: '', later: '', system: null });
    const config = openTimeConfig(c);
    expect(config.promptVersion).toBe(EMPTY_OPENING);
    expect(config.language.temperature).toBe(1);
    expect(config.turnEvery).toBe(30);
    expect(openTimeChoicesOf(config)).toEqual(c);
    expect(openTimePromptsOfConfig(config)).toMatchObject({ noteText: '', systemText: null });
    expect(openTimeSummary(config)?.invitation).toBe('No opening note');
    expect(validMemoryForm(config) && validOpenTimeReadings(config)).toBe(true);
    expect(validMemoryForm({ ...config, memoryForm: { kind: 'none', afterTurns: 1 } })).toBe(false);
    expect(validMemoryForm({ ...config, memoryForm: undefined })).toBe(false);
    expect(validOpenTimeReadings({ ...config, openTimeReadings: 'after-note-v1' })).toBe(false);
    expect(openTimeError({ ...c, readings: true })).toBeTruthy();
    expect(openTimeError({ ...c, returns: 'latest' })).toBeTruthy();
    expect(openTimeError({ ...c, endpoint: DEFAULT_OPEN_TIME.endpoint })).toBeTruthy();
    const solo = { ...c, invitation: 'solo' as const };
    expect(openTimeChoicesOf(openTimeConfig(solo))).toEqual(solo);
    expect(openTimePreview(solo).first).toBe(OPEN_TIME_SOLO);
  });
  it('repeats Continuous at the saved pace and temperature, including legacy greedy decoding', () => {
    const c = chosen({ invitation: 'empty', endpoint: 'http://127.0.0.1:11435', returns: 'none', readings: false, loss: 'whole', entries: 5, turnEvery: 1, temperature: 0 });
    expect(openTimeError(c)).toBeNull();
    expect(openTimePreview(c)).toEqual({ first: '', later: '', system: null });
    const config = openTimeConfig(c);
    expect(config).toMatchObject({ turnEvery: 1, maximumSteps: 6, language: { temperature: 0 } });
    expect(openTimeChoicesOf(config)).toEqual(c);
    for (const temperature of [undefined, 0, .7, .925, 1, 2]) {
      const saved = { ...config, language: { ...config.language, temperature } };
      const repeat = openTimeConfig(openTimeChoicesOf(saved)!);
      expect(repeat).toEqual({ ...saved, language: { ...saved.language, temperature: temperature ?? 0 } });
    }
    const solo = { ...c, invitation: 'solo' as const };
    expect(openTimeConfig(solo)).toMatchObject({ turnEvery: 30, maximumSteps: 151, language: { temperature: .7 } });
  });
  it('checks cadence, sampling and duration without rounding, clamping or leaking into other openings', () => {
    const c = chosen({ invitation: 'empty', endpoint: 'http://127.0.0.1:11435', returns: 'none', readings: false, entries: 2 });
    for (const turnEvery of [NaN, 0, -1, 1.5, 1801]) expect(openTimeError({ ...c, turnEvery })).toContain('whole reservoir steps');
    for (const temperature of [NaN, -.1, 2.001]) expect(openTimeError({ ...c, temperature })).toContain('temperature');
    expect(openTimeError({ ...c, turnEvery: 1800, temperature: 2 })).toBeNull();
    expect(openTimeError({ ...c, entries: 48, turnEvery: 1800 })).toContain('24-hour limit');
    expect(openTimeError({ ...c, invitation: 'solo', turnEvery: NaN, temperature: NaN })).toBeNull();
  });
  it('builds the default run: standing text on, both return, readings on, three words in ten missing after turn 10, forty entries', () => {
    const config = openTimeConfig(chosen());
    expect(config).toEqual({
      ...DEFAULT_SUSTAINED_CONFIG,
      promptVersion: 'reservoir-journal-open-time-contract-two-v1',
      language: { backend: 'ollama', endpoint: 'http://127.0.0.1:11434', model: 'gemma4:12b', contextTokens: 8192, responseFormat: null, temperature: .7, thinking: false },
      outputTokens: 2048, requestDeadlineSeconds: 600,
      maximumSteps: 1201, maximumTurns: 50, maximumDurationSeconds: 86400,
      memoryPolicy: 'state-residual', memoryRecentExclusion: 5,
      memoryForm: { kind: 'drop', share: .3, afterTurns: 10 },
      openTimeReadings: 'after-note-v1',
    });
    // The app's own numerical settings are untouched.
    for (const key of ['seed', 'turnEvery', 'paceMs', 'leak', 'noiseAmplitude', 'initialRetention', 'regulationEnabled', 'sensoryNoiseAmplitude', 'feedbackScale', 'storageBudgetBytes'] as const) expect(config[key]).toEqual(DEFAULT_SUSTAINED_CONFIG[key]);
  });
  it('toggles system prompts and turn notes orthogonally across all twelve pairs', () => {
    for (const sys of ['contract', 'none', 'agenda'] as const) {
      for (const note of ['note', 'away', 'solo', 'cancelled'] as const) {
        const inv = openTimeInvitationFor(sys, note);
        expect(openTimeSystemOf(inv)).toBe(sys);
        expect(openTimeTurnNoteOf(inv)).toBe(note);
        const cfg = openTimeConfig(chosen({ invitation: inv }));
        const prompts = openTimePromptsOfConfig(cfg);
        expect(prompts?.systemId).toBe(sys);
        expect(prompts?.noteId).toBe(note);
      }
    }
  });
  it('maps what comes back and what happens to it', () => {
    expect(openTimeConfig(chosen({ returns: 'latest', invitation: 'note' }))).toMatchObject({ promptVersion: 'reservoir-journal-open-time-v1', memoryPolicy: 'latest', memoryRecentExclusion: 0 });
    expect(openTimeConfig(chosen({ returns: 'latest' }))).toMatchObject({ promptVersion: 'reservoir-journal-open-time-contract-v1', memoryPolicy: 'latest', memoryRecentExclusion: 0 });
    expect(openTimeConfig(chosen({ returns: 'recalled', invitation: 'away' }))).toMatchObject({ promptVersion: 'reservoir-journal-open-time-away-v1', memoryPolicy: 'state-residual', memoryRecentExclusion: 5 });
    expect(openTimeConfig(chosen({ returns: 'both', invitation: 'contract' }))).toMatchObject({ promptVersion: 'reservoir-journal-open-time-contract-two-v1', memoryPolicy: 'state-residual' });
    expect(openTimeConfig(chosen({ loss: 'whole' })).memoryForm).toBeUndefined();
    expect('memoryForm' in openTimeConfig(chosen({ loss: 'whole' }))).toBe(false);
    expect(openTimeForm({ loss: 'most', markGaps: true, lossAfterTurn: 4 })).toEqual({ kind: 'gaps', share: .6, afterTurns: 4 });
    expect(openTimeForm({ loss: 'some', markGaps: false, lossAfterTurn: 0 })).toEqual({ kind: 'drop', share: .3 });
    // A turn is due every 30 steps below the step limit, so n entries need 30n + 1 steps.
    expect(openTimeConfig(chosen({ entries: 14 }))).toMatchObject({ maximumSteps: 421, maximumTurns: 19 });
    expect(openTimeConfig(chosen({ entries: 360, lossAfterTurn: 10 }))).toMatchObject({ maximumSteps: 10801, maximumTurns: 450 });
  });
  it('passes every form check the long form applies, for every combination', () => {
    for (const invitation of OPEN_TIME_INVITATIONS) for (const returns of OPEN_TIME_RETURNS) for (const loss of ['whole', 'some', 'most'] as const) for (const markGaps of [false, true]) {
      if (isContinuousNote(invitation.id)) continue; // Each continuous opening has a single valid form, tested separately.
      const choices = chosen({ invitation: invitation.id, returns: returns.id, loss, markGaps });
      expect(openTimeError(choices)).toBeNull();
      const config = openTimeConfig(choices);
      expect(validMemoryForm(config) && validMemoryPolicy(config) && validMemoryRecentExclusion(config) && validWritingLimits(config) && validFieldControls(config) && validDifferenceControls(config)).toBe(true);
    }
  });
  it('says why a run cannot start', () => {
    expect(openTimeError(DEFAULT_OPEN_TIME)).toContain('Choose an installed model');
    expect(openTimeError(chosen({ endpoint: 'http://example.com:11434' }))).toContain('local Ollama address');
    expect(openTimeError(chosen({ endpoint: 'https://127.0.0.1:11434' }))).toContain('local Ollama address');
    expect(openTimeError(chosen({ model: ' gemma4:12b' }))).toContain('Choose an installed model');
    expect(openTimeError(chosen({ entries: 1 }))).toContain('2 to 360');
    expect(openTimeError(chosen({ entries: 400 }))).toContain('2 to 360');
    expect(openTimeError(chosen({ entries: Number.NaN }))).toContain('2 to 360');
    expect(openTimeError(chosen({ lossAfterTurn: 0 }))).toContain('after turn 1');
    expect(openTimeError(chosen({ lossAfterTurn: 40 }))).toContain('before the last entry');
    expect(openTimeError(chosen({ loss: 'whole', lossAfterTurn: 0 }))).toBeNull();
    expect(openTimeError(chosen({ endpoint: 'http://localhost:11434/' }))).toBeNull();
  });
  it('lossy forms are refused under the default headed invitation, as the engine refuses them', () => {
    const lossy = { kind: 'drop' as const, share: .3, afterTurns: 10 };
    expect(validMemoryForm({ ...DEFAULT_SUSTAINED_CONFIG, memoryForm: lossy })).toBe(false);
    expect(validMemoryForm({ ...DEFAULT_SUSTAINED_CONFIG })).toBe(true);
    expect(validMemoryForm({ ...DEFAULT_SUSTAINED_CONFIG, memoryForm: { kind: 'whole' } })).toBe(true);
    expect(validMemoryForm({ ...DEFAULT_SUSTAINED_CONFIG, memoryForm: { kind: 'whole', share: .3 } })).toBe(false);
    const open = openTimeConfig(chosen());
    for (const share of [0, .005, .96, Number.NaN]) expect(validMemoryForm({ ...open, memoryForm: { kind: 'gaps', share } })).toBe(false);
    for (const afterTurns of [-1, 1.5, 100001]) expect(validMemoryForm({ ...open, memoryForm: { kind: 'drop', share: .3, afterTurns } })).toBe(false);
    expect(validMemoryForm({ ...open, memoryForm: { kind: 'drop', share: .95, afterTurns: 0 } })).toBe(true);
    expect(validMemoryForm({ ...open, actionMode: 'authored-v3' })).toBe(false);
  });
  it('describes a saved session’s settings in a reader’s words', () => {
    expect(openTimeSummary(DEFAULT_SUSTAINED_CONFIG)).toBeNull();
    expect(openTimeSummary(openTimeConfig(chosen()))).toEqual({ invitation: 'The open note, with a standing text', returns: 'the recalled older entry, then the last entry', loss: 'about 30 words in 100 missing', lossAfterTurn: 10, readings: true });
    expect(openTimeSummary(openTimeConfig(chosen({ invitation: 'note', readings: false })))).toEqual({ invitation: 'The open note', returns: 'the recalled older entry, then the last entry', loss: 'about 30 words in 100 missing', lossAfterTurn: 10, readings: false });
    expect(openTimeSummary(openTimeConfig(chosen({ invitation: 'contract', returns: 'recalled', loss: 'most', markGaps: true, lossAfterTurn: 4, readings: false })))).toEqual({ invitation: 'The open note, with a standing text', returns: 'an older entry the reservoir recalls', loss: 'about 60 words in 100 missing, each marked ___', lossAfterTurn: 4, readings: false });
    expect(openTimeSummary(openTimeConfig(chosen({ invitation: 'away', returns: 'latest', loss: 'whole', readings: false })))).toEqual({ invitation: 'Stepping away', returns: 'the last entry', loss: 'whole', lossAfterTurn: null, readings: false });
    expect(openTimeSummary(openTimeConfig(chosen({ invitation: 'agenda', readings: false })))).toEqual({ invitation: 'The open note, under agenda: cancelled', returns: 'the recalled older entry, then the last entry', loss: 'about 30 words in 100 missing', lossAfterTurn: 10, readings: false });
  });
  it('keeps the settings the host’s tests decode in step with this function', () => {
    const current = `${JSON.stringify(FIXTURE_CHOICES.map(choices => ({ choices, config: openTimeConfig(choices) })), null, 2)}\n`;
    if (process.env.UPDATE_FIXTURES === '1' || !existsSync(FIXTURE)) writeFileSync(FIXTURE, current);
    expect(readFileSync(FIXTURE, 'utf8')).toBe(current);
  });
});
