import { describe, expect, it } from 'vitest';
import { replayChoices, roundEffect } from './precisionReplay';

const vector = (...x: number[]) => x.concat(Array(32 - x.length).fill(0));
const entry = (n: number, effect: number[]) => ({
  turnId: n, entryId: String(n), status: 'applied' as const, firstAppliedStep: n + 1,
  observation: { state: vector(1, .4, .5) }, appliedEffect: effect, memoryChoice: null,
});
const a = entry(1, vector(1, .4)), b = entry(2, vector(1, .1)), c = entry(3, vector(0, 0, 1));
const choice = { entryId: '1', age: 2, policy: 'state-residual' as const, candidates: 3, score: 1 };
const d = { ...entry(4, vector(0, 0, 1)), memoryChoice: choice };

describe('replay on a copy of the saved memory ledger', () => {
  it('leaves the source untouched, rounds signed ties symmetrically and preserves zero', () => {
    const v = [4, -2, 0, 2, -1];
    expect(roundEffect(v, 2)).toEqual([4, -4, 0, 4, -0]);
    expect(v).toEqual([4, -2, 0, 2, -1]);
    expect(roundEffect([0], 8)).toEqual([0]);
  });
  it('projects out the latest, checks the score and resolves rounded ties by recency', () => {
    const saved = [d, c, b, a];
    const { trials } = replayChoices(saved, 5, 2);
    expect(trials).toHaveLength(1);
    expect(trials[0].original).toBe(a);
    expect(trials[0].rounded).toBe(b);
    expect(replayChoices(saved, 5, 8).trials[0].rounded).toBe(a);
    expect(saved[0]).toBe(d);
  });
  it('excludes single-option decisions, but reopens a fully excluded pool as the engine does', () => {
    const prior = { ...b, memoryChoice: { ...choice, candidates: 1, age: 0 } };
    const next = { ...c, memoryChoice: { ...choice, candidates: 2, entryId: '2', excludedRecent: 1 } };
    expect(replayChoices([a, prior, c, { ...d, memoryChoice: { ...choice, excludedRecent: 1 } }], 5, 4).uncontested).toBe(2);
    expect(replayChoices([a, prior, next, { ...d, memoryChoice: { ...choice, excludedRecent: 2 } }], 5, 4).trials).toHaveLength(1);
  });
  it('rejects missing effects, incompatible histories, numeric corruption, wrong identity or score', () => {
    for (const patch of [{ score: 0 }, { score: NaN }, { entryId: '2' }, { excludedRecent: 1 }, { candidates: 4 }]) {
      expect(replayChoices([a, b, c, { ...d, memoryChoice: { ...choice, ...patch } }], 5, 3).unverified).toBe(1);
    }
    for (const appliedEffect of [undefined, [], vector(NaN)]) {
      expect(replayChoices([{ ...a, appliedEffect }, b, c, d], 5, 3).unverified).toBe(1);
    }
  });
});

it('keeps the same denominator if rounding erases the residual direction', () => {
  const latest = entry(3, vector(1, .4));
  const decision = { ...d, observation: { state: vector(1) }, memoryChoice: { ...choice, entryId: '1', score: 1 } };
  const { trials } = replayChoices([entry(1, vector(.4, -1)), b, latest, decision], 5, 2);
  expect(trials).toHaveLength(1);
  expect(trials[0].rounded).toBe(b);
  expect(trials[0].roundedScore).toBeNull();
});

it('ages exclusions by turn and skips unapplied feedback in a larger state', () => {
  const returned = { ...b, memoryChoice: { ...choice, candidates: 1, age: 0 } };
  const skipped = { ...d, turnId: 7, status: 'skipped' as const, firstAppliedStep: null, memoryChoice: { ...choice, excludedRecent: 1 } };
  const after = { ...d, turnId: 8, entryId: '8' };
  const entries = [a, returned, c, skipped, after].map(t => ({ ...t, appliedEffect: t.appliedEffect.concat(vector()), observation: { state: t.observation.state.concat(vector()) } }));
  const result = replayChoices(entries, 5, 8);
  expect(result.trials.map(t => t.turn.turnId)).toEqual([8]);
  expect(result.unverified).toEqual(0);
});
