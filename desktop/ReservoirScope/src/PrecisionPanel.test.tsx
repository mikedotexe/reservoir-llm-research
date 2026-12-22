import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { journal } from './myReservoirTestFixtures';
import PrecisionPanel from './PrecisionPanel';

describe('memory replay', () => {
  it('opens at four bits with the first changed decision and real snippets', () => {
    const v = (...coords: number[]) => coords.concat(Array(32 - coords.length).fill(0));
    const effects = [v(1, .05), v(1, .02), v(0, 0, 1), v(0, 1)];
    const entries = effects.map((appliedEffect, i) => ({ ...journal(i + 1), appliedEffect, observation: { state: v(1, .05, 1) } }));
    entries[3].memoryChoice = { policy: 'state-residual', entryId: entries[0].entryId, candidates: 3, score: 1, age: 2 };
    const html = renderToStaticMarkup(<PrecisionPanel journals={Object.fromEntries(entries.map(e => [e.entryId, e]))} window={5} onOpen={() => {}}/>);
    expect(html).toContain('0 of 1 choices held at 4 bits.');
    expect(html).toContain('Original · #1');
    expect(html).toContain('4 bits · #2');
    expect(html).toContain('Read turn 4');
    expect(html).toContain('Journal 2');
    expect(html).not.toContain('inert exact prompt');
  });
  it('never invents data for an empty journal', () => {
    const html = renderToStaticMarkup(<PrecisionPanel journals={{}} window={5} onOpen={() => {}}/>);
    expect(html).toContain('at least two older entries compete');
    expect(html).not.toContain('choices held');
  });
});
