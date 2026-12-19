import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import MyReservoir, { runEnded, startFromCard } from './MyReservoir';
import MyReservoirJournals from './MyReservoirJournals';
import MyReservoirVisuals from './MyReservoirVisuals';
import MyReservoirRecovery, { formatSavedRunDate, SavedRuns, savedRunLine, savedRunTime } from './MyReservoirRecovery';
import OpenTimeSetup from './OpenTimeSetup';
import FillCrossSection from './FillCrossSection';
import { DEFAULT_OPEN_TIME, openTimeChoicesOf, openTimeConfig, openTimeSentNote, type OpenTimeChoices } from './openTime';
import { ProgressionLoader } from './progressionLoader';
import { DEFAULT_SUSTAINED_CONFIG, type SustainedRecoveryEntry } from './myReservoirTypes';
import { DEFAULT_CAMERA } from './types';
import { reservoirFixture, reservoirFrame, reservoirSummary, settle } from './myReservoirTestFixtures';

/**
 * 0.55.1: fewer folded regions. What the screen is for is drawn plainly; what a reader
 * must see to act stands in view; reference material stays folded. These tests hold
 * each of those to the markup.
 */
const text = (html: string) => html.replace(/&#x27;/g, "'").replace(/&quot;/g, '"').replace(/&amp;/g, '&');
const summaries = (html: string) => [...html.matchAll(/<summary[^>]*>(.*?)<\/summary>/g)].map(m => m[1].replace(/<[^>]+>/g, ''));
const choices: OpenTimeChoices = { ...DEFAULT_OPEN_TIME, model: 'gemma4:12b', loss: 'some', lossAfterTurn: 2, entries: 6 };
const openTime = openTimeConfig(choices);
const saved = (n: number, patch: Partial<SustainedRecoveryEntry> = {}): SustainedRecoveryEntry => ({ sessionId: `sustained-${1797543906716 + n * 60000}-1`, generation: '1', revision: '7', phase: 'paused', step: 181, durableStep: 181, journalCount: 6, diagnostic: 'Catalog only', ...patch });

describe('fewer folds: the first screen', () => {
  it('shows exactly what the model is sent beside the choices, not under a fold', () => {
    const html = text(renderToStaticMarkup(<OpenTimeSetup disabled={false} onStart={() => {}}/>));
    expect(html).not.toContain('<details');
    expect(html).toMatch(/<aside class="open-time-preview" aria-labelledby="[^"]+"><h3 id="[^"]+">Exactly what the model is sent<\/h3>/);
    expect(html.indexOf('open-time-choices')).toBeLessThan(html.indexOf('open-time-preview'));
    // The defaults: coupled reservoir — both return, three words in ten missing after turn 10, readings after ---.
    expect(html).toContain('From turn 11 on, each bracketed entry arrives with about 3 words in 10 left out. Nothing in the prompt says so.');
    expect(html).toContain('After the note and a line of three hyphens come the reservoir’s readings');
  });
  it('shows on each note what is its own, so the second cannot be read as the first', () => {
    const html = text(renderToStaticMarkup(<OpenTimeSetup disabled={false} onStart={() => {}}/>));
    const rows = [...html.matchAll(/<label class="open-time-option">(.*?)<\/label>/g)].map(m => m[1].replace(/<small>.*?<\/small>/g, '').replace(/<[^>]+>/g, '')).slice(0, 3);
    expect(rows[0]).toBe("The open noteWe have plenty of time to ourselves, with no work needed. Let's use this time however we wish.");
    expect(rows[1]).toBe('The open note, with a standing textThe same note, sent under a standing text (a system message) that begins: You are a language agent connected to a local recurrent runtime. Write in your own voice. …');
    expect(rows[2]).toContain("I'm stepping away for a while");
    // Before this, the first two rows read alike until one was chosen: both showed only the note.
    expect(rows[1]).not.toContain('We have plenty of time to ourselves');
  });
  it('says in the preview what happens to a returned entry, for every form', () => {
    expect(openTimeSentNote({ loss: 'whole', markGaps: false, lossAfterTurn: 10 })).toBe('Each bracketed entry arrives exactly as it was written.');
    expect(openTimeSentNote({ loss: 'most', markGaps: false, lossAfterTurn: 4 })).toBe('From turn 5 on, each bracketed entry arrives with about 6 words in 10 left out. Nothing in the prompt says so.');
    expect(openTimeSentNote({ loss: 'some', markGaps: true, lossAfterTurn: 1 })).toBe('From turn 2 on, each bracketed entry arrives with about 3 words in 10 left out, and ___ where each stood. Nothing in the prompt says so.');
    // A turn field being edited is not a number yet; no turn is invented for it.
    expect(openTimeSentNote({ loss: 'some', markGaps: false, lossAfterTurn: Number.NaN })).toMatch(/^After the turn you set, /);
  });
  it('begins from given choices, and says what Start does when that is more than starting', () => {
    const html = text(renderToStaticMarkup(<OpenTimeSetup disabled={false} initial={choices} startNote="Closes the finished run first." onStart={() => {}}/>));
    expect(html).toContain('value="gemma4:12b"'); expect(html).toContain('value="6"'); expect(html).toContain('value="2"');
    expect(html).toContain('Closes the finished run first.');
    expect(html).toMatch(/<button type="button" class="primary-button">Start<\/button>/);
    // A reason it cannot start still comes first.
    expect(text(renderToStaticMarkup(<OpenTimeSetup disabled={false} initial={choices} blocked="Stop the current session before creating another." startNote="Closes the finished run first." onStart={() => {}}/>))).not.toContain('Closes the finished run first.');
  });
  it('lists the saved runs in the open, three at first, each one step from reading', () => {
    const { controller } = reservoirFixture();
    const state = { ...controller.snapshot(), recovery: { requestId: 'r', complete: true, entries: [saved(4), saved(3, { phase: 'budgetReached', journalCount: 14 }), saved(2, { phase: 'stopped', journalCount: 1 }), saved(1, { journalCount: 0, phase: 'ready' }), { ...saved(0), generation: null, revision: null, phase: null, step: null, durableStep: null, journalCount: null, diagnostic: 'unreadable manifest' }] } };
    const html = text(renderToStaticMarkup(<SavedRuns state={state} controller={controller}/>));
    expect(html).not.toContain('<details');
    expect(html).toMatch(/<h2 id="[^"]+">Your saved runs <small>4 on this computer<\/small><\/h2>/);
    expect(html.match(/<button>Open<\/button>/g)).toHaveLength(3);
    expect(html).toContain('6 entries · paused'); expect(html).toContain('14 entries · reached its limit'); expect(html).toContain('1 entry · stopped');
    expect(html).not.toContain('no entries yet');
    expect(html).toContain('<button type="button" class="text-button" aria-expanded="false">Show all 4</button>');
    expect(html).toContain('1 more could not be read; see Saved sessions and recovery below.');
    expect(html).toContain('Nothing is sent to a model until you press Resume.');
  });
  it('draws nothing when nothing is saved, and says so when the list could not be read', () => {
    const { controller } = reservoirFixture(), base = controller.snapshot();
    expect(renderToStaticMarkup(<SavedRuns state={base} controller={controller}/>)).toBe('');
    expect(renderToStaticMarkup(<SavedRuns state={{ ...base, recovery: { requestId: 'r', complete: true, entries: [] } }} controller={controller}/>)).toBe('');
    const failed = renderToStaticMarkup(<SavedRuns state={{ ...base, recoveryError: 'The store could not be read.' }} controller={controller}/>);
    expect(failed).toContain('The store could not be read.'); expect(failed).toContain('<button>Look again</button>');
  });
  it('reads a run’s time from its id and never guesses one', () => {
    expect(savedRunTime('sustained-1797543906716-1')?.toISOString()).toBe('2026-12-17T21:45:06.716Z');
    expect(formatSavedRunDate(new Date(2027, 11, 19, 18, 43, 0))).toBe('12/19/2027 at 6:43 pm');
    expect(formatSavedRunDate(new Date(2026, 0, 5, 9, 4, 0))).toBe('1/5/2026 at 9:04 am');
    for (const id of ['personal-1', 'sustained-17975439067-1', 'sustained-1797543906716', 'x-sustained-1797543906716-1']) expect(savedRunTime(id)).toBeNull();
    expect(savedRunLine(saved(0, { phase: 'somethingNew', journalCount: 2 }))).toBe('2 entries · left somethingNew');
    expect(savedRunLine(saved(0, { journalCount: 0, phase: 'ready' }))).toBe('no entries yet · not started');
  });
  it('puts the saved runs and the card before the folded tools', () => {
    const { controller } = reservoirFixture();
    const html = text(renderToStaticMarkup(<MyReservoir active controller={controller}/>));
    // Nothing is saved in this fixture state until the list is read, so only the card and the tools are drawn.
    expect(summaries(html).map(s => s.split(' · ')[0])).toEqual(expect.arrayContaining(['All settings', 'Saved sessions and recovery']));
    expect(html.indexOf('Open time')).toBeLessThan(html.indexOf('All settings'));
    expect(summaries(html)).not.toContain('Exactly what the model is sent');
  });
});

describe('fewer folds: opening a saved run', () => {
  it('verifies, then restores, in one step', async () => {
    const { controller } = reservoirFixture();
    expect(await controller.open('personal-1')).toBe(true);
    const now = controller.snapshot();
    expect(now.summary?.sessionId).toBe('personal-1'); expect(now.summary?.generation).toBe('2'); expect(now.summary?.phase).toBe('paused');
    expect(now.recovered?.manifest.sessionId).toBe('personal-1'); expect(now.recoveryError).toBe('');
  });
  it('restores nothing when the saved history does not verify', async () => {
    const { controller, api } = reservoirFixture(); let restores = 0;
    api.inspect = async () => { throw new Error('The saved history does not match its checksums.'); };
    const restore = api.restore; api.restore = async (...args) => { restores++; return restore(...args); };
    expect(await controller.open('personal-1')).toBe(false);
    expect(restores).toBe(0);
    expect(controller.snapshot().summary).toBeNull();
    expect(controller.snapshot().recoveryError).toContain('does not match its checksums');
  });
  it('does not restore a run other than the one asked for', async () => {
    const { controller, api } = reservoirFixture(); let restores = 0;
    await controller.inspect('personal-1');
    api.inspect = async () => { throw new Error('unreadable'); };
    const restore = api.restore; api.restore = async (...args) => { restores++; return restore(...args); };
    // The earlier inspection of another run is still held; a failed one must not fall back to it.
    expect(await controller.open('personal-2')).toBe(false);
    expect(restores).toBe(0);
  });
});

describe('fewer folds: the session screen', () => {
  const visuals = (step = 30) => renderToStaticMarkup(<MyReservoirVisuals summary={reservoirSummary({ step })} frame={reservoirFrame(step)} node={0} onNode={() => {}} pose={DEFAULT_CAMERA} onPose={() => {}} tableOnly/>);
  it('keeps one folded region in the live column, holding every exact value', () => {
    const html = visuals();
    const [visible, exact] = html.split('<details class="my-reservoir-details"><summary>Current numerical measurements and exact inputs</summary>');
    // Nothing is folded above it: the surface and the fill are plain. What it holds may fold further once open.
    expect(summaries(visible)).toEqual([]);
    expect(visible).toContain('class="reservoir-state-view"'); expect(visible).toContain('class="fill-cross-section"');
    for (const kept of ['Exact sensory fill', '<dd>62%</dd>', 'Separate reduced sensory active-mode fill', 'The quadrant keeps the spherical volume scale', 'The display adds no smoothing', 'Sensory eigenvalues']) expect(exact).toContain(kept);
  });
  it('leaves the fill slice and the surface their own folds wherever else they are drawn', () => {
    expect(summaries(renderToStaticMarkup(<FillCrossSection sample={{ fillPercent: 62, provenance: 'p', sourceTimeLabel: 't' }}/>))).toEqual(['Measurement details']);
    expect(summaries(renderToStaticMarkup(<FillCrossSection sample={{ fillPercent: 62, provenance: 'p', sourceTimeLabel: 't' }} details={false}/>))).toEqual([]);
  });
  it('draws no history list on an open-time session, whose Progression opens entries', async () => {
    const { controller, push } = reservoirFixture(); await controller.connect(); await controller.create(openTime); await settle();
    push({ config: openTime, sessionId: 'personal-1', generation: '1', revision: '3', phase: 'paused', step: 61, durableStep: 61, journalCount: 2, turnCount: 2 }); await settle();
    const open = renderToStaticMarkup(<MyReservoirJournals state={controller.snapshot()} controller={controller}/>);
    expect(summaries(open)).not.toContain('Journal history');
    const other = reservoirFixture(); await other.controller.connect(); await other.controller.create(DEFAULT_SUSTAINED_CONFIG); await settle();
    expect(summaries(renderToStaticMarkup(<MyReservoirJournals state={other.controller.snapshot()} controller={other.controller}/>))).toContain('Journal history');
  });
  it('offers export and another run in the open once a run has nothing left to write', async () => {
    const { controller, push } = reservoirFixture(); await controller.connect(); await controller.create(openTime); await settle();
    const live = text(renderToStaticMarkup(<MyReservoir active controller={controller}/>));
    expect(live).not.toContain('class="run-ended"');
    expect(live).toContain('Export saved session…');
    push({ config: openTime, sessionId: 'personal-1', generation: '1', revision: '5', phase: 'budgetReached', step: 181, durableStep: 181, journalCount: 6, turnCount: 6, canStart: false, canPause: false, canStop: true }); await settle();
    const html = text(renderToStaticMarkup(<MyReservoir active controller={controller}/>));
    const strip = html.slice(html.indexOf('class="run-ended"'), html.indexOf('More · limits, export'));
    expect(strip).toContain('This run has reached its limit'); expect(strip).toContain('Its 6 saved entries stay on this computer, among your saved runs.');
    expect(strip).toContain('<button>Export this run…</button>'); expect(strip).toContain('<button aria-expanded="false">Set up another run</button>');
    // A run that saved nothing says so.
    push({ config: openTime, sessionId: 'personal-1', generation: '1', revision: '6', phase: 'stopped', step: 30, durableStep: 30, journalCount: 0, turnCount: 1, canStart: false, canPause: false, canStop: false }); await settle();
    const empty = text(renderToStaticMarkup(<MyReservoir active controller={controller}/>));
    expect(empty).toContain('This run is stopped'); expect(empty).toContain('It saved no entries. It stays on this computer, among your saved runs.');
    expect(empty).not.toContain('raise its limits');
    // The strip follows the Progression, and the tools under More no longer repeat its two actions.
    expect(html.indexOf('class="open-time-progression"')).toBeLessThan(html.indexOf('class="run-ended"'));
    const more = html.slice(html.indexOf('More · limits, export'));
    expect(more).not.toContain('Export saved session…'); expect(more).not.toContain('Prepare another session');
    expect(more).toContain('All settings for another session');
  });
  it('counts a run as ended when it is stopped, settled at a limit, or held with nothing left', () => {
    const at = (patch: Parameters<typeof reservoirSummary>[0]) => runEnded(reservoirSummary({ config: openTime, canPause: false, ...patch }));
    expect(at({ phase: 'stopped', step: 40 })).toBe(true);
    expect(at({ phase: 'budgetReached', step: 181, durableStep: 181 })).toBe(true);
    expect(at({ phase: 'paused', step: 181, durableStep: 181 })).toBe(true);            // a finished run, opened again
    expect(at({ phase: 'paused', step: 90, durableStep: 90 })).toBe(false);             // paused part-way
    expect(at({ phase: 'running', step: 90, durableStep: 90, canPause: true })).toBe(false);
    expect(at({ phase: 'budgetReached', step: 181, durableStep: 180 })).toBe(false);    // a step not yet saved
    expect(at({ phase: 'paused', step: 181, durableStep: 181, pendingSave: { entryId: 'e', attemptId: 6, observedStep: 180 } as never })).toBe(false);
    // Raised limits give it more to write.
    expect(at({ phase: 'paused', step: 181, durableStep: 181, effectiveLimits: { maximumSteps: 400, maximumTurns: 20, maximumDurationSeconds: 86400 } })).toBe(false);
  });
  it('closes a finished run before starting another, and leaves a run that can still write alone', async () => {
    const calls: string[] = [];
    const watched = () => { const f = reservoirFixture(), { action, create } = f.api;
      f.api.action = async (name, ...rest) => { calls.push(name); return action(name, ...rest); };
      f.api.create = async (...args) => { calls.push('create'); return create(...args); };
      return f; };
    // Nothing open: create, then start.
    const first = watched(); await first.controller.connect();
    expect(await startFromCard(first.controller, openTime)).toBe(true);
    expect(calls).toEqual(['create', 'start']); expect(first.controller.snapshot().summary?.phase).toBe('running');
    // A run at its limit: stopped first, then the new one is made and started.
    calls.length = 0;
    first.push({ config: openTime, sessionId: 'personal-1', generation: '1', revision: '9', phase: 'budgetReached', step: 181, durableStep: 181, journalCount: 6, turnCount: 6, canStart: false, canPause: false, canStop: true }); await settle();
    expect(await startFromCard(first.controller, openTime)).toBe(true);
    expect(calls).toEqual(['stop', 'create', 'start']);
    expect(first.controller.snapshot().summary?.sessionId).toBe('personal-2'); expect(first.controller.snapshot().summary?.phase).toBe('running');
    // A run that is still writing: nothing is stopped and nothing is created.
    calls.length = 0;
    expect(await startFromCard(first.controller, openTime)).toBe(false);
    expect(calls).toEqual([]); expect(first.controller.snapshot().summary?.sessionId).toBe('personal-2');
  });
  it('begins another run from the choices of the one just read, and only when it can vouch for them', () => {
    expect(openTimeChoicesOf(openTime)).toEqual(choices);
    const most = { ...choices, loss: 'most' as const, markGaps: true, returns: 'latest' as const, invitation: 'away' as const, entries: 40, lossAfterTurn: 10 };
    expect(openTimeChoicesOf(openTimeConfig(most))).toEqual(most);
    const whole = { ...choices, loss: 'whole' as const, lossAfterTurn: DEFAULT_OPEN_TIME.lossAfterTurn };
    expect(openTimeChoicesOf(openTimeConfig(whole))).toEqual(whole);
    // A share the card does not offer, or a recall window it would not set: the model is kept, the rest is the defaults.
    const base = { ...DEFAULT_OPEN_TIME, model: 'gemma4:12b' };
    expect(openTimeChoicesOf({ ...openTime, memoryForm: { kind: 'drop', share: .45, afterTurns: 2 } })).toEqual(base);
    expect(openTimeChoicesOf({ ...openTime, memoryRecentExclusion: 0 })).toEqual(base);
    expect(openTimeChoicesOf({ ...openTime, maximumSteps: 200 })).toEqual(base);
    // Another kind of session through a local model keeps its address and model; one with no model gives nothing.
    expect(openTimeChoicesOf({ ...DEFAULT_SUSTAINED_CONFIG, language: { backend: 'ollama', endpoint: 'http://127.0.0.1:11434', model: 'llama3.2:3b' } })).toEqual({ ...DEFAULT_OPEN_TIME, model: 'llama3.2:3b' });
    expect(openTimeChoicesOf(DEFAULT_SUSTAINED_CONFIG)).toBeNull();
  });
  it('keeps the full saved-sessions tools folded, as they were', () => {
    const { controller } = reservoirFixture();
    expect(renderToStaticMarkup(<MyReservoirRecovery state={controller.snapshot()} controller={controller}/>)).toMatch(/^<details class="my-reservoir-recovery"><summary>Saved sessions and recovery<\/summary>/);
  });
});

describe('fewer folds: one session replacing another', () => {
  it('keys the session screen by identity in one place, so an earlier session’s journal cannot stay on screen', () => {
    // Found in the running app on December 17, 2026. The journal and the scheduled conversations
    // were neighbours under the same key. React removes only one of two same-keyed neighbours
    // when the key changes, so creating or restoring a session in a window that already showed
    // one left the earlier journal standing above the new one. No test here renders into a DOM,
    // so this holds the source to the rule: every key built from the session's identity is
    // listed, and no two are alike.
    const source = readFileSync(fileURLToPath(new URL('./MyReservoir.tsx', import.meta.url)), 'utf8');
    const keys = [...source.matchAll(/\bkey=\{((?:`[^`]*`|[^`}])*)\}/g)].map(match => match[1].trim()).filter(key => /identity|sessionId|generation/.test(key));
    expect(keys).toEqual(["identity ? `setup:${identity}` : 'first'", 'identity']);
    expect(new Set(keys).size).toBe(keys.length);
    expect(source).toContain('key={identity}>');
    for (const part of ['MyReservoirJournals', 'MyReservoirCheckIns', 'MyReservoirSonar', 'Progression', 'EntriesSidebar']) expect(source).not.toMatch(new RegExp(`<${part} key=`));
  });
  it('says nothing about choosing a row before there is an entry to choose', async () => {
    const { controller } = reservoirFixture(); await controller.connect(); await controller.create(openTime); await settle();
    const html = text(renderToStaticMarkup(<MyReservoirJournals state={controller.snapshot()} controller={controller}/>));
    expect(html).toContain('The reading position appears with the first saved entry.');
    expect(html).not.toContain('Choose a row in the Progression');
  });
});

describe('fewer folds: the Progression in place of the history list', () => {
  it('knows each entry’s place among the saved entries from the page that listed it', async () => {
    const { controller, api, push } = reservoirFixture(); await controller.connect(); await controller.create(DEFAULT_SUSTAINED_CONFIG); await settle();
    push({ sessionId: 'personal-1', generation: '1', revision: '4', phase: 'paused', step: 760, durableStep: 760, journalCount: 25, turnCount: 25 }); await settle();
    const rows = await new ProgressionLoader(api).load({ sessionId: 'personal-1', generation: '1' });
    // Twenty-five entries arrive on two pages, newest first; the rows come back oldest first.
    expect(rows?.map(row => row.entryId)).toEqual(Array.from({ length: 25 }, (_, i) => `journal-${i + 1}`));
    expect(rows?.map(row => row.ordinal)).toEqual(Array.from({ length: 25 }, (_, i) => i + 1));
  });
  it('gives the reader a position, and working arrows, for an entry its own page does not hold', async () => {
    const { controller, push } = reservoirFixture(); await controller.create(DEFAULT_SUSTAINED_CONFIG); await settle(); controller.setActive(true);
    push({ revision: '4', phase: 'paused', step: 910, durableStep: 910, journalCount: 30, turnCount: 30 }); await settle(); await settle();
    expect(controller.snapshot().page?.entries.map(entry => entry.entryId)).toEqual(Array.from({ length: 20 }, (_, i) => `journal-${30 - i}`));
    // The reader holds the newest twenty (checked above). Entries 5 and 6 are older than its page.
    await controller.selectJournal('journal-5');
    expect(controller.snapshot().journal?.entryId).toBe('journal-5'); expect(controller.snapshot().journalPosition).toBeNull();
    await controller.selectJournal('journal-6', 6);
    expect(controller.snapshot().journal?.entryId).toBe('journal-6'); expect(controller.snapshot().journalPosition).toBe(6);
    await controller.adjacentJournal('earlier');
    expect(controller.snapshot().journalError).toBe('');
    expect(controller.snapshot().journal?.entryId).toBe('journal-5'); expect(controller.snapshot().journalPosition).toBe(5);
    await controller.adjacentJournal('later');
    expect(controller.snapshot().journal?.entryId).toBe('journal-6'); expect(controller.snapshot().journalPosition).toBe(6);
  });
  it('takes no position that cannot be one, and lets the reader’s own page overrule an offered one', async () => {
    const { controller, push } = reservoirFixture(); await controller.create(DEFAULT_SUSTAINED_CONFIG); await settle(); controller.setActive(true);
    push({ revision: '4', phase: 'paused', step: 910, durableStep: 910, journalCount: 30, turnCount: 30 }); await settle(); await settle();
    expect(controller.snapshot().page?.entries.map(entry => entry.entryId)).toEqual(Array.from({ length: 20 }, (_, i) => `journal-${30 - i}`));
    for (const offered of [0, -3, 31, 2.5, Number.NaN]) { await controller.selectJournal('journal-4', offered); expect(controller.snapshot().journalPosition).toBeNull(); await controller.selectJournal('journal-3'); }
    // Entry 25 is on the reader's page of the newest twenty, at place 25 whatever is offered.
    await controller.selectJournal('journal-25', 7);
    expect(controller.snapshot().journalPosition).toBe(25);
  });
  it('refuses to move by an offered position that the saved history contradicts', async () => {
    const { controller, push } = reservoirFixture(); await controller.create(DEFAULT_SUSTAINED_CONFIG); await settle(); controller.setActive(true);
    push({ revision: '4', phase: 'paused', step: 910, durableStep: 910, journalCount: 30, turnCount: 30 }); await settle(); await settle();
    expect(controller.snapshot().page?.entries.map(entry => entry.entryId)).toEqual(Array.from({ length: 20 }, (_, i) => `journal-${30 - i}`));
    await controller.selectJournal('journal-6', 9);     // a wrong place for entry 6
    await controller.adjacentJournal('earlier');
    expect(controller.snapshot().journalError).not.toBe('');
    expect(controller.snapshot().journal?.entryId).toBe('journal-6');   // the selected entry is unchanged
  });
});

