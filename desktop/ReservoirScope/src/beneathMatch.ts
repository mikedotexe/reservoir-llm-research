import type { BeneathTurnSummary, BeneathWriterStatus, SustainedJournal } from './myReservoirTypes';

type JournalEvidence = Pick<SustainedJournal,
  'turnId' | 'attemptId' | 'temperature' | 'sha256' | 'samplingSeed' | 'configuredModel' | 'providerModel' | 'timing'>;

const digest = /^[0-9a-f]{64}$/;
const decimal = /^(0|[1-9][0-9]{0,19})$/;
const seedRange = 2 ** 31;

function requestSeed(value: string | null | undefined): number | null {
  // The host serializes u64 as decimal. Converting to Number before reduction loses low bits.
  if (typeof value !== 'string' || !decimal.test(value)) return null;
  const seed = BigInt(value);
  return seed <= 0xffff_ffff_ffff_ffffn ? Number(seed % BigInt(seedRange)) : null;
}

function duringRequest(row: BeneathTurnSummary, journal: JournalEvidence): boolean {
  const { timing } = journal, at = row.recorded_at_ms;
  if (!timing || timing.attemptId !== journal.attemptId || !Number.isSafeInteger(at) || !at) return false;
  const { dispatchedAtMs: start, receivedAtMs: end } = timing;
  return typeof start === 'string' && typeof end === 'string' && decimal.test(start) && decimal.test(end)
    && Number.isSafeInteger(Number(start)) && Number.isSafeInteger(Number(end))
    && Number(start) <= at && at <= Number(end);
}

/** Mark all copies of a repeated key ambiguous, including the first one. */
function indexUnique<T>(index: Map<string, T | null>, hash: string, seed: number, row: T) {
  const key = `${hash}:${seed}`;
  index.set(key, index.has(key) ? null : row);
}

/**
 * A writer may restart midway through a journal or serve other requests. Pair only unique
 * replies from this model, within the local request's time window (even identical inputs can
 * repeat across runs). Never translate source turn numbers or extrapolate through a gap.
 */
export function matchBeneathTurns(
  status: BeneathWriterStatus | null | undefined,
  journals: Record<string, JournalEvidence> | null | undefined,
  model: string | null | undefined,
) {
  const byTurn: Record<number, BeneathTurnSummary> = {};
  const empty = { byTurn, matched: 0, latest: null };
  if (!model || status?.served_name !== model || !status.session || !Array.isArray(status.per_turn) || !journals) return empty;

  const replies = new Map<string, BeneathTurnSummary | null>();
  const entries = new Map<string, JournalEvidence | null>();
  const writerTurns = new Set<number>(), journalTurns = new Set<number>();
  for (const row of status.per_turn) {
    if (!row || !Number.isSafeInteger(row.turn) || row.turn < 1) continue;
    if (writerTurns.has(row.turn)) return empty;
    writerTurns.add(row.turn);
    const { seed, reply_sha256: hash } = row;
    if (row.served_name !== model || typeof hash !== 'string' || !digest.test(hash)
      || typeof seed !== 'number' || !Number.isInteger(seed) || seed < 0 || seed >= seedRange
      || typeof row.applied !== 'boolean' || !Number.isFinite(row.strength)) continue;
    indexUnique(replies, hash, seed, row);
  }

  let newest = 0;
  for (const journal of Object.values(journals)) {
    if (!journal || !Number.isSafeInteger(journal.turnId) || journal.turnId < 1) continue;
    if (journalTurns.has(journal.turnId)) return empty;
    journalTurns.add(journal.turnId);
    newest = Math.max(newest, journal.turnId);
    // Only explicitly greedy requests omit the seed and use the writer's zero default.
    const seed = journal.temperature === 0 && journal.samplingSeed == null ? 0 : requestSeed(journal.samplingSeed);
    if (journal.configuredModel !== model || (journal.providerModel != null && journal.providerModel !== model)
      || typeof journal.sha256 !== 'string' || !digest.test(journal.sha256) || seed === null) continue;
    indexUnique(entries, journal.sha256, seed, journal);
  }

  let matched = 0;
  for (const [key, journal] of entries) {
    const row = replies.get(key);
    if (!journal || !row || !duringRequest(row, journal)) continue;
    byTurn[journal.turnId] = row;
    matched++;
  }
  const last = status.per_turn.at(-1);
  const latest = last && last.turn === status.turns && last === byTurn[newest] ? last : null;
  return { byTurn, matched, latest };
}
