import type { SustainedJournal } from './myReservoirTypes';

export const PRECISIONS = [2, 3, 4, 6, 8] as const;
type Entry = Pick<SustainedJournal, 'entryId' | 'turnId' | 'status' | 'firstAppliedStep' | 'observation' | 'memoryChoice' | 'appliedEffect'>;
type Mark = { entry: Entry; effect: number[] };
export interface ChoiceReplay {
  turn: Entry;
  original: Entry;
  rounded: Entry;
  score: number;
  roundedScore: number | null;
  candidates: number;
}

const valid = (v: unknown): v is number[] => Array.isArray(v) && v.length >= 32 && v.length <= 128 && v.every(Number.isFinite);
const dot = (a: number[], b: number[]) => a.reduce((sum, x, i) => sum + x * b[i], 0);

// Symmetric signed quantization. Reserve the extra negative code and keep zero exact.
// The scale is per application, independent of other entries (including future ones).
export function roundEffect(effect: number[], bits: number): number[] {
  const peak = Math.max(...effect.map(Math.abs));
  if (peak === 0) return effect.slice();
  const unit = peak / (2 ** (bits - 1) - 1);
  return effect.map(x => Math.sign(x) * Math.round(Math.abs(x) / unit) * unit);
}

// Mirrors project_out, most_aligned and choose_memory in reservoir-core/sustained.rs.
// A tie goes to the most recent mark. A directionless contest is unscored.
function choose(state: number[], latest: number[], older: Mark[]) {
  const norm = dot(latest, latest);
  const k = norm > 0 ? dot(state, latest) / norm : 0;
  const residual = state.map((x, i) => x - k * latest[i]);
  const length = Math.sqrt(dot(residual, residual));
  if (!length) return null;
  let best: { entry: Entry; score: number } | null = null;
  for (const { entry, effect } of older) {
    const size = Math.sqrt(dot(effect, effect));
    if (!size) continue;
    const score = Math.max(-1, Math.min(1, dot(effect, residual) / (size * length)));
    if (!best || score >= best.score) best = { entry, score };
  }
  return best;
}

/** A one-decision intervention. Each subsequent turn starts from the real history.
 * Replaying a stored policy choice says nothing about words reaching the model. */
export function replayChoices(entries: Entry[], window: number, bits: typeof PRECISIONS[number]) {
  const trials: ChoiceReplay[] = [];
  const ledger: Entry[] = [], returnedAt = new Map<string, number>();
  const rounded = new Map<string, number[]>();
  let unverified = 0, uncontested = 0, missing = 0;
  for (const turn of [...entries].sort((a, b) => a.turnId - b.turnId)) {
    const saved = turn.memoryChoice;
    if (saved?.policy === 'state-residual') {
      const current = ledger.slice(-saved.candidates);
      const latest = current.pop();
      const older = current.filter(e => turn.turnId - (returnedAt.get(e.entryId) ?? -Infinity) > window);
      const pool = older.length ? older : current; // If all excluded, all older marks compete.
      const state = (turn.observation as { state?: unknown } | null)?.state;
      const marks = pool.flatMap(entry => valid(entry.appliedEffect) ? [{ entry, effect: entry.appliedEffect }] : []);
      if (!latest || saved.candidates !== Math.min(ledger.length, 256) || current.length - older.length !== (saved.excludedRecent ?? 0)) {
        unverified++;
      } else if (pool.length < 2) {
        uncontested++;
      } else if (marks.length !== pool.length || !valid(latest.appliedEffect)) {
        missing++;
        unverified++;
      } else if (!valid(state) || latest.appliedEffect.length !== state.length || marks.some(m => m.effect.length !== state.length)
        || !Number.isFinite(saved.score)) {
        unverified++;
      } else {
        const base = choose(state, latest.appliedEffect, marks);
        const coarse = choose(state, rounded.get(latest.entryId)!, marks.map(({ entry }) => ({ entry, effect: rounded.get(entry.entryId)! })));
        if (!base || base.entry.entryId !== saved.entryId || Math.abs(base.score - saved.score!) > 1e-10) {
          unverified++;
        } else {
          // Rust falls back to the newest eligible older entry when every cosine
          // is undefined. Rounding can erase a residual which existed at full precision.
          trials.push({ turn, original: base.entry, rounded: coarse?.entry ?? pool[pool.length - 1],
            score: base.score, roundedScore: coarse?.score ?? null, candidates: pool.length });
        }
      }
    }
    if (turn.status === 'applied' && turn.firstAppliedStep != null) {
      if (saved) returnedAt.set(saved.entryId, turn.turnId);
      ledger.push(turn);
      if (valid(turn.appliedEffect)) rounded.set(turn.entryId, roundEffect(turn.appliedEffect, bits));
    }
  }
  return { trials, uncontested, unverified, missing };
}
