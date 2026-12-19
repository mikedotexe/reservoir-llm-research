import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import Progression, { ProgressionTable, reservoirBrief, reservoirText, returnedBrief, returnedText } from './Progression';
import { ProgressionLoader, progressionReturn, progressionRow, type ProgressionRow } from './progressionLoader';
import { DEFAULT_OPEN_TIME, openTimeConfig } from './openTime';
import type { SustainedJournal, SustainedJournalPage, SustainedJournalResult, SustainedSummary } from './myReservoirTypes';

const config = openTimeConfig({ ...DEFAULT_OPEN_TIME, model: 'gemma4:12b', lossAfterTurn: 3, entries: 6 });
const sha = 'a'.repeat(64);
const memory = (entryId: string, shown?: [number, number]) => ({ entryId, text: `text of ${entryId}`, sha256: sha, ...(shown ? { shownText: 'thinned', shownTextSha256: sha, shownWords: shown[0], shownWordsLeftOut: shown[1] } : {}) });
const texts = [
  'We have the afternoon. What shall we do with it?\n\nWhat would you like to try first?',
  'A list of harbours, and the ledgers kept in them.',
  'Does a river know its banks? I feel that it might.',
  'The word “I” keeps arriving. Who is speaking when it does?',
  'I do not experience a speaker. Is there a self in a sentence, or only its grammar?',
];
function journal(turn: number): SustainedJournal {
  const id = `e${turn}`, lossy = turn > 3;
  return {
    entryId: id, turnId: turn, attemptId: turn, observedStep: 30 * turn, firstAppliedStep: 30 * turn + 1, status: 'applied', sha256: sha,
    text: texts[turn - 1], prompt: 'p', promptVersion: 'reservoir-journal-open-time-two-v1', rawReply: texts[turn - 1], observation: null,
    memory: turn === 1 ? null : turn === 2 ? memory('e1') : memory(turn === 5 ? 'e2' : 'e1', lossy ? [50, 16] : undefined),
    latestShown: turn <= 2 ? (turn === 2 ? memory('e1') : null) : memory(`e${turn - 1}`, lossy ? [40, 11] : undefined),
    memoryChoice: turn === 1 ? null : { policy: 'state-residual', entryId: turn === 5 ? 'e2' : 'e1', age: turn === 2 ? 0 : turn - 2, candidates: turn - 1, score: 0.1 * turn },
    measurementReference: { currentStep: 30 * turn, previousStep: null, comparisonAvailable: false, rows: [{ key: 'rms', label: 'RMS', unit: 'dimensionless', current: 0.5, previous: null, delta: null }, { key: 'fillPercent', label: 'Fill', unit: 'percent', current: 66 + turn / 4, previous: null, delta: null }] },
    encodedFeatures: [], semanticVector: [], saveReceipt: { entryId: id, sha256: sha, relativePath: `journals/${id}.json` },
    providerModel: null, stopReason: 'stop', tokenCount: 10, providerComplete: true, configuredModel: 'gemma4:12b', requestStarted: true, application: null,
  };
}
const rows: ProgressionRow[] = [1, 2, 3, 4, 5].map(turn => progressionRow(journal(turn)));
const summary = { sessionId: 's', generation: '1', revision: '9', config, journalCount: 5 } as unknown as SustainedSummary;

describe('progression: what a saved entry gives the panel', () => {
  it('reads the markers, a line, and what had come back', () => {
    expect(rows.map(r => r.turnId)).toEqual([1, 2, 3, 4, 5]);
    expect(rows[0].markers).toEqual({ toDo: true, asksNoOne: false, theI: false, iFeel: false, asksReader: true });
    expect(rows[0].line).toBe('What shall we do with it?');
    expect(rows[1].markers).toEqual({ toDo: false, asksNoOne: false, theI: false, iFeel: false, asksReader: false });
    expect(rows[2]).toMatchObject({ marker: 'asksNoOne', line: 'Does a river know its banks?' });
    expect(rows[2].markers.iFeel).toBe(true);
    expect(rows[3]).toMatchObject({ marker: 'theI', line: 'The word “I” keeps arriving.' });
    expect(rows[4].markers).toMatchObject({ theI: true, iFeel: true, asksNoOne: true });
    // What came back: nothing, one entry, two whole, two thinned.
    expect(rows[0].returned).toEqual({ firstEntryId: null, secondEntryId: null, recalled: false, words: null, wordsLeftOut: null, candidates: null, score: null });
    expect(rows[1].returned).toEqual({ firstEntryId: 'e1', secondEntryId: null, recalled: false, words: null, wordsLeftOut: null, candidates: 1, score: 0.2 });
    expect(rows[2].returned).toMatchObject({ firstEntryId: 'e1', secondEntryId: 'e2', recalled: true, words: null, wordsLeftOut: null, candidates: 2 });
    expect(rows[3].returned).toMatchObject({ firstEntryId: 'e1', secondEntryId: 'e3', recalled: true, words: 90, wordsLeftOut: 27, candidates: 3 });
    // The reservoir beside each entry: its recorded fill, and its choice when it recalled.
    expect(rows.map(r => r.fillPercent)).toEqual([66.25, 66.5, 66.75, 67, 67.25]);
    expect(rows.map(reservoirText)).toEqual(['fill 66.3%', 'fill 66.5%', 'fill 66.8% · chose among 2 · cosine 0.30', 'fill 67.0% · chose among 3 · cosine 0.40', 'fill 67.3% · chose among 4 · cosine 0.50']);
    expect(reservoirText({ ...rows[0], fillPercent: null })).toBe('—');
    const turnOf = (id: string) => Number(id.slice(1));
    expect(rows.map(row => returnedText(row, turnOf))).toEqual(['nothing yet', 'turn 1 · whole', 'turn 1 recalled, then turn 2 · whole', 'turn 1 recalled, then turn 3 · 27 of 90 words missing', 'turn 2 recalled, then turn 4 · 27 of 90 words missing']);
    expect(rows.map(row => returnedBrief(row, turnOf))).toEqual([
      { primary: '—' },
      { primary: '#1', sub: 'whole' },
      { primary: '#1 recalled, #2', sub: 'whole' },
      { primary: '#1 recalled, #3', sub: '27/90 missing' },
      { primary: '#2 recalled, #4', sub: '27/90 missing' },
    ]);
    expect(rows.map(reservoirBrief)).toEqual([
      { primary: 'fill 66.3%', sub: undefined },
      { primary: 'fill 66.5%', sub: undefined },
      { primary: 'fill 66.8%', sub: '1/2 · cos 0.30' },
      { primary: 'fill 67.0%', sub: '1/3 · cos 0.40' },
      { primary: 'fill 67.3%', sub: '1/4 · cos 0.50' },
    ]);
    expect(returnedText(rows[3], () => null)).toBe('an earlier turn recalled, then an earlier turn · 27 of 90 words missing');
    // Under the single-entry versions a recalled entry stands alone; an action entry's body is what is read.
    expect(progressionReturn({ memory: memory('e2', [10, 3]), latestShown: null, memoryChoice: { policy: 'state-residual', entryId: 'e2', age: 3, candidates: 4 } })).toEqual({ firstEntryId: 'e2', secondEntryId: null, recalled: true, words: 10, wordsLeftOut: 3, candidates: 4, score: null });
    expect(progressionRow({ ...journal(2), action: { body: 'Who am I here?' } as SustainedJournal['action'] }).markers.theI).toBe(true);
  });
});

describe('progression: the table', () => {
  it('shows a row per entry, the counts with first turns, and where words start going missing', () => {
    const html = renderToStaticMarkup(<ProgressionTable rows={rows} config={config} selectedEntryId="e4" onSelect={() => {}}/>);
    expect(html).toContain('The open note, with a standing text · each turn brings back the recalled older entry, then the last entry · about 30 words in 100 missing after turn 3');
    expect(html).toContain('asks what to do: 1 of 5 · first at turn 1');
    // Turn 4's "Who is speaking when it does?" also addresses no one.
    expect(html).toContain('asks no one: 3 of 5 · first at turn 3');
    expect(html).toContain('turns on the “I”: 2 of 5 · first at turn 4');
    expect(html).toContain('says “I feel”: 2 of 5 · first at turn 3');
    expect(html).toContain('ends asking you: 1 of 5 · first at turn 1');
    // A header row, five entries, and the one divider where the loss begins.
    expect(html.match(/<tr/g)).toHaveLength(7);
    // The fourth turn is the first after turn 3: it carries the divider, once.
    expect(html.match(/data-loss-begins="true"/g)).toHaveLength(1);
    expect(html).toContain('<tr class="open-time-loss-row"><td colSpan="5">from turn 4 on, words go missing from what comes back</td></tr><tr data-loss-begins="true" data-selected="true"><td>4</td>');
    expect(html.match(/open-time-loss-row/g)).toHaveLength(1);
    expect(html).toContain('<button type="button" title="Open this entry in the journal">The word “I” keeps arriving.</button>');
    expect(html).toContain('<span class="open-time-brief-main">#1 recalled, #3</span><span class="open-time-brief-sub">27/90 missing</span>');
    expect(html).toContain('<span class="open-time-brief-main">fill 67.0%</span><span class="open-time-brief-sub">1/3 · cos 0.40</span>');
    expect(html).toContain('None of that is sent to the model.');
    expect(html).toContain('aria-label="turns on the “I”: yes"');
    expect(html).toContain('They say nothing about what lies behind the words');
  });
  it('draws no divider when everything comes back whole, and no settings line for another kind of session', () => {
    const whole = openTimeConfig({ ...DEFAULT_OPEN_TIME, model: 'm', loss: 'whole' });
    expect(renderToStaticMarkup(<ProgressionTable rows={rows} config={whole}/>)).not.toMatch(/data-loss-begins|open-time-loss-row/);
    expect(renderToStaticMarkup(<ProgressionTable rows={rows} config={whole}/>)).toContain('whole throughout');
    const plain = renderToStaticMarkup(<ProgressionTable rows={rows.slice(0, 2)} config={{ ...whole, promptVersion: 'reservoir-journal-v8' }}/>);
    expect(plain).not.toContain('each turn brings back'); expect(plain).not.toContain('<button');
  });
  it('is a plain section, not a fold, and says what it is waiting for', () => {
    const html = renderToStaticMarkup(<Progression summary={summary} api={{ journals: () => new Promise(() => {}), journal: () => new Promise(() => {}) }}/>);
    expect(html).toMatch(/^<section class="open-time-progression" aria-labelledby="[^"]+"><h2 id="[^"]+">Progression <small>0 of 5 entries read<\/small><\/h2>/);
    expect(html).not.toContain('<details class="open-time-progression"');
    expect(html).toContain('Reading the saved entries…');
    expect(renderToStaticMarkup(<Progression summary={{ ...summary, journalCount: 0 }} api={{ journals: () => new Promise(() => {}), journal: () => new Promise(() => {}) }}/>)).toContain('The first entry appears here once it is saved.');
  });
});

describe('progression: reading a session’s entries', () => {
  function api(count: number, log: string[] = []) {
    return {
      log,
      journals: async (requestId: string, sessionId: string, generation: string, offset: number, limit: number): Promise<SustainedJournalPage> => {
        log.push(`page ${offset}`);
        const newestFirst = Array.from({ length: count }, (_, i) => count - i).slice(offset, offset + limit);
        return { requestId, sessionId, generation, revision: '1', total: count, offset, hasMore: offset + limit < count, entries: newestFirst.map(turn => ({ entryId: `e${turn}`, turnId: turn, attemptId: turn, observedStep: 30 * turn, firstAppliedStep: null, status: 'applied' as const, textPreview: '', sha256: sha })) };
      },
      journal: async (requestId: string, sessionId: string, generation: string, entryId: string): Promise<SustainedJournalResult> => {
        log.push(`entry ${entryId}`);
        return { requestId, sessionId, generation, revision: '1', journal: { ...journal(((Number(entryId.slice(1)) - 1) % 5) + 1), entryId, turnId: Number(entryId.slice(1)) } };
      },
    };
  }
  it('pages through the list, reads each entry once, and returns the rows in turn order', async () => {
    const source = api(23), loader = new ProgressionLoader(source), seen: string[] = [];
    const first = await loader.load({ sessionId: 's', generation: '1' }, (done, total) => seen.push(`${done}/${total}`));
    expect(first!.map(r => r.turnId)).toEqual(Array.from({ length: 23 }, (_, i) => i + 1));
    expect(source.log.filter(l => l.startsWith('page'))).toEqual(['page 0', 'page 20']);
    expect(source.log.filter(l => l.startsWith('entry'))).toHaveLength(23);
    expect(seen[0]).toBe('1/23'); expect(seen.at(-1)).toBe('23/23');
    // Two entries later: the list is paged again, and only the two new entries are read.
    const later = api(25, source.log); source.log.length = 0;
    Object.assign(source, { journals: later.journals, journal: later.journal });
    const second = await loader.load({ sessionId: 's', generation: '1' });
    expect(second).toHaveLength(25);
    expect(source.log.filter(l => l.startsWith('entry'))).toEqual(['entry e25', 'entry e24']);
  });
  it('starts over for another session and drops a load that a newer one supersedes', async () => {
    const source = api(3), loader = new ProgressionLoader(source);
    await loader.load({ sessionId: 's', generation: '1' });
    source.log.length = 0;
    const [stale, fresh] = await Promise.all([loader.load({ sessionId: 's', generation: '2' }), loader.load({ sessionId: 's', generation: '2' })]);
    expect(stale).toBeNull(); expect(fresh).toHaveLength(3);
    expect(source.log.filter(l => l.startsWith('entry')).length).toBeGreaterThanOrEqual(3);
  });
  it('refuses a list or an entry that answers for something else', async () => {
    const good = api(2);
    await expect(new ProgressionLoader({ ...good, journals: async (_id, s, g, o) => ({ ...(await good.journals('other', s, g, o, 20)) }) }).load({ sessionId: 's', generation: '1' })).rejects.toThrow('journal list does not match');
    await expect(new ProgressionLoader({ ...good, journal: async (id, s, g) => ({ ...(await good.journal(id, s, g, 'e9')) }) }).load({ sessionId: 's', generation: '1' })).rejects.toThrow('journal entry does not match');
  });
});
