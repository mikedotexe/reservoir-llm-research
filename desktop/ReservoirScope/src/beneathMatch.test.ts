import { describe, expect, it } from 'vitest';
import { matchBeneathTurns } from './beneathMatch';
import type { BeneathTurnSummary, BeneathWriterStatus } from './myReservoirTypes';

const model = 'test-metal:12b';
const timing = {
  attemptId: 11, dispatchedAtMs: '1000', receivedAtMs: '3000', transportDurationMs: 2000, publishedAtMs: '3200',
};
const entry = {
  turnId: 7, attemptId: 11, sha256: 'a'.repeat(64), configuredModel: model, providerModel: model,
  samplingSeed: '18446744073709551615', timing,
};
const row: BeneathTurnSummary = {
  turn: 1, served_name: model, seed: 2 ** 31 - 1, reply_sha256: entry.sha256, recorded_at_ms: 1200,
  applied: true, intervention: 'output', strength: 0,
};
const status: BeneathWriterStatus = {
  session: 'session-test', served_name: model, turns: 1, per_turn: [row],
};
const empty = { byTurn: {}, matched: 0, latest: null };

describe('matching local writer receipts to saved journals', () => {
  it('preserves writer-relative references across a restart, skipped turns and partial status', () => {
    const recent = { ...row, turn: 4, reply_sha256: 'b'.repeat(64), sources: { '1': 0.8 } };
    const result = matchBeneathTurns({ ...status, turns: 4, per_turn: [row, recent] }, {
      e14: { ...entry, turnId: 14, sha256: recent.reply_sha256 },
      e7: entry,
      e1: { ...entry, turnId: 1, sha256: 'c'.repeat(64) },
    }, model);
    expect(result).toEqual({ matched: 2, byTurn: { 7: row, 14: recent }, latest: recent });
    expect(result.latest?.sources).toEqual({ '1': 0.8 });
  });

  it('does not infer associations from turn number, writer availability, or text alone', () => {
    for (const change of [
      { seed: 0 }, { seed: undefined }, { seed: 2 ** 31 }, { seed: 1.5 }, { served_name: 'other' },
      { reply_sha256: 'b'.repeat(64) }, { reply_sha256: undefined }, { recorded_at_ms: undefined },
      // Same response from the same model and seed in an earlier or later run.
      { recorded_at_ms: 999 }, { recorded_at_ms: 3001 },
    ]) {
      expect(matchBeneathTurns({ ...status, per_turn: [{ ...row, ...change }] },
        { e1: { ...entry, turnId: 1 } }, model)).toEqual(empty);
    }
    expect(matchBeneathTurns({ ...status, session: null }, { entry }, model)).toEqual(empty);
    expect(matchBeneathTurns({ ...status, served_name: 'other' }, { entry }, model)).toEqual(empty);
    expect(matchBeneathTurns(status, { entry }, 'other')).toEqual(empty);
    expect(matchBeneathTurns(status, undefined, model)).toEqual(empty);
    expect(matchBeneathTurns(null, { entry }, model)).toEqual(empty);
  });

  it('refuses missing, malformed and conflicting journal evidence', () => {
    for (const change of [
      { samplingSeed: '18446744075857035263' }, { samplingSeed: '2147483647.0' }, { samplingSeed: '-1' },
      { samplingSeed: null }, { samplingSeed: '0' }, { configuredModel: 'other' }, { providerModel: 'other' },
      { timing: undefined }, { timing: { ...timing, receivedAtMs: null } }, { attemptId: 12 },
    ]) {
      expect(matchBeneathTurns(status, { entry: { ...entry, ...change } }, model)).toEqual(empty);
    }
  });

  it('omits ambiguous replies in either direction and rejects duplicate turns', () => {
    expect(matchBeneathTurns(status, { entry, copy: { ...entry, turnId: 8 } }, model)).toEqual(empty);
    expect(matchBeneathTurns({ ...status, turns: 2, per_turn: [row, { ...row, turn: 2 }] },
      { entry }, model)).toEqual(empty);
    expect(matchBeneathTurns(status, { entry, copy: { ...entry, sha256: 'c'.repeat(64) } }, model)).toEqual(empty);
    expect(matchBeneathTurns({ ...status, per_turn: [row, { ...row, seed: 100 }] }, { entry }, model)).toEqual(empty);
  });

  it('keeps old matches but withholds live readings until both latest turns match', () => {
    const historical = { byTurn: { 7: row }, matched: 1, latest: null };
    expect(matchBeneathTurns({ ...status, turns: 2 }, { entry }, model)).toEqual(historical);
    expect(matchBeneathTurns(status, { entry, later: { ...entry, turnId: 8, sha256: 'b'.repeat(64) } },
      model)).toEqual(historical);
    expect(matchBeneathTurns({ ...status, turns: 2, per_turn: [row, { ...row, turn: 2, seed: 8 }] },
      { entry }, model)).toEqual(historical);
  });
});

it('accepts an omitted seed only for a documented greedy request with writer seed zero', () => {
  const greedy = { ...entry, temperature: 0, samplingSeed: null };
  const zero = { ...status, per_turn: [{ ...row, seed: 0 }] };
  expect(matchBeneathTurns(zero, { greedy }, model).matched).toBe(1);
  expect(matchBeneathTurns(zero, { greedy: { ...greedy, temperature: null } }, model)).toEqual(empty);
  expect(matchBeneathTurns(status, { greedy }, model)).toEqual(empty);
});
