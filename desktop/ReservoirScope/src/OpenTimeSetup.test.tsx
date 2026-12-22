import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import OpenTimeSetup from './OpenTimeSetup';
import MyReservoir from './MyReservoir';
import { MyReservoirController } from './myReservoirController';
import { listInstalledModels, modelLabel, type InstalledModels } from './openTimeModels';
import MyReservoirConfig from './MyReservoirConfig';
import { ShownWithWordsMissing } from './MyReservoirJournals';
import JournalMeasurements from './JournalMeasurements';
import { DEFAULT_OPEN_TIME, openTimeConfig } from './openTime';
import { DEFAULT_SUSTAINED_CONFIG } from './myReservoirTypes';

const text = (html: string) => html.replace(/&#x27;/g, "'").replace(/&quot;/g, '"').replace(/&amp;/g, '&');

describe('open time: the first screen', () => {
  it('presents the opening and the actual default settings together, without a placeholder model', () => {
    const html = text(renderToStaticMarkup(<OpenTimeSetup disabled={false} onStart={() => {}}/>));
    expect(html).toContain('Open time');
    expect(html).toContain("We have plenty of time to ourselves, with no work needed. Let's use this time however we wish.");
    for (const label of ['Opening note', 'Stepping away', 'Local writer', 'System message', 'No earlier text', 'Last entry', 'Older recall', 'Recall + last', 'Include readings', 'Fidelity', 'Entries to write', 'Seed', 'Prompt preview', 'Later turns']) expect(html).toContain(label);
    for (const value of ['both', 'contract', 'some']) expect(html).toContain('value="' + value + '" selected=""');
    expect(html).toContain('value="10"'); expect(html).toContain('value="40"');
    expect(html).toMatch(/<button type="button" class="primary-button" disabled="">Start<\/button>/);
    expect(html).toContain('Choose an installed model.');
    expect(html).toContain('30% target after turn 10');
    expect(html).toContain('Example readings');
    expect(html).not.toContain('Reservoir steps per turn');
    expect(html).not.toContain('Temperature');
  });
  it('shows the Continuous schedule and temperature beside a copied run with no opening note', () => {
    const choices = { ...DEFAULT_OPEN_TIME, model: 'abliterated:31b', endpoint: 'http://127.0.0.1:11435', invitation: 'empty' as const, entries: 5 };
    const html = text(renderToStaticMarkup(<OpenTimeSetup disabled={false} initial={{ ...choices, turnEvery: 13, temperature: 0 }} startNote="Starts a new run." onStart={() => {}}/>));
    expect(html).toMatch(/Reservoir steps per turn<input[^>]+value="13"/);
    expect(html).toMatch(/Temperature<input[^>]+value="0"/);
    expect(html).toContain('First turn at step 13. 66 steps');
    expect(html).toContain('1 minute 6 seconds plus writing and saving');
    expect(html).toContain('Starts a new run.');
    expect(html).not.toContain('step 30');
    const invalid = text(renderToStaticMarkup(<OpenTimeSetup disabled={false} initial={{ ...choices, turnEvery: NaN }} onStart={() => {}}/>));
    expect(invalid).toContain('whole reservoir steps');
    expect(invalid).not.toContain('NaN');
    expect(invalid).toMatch(/class="primary-button" disabled="">Start/);
  });
  it('keeps a copied seed and hides text-return settings on a continuous writer', () => {
    const choices = { ...DEFAULT_OPEN_TIME, model: 'abliterated:31b', endpoint: 'http://127.0.0.1:11435' };
    const html = text(renderToStaticMarkup(<OpenTimeSetup disabled={false} initial={choices} initialSeed="777" onStart={() => {}}/>));
    expect(html).toContain('value="777"');
    expect(html).toContain('value="abliterated:31b"');
    expect(html).toContain('No earlier text');
    expect(html).not.toContain('Fidelity');
    expect(html).not.toContain('Include readings');
    expect(html).not.toContain('Reservoir readings at step');
    expect(html).toContain('Memory replay');
  });
  it('says why a session cannot be created while another is running', () => {
    const html = text(renderToStaticMarkup(<OpenTimeSetup disabled={false} blocked="Stop the current session before creating another." onStart={() => {}}/>));
    expect(html).toContain('Stop the current session before creating another.');
  });
  it('stands first on the screen, with the long form under All settings', () => {
    const html = text(renderToStaticMarkup(<MyReservoir active controller={new MyReservoirController()}/>));
    const card = html.indexOf('Open time'), all = html.indexOf('All settings'), form = html.indexOf('Prepare your reservoir');
    expect(card).toBeGreaterThan(0); expect(all).toBeGreaterThan(card); expect(form).toBeGreaterThan(all);
    expect(html).toMatch(/<details class="my-reservoir-details my-reservoir-all-settings"><summary>All settings/);
  });
});

describe('open time: the installed-model list', () => {
  const answer = (requestId: string, endpoint: string): InstalledModels => ({ requestId, endpoint, checkedAtMs: '1', models: [
    { name: 'gemma4:12b', digest: 'sha256:a', parameterSize: '12.2B', quantization: 'Q4_K_M', sizeBytes: '8100000000' },
    { name: 'llama3.2:3b', digest: null, parameterSize: null, quantization: null, sizeBytes: null },
  ] });
  it('returns the names the server lists, for the address asked', async () => {
    const calls: string[] = [];
    const models = await listInstalledModels('http://127.0.0.1:11434', { list: async (requestId, endpoint) => { calls.push(endpoint); return answer(requestId, endpoint); } });
    expect(calls).toEqual(['http://127.0.0.1:11434']);
    expect(models.map(m => m.name)).toEqual(['gemma4:12b', 'llama3.2:3b']);
    expect(models.map(modelLabel)).toEqual(['gemma4:12b · 12.2B · Q4_K_M', 'llama3.2:3b']);
  });
  it('refuses an answer for another request, another address, or with an unusable name', async () => {
    await expect(listInstalledModels('http://127.0.0.1:11434', { list: async (_id, endpoint) => answer('other', endpoint) })).rejects.toThrow('does not match');
    await expect(listInstalledModels('http://127.0.0.1:11434', { list: async requestId => answer(requestId, 'http://127.0.0.1:9') })).rejects.toThrow('does not match');
    await expect(listInstalledModels('http://127.0.0.1:11434', { list: async (requestId, endpoint) => ({ ...answer(requestId, endpoint), models: [{ name: ' x', digest: null, parameterSize: null, quantization: null, sizeBytes: null }] }) })).rejects.toThrow('does not match');
  });
});

describe('open time: all settings and the journal detail', () => {
  it('offers the six invitations and the words-left-out controls in the long form', () => {
    const config = openTimeConfig({ ...DEFAULT_OPEN_TIME, model: 'gemma4:12b', readings: false });
    const html = text(renderToStaticMarkup(<MyReservoirConfig config={config} setConfig={() => {}} disabled={false}/>));
    for (const id of ['reservoir-journal-open-time-v1', 'reservoir-journal-open-time-contract-v1', 'reservoir-journal-open-time-away-v1', 'reservoir-journal-open-time-two-v1', 'reservoir-journal-open-time-contract-two-v1', 'reservoir-journal-open-time-away-two-v1']) expect(html).toContain(`<option value="${id}"`);
    expect(html).toMatch(/<option value="reservoir-journal-open-time-contract-two-v1" selected="">/);
    expect(html).not.toContain('Research invitation ·');
    expect(html).toContain('Words left out of what returns');
    expect(html).toMatch(/<input type="checkbox" checked=""\/>Leave words out of what returns/);
    expect(html).toMatch(/<option value="drop" selected="">Left out · the text closes up<\/option>/);
    expect(html).toContain('Share of words left out'); expect(html).toContain('Whole through turn');
    expect(html).toContain('No numerical readout, measurement or description of the reservoir is sent');
    expect(html).not.toContain('Use a share of 0.01–0.95');
    // An invalid share is said so; the default invitation says why it takes no such setting (0.57.0).
    expect(text(renderToStaticMarkup(<MyReservoirConfig config={{ ...config, memoryForm: { kind: 'drop', share: 2 } }} setConfig={() => {}} disabled={false}/>))).toContain('Use a share of 0.01–0.95');
    const headed = text(renderToStaticMarkup(<MyReservoirConfig config={DEFAULT_SUSTAINED_CONFIG} setConfig={() => {}} disabled={false}/>));
    expect(headed).toContain('its earlier entry returns in full, so words are not left out under it');
    expect(headed).not.toContain('Leave words out of what returns</label>');
    // With the readings ticked, the long form's account of the turn says so.
    const withReadings = text(renderToStaticMarkup(<MyReservoirConfig config={{ ...config, openTimeReadings: 'after-note-v1' }} setConfig={() => {}} disabled={false}/>));
    expect(withReadings).toContain('After the note, a line of three hyphens and the reservoir’s readings');
    expect(withReadings).not.toContain('No numerical readout, measurement or description of the reservoir is sent');
  });
  it('shows what a turn was shown beside the entry as written, with the count', () => {
    const memory = { entryId: 'e1', text: 'one two three four five', sha256: 'a'.repeat(64), shownText: 'one three five', shownTextSha256: 'b'.repeat(64), shownWords: 5, shownWordsLeftOut: 2 };
    const html = text(renderToStaticMarkup(<ShownWithWordsMissing memory={memory} label="Earlier entry as shown"/>));
    expect(html).toContain('Earlier entry as shown · 2 of 5 words left out');
    expect(html).toContain('>one three five</pre>');
    expect(html).toContain('Nothing in the prompt said that words were missing.');
    expect(html).toContain('b'.repeat(64));
    expect(renderToStaticMarkup(<ShownWithWordsMissing memory={{ entryId: 'e1', text: 'whole', sha256: 'a'.repeat(64) }} label="x"/>)).toBe('');
  });
  it('says in the measurements that an open-time prompt sent none of them', () => {
    const open = text(renderToStaticMarkup(<JournalMeasurements value={null} observedStep={30} promptVersion="reservoir-journal-open-time-two-v1"/>));
    expect(open).toContain('This open-time prompt sent none of them');
    expect(text(renderToStaticMarkup(<JournalMeasurements value={null} observedStep={30} promptVersion="reservoir-journal-v8"/>))).not.toContain('open-time');
  });
});
