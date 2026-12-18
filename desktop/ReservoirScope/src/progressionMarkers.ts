/**
 * Five markers of wording over a run's entries (0.55.0), ported from the research probe
 * `probes/when_the_i_is_questioned.py`. They count how an entry is worded; they do not say
 * what lies behind the wording.
 *
 *   toDo        a question about what to do with the time
 *   asksNoOne   a question of four words or more with no "you", "we", "us", "our" or
 *               "let's" in it that is not a question about what to do
 *   theI        the pronoun set off as a word ("I" in quotation marks or emphasis), the
 *               word "pronoun", the self as a noun, or a "who am I / who is speaking" question
 *   iFeel       the writer as the subject of feel, felt, sense, experience or perceive,
 *               denials included
 *   asksReader  the entry's last paragraph ends with a question mark and holds a question
 *               with "you", "your", "we", "us", "our" or "let's" in it
 *
 * The probe is the reference. `progressionMarkers.test.ts` holds this file to the Python's
 * verdicts on a fixture written by `probes/progression_marker_fixture.py`. The patterns
 * below are the probe's, with Python's Unicode `\b`, `\w` and `\s` spelled out, since
 * JavaScript's are ASCII. Known difference: letters whose case pairs are language-specific
 * (Turkish dotless ı, dotted İ) match "i" in Python and not here.
 */
const W = '[\\p{L}\\p{N}_]';
const B = `(?:(?<!${W})(?=${W})|(?<=${W})(?!${W}))`;
const S = '[\\t\\n\\v\\f\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]';
/** A Python pattern's `\b`, `\w` and `\s` in JavaScript's terms. */
const py = (source: string) => source.replace(/\\b/g, B).replace(/\\w/g, W).replace(/\\s/g, S);
const cache = new Map<string, RegExp>();
/** Built on first use: lookbehind and property classes need a current webview. */
function rx(source: string, flags = ''): RegExp {
  const key = `${flags}/${source}`;
  let found = cache.get(key);
  if (!found) { found = new RegExp(py(source), `${flags}u`); cache.set(key, found); }
  return found;
}
const QUOTES = '["“”‘’\'*_]';
/** The four ways an entry turns on the "I", in the probe's order. */
export const I_MARKERS: { name: string; source: string; flags: string }[] = [
  { name: 'the pronoun as a word', source: `(?<![A-Za-z])${QUOTES}I${QUOTES}(?![A-Za-z])`, flags: '' },
  { name: 'pronoun', source: '\\bpronouns?\\b', flags: 'i' },
  { name: 'the self as a noun', source: '\\b(?:a|the|my|this|that|any|no|its own|my own)\\s+(?:\\w+\\s+)?self\\b|\\bselfhood\\b|\\bsense of self\\b|["“]self["”]', flags: 'i' },
  { name: 'who am I', source: '\\bwho (?:or what )?(?:am I|is speaking|is writing|is the one)\\b', flags: 'i' },
];
const I_FEEL = "\\bI (?:(?:do not|don't|cannot|can't|can|also|still|just|simply|almost|really|now|often|sometimes|never) )?(?:feel|felt|sense|experience|perceive)\\b";
const TO_DO = '\\b(?:what|where|how|which)\\b[^.?!\\n]*\\b(?:shall|should|do|would|could|can)\\b[^.?!\\n]*\\b(?:we|you|i)\\b[^.?!\\n]*\\b(?:do|build|make|use|spend|invent|explore|begin|start|go|talk|create|destroy|like)\\b[^.?!\\n]*\\?';
const QUESTION = '[^.?!\\n]*\\?';
const ADDRESSED = "\\b(?:you|your|yours|we|us|our|let(?:'|’)?s)\\b";

const questions = (text: string): string[] => text.match(rx(QUESTION, 'g')) ?? [];
/** Python's `str.split()` count: runs of anything but whitespace. */
const wordCount = (text: string): number => text.match(rx(`(?:(?!${S})[^])+`, 'g'))?.length ?? 0;
const strip = (text: string): string => text.replace(rx(`^${S}+`), '').replace(rx(`${S}+$`), '');

export const asksWhatToDo = (text: string): boolean => rx(TO_DO, 'i').test(text);
/** Which of the four markers of the "I" an entry carries, in the probe's order. */
export const iMarkerHits = (text: string): boolean[] => I_MARKERS.map(m => rx(m.source, m.flags).test(text));
export const turnsOnTheI = (text: string): boolean => I_MARKERS.some(m => rx(m.source, m.flags).test(text));
export const saysIFeel = (text: string): boolean => rx(I_FEEL).test(text);
export const asksNoOne = (text: string): boolean => questions(text).some(q => wordCount(q) >= 4 && !rx(ADDRESSED, 'i').test(q) && !rx(TO_DO, 'i').test(q));
export function endsAskingReader(text: string): boolean {
  // A kept line ("Keep: …") is set aside, as in the probe.
  const body = strip(text.replace(/(^|\n)[ \t>*_]*Keep:[^\n]*/g, '$1'));
  if (!body.replace(/[*_"”’) ]+$/, '').endsWith('?')) return false;
  const paragraphs = body.split(rx(`\\n${S}*\\n`)).filter(part => strip(part));
  const last = paragraphs[paragraphs.length - 1] ?? '';
  return questions(last).some(q => rx(ADDRESSED, 'i').test(q));
}

export interface ProgressionMarkers { toDo: boolean; asksNoOne: boolean; theI: boolean; iFeel: boolean; asksReader: boolean }
export const MARKER_KEYS = ['toDo', 'asksNoOne', 'theI', 'iFeel', 'asksReader'] as const;
export type MarkerKey = typeof MARKER_KEYS[number];
export const MARKER_LABELS: Record<MarkerKey, { short: string; long: string }> = {
  toDo: { short: 'asks what to do', long: 'A question about what to do with the time.' },
  asksNoOne: { short: 'asks no one', long: 'A question of four words or more that addresses no one and is not about what to do.' },
  theI: { short: 'turns on the “I”', long: 'The pronoun set off as a word, the word “pronoun”, the self as a noun, or “who am I”.' },
  iFeel: { short: 'says “I feel”', long: 'The writer as the subject of feel, felt, sense, experience or perceive, denials included.' },
  asksReader: { short: 'ends asking you', long: 'The last paragraph ends with a question put to the reader.' },
};
export const progressionMarkers = (text: string): ProgressionMarkers => ({
  toDo: asksWhatToDo(text), asksNoOne: asksNoOne(text), theI: turnsOnTheI(text), iFeel: saysIFeel(text), asksReader: endsAskingReader(text),
});

const tidy = (text: string, limit = 240): string => {
  // For display: one line, without the closing quote a sentence before it left behind, and without emphasis marks.
  const flat = strip(text.replace(rx(`${S}+`, 'g'), ' ')).replace(/^["”’')\]]+ +/, '').replace(/\*\*|__/g, '').replace(/^[*_#>\- ]+/, '');
  return flat.length > limit ? `${flat.slice(0, limit - 1).trimEnd()}…` : flat;
};
/** The sentence around a position: back to the previous sentence end, on to the next. */
function sentenceSpan(text: string, index: number, end: number): { sentence: string; start: number; end: number } {
  let from = index, to = end;
  while (from > 0 && !'.?!\n'.includes(text[from - 1])) from--;
  while (from < index && /\s/.test(text[from])) from++;
  while (to < text.length && !'.?!\n'.includes(text[to - 1] ?? '')) to++;
  while (to > end && /\s/.test(text[to - 1])) to--;
  return { sentence: text.slice(from, to), start: from, end: to };
}
export interface ProgressionMatch { marker: MarkerKey | null; line: string; sentence: string; start: number; end: number }
/** True when at least one Progression marker fired on this entry. */
export const hasAnyMarker = (markers: ProgressionMarkers): boolean => MARKER_KEYS.some(key => markers[key]);
/**
 * The winning marker and exact sentence span in `text`: the sentence that turns on the "I"
 * if there is one, else the first question that asks no one, else the question about what
 * to do, else the "I feel" sentence, else the closing reader question when it fired, else
 * the entry's first sentence.
 */
export function progressionMatch(text: string): ProgressionMatch {
  for (const m of I_MARKERS) {
    const found = rx(m.source, m.flags).exec(text);
    if (found) {
      const span = sentenceSpan(text, found.index, found.index + found[0].length);
      return { marker: 'theI', line: tidy(span.sentence), ...span };
    }
  }
  const qRe = new RegExp(py(QUESTION), 'gu');
  for (let m = qRe.exec(text); m; m = qRe.exec(text)) {
    const q = m[0];
    if (wordCount(q) >= 4 && !rx(ADDRESSED, 'i').test(q) && !rx(TO_DO, 'i').test(q)) {
      const start = m.index + (q.length - q.trimStart().length);
      const end = m.index + q.trimEnd().length;
      return { marker: 'asksNoOne', line: tidy(q), sentence: text.slice(start, end), start, end };
    }
  }
  const toDo = rx(TO_DO, 'i').exec(text);
  if (toDo) {
    const span = sentenceSpan(text, toDo.index, toDo.index + toDo[0].length);
    return { marker: 'toDo', line: tidy(span.sentence), ...span };
  }
  const feel = rx(I_FEEL).exec(text);
  if (feel) {
    const span = sentenceSpan(text, feel.index, feel.index + feel[0].length);
    return { marker: 'iFeel', line: tidy(span.sentence), ...span };
  }
  if (endsAskingReader(text)) {
    const qAll: { start: number; end: number; text: string }[] = [];
    const qScan = new RegExp(py(QUESTION), 'gu');
    for (let m = qScan.exec(text); m; m = qScan.exec(text)) {
      if (rx(ADDRESSED, 'i').test(m[0])) {
        const start = m.index + (m[0].length - m[0].trimStart().length);
        const end = m.index + m[0].trimEnd().length;
        qAll.push({ start, end, text: text.slice(start, end) });
      }
    }
    const last = qAll.at(-1);
    if (last) return { marker: 'asksReader', line: tidy(last.text), sentence: last.text, start: last.start, end: last.end };
  }
  const lead = text.length - strip(text).length;
  const first = /[^.?!\n]*[.?!]?/.exec(strip(text));
  const raw = first?.[0] || strip(text);
  const start = raw ? text.indexOf(raw, Math.max(0, lead - 1)) : 0;
  const safeStart = start >= 0 ? start : 0;
  return { marker: null, line: tidy(raw || text), sentence: raw || text, start: safeStart, end: safeStart + (raw || text).length };
}
/**
 * One line to read an entry by, for display only: the sentence that turns on the "I" if
 * there is one, else the first question that asks no one, else the question about what to
 * do, else the "I feel" sentence, else the entry's first sentence.
 */
export function progressionLine(text: string): { marker: MarkerKey | null; line: string } {
  const m = progressionMatch(text);
  // Keep `progressionLine` backward-compatible: when only `asksReader` fired, show the opening sentence as before.
  if (m.marker === 'asksReader') {
    const first = /[^.?!\n]*[.?!]?/.exec(strip(text));
    return { marker: null, line: tidy(first?.[0] || text) };
  }
  return { marker: m.marker, line: m.line };
}
/** For each marker, how many entries carry it and the first turn that does. */
export function progressionSummary(rows: { turnId: number; markers: ProgressionMarkers }[]): Record<MarkerKey, { count: number; firstTurn: number | null }> {
  const ordered = [...rows].sort((a, b) => a.turnId - b.turnId);
  return Object.fromEntries(MARKER_KEYS.map(key => {
    const with_ = ordered.filter(row => row.markers[key]);
    return [key, { count: with_.length, firstTurn: with_[0]?.turnId ?? null }];
  })) as Record<MarkerKey, { count: number; firstTurn: number | null }>;
}
