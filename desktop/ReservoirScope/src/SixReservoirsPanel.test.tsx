import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { DEFAULT_SUSTAINED_CONFIG } from './myReservoirTypes';
import { beneathText, ProgressionTable } from './Progression';
import type { ProgressionRow } from './progressionLoader';
import SixReservoirsPanel from './SixReservoirsPanel';
import { computeKuramotoR, topPushSources } from './sixReservoirsMath';

function wave(phase: number, len = 60): number[] {
  return Array.from({ length: len }, (_, i) => 66.5 + 11.0 * Math.sin((2 * Math.PI * i) / 24 + phase));
}

describe('six reservoirs panel and coherence math', () => {
  it('distinguishes phase-locked trajectories from desynchronized ones', () => {
    const synced = Array.from({ length: 6 }, (_, k) => wave(0.05 * k));
    const spread = Array.from({ length: 6 }, (_, k) => wave((2 * Math.PI * k) / 6));
    expect(computeKuramotoR(synced)!).toBeGreaterThan(0.95);
    expect(computeKuramotoR(spread)!).toBeLessThan(0.08);
    expect(computeKuramotoR([wave(0)])).toBeNull();
  });

  it('sorts push provenance descending and filters negligible entries', () => {
    expect(topPushSources({ '1': 0.12, '4': 0.58, '2': 0.002, '3': 0.30 })).toEqual([
      { turn: '4', sharePct: 58 },
      { turn: '3', sharePct: 30 },
      { turn: '1', sharePct: 12 },
    ]);
  });

  it('renders the six traces, plain label, coherence, push cap, provenance, and muted sound toggle', () => {
    const html = renderToStaticMarkup(
      <SixReservoirsPanel
        data={{
          histories: Array.from({ length: 6 }, (_, k) => wave(0.08 * k, 31)),
          coupling: 'coupled',
          source: 'own',
          strength: 0.087,
          maxStrength: 0.145,
          sources: { '1': 0.42, '3': 0.58 },
          turn: 7,
        }}
      />,
    );
    expect(html).toContain('Six reservoirs');
    expect(html).toContain('in step (coupled)');
    expect(html).toContain('turn 7');
    expect(html).toContain('Six reservoirs blend this writer’s own entries from two or more turns back');
    expect(html).toContain('8.7%');
    expect(html).toContain('14.5% cap');
    expect(html).toContain('turn 3 (58%) · turn 1 (42%)');
    expect(html).toContain('Listen to the beat');
    expect(html).toContain('aria-pressed="false"');
    expect(html.match(/<path /g)).toHaveLength(6);
  });

  it('formats beneathText cleanly and renders the optional Beneath column only when beneath data is present', () => {
    expect(beneathText(undefined)).toBe('—');
    expect(beneathText({ turn: 1, applied: false, strength: 0 })).toBe('no push yet');
    expect(beneathText({ turn: 5, applied: false, strength: 0.087, sources: { '1': 0.42, '3': 0.58 } })).toBe(
      'recorded 8.7% (unapplied) · turn 3 (58%), turn 1 (42%)',
    );
    expect(beneathText({ turn: 5, applied: true, strength: 0.087, sources: { '1': 0.42, '3': 0.58 } })).toBe(
      'push 8.7% · turn 3 (58%), turn 1 (42%)',
    );

    const rows: ProgressionRow[] = [
      {
        entryId: 'entry-1',
        ordinal: 1,
        turnId: 1,
        observedStep: 30,
        line: 'First line.',
        marker: null,
        markers: { toDo: false, asksNoOne: false, theI: false, iFeel: false, asksReader: false },
        matchStart: 0,
        matchEnd: 0,
        matchMarker: null,
        matchSentence: '',
        fillPercent: 64.2,
        returned: { firstEntryId: null, secondEntryId: null, recalled: false, candidates: null, score: null, words: null, wordsLeftOut: null },
      },
      {
        entryId: 'entry-3',
        ordinal: 2,
        turnId: 3,
        observedStep: 90,
        line: 'Third line.',
        marker: 'asksNoOne',
        markers: { toDo: false, asksNoOne: true, theI: false, iFeel: false, asksReader: false },
        matchStart: 0,
        matchEnd: 11,
        matchMarker: 'asksNoOne',
        matchSentence: 'Third line.',
        fillPercent: 71.5,
        returned: { firstEntryId: 'entry-1', secondEntryId: null, recalled: false, candidates: null, score: null, words: 40, wordsLeftOut: 4 },
      },
    ];
    const config = {
      ...DEFAULT_SUSTAINED_CONFIG,
      promptVersion: 'reservoir-journal-open-time-contract-v1' as const,
      memoryForm: { kind: 'drop' as const, share: 0.1, afterTurns: 2 },
    };

    const withoutBeneath = renderToStaticMarkup(<ProgressionTable rows={rows} config={config} />);
    expect(withoutBeneath).not.toContain('<th scope="col" title="Six oscillating reservoirs');
    expect(withoutBeneath).toContain('colSpan="5"');

    const withBeneath = renderToStaticMarkup(
      <ProgressionTable
        rows={rows}
        config={config}
        beneathByTurn={{
          1: { turn: 1, applied: false, strength: 0 },
          3: { turn: 3, applied: true, strength: 0.094, sources: { '1': 1.0 } },
        }}
      />,
    );
    expect(withBeneath).toContain('>Beneath</th>');
    expect(withBeneath).toContain('colSpan="6"');
    expect(withBeneath).toContain('no push yet');
    expect(withBeneath).toContain('push 9.4% · turn 1 (100%)');
  });
});
