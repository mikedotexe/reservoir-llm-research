import { ONE_INVITATION_LIMIT, type BeneathMemorySummary } from './myReservoirTypes';

const count = (n: unknown): n is number => typeof n === 'number' && Number.isSafeInteger(n) && n >= 0;
const boundaries: Record<string, string> = {
  token_budget: 'Token limit', sampled_stop: 'Sampled stop', spelled_markup: 'Markup boundary',
  rest_gesture: 'Rest command', repeat_trim: 'Repetition trimmed', stop_probability: 'Stop probability threshold',
  sentence_pause: 'Sentence boundary',
};

function totals(before?: number, after?: number) {
  if (count(before) && count(after)) return before + ' → ' + after;
  if (count(before)) return before + ' before';
  if (count(after)) return after + ' after';
  return null;
}

/** A quiet window has no reply. Only label confirmed writer events on a matching turn. */
export function primeEventLabel(m?: BeneathMemorySummary): string | null {
  if (m?.prime_mover !== 1 || m.learned_memory !== 1) return null;
  if (m.prime_event === 2) {
    return count(m.prime_ticks) && m.prime_ticks > 0 && m.prime_ticks <= 32
      && count(m.prime_peak) && m.prime_peak > 0 && m.prime_peak <= 96 ? 'Reservoir trigger' : null;
  }
  if (m.prime_ticks !== 0) return null;
  switch (m.prime_event) {
    case 1: return 'Opening';
    case 3: return 'Continuation after token limit';
    case 4: return 'Your note';
    default: return null;
  }
}

/** A matched reply is required by the caller. Never infer an absent reading. */
export default function WriterMemory({ memory: m }: { memory?: BeneathMemorySummary }) {
  if (!m) return null;
  const items: [string, string][] = [];
  function add(label: string, value: string | null) {
    if (value) items.push([label, value]);
  }
  const learned = m.learned_memory === 1;
  const event = primeEventLabel(m);
  const weighted = !!event && count(m.prime_pages) && m.prime_pages > 0 && m.prime_pages <= 16
    && count(m.prime_draw_checks) && m.prime_draw_checks > 0 && m.prime_draw_checks === m.read_steps
    && count(m.prime_draw_changes) && m.prime_draw_changes <= m.prime_draw_checks;
  if (learned && m.prime_mover === 1) add('Opening', 'Open page · Reservoir-led');
  else if (learned) add('Opening', 'Open page · Learned memory');
  else if (m.open_page === 1) add('Opening', 'Open page');
  else if (m.one_invitation === 1) add('Opening', 'One invitation');
  else if (m.model_only_start === true) add('Opening', 'Model header only');
  if (event) {
    add('Turn started by', event);
    if (m.prime_event === 2) {
      add('Ticks to trigger in this window', String(m.prime_ticks));
      add('Peak active units', m.prime_peak + ' of 96');
    }
    if (count(m.prime_pages) && m.prime_pages <= 16) add('Pages eligible for weighting', String(m.prime_pages));
    if (weighted) add('Samples changed by page weighting', m.prime_draw_changes + ' of ' + m.prime_draw_checks);
  }
  if (typeof m.gestures_enabled === 'boolean') add('Inline commands', m.gestures_enabled ? 'Enabled' : 'Off');
  if (typeof m.boundary === 'string' && Object.hasOwn(boundaries, m.boundary)) add('Segment ended', boundaries[m.boundary]);
  if (count(m.gap_ticks)) add('Room ticks between segments', String(m.gap_ticks));
  if (count(m.prefix_tokens) && count(m.context_limit)) add('Context at opening', m.prefix_tokens + ' / ' + m.context_limit + ' tokens');
  if (count(m.rolls)) add('Context rebuilds so far', String(m.rolls));
  // The learned-layer replay can also check positions where its contribution is zero.
  const layerCompared = learned && count(m.learned_draw_checks) && m.learned_draw_checks > 0 && m.learned_draw_checks === m.read_steps
    && count(m.learned_draw_changes) && m.learned_draw_changes <= m.learned_draw_checks
    && (m.learned_steps === undefined || (count(m.learned_steps) && m.learned_draw_changes <= m.learned_steps));
  if (learned) {
    if (count(m.learned_pages)) add('Older pages available', String(m.learned_pages));
    if (count(m.learned_examples)) add('Eligible examples', String(m.learned_examples));
    if (count(m.learned_steps)) add('Steps with a learned shift', String(m.learned_steps));
    if (layerCompared) {
      add('Samples changed by the learned layer', m.learned_draw_changes + ' of ' + m.learned_draw_checks);
      const positions = m.learned_changed_positions;
      if (Array.isArray(positions) && count(m.learned_draw_changes) && m.learned_draw_changes > 0
        && positions.length === Math.min(8, m.learned_draw_changes)
        && positions.every((n, i) => count(n) && n <= ONE_INVITATION_LIMIT && n <= m.learned_draw_checks! && n > (positions[i - 1] ?? 0))) {
        add(m.learned_draw_changes > 8 ? 'Changed token positions (first 8)' : 'Changed token positions', positions.join(', '));
      }
    }
  }
  if (count(m.read_steps)) add('Steps with a memory read', String(m.read_steps));
  if (count(m.leader_changes)) add('Top token changes', String(m.leader_changes));
  const matched = count(m.draw_checks) && m.draw_checks > 0 && m.draw_checks === m.read_steps
    && count(m.draw_changes) && m.draw_changes <= m.draw_checks;
  if (matched) add('Samples changed by the read', m.draw_changes + ' of ' + m.draw_checks);
  if (count(m.peak_shift_ppm) && m.peak_shift_ppm <= 1_000_000) {
    add('Largest probability shift', (m.peak_shift_ppm / 10_000).toLocaleString('en-US', { maximumFractionDigits: 4 }) + '%');
  }
  if (count(m.kv_requests) && m.kv_requests > 0) {
    add('Attention recalls requested', String(m.kv_requests));
    if (count(m.kv_misses)) add('Missing spans', String(m.kv_misses));
    if (count(m.kv_restored)) add('Spans strengthened', String(m.kv_restored));
  }
  if (count(m.attempts)) add('Attempts', String(m.attempts));
  if (count(m.stop_mask_steps)) add('Steps with stops blocked', String(m.stop_mask_steps));
  if (count(m.bracket_mask_steps)) add('Steps with brackets blocked', String(m.bracket_mask_steps));
  if (count(m.stop_penalty_steps)) add('Steps with stops penalized', String(m.stop_penalty_steps));
  if (count(m.spatial)) add('Spatial episodes', String(m.spatial));
  if (count(m.landmarks)) add('Landmarks', String(m.landmarks));
  if (m.enabled === false) add('Output crystal', 'Off');
  if (m.enabled === true && count(m.transition_writes)) {
    add('Stored transitions', totals(m.before, m.after));
    add('Written this segment', String(m.transition_writes));
  } else if (m.enabled === true) {
    add('Habit writes', totals(m.habit_before, m.habit_after));
    if (count(m.habit_restored) && m.habit_restored) add('From replay', String(m.habit_restored));
    add('Identifier writes', totals(m.before, m.after));
    if (count(m.queries)) add('Identifier queries', String(m.queries));
    if (count(m.boosts)) add('Score boosts', String(m.boosts));
    if (count(m.sampled_matches)) add('Boost leader sampled', String(m.sampled_matches));
  }
  if (!items.length) return null;
  return <details className="writer-memory">
    <summary>Memory and turn boundaries</summary>
    <dl>{items.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
    {learned && count(m.learned_pages) && <p>Counts are taken before this segment. The last complete reply stays in context while it fits. Earlier writing can influence word choices once there are at least two eligible examples.</p>}
    {layerCompared && <p>The learned layer comparison keeps the same context, random draw and reservoir read. Only the learned contribution is removed. A changed choice can include a stop.</p>}
    {weighted && <p>The page weighting comparison keeps the learned layer and the same draw. It gives each earlier page its ordinary weight.</p>}
    {count(m.peak_shift_ppm) && <p>The shift is the share of probability moved between tokens by a single memory read. It compares the same context with and without that read. A different top token can still lead to the same sample.</p>}
    {matched && <p>Each comparison uses the same words and random draw, with and without the current memory read. It measures one choice at a time, including a possible stop.</p>}
    {count(m.transition_writes) && <p>Each write links the state before a sampled content token to that token. The writer can read those associations in later segments. Counts alone cannot establish recall.</p>}
    {m.enabled === true && !count(m.transition_writes) && <p>Writes count token transitions before and after generation. Spatial episodes are stored separately. Missing readings are omitted.</p>}
    {count(m.attempts) && !count(m.transition_writes) && <p>Step counts refer to the returned attempt. Write totals can include earlier attempts.</p>}
    {m.enabled === true && count(m.boosts) && m.boosts > 0 && <p>A sampled match alone cannot tell us whether the boost changed the choice.</p>}
  </details>;
}
