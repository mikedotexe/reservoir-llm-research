import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import EntriesSidebar from './EntriesSidebar';
import MyReservoir from './MyReservoir';
import { MyReservoirJournalDetail } from './MyReservoirJournals';
import { activeOpenTimePreset, DEFAULT_OPEN_TIME, OPEN_TIME_PRESETS, openTimeConfig, openTimeError } from './openTime';
import { isLikelyEmbeddingModel, pickPreferredWriterModel, type InstalledModel } from './openTimeModels';
import OpenTimeSetup from './OpenTimeSetup';
import { progressionRow } from './progressionLoader';
import { hasAnyMarker, progressionMatch } from './progressionMarkers';
import { DEFAULT_SUSTAINED_CONFIG, type SustainedJournal } from './myReservoirTypes';
import { journal, reservoirFixture, settle } from './myReservoirTestFixtures';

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
  it('defaults Open time to the standing text with 40 entries, both returns, and 30% loss after turn 10', () => {
    expect(DEFAULT_OPEN_TIME).toMatchObject({
      invitation: 'contract',
      returns: 'both',
      loss: 'some',
      lossAfterTurn: 10,
      entries: 40,
      readings: false,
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

  it('uses the three-part layout with left sidebar, center visuals/progression, and right closable reader for Open time', async () => {
    const openTime = openTimeConfig({ ...DEFAULT_OPEN_TIME, model: 'gemma4:12b' });
    const { controller } = reservoirFixture();
    await controller.create(openTime);
    await settle();

    const html = renderToStaticMarkup(<MyReservoir active controller={controller} />);
    expect(html).toContain('reservoir-desk--three-part');
    expect(html).toContain('reservoir-entries-sidebar');
    expect(html).toContain('reservoir-center-column');
    expect(html).toContain('reservoir-reader-panel');
    expect(html).toContain('aria-label="Close reader"');
    // Left -> Middle -> Right order in markup
    const leftIdx = html.indexOf('reservoir-entries-sidebar');
    const centerIdx = html.indexOf('reservoir-center-column');
    const rightIdx = html.indexOf('reservoir-reader-panel');
    expect(leftIdx).toBeGreaterThan(0);
    expect(centerIdx).toBeGreaterThan(leftIdx);
    expect(rightIdx).toBeGreaterThan(centerIdx);

    // Non-open-time sessions keep the classic two-column desk.
    const legacy = reservoirFixture();
    await legacy.controller.create(DEFAULT_SUSTAINED_CONFIG);
    await settle();
    const legacyHtml = renderToStaticMarkup(<MyReservoir active controller={legacy.controller} />);
    expect(legacyHtml).not.toContain('reservoir-desk--three-part');
  });

  it('skips embedding models during auto-selection, prefers gemma4 writers, and offers the 3-pillar shortlist presets', () => {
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

    expect(activeOpenTimePreset(DEFAULT_OPEN_TIME)).toBe('fading-memory');
    expect(OPEN_TIME_PRESETS.map(p => p.id)).toEqual(['fading-memory', 'stepping-away', 'with-readings']);

    const setupHtml = renderToStaticMarkup(<OpenTimeSetup disabled={false} onStart={() => {}} />);
    expect(setupHtml).toContain('Fading memory');
    expect(setupHtml).toContain('Stepping away');
    expect(setupHtml).toContain('With reservoir readings');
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
});
