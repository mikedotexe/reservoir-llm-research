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
