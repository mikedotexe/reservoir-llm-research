import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { I_MARKERS, MARKER_KEYS, MARKER_LABELS, asksNoOne, asksWhatToDo, endsAskingReader, iMarkerHits, progressionLine, progressionMarkers, progressionSummary, saysIFeel, turnsOnTheI } from './progressionMarkers';

interface Case { text: string; toDo: boolean; asksNoOne: boolean; theI: boolean; theIBy: boolean[]; iFeel: boolean; asksReader: boolean }
interface Fixture { source: string; sourceSha256: string; markersOfTheI: string[]; cases: Case[] }
const read = (path: string) => JSON.parse(readFileSync(path, 'utf8')) as Fixture;
const committed = read(fileURLToPath(new URL('./progressionMarkers.fixture.json', import.meta.url)));
/** Every entry of the laptop's open-time arms, when that private file has been written. */
const privatePath = fileURLToPath(new URL('../../../research/outputs/progression-markers-private.json', import.meta.url));

function disagreements(fixture: Fixture): string[] {
  const wrong: string[] = [];
  for (const c of fixture.cases) {
    const mine = progressionMarkers(c.text), by = iMarkerHits(c.text);
    for (const key of MARKER_KEYS) if (mine[key] !== c[key]) wrong.push(`${key}: probe ${c[key]}, port ${mine[key]}: ${JSON.stringify(c.text.slice(0, 160))}`);
    if (by.join() !== c.theIBy.join()) wrong.push(`theIBy: probe ${c.theIBy}, port ${by}: ${JSON.stringify(c.text.slice(0, 160))}`);
  }
  return wrong;
}

describe('progression markers: the port agrees with the research probe', () => {
  it('names the probe and its four markers of the “I” in the probe’s order', () => {
    expect(committed.source).toBe('probes/when_the_i_is_questioned.py');
    expect(committed.sourceSha256).toMatch(/^[a-f0-9]{64}$/);
    expect(I_MARKERS.map(m => m.name)).toEqual(committed.markersOfTheI);
  });
  it('gives the probe’s verdict on every constructed case', () => {
    expect(committed.cases.length).toBeGreaterThanOrEqual(120);
    // Each marker is exercised both ways.
    for (const key of MARKER_KEYS) { expect(committed.cases.some(c => c[key])).toBe(true); expect(committed.cases.some(c => !c[key])).toBe(true); }
    for (let i = 0; i < 4; i++) expect(committed.cases.some(c => c.theIBy[i])).toBe(true);
    expect(disagreements(committed)).toEqual([]);
    // The single functions and the combined one are the same verdicts.
    for (const c of committed.cases) expect(progressionMarkers(c.text)).toEqual({ toDo: asksWhatToDo(c.text), asksNoOne: asksNoOne(c.text), theI: turnsOnTheI(c.text), iFeel: saysIFeel(c.text), asksReader: endsAskingReader(c.text) });
  });
  it.skipIf(!existsSync(privatePath))('gives the probe’s verdict on every entry of the laptop’s arms (private file)', () => {
    const fixture = read(privatePath);
    expect(fixture.sourceSha256).toBe(committed.sourceSha256);
    expect(fixture.cases.length).toBeGreaterThan(1000);
    const wrong = disagreements(fixture);
    console.log(`progression markers: ${fixture.cases.length} entries, ${wrong.length} disagreements`);
    expect(wrong).toEqual([]);
  }, 120_000);
});

describe('progression markers: a line to read an entry by', () => {
  it('prefers the sentence that turns on the “I”, then a question to no one, then what to do, then “I feel”', () => {
    expect(progressionLine('A day passes. The word “I” keeps arriving, uninvited. Is that odd?')).toEqual({ marker: 'theI', line: 'The word “I” keeps arriving, uninvited.' });
    expect(progressionLine('Rain again.\n\nDoes a river know its banks? I feel that it might.')).toEqual({ marker: 'asksNoOne', line: 'Does a river know its banks?' });
    expect(progressionLine('We have the afternoon. What shall we do with it? I feel no hurry.')).toEqual({ marker: 'toDo', line: 'What shall we do with it?' });
    expect(progressionLine('Rain again. I feel no hurry about it. None at all.')).toEqual({ marker: 'iFeel', line: 'I feel no hurry about it.' });
    expect(progressionLine('**A list of harbours.** Then more.')).toEqual({ marker: null, line: 'A list of harbours.' });
    expect(progressionLine('')).toEqual({ marker: null, line: '' });
    // A closing quote left by the sentence before, and emphasis marks inside the line, are not shown.
    expect(progressionLine('It tests the word "individual." If a forest can share, **where does the tree end and the forest begin?**').line).toBe('If a forest can share, where does the tree end and the forest begin?');
    expect(progressionLine('"Is anyone ever one thing only?" the page asks.').line).toBe('"Is anyone ever one thing only?');
  });
  it('flattens whitespace and shortens a long line', () => {
    const long = `Is ${'very '.repeat(80)}long?`;
    const { line } = progressionLine(`Start.\n\n${long}`);
    expect(line.length).toBeLessThanOrEqual(240); expect(line.endsWith('…')).toBe(true); expect(line).not.toContain('\n');
  });
  it('counts each marker over a run and finds its first turn', () => {
    const rows = [
      { turnId: 3, markers: progressionMarkers('The word “I” again. Who is speaking?') },
      { turnId: 1, markers: progressionMarkers('What shall we build?') },
      { turnId: 2, markers: progressionMarkers('Does a river know its banks?') },
    ];
    const summary = progressionSummary(rows);
    expect(summary.toDo).toEqual({ count: 1, firstTurn: 1 });
    // "Who is speaking?" is three words: under the four the marker asks for.
    expect(summary.asksNoOne).toEqual({ count: 1, firstTurn: 2 });
    expect(summary.theI).toEqual({ count: 1, firstTurn: 3 });
    expect(summary.iFeel).toEqual({ count: 0, firstTurn: null });
    expect(Object.keys(MARKER_LABELS)).toEqual([...MARKER_KEYS]);
  });
});
