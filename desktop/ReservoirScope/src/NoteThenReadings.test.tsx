import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import OpenTimeSetup from './OpenTimeSetup';
import MyReservoirConfig, { lossyRefusal, withInvitation } from './MyReservoirConfig';
import { MyReservoirJournalDetail } from './MyReservoirJournals';
import JournalMeasurements from './JournalMeasurements';
import { ProgressionTable } from './Progression';
import { DEFAULT_OPEN_TIME, OPEN_TIME_DIVIDER, OPEN_TIME_NOTE, OPEN_TIME_READINGS_FIRST_EXAMPLE, OPEN_TIME_READINGS_LATER_EXAMPLE, openTimeChoicesOf, openTimeConfig, openTimeLossToggle, openTimePreview, openTimeReservoirNote, openTimeSummary, type OpenTimeChoices } from './openTime';
import { DEFAULT_SUSTAINED_CONFIG, FRAME_ARM_PROMPT_VERSIONS, OPEN_TIME_PROMPT_VERSIONS, isSustainedPromptVersion, sendsOpenTimeReadings, takesLossyMemory, validMemoryForm, validOpenTimeReadings, type SustainedConfig, type SustainedJournal, type SustainedPromptVersion } from './myReservoirTypes';
import { reservoirFixture, settle } from './myReservoirTestFixtures';

/**
 * 0.57.0: two settings a person ticks. After an open-time note, a line of three hyphens
 * and the reservoir's readings; and words left out of what returns under every invitation
 * whose own text does not say the earlier entry is whole. These tests hold the screen's
 * words and rules to the engine's, and the engine's texts to what the screen shows.
 */
const text = (html: string) => html.replace(/&#x27;/g, "'").replace(/&quot;/g, '"').replace(/&amp;/g, '&');
const read = (relative: string) => readFileSync(fileURLToPath(new URL(relative, import.meta.url)), 'utf8');
const engine = read('../crates/reservoir-core/src/sustained.rs');
const engineTests = read('../crates/reservoir-core/tests/sustained_open_time.rs').replace(/\\\n\s*/g, '');
const rustLiteral = (value: string) => JSON.stringify(value).slice(1, -1);
const choices: OpenTimeChoices = { ...DEFAULT_OPEN_TIME, model: 'gemma4:12b', readings: true, lossAfterTurn: 2, entries: 6 };
const PLAIN = 'reservoir-journal-inert-plain-contract-no-tag-v1' as const;
const ollama: SustainedConfig = { ...DEFAULT_SUSTAINED_CONFIG, language: { backend: 'ollama', endpoint: 'http://127.0.0.1:11434', model: 'gemma4:12b', contextTokens: 8192, responseFormat: null, temperature: 1 } };
const longForm = (config: SustainedConfig) => text(renderToStaticMarkup(<MyReservoirConfig config={config} setConfig={() => {}} disabled={false}/>));

describe('the note, then three hyphens, then the readings', () => {
  it('shows the engine’s own text: the divider, and the two examples the engine’s test expects', () => {
    expect(engine).toContain(`pub const OPEN_TIME_DIVIDER_V1: &str = "${OPEN_TIME_DIVIDER}";`);
    for (const example of [OPEN_TIME_READINGS_FIRST_EXAMPLE, OPEN_TIME_READINGS_LATER_EXAMPLE]) expect(engineTests).toContain(`"${rustLiteral(example)}"`);
    // Each line of the examples comes from one of the engine's four formats.
    for (const format of ['"Reservoir readings at step {} (last read at step {step})"', '"Reservoir readings at step {}"', '"state RMS {}, was {}"', '"state RMS {}"', '"fill {:.2}%, was {:.2}%"', '"fill {:.2}%"', '"distance moved {}"']) expect(engine).toContain(format);
    // And the engine puts them where the preview does: the turn as built, a blank line, the divider, a blank line.
    expect(engine).toContain('"{turn}\\n\\n{OPEN_TIME_DIVIDER_V1}\\n\\n{}"');
  });
  it('is on for the Coupled reservoir default, off when unticked, and closes every turn after the note when on', () => {
    expect(DEFAULT_OPEN_TIME.readings).toBe(true);
    expect(JSON.stringify(openTimeConfig({ ...choices, readings: false }))).not.toContain('openTimeReadings');
    expect(openTimeConfig(choices).openTimeReadings).toBe('after-note-v1');
    const plain = openTimePreview({ ...choices, readings: false }), sent = openTimePreview(choices);
    expect(plain.first).toBe(OPEN_TIME_NOTE);
    expect(sent.first).toBe(`${OPEN_TIME_NOTE}\n\n---\n\n${OPEN_TIME_READINGS_FIRST_EXAMPLE}`);
    expect(sent.later).toBe(`${plain.later}\n\n---\n\n${OPEN_TIME_READINGS_LATER_EXAMPLE}`);
    expect(sent.later.indexOf(OPEN_TIME_NOTE)).toBeLessThan(sent.later.indexOf('\n---\n'));
    expect(sent.system).toBe(plain.system);
    // With one entry coming back, and with the standing text, the tail is the same.
    for (const other of [{ ...choices, returns: 'latest' as const }, { ...choices, invitation: 'contract' as const }, { ...choices, invitation: 'away' as const }]) expect(openTimePreview(other).later.endsWith(`\n\n---\n\n${OPEN_TIME_READINGS_LATER_EXAMPLE}`)).toBe(true);
  });
  it('says beside the preview what of the reservoir is sent, either way', () => {
    expect(openTimeReservoirNote({ readings: false })).toBe('No measurement, number or description of the reservoir is sent.');
    const on = openTimeReservoirNote({ readings: true });
    expect(on).toContain('After the note and a line of three hyphens'); expect(on).toContain('Nothing asks the model to use them.'); expect(on).toContain('as an example');
    const html = text(renderToStaticMarkup(<OpenTimeSetup disabled={false} initial={choices} onStart={() => {}}/>));
    expect(html).toContain(on); expect(html).not.toContain('No measurement, number or description of the reservoir is sent.');
    expect(html).toContain(`${OPEN_TIME_NOTE}\n\n---\n\n${OPEN_TIME_READINGS_FIRST_EXAMPLE}</pre>`);
    expect(html).toMatch(/<input type="checkbox" checked=""\/><span><strong>Then the reservoir’s readings<\/strong>/);
    // When unticked, the row says what ticking does before it is ticked.
    const unticked = text(renderToStaticMarkup(<OpenTimeSetup disabled={false} initial={{ ...DEFAULT_OPEN_TIME, readings: false }} onStart={() => {}}/>));
    expect(unticked).toMatch(/<label class="open-time-option open-time-tick"><input type="checkbox"\/><span><strong>Then the reservoir’s readings<\/strong><small>After the note comes a line of three hyphens/);
    expect(unticked).not.toContain('Reservoir readings at step');
    expect(read('./openTime.css')).toContain('.open-time-option.open-time-tick small { display: block; }');
  });
  it('begins another run from a run that sent them, and names them in the Progression', () => {
    const config = openTimeConfig(choices);
    expect(openTimeChoicesOf(config)).toEqual(choices);
    expect(openTimeChoicesOf(openTimeConfig({ ...choices, readings: false }))?.readings).toBe(false);
    expect(openTimeSummary(config)?.readings).toBe(true);
    expect(text(renderToStaticMarkup(<ProgressionTable rows={[]} config={config}/>))).toContain('the reservoir’s readings follow the note');
    expect(text(renderToStaticMarkup(<ProgressionTable rows={[]} config={openTimeConfig({ ...choices, readings: false })}/>))).not.toContain('readings follow');
  });
  it('is taken only under an open-time note, in the rule and at Create', async () => {
    expect(sendsOpenTimeReadings(DEFAULT_SUSTAINED_CONFIG)).toBe(false);
    expect(validOpenTimeReadings(DEFAULT_SUSTAINED_CONFIG)).toBe(true);
    expect(validOpenTimeReadings(openTimeConfig(choices))).toBe(true);
    expect(validOpenTimeReadings({ ...ollama, promptVersion: 'reservoir-journal-v8', openTimeReadings: 'after-note-v1' })).toBe(false);
    expect(validOpenTimeReadings({ ...ollama, promptVersion: PLAIN, openTimeReadings: 'after-note-v1' })).toBe(false);
    const { controller } = reservoirFixture(); await controller.connect();
    expect(await controller.create({ ...ollama, promptVersion: 'reservoir-journal-v8', openTimeReadings: 'after-note-v1' })).toBe(false); await settle();
    expect(controller.snapshot().error).toBe('The reservoir’s readings follow the note only under an open-time invitation.');
  });
  it('is a tick in the long form under an open-time note, and nowhere else', () => {
    const open = longForm({ ...openTimeConfig({ ...choices, readings: false }) });
    expect(open).toMatch(/<label class="my-reservoir-tick"><input type="checkbox"\/>After the note, send the reservoir’s readings<\/label>/);
    expect(longForm(openTimeConfig(choices))).toMatch(/<input type="checkbox" checked=""\/>After the note, send the reservoir’s readings/);
    for (const version of ['reservoir-journal-v8', PLAIN] as const) expect(longForm({ ...ollama, promptVersion: version })).not.toContain('send the reservoir’s readings');
    expect(read('./myReservoir.css')).toContain('.my-reservoir-config .my-reservoir-tick{flex-direction:row;');
  });
  it('records in each journal the lines its prompt carried', () => {
    const journal = { entryId: 'e2', turnId: 2, attemptId: 2, observedStep: 60, firstAppliedStep: 61, status: 'applied', sha256: 'a'.repeat(64), text: 'An entry.', prompt: `Earlier you wrote:\n\nx\n\n${OPEN_TIME_NOTE}\n\n---\n\n${OPEN_TIME_READINGS_LATER_EXAMPLE}`, promptVersion: 'reservoir-journal-open-time-v1', rawReply: 'An entry.', observation: null, memory: null, latestShown: null, memoryChoice: null, measurementReference: null, encodedFeatures: [], semanticVector: [], saveReceipt: { entryId: 'e2', sha256: 'a'.repeat(64), relativePath: 'journals/e2.json' }, providerModel: null, stopReason: 'stop', tokenCount: 10, providerComplete: true, configuredModel: 'gemma4:12b', requestStarted: true, application: null, readingsShown: OPEN_TIME_READINGS_LATER_EXAMPLE } as unknown as SustainedJournal;
    const html = text(renderToStaticMarkup(<MyReservoirJournalDetail journal={journal} revision="3"/>));
    expect(html).toContain(`<h5>Reservoir readings sent after the note</h5><pre tabindex="0" role="region" aria-label="Reservoir readings sent after the note">${OPEN_TIME_READINGS_LATER_EXAMPLE}</pre>`);
    expect(html).toContain('Nothing asked the model to use them.');
    expect(html).toContain('This turn’s prompt carried a few of them after its note');
    const without = text(renderToStaticMarkup(<MyReservoirJournalDetail journal={{ ...journal, readingsShown: undefined }} revision="3"/>));
    expect(without).not.toContain('Reservoir readings sent after the note');
    expect(without).toContain('This open-time prompt sent none of them');
    // The note in the measurements follows the turn, not the version.
    expect(text(renderToStaticMarkup(<JournalMeasurements value={null} observedStep={60} promptVersion="reservoir-journal-open-time-v1" readingsShown="x"/>))).toContain('It did not carry this table.');
    expect(text(renderToStaticMarkup(<JournalMeasurements value={null} observedStep={60} promptVersion="reservoir-journal-v8" readingsShown="x"/>))).not.toContain('after its note');
  });
});

describe('words left out, under every invitation that does not say the entry is whole', () => {
  it('follows the engine’s list, name for name', () => {
    const body = engine.slice(engine.indexOf('pub fn takes_lossy_memory(self) -> bool {'));
    const named = [...body.slice(0, body.indexOf('\n    }\n')).matchAll(/Self::([A-Za-z0-9]+)/g)].map(m => `reservoir-journal-${m[1].replace(/([a-z0-9])([A-Z])/g, '$1-$2').toLowerCase()}`);
    expect(named.length).toBe(12);
    for (const version of named) expect(isSustainedPromptVersion(version)).toBe(true);
    const every = [...new Set<SustainedPromptVersion>(['reservoir-journal-v1', 'reservoir-journal-v2', 'reservoir-journal-v3', 'reservoir-journal-v4', 'reservoir-journal-v5', 'reservoir-journal-v6', 'reservoir-journal-v7', 'reservoir-journal-v8', 'reservoir-journal-actions-v1', 'reservoir-journal-actions-v2', 'reservoir-journal-actions-v3', ...FRAME_ARM_PROMPT_VERSIONS, ...OPEN_TIME_PROMPT_VERSIONS])];
    expect(every.filter(takesLossyMemory).sort()).toEqual([...named, ...OPEN_TIME_PROMPT_VERSIONS].sort());
    // The headed forms say the entry is whole, in the words the refusal reports.
    expect(engine).toContain('The latest applied entry also returns here in full.');
    expect(engine).toContain('Full previous text as one JSON string: {}');
    expect(takesLossyMemory('reservoir-journal-v8')).toBe(false);
    expect(takesLossyMemory('reservoir-journal-inert-no-memory-v1')).toBe(false);
    expect(takesLossyMemory(PLAIN)).toBe(true);
  });
  it('is valid under the plain journal and the open-time notes, and not with actions or a headed form', () => {
    const form = { kind: 'drop' as const, share: .3, afterTurns: 10 };
    expect(validMemoryForm({ ...ollama, promptVersion: PLAIN, memoryForm: form })).toBe(true);
    expect(validMemoryForm({ ...openTimeConfig(choices), memoryForm: form })).toBe(true);
    expect(validMemoryForm({ ...ollama, promptVersion: 'reservoir-journal-v8', memoryForm: form })).toBe(false);
    expect(validMemoryForm({ ...ollama, promptVersion: PLAIN, memoryForm: form, actionMode: 'authored-v3' } as SustainedConfig)).toBe(false);
    expect(validMemoryForm({ ...ollama, promptVersion: PLAIN, memoryForm: { ...form, share: .99 } })).toBe(false);
  });
  it('is one tick in the long form, with its amounts under it once ticked', () => {
    const clear = longForm({ ...ollama, promptVersion: PLAIN });
    expect(clear).toMatch(/<h3>Words left out of what returns<\/h3><label class="my-reservoir-tick"><input type="checkbox"\/>Leave words out of what returns<\/label>/);
    expect(clear).not.toContain('Share of words left out');
    const ticked = longForm({ ...ollama, promptVersion: PLAIN, memoryForm: { kind: 'gaps', share: .6, afterTurns: 4 } });
    expect(ticked).toMatch(/<input type="checkbox" checked=""\/>Leave words out of what returns/);
    expect(ticked).toContain('Share of words left out'); expect(ticked).toContain('Whole through turn');
    expect(ticked).toMatch(/<option value="gaps" selected="">Replaced by ___<\/option>/);
    expect(ticked).not.toContain('Use a share of 0.01–0.95');
    // An open-time note takes it as before.
    expect(longForm(openTimeConfig({ ...choices, loss: 'whole' }))).toMatch(/<input type="checkbox"\/>Leave words out of what returns/);
  });
  it('says why under an invitation that tells the writer its entry returns in full', () => {
    const headed = longForm({ ...ollama, promptVersion: 'reservoir-journal-v8' });
    expect(headed).toContain('<h3>Words left out of what returns</h3><p>This invitation tells the writer that its earlier entry returns in full, so words are not left out under it.');
    expect(headed).not.toContain('Leave words out of what returns</label>');
    expect(lossyRefusal('reservoir-journal-inert-no-memory-v1')).toBe('This invitation returns no earlier entry, so there is nothing to leave words out of.');
    // Each reason is true of its invitation: the headed forms' own words, the checksum, the first form.
    for (const version of ['reservoir-journal-v3', 'reservoir-journal-v4', 'reservoir-journal-v5', 'reservoir-journal-v6', 'reservoir-journal-v7', 'reservoir-journal-v8'] as const) expect(lossyRefusal(version)).toContain('returns in full');
    expect(lossyRefusal('reservoir-journal-v2')).toContain('checksum'); expect(lossyRefusal('reservoir-journal-v1')).toContain('kept as it was built');
    expect(read('../crates/reservoir-core/tests/fixtures/sustained-prompts/v2-memory-20.txt')).toContain('SHA-256');
    expect(read('../crates/reservoir-core/tests/fixtures/sustained-prompts/v3-memory-20.txt')).toContain('Prior full text returns separately as journal memory');
  });
  it('drops, on a change of invitation, only what the new one does not take', () => {
    const form = { kind: 'drop' as const, share: .3, afterTurns: 10 };
    const from: SustainedConfig = { ...openTimeConfig(choices), memoryForm: form };
    expect(withInvitation(from, 'reservoir-journal-open-time-away-v1')).toEqual({ promptVersion: 'reservoir-journal-open-time-away-v1' });
    expect(withInvitation(from, PLAIN)).toEqual({ promptVersion: PLAIN, openTimeReadings: undefined });
    expect(withInvitation(from, 'reservoir-journal-v8')).toEqual({ promptVersion: 'reservoir-journal-v8', memoryForm: undefined, openTimeReadings: undefined });
    expect(withInvitation({ ...ollama, promptVersion: PLAIN, memoryForm: form }, 'reservoir-journal-v8')).toEqual({ promptVersion: 'reservoir-journal-v8', memoryForm: undefined });
    expect(withInvitation(ollama, 'reservoir-journal-v8')).toEqual({ promptVersion: 'reservoir-journal-v8' });
  });
  it('is a tick on the first screen, which brings back the amount last chosen', () => {
    expect(openTimeLossToggle(false, 'most')).toBe('whole');
    expect(openTimeLossToggle(true, 'most')).toBe('most');
    expect(openTimeLossToggle(true, 'whole')).toBe('some');
    const on = text(renderToStaticMarkup(<OpenTimeSetup disabled={false} onStart={() => {}}/>));
    expect(on).toMatch(/<label class="open-time-option open-time-tick"><input type="checkbox" checked=""\/><span><strong>Words go missing from it<\/strong>/);
    expect(on).toContain('About 3 words in 10 go missing'); expect(on).toContain('starting after turn');
    const off = text(renderToStaticMarkup(<OpenTimeSetup disabled={false} initial={{ ...choices, loss: 'whole' }} onStart={() => {}}/>));
    expect(off).toMatch(/<input type="checkbox"\/><span><strong>Words go missing from it<\/strong><small>Left clear, every entry comes back exactly as it was written\.<\/small>/);
    for (const gone of ['About 3 words in 10 go missing', 'About 6 words in 10 go missing', 'starting after turn', 'Leave ___ where each word was', 'It stays whole']) expect(off).not.toContain(gone);
    expect(off).toContain('Each bracketed entry arrives exactly as it was written.');
  });
});
