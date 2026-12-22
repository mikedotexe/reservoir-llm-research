import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import WriterMemory from './WriterMemory';

describe('writer memory evidence', () => {
  it('distinguishes the two opening notes on turn receipts', () => {
    const legacy = { model_only_start: true, one_invitation: 1 };
    expect(renderToStaticMarkup(<WriterMemory memory={legacy}/>)).toContain('Opening</dt><dd>One invitation');
    const page = renderToStaticMarkup(<WriterMemory memory={{ ...legacy, open_page: 1 }}/>);
    expect(page).toContain('Opening</dt><dd>Open page');
    expect(page).not.toContain('One invitation');
  });
  it('separates older pages, learned shifts and paired draws with the reservoir read held fixed', () => {
    const html = renderToStaticMarkup(<WriterMemory memory={{
      open_page: 1, learned_memory: 1, learned_pages: 3, learned_examples: 42, learned_steps: 6,
      learned_draw_checks: 8, learned_draw_changes: 1, read_steps: 8, draw_checks: 8, draw_changes: 2,
    }}/>);
    expect(html).toContain('Opening</dt><dd>Open page · Learned memory');
    expect(html).toContain('Older pages available</dt><dd>3');
    expect(html).toContain('Eligible examples</dt><dd>42');
    expect(html).toContain('Steps with a learned shift</dt><dd>6');
    expect(html).toContain('Samples changed by the learned layer</dt><dd>1 of 8');
    expect(html).toContain('Samples changed by the read</dt><dd>2 of 8');
    expect(html).toContain('same context, random draw and reservoir read');
  });
  it('shows measured zeros during warm-up and suppresses missing or inconsistent learned comparisons', () => {
    const zero = renderToStaticMarkup(<WriterMemory memory={{
      learned_memory: 1, learned_pages: 0, learned_examples: 0, learned_steps: 0, read_steps: 7, learned_draw_checks: 7, learned_draw_changes: 0,
    }}/>);
    expect(zero).toContain('Older pages available</dt><dd>0');
    expect(zero).toContain('Samples changed by the learned layer</dt><dd>0 of 7');
    const legacy = renderToStaticMarkup(<WriterMemory memory={{ open_page: 1, learned_pages: 8, learned_steps: 2 }}/>);
    expect(legacy).not.toMatch(/Older pages|learned/i);
    for (const partial of [{ read_steps: 5 }, { learned_draw_checks: undefined }, { learned_draw_changes: undefined }, { learned_draw_checks: 0 },
      { learned_draw_changes: -1 }, { learned_draw_changes: 5 }, { learned_draw_changes: 1.5 }, { learned_steps: 0 }]) {
      const html = renderToStaticMarkup(<WriterMemory memory={{
        learned_memory: 1, read_steps: 4, learned_draw_checks: 4, learned_draw_changes: 1, learned_pages: -1, ...partial,
      }}/>);
      expect(html).not.toMatch(/Samples changed by the learned layer|Older pages available|Eligible examples/);
    }
  });
  it('reports only ordered one-based positions for verified draws, with a clear truncation label', () => {
    const render = (positions: number[], changes = 2) => renderToStaticMarkup(<WriterMemory memory={{
      learned_memory: 1, learned_draw_changes: changes, read_steps: 20, learned_draw_checks: 20, learned_changed_positions: positions,
    }}/>);
    expect(render([1, 20])).toContain('Changed token positions</dt><dd>1, 20');
    expect(render([1, 2, 3, 4, 6, 10, 14, 19], 9)).toContain('Changed token positions (first 8)</dt><dd>1, 2, 3, 4, 6, 10, 14, 19');
    for (const invalid of [[0, 1], [2, 1], [3, 3], [1, 4.5], [1, 21], [1, 1025], [1], [1, 2, 3], []]) {
      expect(render(invalid)).not.toContain('Changed token positions');
    }
    expect(render([1, 2, 3, 4, 5, 6, 7, 8, 9], 9)).not.toContain('Changed token positions');
    expect(render([1, 2, 3, 4, 5, 6, 7, 8], 21)).not.toContain('Changed token positions');
  });
  it('labels only measured reservoir triggers and distinguishes direct turns from a quiet window', () => {
    const measured = { prime_mover: 1, learned_memory: 1, prime_event: 2, prime_ticks: 12, prime_peak: 38, prime_pages: 3 };
    const html = renderToStaticMarkup(<WriterMemory memory={measured}/>);
    expect(html).toContain('Open page · Reservoir-led');
    expect(html).toContain('Turn started by</dt><dd>Reservoir trigger');
    expect(html).toContain('Peak active units</dt><dd>38 of 96');
    expect(html).toContain('Pages eligible for weighting</dt><dd>3');
    const comparison = { ...measured, read_steps: 8, prime_draw_checks: 8, prime_draw_changes: 0 };
    const measuredZero = renderToStaticMarkup(<WriterMemory memory={comparison}/>);
    expect(measuredZero).toContain('Samples changed by page weighting</dt><dd>0 of 8');
    for (const partial of [{ read_steps: 7 }, { prime_pages: 0 }, { prime_draw_changes: 9 }, { prime_event: 0 }]) {
      const incomplete = renderToStaticMarkup(<WriterMemory memory={{ ...comparison, ...partial }}/>);
      expect(incomplete).not.toContain('Samples changed by page weighting');
    }
    for (const partial of [{ prime_mover: 0 }, { learned_memory: 0 }, { prime_event: 0 }, { prime_event: 7 },
      { prime_ticks: 0 }, { prime_ticks: 33 }, { prime_peak: 97 }, { prime_peak: undefined }]) {
      const incomplete = renderToStaticMarkup(<WriterMemory memory={{ ...measured, ...partial }}/>);
      expect(incomplete).not.toMatch(/Turn started by|Ticks to trigger|Peak active units/);
    }
    for (const [prime_event, expected] of [[1, 'Opening'], [3, 'Continuation after token limit'], [4, 'Your note']] as const) {
      const direct = renderToStaticMarkup(<WriterMemory memory={{ ...measured, prime_event, prime_ticks: 0, prime_peak: 0 }}/>);
      expect(direct).toContain('Turn started by</dt><dd>' + expected);
      expect(direct).not.toMatch(/Ticks to trigger|Peak active units/);
    }
  });

  it('keeps old snapshots separate from final measurements and unknown queries', () => {
    const html = renderToStaticMarkup(<WriterMemory memory={{ enabled: true, before: 0, spatial: 21, landmarks: 3 }}/>);
    expect(html).toContain('Identifier writes</dt><dd>0 before');
    expect(html).toContain('Spatial episodes</dt><dd>21');
    expect(html).not.toContain('Identifier queries');
    expect(html).not.toContain('→');
    expect(html).not.toContain('[keep]');
  });
  it('reports local shifts separately from misses, reads and the chosen token', () => {
    const html = renderToStaticMarkup(<WriterMemory memory={{
      enabled: true, transition_writes: 7, before: 30, after: 37, gap_ticks: 23, prefix_tokens: 3821, context_limit: 8192, rolls: 2, read_steps: 98,
      leader_changes: 0, peak_shift_ppm: 4275, kv_requests: 3, kv_misses: 1, kv_restored: 0,
    }}/>);
    expect(html).toContain('3821 / 8192 tokens');
    expect(html).toContain('Top token changes</dt><dd>0');
    expect(html).toContain('0.4275%');
    expect(html).toContain('Stored transitions</dt><dd>30 → 37');
    expect(html).not.toContain('Identifier writes');
    expect(html).toContain('Missing spans</dt><dd>1');
    expect(html).toContain('Spans strengthened</dt><dd>0');
  });
  it('distinguishes a changed draw from a new leader and omits incomplete replays', () => {
    const render = (m: { draw_checks?: number; draw_changes?: number }) =>
      renderToStaticMarkup(<WriterMemory memory={{ read_steps: 8, leader_changes: 1, ...m }}/>);
    expect(render({ draw_checks: 8, draw_changes: 0 })).toContain('Samples changed by the read</dt><dd>0 of 8');
    expect(render({ draw_checks: 8, draw_changes: 2 })).toContain('2 of 8');
    for (const m of [{}, { draw_checks: 8 }, { draw_checks: 7, draw_changes: 0 },
      { draw_checks: 8, draw_changes: 9 }, { draw_checks: 8, draw_changes: -1 }]) {
      expect(render(m)).not.toContain('Samples changed');
    }
  });
  it('shows real zeroes and both boundaries, with no extrapolation', () => {
    const html = renderToStaticMarkup(<WriterMemory memory={{
      model_only_start: true, gestures_enabled: false, enabled: true, before: 2, after: 2,
      habit_before: 12, habit_after: 14, queries: 6, boosts: 1, sampled_matches: 0,
      attempts: 1, boundary: 'sampled_stop', stop_mask_steps: 0, bracket_mask_steps: 0,
    }}/>);
    expect(html).toContain('Model header only');
    expect(html).toContain('Inline commands</dt><dd>Off');
    expect(html).toContain('12 → 14');
    expect(html).toContain('Boost leader sampled</dt><dd>0');
    expect(html).toContain('Sampled stop');
    expect(html).toContain('cannot tell us whether');
  });
  it('does not display arbitrary boundary text, malformed counters or disabled identifier data', () => {
    expect(renderToStaticMarkup(<WriterMemory/>)).toBe('');
    expect(renderToStaticMarkup(<WriterMemory memory={{ boundary: 'private text', spatial: -1 }}/>)).toBe('');
    const html = renderToStaticMarkup(<WriterMemory memory={{ enabled: false, before: 2 }}/>);
    expect(html).toContain('Output crystal</dt><dd>Off');
    expect(html).not.toContain('Identifier writes');
  });
});
