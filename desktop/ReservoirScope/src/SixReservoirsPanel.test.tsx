import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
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
});
