import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';
import App from './App';
import MyReservoir from './MyReservoir';
import MyReservoirVisuals from './MyReservoirVisuals';
import { MyReservoirJournalDetail } from './MyReservoirJournals';
import { DEFAULT_OPEN_TIME, openTimeConfig } from './openTime';
import { DEFAULT_SUSTAINED_CONFIG } from './myReservoirTypes';
import { DEFAULT_CAMERA } from './types';
import { journal, reservoirFixture, reservoirFrame, reservoirSummary, settle } from './myReservoirTestFixtures';

vi.mock('./GuidedTour', () => ({ default: ({ active }: { active: boolean }) => <div data-reader="guide" hidden={!active}/> }));
vi.mock('./CasesWorkspace', () => ({ default: ({ active }: { active: boolean }) => <div data-reader="cases" hidden={!active}/> }));
vi.mock('./RecordedExperiments', () => ({ default: ({ active }: { active: boolean }) => <div data-reader="recording" hidden={!active}/> }));

const openTime = openTimeConfig({ ...DEFAULT_OPEN_TIME, model: 'gemma4:12b' });

describe('0.55.0 tidy: the header', () => {
  it('shows three workspaces and keeps the other five one step away under More', () => {
    const html = renderToStaticMarkup(<App/>);
    const nav = html.match(/<nav class="workspace-nav"[^>]*>(.*?)<\/nav>/)?.[1] ?? '';
    const [before, menu] = nav.split('<div class="workspace-more">');
    expect(before.match(/<button[^>]*>([^<]+)<\/button>/g)?.map(b => b.replace(/<[^>]+>/g, ''))).toEqual(['My reservoir', 'Guided tour', 'Study']);
    expect(before).toContain('<button aria-current="page">My reservoir</button>');
    expect(menu).toContain('<button aria-haspopup="true" aria-expanded="false">More</button><div class="workspace-more-menu" hidden="">');
    expect(menu.match(/<button[^>]*>([^<]+)<\/button>/g)?.map(b => b.replace(/<[^>]+>/g, ''))).toEqual(['More', 'Research runs', 'Experiments', 'Research cases', 'Geometry bookmarks', 'Observatory']);
  });
});

describe('0.55.0 tidy: the session screen', () => {
  it('leads with the live reservoir surface, then the fill', () => {
    const html = renderToStaticMarkup(<MyReservoirVisuals summary={reservoirSummary({})} frame={reservoirFrame(30)} node={0} onNode={() => {}} pose={DEFAULT_CAMERA} onPose={() => {}} tableOnly/>);
    // 0.55.1: the surface is a plain block under its own heading, no longer a fold.
    expect(html).toMatch(/<section class="reservoir-state-view" aria-labelledby="[^"]+"><header><div><span class="eyebrow">LIVE STATE · 32 COORDINATES<\/span><h2 id="[^"]+">Reservoir state<\/h2>/);
    expect(html.indexOf('reservoir-state-view')).toBeLessThan(html.indexOf('fill-cross-section'));
  });
  it('shows an open-time session as journal, progression and reservoir, with the tools under one More', async () => {
    const { controller } = reservoirFixture(); await controller.create(openTime); await settle();
    const html = renderToStaticMarkup(<MyReservoir active controller={controller}/>);
    expect(html).toContain('class="open-time-progression"');
    expect(html).not.toContain('Exploration · actions, scans and experiments');
    expect(html).toContain('<summary>More · limits, export, saved sessions and other tools</summary>');
    expect(html).not.toContain('Session tools · settings, export and recovery');
    // The attention-memory reader moves inside More while a session is open.
    const more = html.slice(html.indexOf('More · limits, export'));
    expect(more).toContain('Attention memory');
    expect(html.match(/Attention memory · compare a saved experiment/g)).toHaveLength(1);
    // A session that can still write keeps the setup card under More, where it says why it waits.
    expect(more).toContain('Prepare another session'); expect(more).toContain('Open time');
    expect(more).toContain('Stop the current session before creating another.');
  });
  it('keeps the exploration panel for a session that can use it', async () => {
    const { controller } = reservoirFixture(); await controller.create(DEFAULT_SUSTAINED_CONFIG); await settle();
    const html = renderToStaticMarkup(<MyReservoir active controller={controller}/>);
    expect(html).toContain('Exploration · actions, scans and experiments');
    expect(html).not.toContain('class="open-time-progression"');
  });
  it('drops the “actions off” strip from an open-time entry and keeps it elsewhere', () => {
    const open = renderToStaticMarkup(<MyReservoirJournalDetail journal={{ ...journal(), promptVersion: 'reservoir-journal-open-time-v1' }} revision="1" config={openTime}/>);
    expect(open).not.toContain('journal-action-strip');
    const other = renderToStaticMarkup(<MyReservoirJournalDetail journal={journal()} revision="1" config={DEFAULT_SUSTAINED_CONFIG}/>);
    expect(other).toContain('journal-action-strip');
  });
});
