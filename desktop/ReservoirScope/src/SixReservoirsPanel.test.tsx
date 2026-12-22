import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { DEFAULT_SUSTAINED_CONFIG } from './myReservoirTypes';
import { beneathText, ProgressionTable } from './Progression';
import type { ProgressionRow } from './progressionLoader';
import SixReservoirsPanel, { type SixReservoirsData } from './SixReservoirsPanel';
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
          intervention: 'layers', strength: 0.087,
          maxStrength: 0.145,
          sources: { '1': 0.42, '3': 0.58 },
          turn: 7,
        }}
      />,
    );
    expect(html).toContain('Six reservoirs');
    expect(html).toContain('in step (coupled)');
    expect(html).toContain('turn 7');
    expect(html).toContain('direct adjustment to hidden layers');
    expect(html).toContain('8.7%');
    expect(html).toContain('14.5% cap');
    expect(html).toContain('turn 3 (58%) · turn 1 (42%)');
    expect(html).toContain('Listen to the beat');
    expect(html).toContain('aria-pressed="false"');
    expect(html.match(/<path /g)).toHaveLength(6);
  });

  it('formats beneathText cleanly and renders the optional Beneath column only when beneath data is present', () => {
    expect(beneathText(undefined)).toBe('—');
    expect(beneathText({ turn: 2, applied: false, intervention: 'none', strength: 0.18 })).toBe('no crystal or layer adjustment recorded');
    expect(beneathText({ turn: 1, applied: false, strength: 0 })).toBe('mode unknown');
    expect(beneathText({ turn: 5, applied: false, strength: 0.087, sources: { '1': 0.42, '3': 0.58 } })).toBe(
      'nominal 8.7% · mode unknown · writer turn 3 (58%), writer turn 1 (42%)',
    );
    expect(beneathText({ turn: 5, applied: true, strength: 0.087, sources: { '1': 0.42, '3': 0.58 } })).toBe(
      'nominal 8.7% · mode unknown · writer turn 3 (58%), writer turn 1 (42%)',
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
          3: { turn: 3, intervention: 'layers', applied: true, strength: 0.18, layer_strength: 0.094, sources: { '1': 1.0 } },
        }}
      />,
    );
    expect(withBeneath).toContain('>Beneath</th>');
    expect(withBeneath).toContain('colSpan="6"');
    expect(withBeneath).toContain('mode unknown');
    expect(withBeneath).toContain('peak layer push 9.4% · writer turn 1 (100%)');
  });

  it('renders 3-D Spatial Hippocampus Bragg and planet-drift telemetry when engine is cube3d', () => {
    const html = renderToStaticMarkup(
      <SixReservoirsPanel
        data={{
          histories: Array.from({ length: 6 }, (_, k) => wave(0.06 * k, 31)),
          coupling: 'coupled',
          source: 'own',
          strength: 0.142,
          maxStrength: 0.18,
          sources: { '4': 0.61, '2': 0.39 },
          turn: 12,
          engine: 'cube3d',
          pushLayer: 43,
          bragg: { active: true, top_turn: 4, gap_turns: 8, resonance: 0.74, share: 0.58, crystal_fidelity: 0.93 },
          geometry: { crystal_episodes: 10, planet_drift_step: 0.86, planet_min_dist: 2.24, planet_closest_pair: 'R1-R4', planet_weight_shift_total: 1.53 },
        }}
      />,
    );
    expect(html).toContain('3-D Spatial Hippocampus');
    expect(html).toContain('L43');
    expect(html).toContain('19³ Spin-+6 Bragg');
    expect(html).toContain('Turn #4');
    expect(html).toContain('res 0.74 (gap 8)');
    expect(html).toContain('0.86 vx');
    expect(html).toContain('R1-R4');
    expect(
      beneathText({
        turn: 12,
        applied: true,
        engine: 'cube3d',
        strength: 0.142,
        sources: { '4': 0.61, '2': 0.39 },
        bragg: { active: true, top_turn: 4, resonance: 0.74 },
      }),
    ).toContain('Bragg → writer turn 4 (0.74)');
  });

  it('renders V1.1 3-D Toroidal Hippocampus supercurrent, Bragg->KV reconsolidation, and sovereign silence telemetry when engine is torus3d', () => {
    const html = renderToStaticMarkup(
      <SixReservoirsPanel
        data={{
          histories: Array.from({ length: 6 }, (_, k) => wave((2 * Math.PI * k) / 6, 31)),
          coupling: 'coupled',
          source: 'own',
          strength: 0.158,
          maxStrength: 0.18,
          sources: { '2': 0.64, '8': 0.36 },
          turn: 13,
          engine: 'torus3d',
          pushLayer: 50,
          coherence: 0.14,
          bragg: { active: true, top_turn: 2, gap_turns: 11, resonance: 0.62 },
          geometry: {
            engine: 'torus3d',
            winding_w: -1,
            j_theta: -0.0138,
            vessel_diversity: 0.34,
            continuous_kv_tokens: 2140,
            last_reconsolidation: { reconsolidated: true, breath: 2, weight_before: 0.31, weight_after: 0.95 },
            last_rest: { rested: true, rest_ticks: 640, wake_reason: 'archive_crest_emergence', woke_memory_turn: 2 },
          },
        }}
      />,
    );
    expect(html).toContain('3-D Toroidal Hippocampus');
    expect(html).toContain('W = ±1 pillar ring · zero user turns');
    expect(html).toContain('L50');
    expect(html).toContain('W = -1');
    expect(html).toContain('KV 2140');
    expect(html).toContain('Re-brightened #2');
    expect(html).toContain('0.31 → 0.95');
    expect(html).toContain('640 ticks');
    expect(html).toContain('woke on archive #2');
    const prog = beneathText({
      turn: 13,
      applied: true,
      engine: 'torus3d',
      strength: 0.158,
      sources: { '2': 0.64 },
      bragg: { active: true, top_turn: 2, resonance: 0.62 },
      geometry: {
        engine: 'torus3d',
        last_reconsolidation: { reconsolidated: true, breath: 2, weight_before: 0.31, weight_after: 0.95 },
        last_rest: { rested: true, rest_ticks: 640, wake_reason: 'archive_crest_emergence', woke_memory_turn: 2 },
      },
    });
    expect(prog).toContain('Re-brightened writer turn 2');
    expect(prog).toContain('rested 640t');
  });

  it('keeps cache boosts distinct from crystal or layer changes and leaves missing weights unknown', () => {
    const data: SixReservoirsData = { histories: [], coupling: 'coupled', source: 'own', engine: 'chronotope3d', intervention: 'none' };
    const recap = { reconsolidated: true, breath: 7, weight_before: 0.26 };
    const html = renderToStaticMarkup(<SixReservoirsPanel data={{ ...data, geometry: { last_reconsolidation: recap } }}/>);
    expect(html).toContain('No crystal or layer adjustment recorded');
    expect(html).not.toContain('no intervention');
    expect(html).toContain('Re-brightened #7');
    expect(html).toContain('weights unavailable');
    expect(html).not.toContain('0.26 → 0.95');
    expect(beneathText({ turn: 10, applied: false, strength: 0, intervention: 'none', geometry: { last_reconsolidation: recap } }))
      .toBe('no crystal or layer adjustment recorded · Re-brightened writer turn 7');
    for (const receipt of [null, undefined, { ...recap, reconsolidated: false }]) {
      const absent = renderToStaticMarkup(<SixReservoirsPanel data={{ ...data, geometry: { last_reconsolidation: receipt } }}/>);
      expect(absent).toContain('No cache boost recorded');
      expect(absent).not.toContain('Re-brightened');
      expect(absent).not.toContain('twilight active');
    }
  });
});

it('never describes token-score adjustments as a percentage of a layer', () => {
  for (const intervention of ['output', 'none', undefined] as const) {
    const html = renderToStaticMarkup(<SixReservoirsPanel data={{ histories: [], coupling: 'coupled', source: 'own', strength: .18, intervention }}/>);
    expect(html).not.toContain('18.0%');
    expect(html).not.toContain('Current push');
    expect(html).toContain(intervention === 'output' ? 'Token scores' : intervention === 'none' ? 'None' : 'Unknown');
  }
});
