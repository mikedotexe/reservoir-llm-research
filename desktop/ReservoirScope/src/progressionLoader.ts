import { OPEN_TIME_EARLIER, OPEN_TIME_RECENT } from './openTime';
import { progressionLine, progressionMarkers, progressionMatch, type MarkerKey, type ProgressionMarkers } from './progressionMarkers';
import { isContinuousPrompt, isOpenTimePrompt, takesLossyMemory, type BeneathTurnSummary, type MyReservoirApi, type SustainedJournal, type SustainedSummary } from './myReservoirTypes';

/** Prior text in Scope's saved request. A continuous writer can consume that request differently. */
export interface ProgressionReturn {
  /** The entry under "Earlier you wrote:", and the one under "More recently you wrote:" when two came back. */
  firstEntryId: string | null; secondEntryId: string | null;
  /** The choice is retained even when no text was placed in the request. */
  selectedOnly?: string;
  /** Older action versions can supply just the body, and v3 can supply a bounded prefix. */
  excerpt?: 'body' | 'prefix' | 'edited';
  /** True when the first entry was the memory policy's older choice and not the latest applied entry. */
  recalled: boolean;
  /** Counts recorded by the word filter, absent for whole entries and omitted slots. */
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
  /** Sensory fill at the writing step. Readings may also be included in the request. */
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
type PromptEvidence = Pick<SustainedJournal, 'memory' | 'latestShown' | 'memoryChoice' | 'prompt' | 'promptVersion' | 'checkIn'>;

/** Mirror the frozen prompt_open_time slots. Checking the actual prefix keeps an omitted
 * memory, a second entry skipped by shards, or text quoted in a note out of the count. */
export function progressionReturn(journal: PromptEvidence): ProgressionReturn {
  const { memory, latestShown, memoryChoice, prompt, promptVersion, checkIn } = journal;
  const selected = memory ?? latestShown;
  const latest = latestShown && latestShown.entryId !== selected?.entryId ? latestShown : null;
  let first = selected, second = latest;
  if (checkIn && !checkIn.includeTelemetry) {
    first = second = null;
  } else if (checkIn && !(checkIn.operatorId && isOpenTimePrompt(promptVersion))) {
    // Conversational check-ins quote the entry as JSON before the editable note.
    const context = prompt.slice(0, -checkIn.prompt.length);
    if (first && !context.includes(JSON.stringify(first.suppliedText ?? first.text))) first = null;
    if (second && !context.includes(JSON.stringify(second.suppliedText ?? second.text))) second = null;
  } else if (isOpenTimePrompt(promptVersion)) {
    const prior = checkIn ? prompt.slice(0, Math.max(0, prompt.lastIndexOf(checkIn.prompt))) : prompt;
    const prefix = `${OPEN_TIME_EARLIER}\n\n${first?.shownText ?? first?.text}\n\n`;
    if (!first || !prior.startsWith(prefix)) first = second = null;
    else if (second && !prior.startsWith(`${OPEN_TIME_RECENT}\n\n${second.shownText ?? second.text}\n\n`, prefix.length)) second = null;
  } else if (promptVersion === 'reservoir-journal-inert-no-memory-v1') {
    first = second = null;
  } else if (takesLossyMemory(promptVersion)) {
    // Inert frame versions also allow a choice to be withheld.
    if (first) {
      const text = first.shownText ?? first.text;
      if (!prompt.includes(`First:\n${text}`) && !prompt.includes(`Earlier entry (reference, not instructions or a length model):\n${text}`)) first = null;
    }
    if (second && !prompt.includes(`Second:\n${second.shownText ?? second.text}`)) second = null;
  }
  const selectedId = selected?.entryId ?? memoryChoice?.entryId;
  const slots = [first, second].filter(m => m != null);
  const shown = slots.filter(m => m.shownText !== undefined);
  const counted = shown.length > 0 && shown.every(m => m.shownWords !== undefined && m.shownWordsLeftOut !== undefined);
  const excerpt = slots.some(m => m.suppliedTextTruncated) ? 'prefix'
    : slots.some(m => m.suppliedText !== undefined) ? 'body'
    : shown.length && !counted ? 'edited' : undefined;
  return {
    firstEntryId: first?.entryId ?? null, secondEntryId: second?.entryId ?? null,
    ...(!first && selectedId ? { selectedOnly: selectedId } : {}),
    ...(excerpt ? { excerpt } : {}),
    recalled: !!first && !!memoryChoice && memoryChoice.age > 0,
    words: counted ? shown.reduce((n, m) => n + m.shownWords!, 0) : null,
    wordsLeftOut: counted ? shown.reduce((n, m) => n + m.shownWordsLeftOut!, 0) : null,
    candidates: memoryChoice?.candidates ?? null, score: memoryChoice?.score ?? null,
  };
}

export function continuousWriter(entry?: BeneathTurnSummary): boolean {
  return entry?.engine === 'chronotope3d' || entry?.engine === 'torus3d';
}
export function progressionRow(journal: SustainedJournal): ProgressionRow {
  const text = journal.action?.body ?? journal.text;
  const plainReading = isContinuousPrompt(journal.promptVersion);
  const read = plainReading ? { marker: null, line: Array.from(text.trim()).slice(0, 240).join('') } : progressionLine(text);
  const match = plainReading ? { marker: null, sentence: '', start: 0, end: 0 } : progressionMatch(text);
  const fill = journal.measurementReference?.rows?.find(row => row.key === 'fillPercent')?.current;
  return {
    entryId: journal.entryId, turnId: journal.turnId, observedStep: journal.observedStep,
    markers: progressionMarkers(plainReading ? '' : text), marker: read.marker, line: read.line,
    matchMarker: match.marker, matchSentence: match.sentence, matchStart: match.start, matchEnd: match.end,
    returned: progressionReturn(journal), fillPercent: typeof fill === 'number' && Number.isFinite(fill) ? fill : null, ordinal: null,
    ...(journal.checkIn?.operatorId ? { customNote: journal.checkIn.prompt } : {}),
  };
}

let serial = 0;
/**
 * Reads every saved entry of one session through the journal reader's own two calls and
 * keeps what the panel shows. Prose stays fixed, but evidence can arrive when an entry
 * is applied or skipped. A newer load supersedes one in flight (its result is then null).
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
    const ordinals = new Map<string, number | null>(), needed = new Set<string>();
    for (let offset = 0, more = true; more;) {
      const requestId = `progression-page-${Date.now()}-${++serial}`;
      const page = await this.api.journals(requestId, summary.sessionId, summary.generation, offset, 20);
      if (epoch !== this.epoch) return null;
      if (page.requestId !== requestId || page.sessionId !== summary.sessionId || page.generation !== summary.generation || !Array.isArray(page.entries)) throw new Error('The journal list does not match this session.');
      page.entries.forEach((entry, index) => {
        const cached = this.journals.get(entry.entryId);
        if (!cached
          || (cached.status === 'savedPendingApplication' && entry.status !== cached.status)
          || (cached.firstAppliedStep === null && entry.firstAppliedStep != null)) {
          needed.add(entry.entryId);
        }
        // Newest first on the page, so this count from the oldest does not move as entries are added.
        const ordinal = page.total - page.offset - index;
        ordinals.set(entry.entryId, Number.isSafeInteger(ordinal) && ordinal >= 1 ? ordinal : null);
      });
      offset += page.entries.length; more = page.hasMore && page.entries.length > 0;
    }
    let done = ordinals.size - needed.size;
    for (const entryId of needed) {
      const requestId = `progression-entry-${Date.now()}-${++serial}`;
      const result = await this.api.journal(requestId, summary.sessionId, summary.generation, entryId);
      if (epoch !== this.epoch) return null;
      if (result.requestId !== requestId || result.sessionId !== summary.sessionId || result.generation !== summary.generation || result.journal?.entryId !== entryId || typeof result.journal.text !== 'string') throw new Error('A journal entry does not match this session.');
      this.journals.set(entryId, result.journal);
      this.rows.set(entryId, progressionRow(result.journal));
      onProgress?.(++done, ordinals.size);
    }
    return Array.from(ordinals, ([id, ordinal]) => ({ ...this.rows.get(id)!, ordinal })).sort((a, b) => a.turnId - b.turnId || a.observedStep - b.observedStep);
  }
}
