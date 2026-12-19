import { progressionLine, progressionMarkers, progressionMatch, type MarkerKey, type ProgressionMarkers } from './progressionMarkers';
import type { MyReservoirApi, SustainedJournal, SustainedSummary } from './myReservoirTypes';

/** What a turn was given back, as the saved journal records it. */
export interface ProgressionReturn {
  /** The entry under "Earlier you wrote:", and the one under "More recently you wrote:" when two came back. */
  firstEntryId: string | null; secondEntryId: string | null;
  /** True when the first entry was the memory policy's older choice and not the latest applied entry. */
  recalled: boolean;
  /** Words of the returned entries and how many were left out; null when everything came back whole. */
  words: number | null; wordsLeftOut: number | null;
  /** The reservoir's recorded choice: how many entries it chose among, and the cosine between the chosen entry's recorded effect and the reservoir's state at this turn. */
  candidates: number | null; score: number | null;
}
export interface ProgressionRow {
  entryId: string; turnId: number; observedStep: number;
  markers: ProgressionMarkers; marker: MarkerKey | null; line: string;
  /** Exact triggering sentence span in the entry body, for opening Moments at the sentence that tripped them. */
  matchMarker: MarkerKey | null; matchSentence: string; matchStart: number; matchEnd: number;
  returned: ProgressionReturn;
  /** The reservoir's sensory fill at this entry's writing step, as recorded; never sent to the model under an open-time invitation. */
  fillPercent: number | null;
  /**
   * The entry's place among the saved entries, 1 for the oldest (0.55.1): the same count
   * the journal reader shows as "Journal 5 of 40". It comes from the list page the entry
   * was on; null when no page has listed it.
   */
  ordinal: number | null;
  /** Present when this entry answered a user-injected custom note. */
  customNote?: string;
}
export function progressionReturn(journal: Pick<SustainedJournal, 'memory' | 'latestShown' | 'memoryChoice'>): ProgressionReturn {
  const first = journal.memory ?? null, latest = journal.latestShown ?? null;
  const second = first && latest && latest.entryId !== first.entryId ? latest : null;
  const shown = [first, second].filter(m => m?.shownText !== undefined);
  return {
    firstEntryId: first?.entryId ?? null, secondEntryId: second?.entryId ?? null,
    recalled: !!journal.memoryChoice && journal.memoryChoice.age > 0,
    words: shown.length ? shown.reduce((n, m) => n + (m!.shownWords ?? 0), 0) : null,
    wordsLeftOut: shown.length ? shown.reduce((n, m) => n + (m!.shownWordsLeftOut ?? 0), 0) : null,
    candidates: journal.memoryChoice?.candidates ?? null, score: journal.memoryChoice?.score ?? null,
  };
}
export function progressionRow(journal: SustainedJournal): ProgressionRow {
  const text = journal.action?.body ?? journal.text, read = progressionLine(text), match = progressionMatch(text);
  const fill = journal.measurementReference?.rows?.find(row => row.key === 'fillPercent')?.current;
  return {
    entryId: journal.entryId, turnId: journal.turnId, observedStep: journal.observedStep,
    markers: progressionMarkers(text), marker: read.marker, line: read.line,
    matchMarker: match.marker, matchSentence: match.sentence, matchStart: match.start, matchEnd: match.end,
    returned: progressionReturn(journal), fillPercent: typeof fill === 'number' && Number.isFinite(fill) ? fill : null, ordinal: null,
    ...(journal.checkIn?.operatorId ? { customNote: journal.checkIn.prompt } : {}),
  };
}

let serial = 0;
/**
 * Reads every saved entry of one session through the journal reader's own two calls and
 * keeps what the panel shows. An entry is read once: saved entries do not change. A newer
 * load, or another session, supersedes one in flight (its result is then null).
 */
export class ProgressionLoader {
  private rows = new Map<string, ProgressionRow>();
  private journals = new Map<string, SustainedJournal>();
  private identity = '';
  private epoch = 0;
  constructor(private api: Pick<MyReservoirApi, 'journals' | 'journal'>) {}
  cancel() { this.epoch++; }
  journalMap(): Record<string, SustainedJournal> {
    return Object.fromEntries(this.journals.entries());
  }
  async load(summary: Pick<SustainedSummary, 'sessionId' | 'generation'>, onProgress?: (done: number, total: number) => void): Promise<ProgressionRow[] | null> {
    const identity = `${summary.sessionId}:${summary.generation}`, epoch = ++this.epoch;
    if (identity !== this.identity) { this.identity = identity; this.rows.clear(); this.journals.clear(); }
    const ids: string[] = [], ordinals = new Map<string, number>();
    for (let offset = 0, more = true; more;) {
      const requestId = `progression-page-${Date.now()}-${++serial}`;
      const page = await this.api.journals(requestId, summary.sessionId, summary.generation, offset, 20);
      if (epoch !== this.epoch) return null;
      if (page.requestId !== requestId || page.sessionId !== summary.sessionId || page.generation !== summary.generation || !Array.isArray(page.entries)) throw new Error('The journal list does not match this session.');
      page.entries.forEach((entry, index) => {
        if (!ids.includes(entry.entryId)) ids.push(entry.entryId);
        // Newest first on the page, so this count from the oldest does not move as entries are added.
        const ordinal = page.total - page.offset - index;
        if (Number.isSafeInteger(ordinal) && ordinal >= 1) ordinals.set(entry.entryId, ordinal);
      });
      offset += page.entries.length; more = page.hasMore && page.entries.length > 0;
    }
    let done = ids.filter(id => this.rows.has(id)).length;
    for (const entryId of ids) {
      if (this.rows.has(entryId)) continue;
      const requestId = `progression-entry-${Date.now()}-${++serial}`;
      const result = await this.api.journal(requestId, summary.sessionId, summary.generation, entryId);
      if (epoch !== this.epoch) return null;
      if (result.requestId !== requestId || result.sessionId !== summary.sessionId || result.generation !== summary.generation || result.journal?.entryId !== entryId || typeof result.journal.text !== 'string') throw new Error('A journal entry does not match this session.');
      this.journals.set(entryId, result.journal);
      this.rows.set(entryId, progressionRow(result.journal));
      onProgress?.(++done, ids.length);
    }
    return ids.map(id => ({ ...this.rows.get(id)!, ordinal: ordinals.get(id) ?? null })).sort((a, b) => a.turnId - b.turnId || a.observedStep - b.observedStep);
  }
}
