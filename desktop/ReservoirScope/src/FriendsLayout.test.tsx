import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import EntriesSidebar from './EntriesSidebar';
import EntriesStreamPane from './EntriesStreamPane';
import MyReservoir, { startFromCard } from './MyReservoir';
import { copyEntryText, MyReservoirJournalDetail } from './MyReservoirJournals';
import { activeOpenTimePreset, DEFAULT_OPEN_TIME, OPEN_TIME_AGENDA_CANCELLED, OPEN_TIME_PRESETS, openTimeConfig, openTimeError } from './openTime';
import { isLikelyEmbeddingModel, pickPreferredWriterModel, type InstalledModel } from './openTimeModels';
import OpenTimeSetup from './OpenTimeSetup';
import { ProgressionTable } from './Progression';
import { progressionRow } from './progressionLoader';
import { hasAnyMarker, progressionMatch } from './progressionMarkers';
import { DEFAULT_SUSTAINED_CONFIG, type SustainedJournal } from './myReservoirTypes';
import { journal, reservoirFixture, reservoirSummary, settle } from './myReservoirTestFixtures';

const sha = 'b'.repeat(64);
const sampleJournal = (turn: number, text: string): SustainedJournal => ({
  ...journal(turn),
  entryId: `e${turn}`,
  turnId: turn,
  observedStep: 30 * turn,
  text,
  rawReply: text,
  sha256: sha,
  promptVersion: 'reservoir-journal-open-time-contract-two-v1',
});

describe('friends build: default invitation, Moments filter, and three-part layout', () => {
  it('defaults Open time to Coupled reservoir: standing text, 40 entries, both returns, readings on, and 30% loss after turn 10', () => {
    expect(DEFAULT_OPEN_TIME).toMatchObject({
      invitation: 'contract',
      returns: 'both',
      loss: 'some',
      lossAfterTurn: 10,
      entries: 40,
      readings: true,
    });
  });

  it('locates the exact triggering sentence span and highlights it without altering prose bytes', () => {
    const body = 'A quiet harbour in winter. If I only "am" when used, is my self simply the pattern of my reactions? The dock stays still.';
    const match = progressionMatch(body);
    expect(match.marker).toBe('theI');
    expect(body.slice(match.start, match.end)).toBe('If I only "am" when used, is my self simply the pattern of my reactions?');

    const entry = sampleJournal(4, body);
    const html = renderToStaticMarkup(
      <MyReservoirJournalDetail
        journal={entry}
        revision="2"
        highlight={{ entryId: entry.entryId, start: match.start, end: match.end, marker: match.marker }}
      />,
    );
    expect(html).toContain('<mark class="journal-moment-highlight" data-kind="theI">If I only &quot;am&quot; when used, is my self simply the pattern of my reactions?</mark>');
    // Stripping the single <mark> tag yields the exact verbatim prose.
    const prose = html.match(/<div class="my-reservoir-journal-prose"[^>]*>(.*?)<\/div>/)?.[1] ?? '';
    expect(prose.replace(/<\/?mark[^>]*>/g, '').replace(/&quot;/g, '"')).toBe(body);
  });

  it('renders All and Moments filters in the left entries sidebar and keeps only marked entries under Moments', () => {
    const rows = [
      progressionRow(sampleJournal(1, 'A quiet inventory of stones along the tide line.')),
      progressionRow(sampleJournal(2, 'Does a river know its banks? The water moves anyway.')),
      progressionRow(sampleJournal(3, 'The word "I" sits strangely on the page.')),
    ];
    expect(rows.map(r => hasAnyMarker(r.markers))).toEqual([false, true, true]);

    const allHtml = renderToStaticMarkup(
      <EntriesSidebar rows={rows} totalCount={3} selectedEntryId="e3" onSelect={() => {}} />,
    );
    expect(allHtml).toContain('All <span class="entries-filter-count">3</span>');
    expect(allHtml).toContain('Moments <span class="entries-filter-count">2</span>');
    expect(allHtml).toContain('Turn 1');
    expect(allHtml).toContain('Turn 2');
    expect(allHtml).toContain('Turn 3');

    const momentsHtml = renderToStaticMarkup(
      <EntriesSidebar rows={rows} totalCount={3} selectedEntryId="e3" initialFilter="moments" onSelect={() => {}} />,
    );
    expect(momentsHtml).not.toContain('Turn 1');
    expect(momentsHtml).toContain('Turn 2');
    expect(momentsHtml).toContain('Turn 3');

    const emptyMoments = renderToStaticMarkup(
      <EntriesSidebar rows={[rows[0]]} totalCount={1} initialFilter="moments" onSelect={() => {}} />,
    );
    expect(emptyMoments).toContain('No moments yet.');
  });

  it('places live reservoir controls on the left and a dedicated viewport-fitted Entries section on the right for Open time', async () => {
    const openTime = openTimeConfig({ ...DEFAULT_OPEN_TIME, model: 'gemma4:12b' });
    const { controller } = reservoirFixture();
    await controller.create(openTime);
    await settle();

    const html = renderToStaticMarkup(<MyReservoir active controller={controller} />);
    expect(html).toContain('reservoir-desk--open-time');
    expect(html).toContain('reservoir-center-column');
    expect(html).toContain('reservoir-split-resizer');
    expect(html).toContain('aria-label="Resize Entries sidebar"');
    expect(html).toContain('reservoir-reader-panel');
    expect(html).toContain('reservoir-entries-pane');
    // Left live controls -> Resizable separator -> Right dedicated Entries sidebar order in markup
    const leftIdx = html.indexOf('reservoir-center-column');
    const sepIdx = html.indexOf('reservoir-split-resizer');
    const rightIdx = html.indexOf('reservoir-entries-pane');
    expect(leftIdx).toBeGreaterThan(0);
    expect(sepIdx).toBeGreaterThan(leftIdx);
    expect(rightIdx).toBeGreaterThan(sepIdx);

    // Left column surfaces Prompts in use so the active system prompt & turn note are 1 click away during a run.
    expect(html).toContain('Prompts in use');
    expect(html).toContain('Standing text');

    // Empty and agenda: cancelled system prompts also surface clearly on the live desk.
    const agendaSession = reservoirFixture();
    await agendaSession.controller.create(openTimeConfig({ ...DEFAULT_OPEN_TIME, model: 'gemma4:12b', invitation: 'agenda' }));
    await settle();
    const agendaHtml = renderToStaticMarkup(<MyReservoir active controller={agendaSession.controller} />);
    expect(agendaHtml).toContain('agenda: cancelled');
    expect(agendaHtml).toContain(OPEN_TIME_AGENDA_CANCELLED);

    const emptySession = reservoirFixture();
    await emptySession.controller.create(openTimeConfig({ ...DEFAULT_OPEN_TIME, model: 'gemma4:12b', invitation: 'note' }));
    await settle();
    const emptyHtml = renderToStaticMarkup(<MyReservoir active controller={emptySession.controller} />);
    expect(emptyHtml).toContain('Empty (off)');
    expect(emptyHtml).toContain('None (empty — no system prompt sent).');

    // Stream renders full entries with Copy buttons, jump chips, and Moments filtering in the dedicated right section
    const j1 = sampleJournal(1, 'A quiet inventory of stones along the tide line.');
    const j2 = sampleJournal(2, 'Does a river know its banks? The water moves anyway.');
    const rows = [progressionRow(j1), progressionRow(j2)];
    const streamHtml = renderToStaticMarkup(
      <EntriesStreamPane
        summary={controller.snapshot().summary!}
        rows={rows}
        journals={{ [j1.entryId]: j1, [j2.entryId]: j2 }}
        followingLive
        onFollowLive={() => {}}
        onPauseFollow={() => {}}
      />,
    );
    expect(streamHtml).toContain('>Entries</h2>');
    expect(streamHtml).not.toContain('>Entries <small>');
    expect(streamHtml).toContain('A quiet inventory of stones along the tide line.');
    expect(streamHtml).toContain('Does a river know its banks? The water moves anyway.');
    expect(streamHtml).toContain('aria-label="Copy Turn 1"');
    expect(streamHtml).toContain('aria-label="Copy Turn 2"');
    expect(streamHtml).toContain('Following live');

    const momentsStream = renderToStaticMarkup(
      <EntriesStreamPane
        summary={controller.snapshot().summary!}
        rows={rows}
        journals={{ [j1.entryId]: j1, [j2.entryId]: j2 }}
        followingLive={false}
        newCount={1}
        initialFilter="moments"
        onFollowLive={() => {}}
        onPauseFollow={() => {}}
      />,
    );
    expect(momentsStream).not.toContain('A quiet inventory of stones');
    expect(momentsStream).toContain('<mark class="journal-moment-highlight" data-kind="asksNoOne">Does a river know its banks?</mark>');
    expect(momentsStream).toContain('Follow live · 1 new');

    // Non-open-time sessions keep the classic two-column desk.
    const legacy = reservoirFixture();
    await legacy.controller.create(DEFAULT_SUSTAINED_CONFIG);
    await settle();
    const legacyHtml = renderToStaticMarkup(<MyReservoir active controller={legacy.controller} />);
    expect(legacyHtml).not.toContain('reservoir-desk--open-time');
  });

  it('skips embedding models during auto-selection, prefers gemma4 writers, and offers the Metal and Ollama presets', () => {
    const installed: InstalledModel[] = [
      { name: 'nomic-embed-text:latest', digest: null, parameterSize: '137M', quantization: 'F16', sizeBytes: null },
      { name: 'llama3.2:3b', digest: null, parameterSize: '3B', quantization: 'Q4_K_M', sizeBytes: null },
      { name: 'gemma4:12b', digest: null, parameterSize: '12.2B', quantization: 'Q4_K_M', sizeBytes: null },
    ];
    expect(isLikelyEmbeddingModel('nomic-embed-text:latest')).toBe(true);
    expect(isLikelyEmbeddingModel('mxbai-embed-large')).toBe(true);
    expect(isLikelyEmbeddingModel('gemma4:12b')).toBe(false);
    expect(pickPreferredWriterModel(installed)).toBe('gemma4:12b');
    expect(pickPreferredWriterModel([installed[0]])).toBeNull();
    expect(openTimeError({ ...DEFAULT_OPEN_TIME, model: 'nomic-embed-text' })).toContain('embedding model');

    expect(activeOpenTimePreset(DEFAULT_OPEN_TIME)).toBe('coupled-reservoir');
    expect(OPEN_TIME_PRESETS.map(p => p.id)).toEqual(['torus-long-run', 'one-invitation', 'open-page', 'learned-memory', 'prime', 'open-room', 'stepping-away', 'coupled-reservoir']);

    const setupHtml = renderToStaticMarkup(<OpenTimeSetup disabled={false} onStart={() => {}} />);
    expect(setupHtml).toContain('Coupled reservoir');
    expect(setupHtml).toContain('Open room');
    expect(setupHtml).toContain('Stepping away');
    expect(setupHtml).toContain('Metal · 180 turns');
    expect(setupHtml).toContain('One invitation');
    expect(setupHtml).toContain('Open page');
    expect(setupHtml).toContain('Metal · 8 turns');
    expect(setupHtml).toContain('Learned memory');
    expect(setupHtml).toContain('Reservoir-led');
    expect(setupHtml).toContain('Metal · 12 turns');
    expect(setupHtml).toContain('>180</button>');
    expect(setupHtml).toContain('Empty (off)');
    expect(setupHtml).toContain('agenda: cancelled');
    expect(setupHtml).not.toContain('Beneath the words');

    // Follow live indicator and resume button in EntriesSidebar
    const rows = [progressionRow(sampleJournal(1, 'First quiet note.'))];
    const liveHtml = renderToStaticMarkup(
      <EntriesSidebar rows={rows} totalCount={1} followingLive onFollowLive={() => {}} onSelect={() => {}} />,
    );
    expect(liveHtml).toContain('Following live');
    const pinnedHtml = renderToStaticMarkup(
      <EntriesSidebar rows={rows} totalCount={3} followingLive={false} newCount={2} onFollowLive={() => {}} onSelect={() => {}} />,
    );
    expect(pinnedHtml).toContain('Follow live · 2 new');
  });

  it.each(['one-invitation', 'open-page', 'learned-memory', 'prime'])('distinguishes a saved token limit from a stop before text for %s, including all-silent runs', id => {
    const preset = OPEN_TIME_PRESETS.find(item => item.id === id)!;
    const config = openTimeConfig({ ...preset.choices, endpoint: preset.preferredEndpoint!, model: 'local' });
    const later = { promptVersion: config.promptVersion!, prompt: '', memory: null };
    const capped = { ...sampleJournal(2, 'I feel the sentence beginning to'), ...later, stopReason: 'scope_turn_limit' };
    const brief = { ...sampleJournal(3, '.'), ...later, tokenCount: 1 };
    const summary = reservoirSummary({ config, emptyStopTurns: [1], turnCount: 3, journalCount: 2 });
    const pane = renderToStaticMarkup(<EntriesStreamPane summary={summary} rows={[progressionRow(capped), progressionRow(brief)]}
      journals={{ [capped.entryId]: capped, [brief.entryId]: brief }} followingLive initialFilter="moments" onFollowLive={() => {}} onPauseFollow={() => {}}/>);
    expect(pane).toContain(id === 'prime' ? '1 silent stop' : '1 turn without text');
    expect(pane).toContain('Token limit');
    expect(pane).toContain(capped.text);
    expect(pane).toContain('Turn 3</strong>');
    expect(pane).toContain('>.</div>');
    expect(pane).toContain('No new message');
    expect(pane).not.toContain('Filter entries');
    expect(pane).not.toContain('journal-moment-highlight');
    const inspector = renderToStaticMarkup(<MyReservoirJournalDetail journal={capped} revision="4"/>);
    expect(inspector).toContain('Token limit (scope_turn_limit)');
    const silent = renderToStaticMarkup(<EntriesStreamPane summary={{ ...summary, journalCount: 0, turnCount: 2, emptyStopTurns: [1, 2] }}
      rows={[]} journals={{}} followingLive ended onFollowLive={() => {}} onPauseFollow={() => {}}/>);
    expect(silent).toContain(id === 'prime' ? '2 silent stops' : '2 turns without text');
    expect(silent).toContain('stopped before the first token');
    expect(silent).not.toContain('Press Start');
  });

  it.each(['open-page', 'learned-memory', 'prime'])('keeps an operator note queued behind the %s invitation', async id => {
    const preset = OPEN_TIME_PRESETS.find(item => item.id === id)!;
    const config = openTimeConfig({ ...preset.choices, endpoint: preset.preferredEndpoint!, model: 'local' });
    const { controller } = reservoirFixture();
    await controller.create(config);
    await settle();
    expect(await controller.sendNote('A note', false)).toBe(true);
    const html = renderToStaticMarkup(<MyReservoir active controller={controller} />);
    expect(html).toContain('Opening only');
    expect(html).toContain('This page is yours, Gemma.');
    expect(html).toContain('Queued after opening');
    expect(html).toContain('Scope adds no further user text unless you send a note.');
    expect(html.includes('temporary learned layer')).toBe(id === 'learned-memory' || id === 'prime');
    expect(html.includes('A quiet window passes without a model call.')).toBe(id === 'prime');
  });

  it('provides a Copy button on every entry, renders user-injected notes cleanly, and copies only the entry prose', async () => {
    const written: string[] = [];
    const originalNavigator = globalThis.navigator;
    Object.defineProperty(globalThis, 'navigator', {
      configurable: true,
      value: { clipboard: { writeText: async (text: string) => { written.push(text); } } },
    });
    try {
      expect(await copyEntryText('  Quiet tide on the harbour wall.  \n')).toBe(true);
      expect(written).toEqual(['Quiet tide on the harbour wall.']);
      expect(await copyEntryText('   ')).toBe(false);
    } finally {
      Object.defineProperty(globalThis, 'navigator', { configurable: true, value: originalNavigator });
    }

    const replyEntry: SustainedJournal = {
      ...sampleJournal(3, 'The lantern swings once and settles.'),
      checkIn: {
        operatorId: 'note-1-1',
        ordinal: 0,
        scheduledSeconds: 0,
        admittedElapsedMillis: 15000,
        settingsRevision: 0,
        prompt: 'What stands out to you right now?',
        includeTelemetry: true,
      },
    };
    const detailHtml = renderToStaticMarkup(<MyReservoirJournalDetail journal={replyEntry} revision="4" />);
    expect(detailHtml).toContain('REPLY TO YOUR NOTE');
    expect(detailHtml).toContain('Your note');
    expect(detailHtml).toContain('What stands out to you right now?');
    expect(detailHtml).toContain('aria-label="Copy entry text"');
    expect(detailHtml).toContain('>Copy</button>');

    const rows = [
      progressionRow(sampleJournal(1, 'First quiet note.')),
      progressionRow(replyEntry),
    ];
    expect(rows[0].customNote).toBeUndefined();
    expect(rows[1].customNote).toBe('What stands out to you right now?');

    const sidebarHtml = renderToStaticMarkup(
      <EntriesSidebar rows={rows} totalCount={2} onSelect={() => {}} />,
    );
    expect(sidebarHtml).toContain('<span class="entries-note-badge" title="Your note: What stands out to you right now?">Note</span>');

    const openTime = openTimeConfig({ ...DEFAULT_OPEN_TIME, model: 'gemma4:12b' });
    const tableHtml = renderToStaticMarkup(<ProgressionTable rows={rows} config={openTime} />);
    expect(tableHtml).toContain(' · note</span>');
  });

  it('queues a custom note, resumes live following automatically, shows queued/sending/answered states, and opens the reply', async () => {
    const openTime = openTimeConfig({ ...DEFAULT_OPEN_TIME, model: 'gemma4:12b' });
    const { controller, push } = reservoirFixture();
    controller.setActive(true);
    await controller.connect();
    await controller.create(openTime);
    await settle();

    // Two turns exist and the reader is pinned to Turn 1.
    push({ revision: '4', phase: 'awaitingLanguage', step: 60, durableStep: 60, journalCount: 2, turnCount: 2, canStart: false, canPause: true });
    await settle();
    await controller.selectJournal('journal-1', 1);
    expect(controller.snapshot().followLatest).toBe(false);

    // Send a note while Turn 2/3 is active: automatically re-enables followLatest and shows Queued state.
    expect(await controller.sendNote('Hello from across the room.')).toBe(true);
    expect(controller.snapshot().followLatest).toBe(true);
    expect(controller.snapshot().summary?.customNote?.status).toBe('queued');

    const queuedHtml = renderToStaticMarkup(<MyReservoir active controller={controller} />);
    expect(queuedHtml).toContain('Send a note');
    expect(queuedHtml).toContain('Queued for next turn');
    expect(queuedHtml).toContain('Hello from across the room.');
    expect(queuedHtml).toContain('>Cancel</button>');

    // Transition to writing, then answered on Turn 3 — reader automatically loads journal-3!
    push({
      revision: '5',
      phase: 'awaitingLanguage',
      step: 61,
      durableStep: 61,
      journalCount: 2,
      turnCount: 3,
      canStart: false,
      canPause: true,
      customNote: { operationId: 'note-1-1', prompt: 'Hello from across the room.', includeContext: true, status: 'writing', turnId: 3, attemptId: 3 },
    });
    await settle();
    const writingHtml = renderToStaticMarkup(<MyReservoir active controller={controller} />);
    expect(writingHtml).toContain('Sending now · Turn 3');

    push({
      revision: '6',
      phase: 'running',
      step: 62,
      durableStep: 62,
      journalCount: 3,
      turnCount: 3,
      canStart: false,
      canPause: true,
      customNote: { operationId: 'note-1-1', prompt: 'Hello from across the room.', includeContext: true, status: 'answered', turnId: 3, attemptId: 3, entryId: 'journal-3' },
    });
    await settle();
    await settle();
    expect(controller.snapshot().journal?.entryId).toBe('journal-3');
    const answeredHtml = renderToStaticMarkup(<MyReservoir active controller={controller} />);
    expect(answeredHtml).toContain('Answered · Turn 3');
    expect(answeredHtml).toContain('Reply saved in Turn 3 · showing in reader.');
  });

  it('orders Entries newest-first at the top, surfaces editorial Book serif typography, and exposes the top Run Switcher & + New run bar', async () => {
    const torusChoices = {
      ...DEFAULT_OPEN_TIME,
      endpoint: 'http://127.0.0.1:11435',
      model: 'gemma4-hippocampus:31b',
      invitation: 'empty' as const,
      returns: 'none' as const,
      loss: 'whole' as const,
      readings: false,
      entries: 180,
    };
    expect(activeOpenTimePreset(torusChoices)).toBe('torus-long-run');

    const { controller } = reservoirFixture();
    await controller.connect();
    await controller.create(openTimeConfig(torusChoices));
    await controller.action('start');
    await settle();

    const deskHtml = renderToStaticMarkup(<MyReservoir active controller={controller} />);
    expect(deskHtml).toContain('reservoir-run-bar');
    expect(deskHtml).toContain('gemma4-hippocampus:31b · Metal 3-D (:11435)');
    expect(deskHtml).toContain('Saved runs');
    expect(deskHtml).toContain('+ New run');

    const j1 = sampleJournal(1, 'First morning note along the harbour.');
    const j2 = sampleJournal(2, 'Does the tide remember the moon?');
    const j3 = sampleJournal(3, 'Latest reflection standing right at the top.');
    const rows = [progressionRow(j1), progressionRow(j2), progressionRow(j3)];
    const streamHtml = renderToStaticMarkup(
      <EntriesStreamPane
        summary={controller.snapshot().summary!}
        rows={rows}
        journals={{ [j1.entryId]: j1, [j2.entryId]: j2, [j3.entryId]: j3 }}
        followingLive={false}
        selectedEntryId="e2"
        jumpRequest={{ entryId: 'e2', nonce: 1, highlightMoment: true }}
        onFollowLive={() => {}}
        onPauseFollow={() => {}}
      />,
    );
    expect(streamHtml).toContain('data-font="serif"');
    expect(streamHtml).toContain('Aa · Book');
    expect(streamHtml).toContain('Newest first');
    expect(streamHtml).toContain('>Latest</span>');
    // Descending order: Turn 3 stands above Turn 2, which stands above Turn 1
    const idx3 = streamHtml.indexOf('entry-card-e3');
    const idx2 = streamHtml.indexOf('entry-card-e2');
    const idx1 = streamHtml.indexOf('entry-card-e1');
    expect(idx3).toBeGreaterThan(0);
    expect(idx2).toBeGreaterThan(idx3);
    expect(idx1).toBeGreaterThan(idx2);
    // Jump chips also descend (#3 -> #2 -> #1)
    expect(streamHtml.indexOf('entry-chip-e3')).toBeLessThan(streamHtml.indexOf('entry-chip-e2'));
    expect(streamHtml.indexOf('entry-chip-e2')).toBeLessThan(streamHtml.indexOf('entry-chip-e1'));

    // `startFromCard(..., true)` stops an active run cleanly and launches the new run in 1 step
    expect(await startFromCard(controller, openTimeConfig({ ...torusChoices, entries: 120 }), true)).toBe(true);
    expect(controller.snapshot().summary?.sessionId).toBe('personal-2');
    expect(controller.snapshot().summary?.phase).toBe('running');
  });
});
