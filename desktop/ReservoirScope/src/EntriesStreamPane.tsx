import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { copyEntryText, ShownWithWordsMissing } from './MyReservoirJournals';
import type { EntriesFilter } from './EntriesSidebar';
import { openTimePromptsOfConfig } from './openTime';
import { returnedBrief } from './Progression';
import { continuousWriter, type ProgressionRow } from './progressionLoader';
import { hasAnyMarker, MARKER_KEYS, MARKER_LABELS, type MarkerKey } from './progressionMarkers';
import WriterMemory, { primeEventLabel } from './WriterMemory';
import { isContinuousPrompt, isLearnedPrompt, RESERVOIR_LED, type BeneathTurnSummary, type SustainedJournal, type SustainedSummary } from './myReservoirTypes';
import { sessionLimits } from './sustainedLimits';
import UiIcon from './UiIcon';

const GLANCE_MARKER_LABELS: Record<MarkerKey, string> = {
  toDo: 'to-do',
  asksNoOne: 'open ?',
  theI: '“I”',
  iFeel: 'feel',
  asksReader: 'asks you',
};

function glanceEvidenceSummary(row: ProgressionRow, turnOf: (entryId: string) => number | null,
  journal?: SustainedJournal, writer?: BeneathTurnSummary): string {
  const { primary, sub } = returnedBrief(row, turnOf);
  const parts: string[] = [];
  if (journal && isContinuousPrompt(journal.promptVersion) && !row.returned.firstEntryId) {
    // A blank request can still have a long input prefix. Only a matched
    // receipt tells us its size, including the role and turn framing.
    const event = journal.promptVersion === RESERVOIR_LED ? primeEventLabel(writer?.memory) : null;
    parts.push(event ?? (journal.checkIn?.operatorId ? 'Your note' : row.turnId === 1 ? 'Opening'
      : journal.prompt === '' ? 'No new message' : 'Message sent'));
    const tokens = writer?.memory?.prefix_tokens;
    const writes = writer?.memory?.transition_writes;
    if (tokens != null) parts.push(`${tokens.toLocaleString('en-US')} tokens in context`);
    const pages = writer?.memory?.learned_pages;
    if (isLearnedPrompt(journal.promptVersion) && writer?.memory?.learned_memory === 1
      && typeof pages === 'number' && Number.isSafeInteger(pages) && pages >= 0) {
      parts.push(`${pages} older ${pages === 1 ? 'page' : 'pages'} available`);
    }
    if (writes != null) parts.push(`${writes} memory ${writes === 1 ? 'write' : 'writes'}`);
  } else {
    parts.push(row.returned.firstEntryId ? `${primary} in request` : primary);
    if (sub) parts.push(sub);
    if (continuousWriter(writer)) parts.push('continuous writer');
  }
  if (row.fillPercent !== null) parts.push(`fill ${row.fillPercent.toFixed(1)}%`);
  return parts.join(' · ');
}

export type ReaderFontStyle = 'serif' | 'sans';
const READER_FONT_STORAGE_KEY = 'reservoir.entriesFontStyle';
function readInitialReaderFont(): ReaderFontStyle {
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      const saved = window.localStorage.getItem(READER_FONT_STORAGE_KEY);
      if (saved === 'serif' || saved === 'sans') return saved;
    }
  } catch { /* ignore */ }
  return 'serif';
}

export interface EntryJumpRequest {
  entryId: string;
  nonce: number;
  highlightMoment?: boolean;
}

function StreamEntryCard({
  row,
  journal,
  fallbackSystemContract,
  writer,
  turnOf,
  highlightMoment,
  selected,
  jumped,
  isLatest,
  onFocusEntry,
  onJumpToEntryId,
}: {
  row: ProgressionRow;
  journal?: SustainedJournal;
  fallbackSystemContract: string | null;
  writer?: BeneathTurnSummary;
  turnOf: (entryId: string) => number | null;
  highlightMoment: boolean;
  selected: boolean;
  jumped?: boolean;
  isLatest?: boolean;
  onFocusEntry?: (row: ProgressionRow) => void;
  onJumpToEntryId?: (entryId: string) => void;
}) {
  const [copied, setCopied] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);
  const body = journal ? (journal.action?.body ?? journal.text) : row.line;
  const continuous = continuousWriter(writer);
  const system = journal?.systemContract === undefined ? fallbackSystemContract : journal.systemContract;
  const activeMarkers = MARKER_KEYS.filter(key => row.markers[key]);
  const isCustomNote = !!(journal?.checkIn?.operatorId || row.customNote);
  const notePrompt = journal?.checkIn?.prompt ?? row.customNote ?? '';
  const showHighlight = highlightMoment && row.matchMarker !== null && row.matchEnd > row.matchStart && row.matchEnd <= body.length;

  const onCopy = async () => {
    if (await copyEntryText(body)) {
      setCopied(true);
      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(() => setCopied(false), 1800);
    }
  };

  return (
    <article
      id={`entry-card-${row.entryId}`}
      className="entries-stream-card"
      data-selected={selected || undefined}
      data-jumped={jumped || undefined}
      data-latest={isLatest || undefined}
      onClick={() => onFocusEntry?.(row)}
    >
      <header className="entries-card-header">
        <div className="entries-card-meta">
          <strong>Turn {row.turnId}</strong>
          {isLatest && <span className="entries-latest-badge">Latest</span>}
          {journal?.stopReason === 'scope_turn_limit' && <span className="entries-note-badge" title="The writer reached the token limit. The next automatic turn can continue this reply.">Token limit</span>}
          {isCustomNote && <span className="entries-note-badge">Reply to your note</span>}
          {activeMarkers.length > 0 && (
            <span className="entries-card-markers">
              {activeMarkers.map(key => (
                <span key={key} className="entries-card-marker-pill" title={`${MARKER_LABELS[key].short} — ${MARKER_LABELS[key].long}`}>
                  <span className="open-time-mark" data-kind={key} data-on="true" />
                  <span>{GLANCE_MARKER_LABELS[key]}</span>
                </span>
              ))}
            </span>
          )}
        </div>
        <button
          type="button"
          className="journal-copy-button"
          data-copied={copied || undefined}
          disabled={!body.trim()}
          onClick={event => {
            event.stopPropagation();
            void onCopy();
          }}
          aria-label={copied ? `Copied Turn ${row.turnId}` : `Copy Turn ${row.turnId}`}
        >
          {copied ? 'Copied' : 'Copy'}
        </button>
      </header>
      {isCustomNote && notePrompt && (
        <blockquote className="my-reservoir-user-note">
          <span className="my-reservoir-user-note-label">Your note</span>
          <p>{notePrompt}</p>
        </blockquote>
      )}
      <div className="my-reservoir-journal-prose entries-card-prose" style={{ whiteSpace: 'pre-wrap' }}>
        {body.trim() ? (
          showHighlight ? (
            <>
              {body.slice(0, row.matchStart)}
              <mark className="journal-moment-highlight" data-kind={row.matchMarker ?? undefined}>
                {body.slice(row.matchStart, row.matchEnd)}
              </mark>
              {body.slice(row.matchEnd)}
            </>
          ) : (
            body
          )
        ) : (
          <span className="my-reservoir-small">No journal text in this entry.</span>
        )}
      </div>
      <details className="entries-card-evidence" onClick={event => event.stopPropagation()}>
        <summary>
          {glanceEvidenceSummary(row, turnOf, journal, writer)}
        </summary>
        {journal ? (
          <div className="entries-card-evidence-body">
            {(continuous || isContinuousPrompt(journal.promptVersion)) && <p className="my-reservoir-small">The writer keeps a running context.
              {isContinuousPrompt(journal.promptVersion) && ' Scope sends no automatic excerpts. Context counts include the opening and turn formatting.'}
              {writer?.geometry?.custom_note_injected && ' The writer recorded a note on this turn.'}</p>}
            {isLearnedPrompt(journal.promptVersion) && writer?.memory?.learned_memory === 1 && <WriterMemory memory={writer.memory}/>}
            {row.returned.selectedOnly && <p className="my-reservoir-small">Scope selected an entry but included none of its text in the prompt.</p>}
            {[journal.memory, journal.latestShown].map((entry, index) => {
              if (!entry || (index === 1 && entry.entryId === journal.memory?.entryId)) return null;
              const included = [row.returned.firstEntryId, row.returned.secondEntryId].includes(entry.entryId);
              if (!included && entry.entryId !== row.returned.selectedOnly) return null;
              const turn = turnOf(entry.entryId);
              return <div key={entry.entryId}>
                {onJumpToEntryId && turn !== null && (
                  <button
                    type="button"
                    className="text-button entries-jump-memory-link"
                    onClick={() => onJumpToEntryId(entry.entryId)}
                  >
                    Jump to Turn {turn} →
                  </button>
                )}
                {included && <ShownWithWordsMissing memory={entry} label={index === 0 ? 'Earlier entry in request' : 'Latest entry in request'} />}
              </div>;
            })}
            <h5>{journal.systemContract === undefined ? 'Configured system prompt' : 'System prompt in request'}</h5>
            {system ? <pre tabIndex={0}>{system}</pre> : <p className="my-reservoir-small">None</p>}
            <h5>Saved app request</h5>
            {journal.prompt === '' ? <p className="my-reservoir-small">Empty user field</p> : <pre tabIndex={0}>{journal.prompt}</pre>}
          </div>
        ) : (
          <p className="my-reservoir-small">Loading full prompt details…</p>
        )}
      </details>
    </article>
  );
}

/**
 * Dedicated right-hand Entries section for Open-Time runs: fits the viewport so the reader
 * can press Start and watch entries arrive in full, filter to Moments, jump or scroll back
 * to earlier entries without losing their place, and copy any entry with one button.
 */
export default function EntriesStreamPane({
  summary,
  rows,
  journals,
  beneathByTurn,
  followingLive,
  newCount = 0,
  selectedEntryId,
  jumpRequest = null,
  initialFilter = 'all',
  openingFolder = false,
  ended = false,
  onFollowLive,
  onPauseFollow,
  onSelectEntry,
  onOpenFolder,
}: {
  summary: SustainedSummary;
  rows: ProgressionRow[];
  journals: Record<string, SustainedJournal>;
  beneathByTurn?: Record<number, BeneathTurnSummary>;
  followingLive: boolean;
  newCount?: number;
  selectedEntryId?: string | null;
  jumpRequest?: EntryJumpRequest | null;
  initialFilter?: EntriesFilter;
  openingFolder?: boolean;
  ended?: boolean;
  onFollowLive: () => void;
  onPauseFollow: () => void;
  onSelectEntry?: (row: ProgressionRow, fromMoments: boolean) => void;
  onOpenFolder?: () => void;
}) {
  const plainReading = isContinuousPrompt(summary.config.promptVersion);
  const stops = summary.emptyStopTurns?.length ?? 0;
  const prime = summary.config.promptVersion === RESERVOIR_LED;
  const quiet = prime ? summary.quietWindowTurns?.length ?? 0 : 0;
  const [activeFilter, setFilter] = useState<EntriesFilter>(initialFilter);
  const filter = plainReading ? 'all' : activeFilter;
  const [fontStyle, setFontStyle] = useState<ReaderFontStyle>(readInitialReaderFont);
  const [highlightedId, setHighlightedId] = useState<string | null>(null);
  const [jumpedId, setJumpedId] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const programmaticScroll = useRef(false);
  const jumpFlashTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const pendingJumpRef = useRef<EntryJumpRequest | null>(null);
  const headingId = useId();

  useEffect(() => () => {
    if (jumpFlashTimer.current) clearTimeout(jumpFlashTimer.current);
  }, []);

  const toggleFontStyle = () => {
    const next: ReaderFontStyle = fontStyle === 'serif' ? 'sans' : 'serif';
    setFontStyle(next);
    try {
      if (typeof window !== 'undefined' && window.localStorage) {
        window.localStorage.setItem(READER_FONT_STORAGE_KEY, next);
      }
    } catch { /* ignore */ }
  };

  const moments = useMemo(() => rows.filter(row => hasAnyMarker(row.markers)), [rows]);
  const turns = useMemo(() => new Map(rows.map(row => [row.entryId, row.turnId])), [rows]);
  const defaultSystemContract = useMemo(() => openTimePromptsOfConfig(summary.config)?.systemText ?? null, [summary.config]);
  const latestEntryId = rows.length > 0 ? rows[rows.length - 1].entryId : null;
  // Descending order: newest entry stands at the very top so the latest prose is always immediately visible.
  const visible = useMemo(() => {
    const base = filter === 'moments' ? moments : rows;
    return [...base].reverse();
  }, [filter, moments, rows]);
  const modelName = summary.config.language.backend === 'scripted'
    ? 'example writer'
    : summary.config.language.model || 'local model';
  const writing = summary.pendingLanguage?.state === 'requesting' ? summary.pendingLanguage : null;
  const turnEvery = Math.max(1, summary.config.turnEvery || 30);
  const nextStep = Math.ceil((summary.step + 1) / turnEvery) * turnEvery;

  const nextTurn = nextStep < sessionLimits(summary).maximumSteps
    ? (prime ? 'next opportunity at step ' : 'next turn at step ') + nextStep : 'finishing this run';

  const scrollToTop = (behavior: ScrollBehavior = 'smooth') => {
    const el = scrollRef.current;
    if (!el) return;
    programmaticScroll.current = true;
    if (typeof el.scrollTo === 'function') {
      el.scrollTo({ top: 0, behavior });
    } else {
      el.scrollTop = 0;
    }
    setTimeout(() => { programmaticScroll.current = false; }, 350);
  };

  useEffect(() => {
    if (!followingLive) return;
    scrollToTop(rows.length <= 1 ? 'auto' : 'smooth');
  }, [followingLive, rows.length, writing?.turnId]);

  const scrollCardIntoPane = (targetId: string, preferHighlightMark: boolean): boolean => {
    if (typeof document === 'undefined') return false;
    const card = document.getElementById(`entry-card-${targetId}`);
    const container = scrollRef.current;
    if (!card || !container) return false;

    programmaticScroll.current = true;
    const paneRect = container.getBoundingClientRect();
    if (typeof window !== 'undefined' && paneRect.height > 0 && (paneRect.bottom <= 24 || paneRect.top >= window.innerHeight - 24)) {
      container.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' });
    }

    const mark = preferHighlightMark
      ? (card.querySelector('mark.journal-moment-highlight') as HTMLElement | null)
      : null;
    const anchor = mark ?? card;
    const aRect = anchor.getBoundingClientRect();
    const cRect = container.getBoundingClientRect();
    const pad = mark ? Math.max(24, cRect.height * 0.22) : 12;
    const top = (aRect.height > 0 || cRect.height > 0)
      ? Math.max(0, container.scrollTop + (aRect.top - cRect.top) - pad)
      : Math.max(0, card.offsetTop - container.offsetTop - 12);

    if (typeof container.scrollTo === 'function') {
      container.scrollTo({ top, behavior: 'smooth' });
    } else {
      container.scrollTop = top;
    }

    const chip = document.getElementById(`entry-chip-${targetId}`);
    chip?.scrollIntoView?.({ block: 'nearest', inline: 'center', behavior: 'smooth' });

    setTimeout(() => { programmaticScroll.current = false; }, 450);
    return true;
  };

  const flashJumpedEntry = (targetId: string) => {
    setJumpedId(targetId);
    if (jumpFlashTimer.current) clearTimeout(jumpFlashTimer.current);
    jumpFlashTimer.current = setTimeout(() => setJumpedId(cur => (cur === targetId ? null : cur)), 1800);
  };

  useEffect(() => {
    if (!jumpRequest?.entryId) return;
    const targetRow = rows.find(r => r.entryId === jumpRequest.entryId);
    const hasMark = targetRow ? hasAnyMarker(targetRow.markers) : false;
    const shouldHighlight = !!(jumpRequest.highlightMoment || hasMark);
    setHighlightedId(shouldHighlight ? jumpRequest.entryId : null);
    flashJumpedEntry(jumpRequest.entryId);

    if (filter === 'moments' && targetRow && !hasMark) {
      pendingJumpRef.current = { ...jumpRequest, highlightMoment: shouldHighlight };
      setFilter('all');
      return;
    }

    if (!scrollCardIntoPane(jumpRequest.entryId, shouldHighlight)) {
      pendingJumpRef.current = { ...jumpRequest, highlightMoment: shouldHighlight };
      if (typeof requestAnimationFrame === 'function') {
        requestAnimationFrame(() => {
          if (pendingJumpRef.current?.nonce === jumpRequest.nonce && scrollCardIntoPane(jumpRequest.entryId, shouldHighlight)) {
            pendingJumpRef.current = null;
          }
        });
      }
    } else {
      pendingJumpRef.current = null;
    }
  }, [jumpRequest?.entryId, jumpRequest?.nonce]);

  useEffect(() => {
    const pending = pendingJumpRef.current;
    if (!pending) return;
    if (scrollCardIntoPane(pending.entryId, !!pending.highlightMoment)) {
      pendingJumpRef.current = null;
    }
  }, [filter, rows.length]);

  const jumpToRow = (row: ProgressionRow) => {
    const fromMoments = filter === 'moments' || hasAnyMarker(row.markers);
    setHighlightedId(fromMoments ? row.entryId : null);
    flashJumpedEntry(row.entryId);
    onSelectEntry?.(row, fromMoments);
    scrollCardIntoPane(row.entryId, fromMoments);
  };

  return (
    <section className="reservoir-entries-pane" data-font={fontStyle} aria-labelledby={headingId}>
      <header className="entries-pane-header">
        <div className="entries-pane-title-group">
          <h2 id={headingId}>Entries</h2>
          <span className="entries-order-hint" title="Newest entries appear first at the top">Newest first</span>
          {stops > 0 && <span className="entries-order-hint" title={'Stopped before the first token on turns ' + summary.emptyStopTurns!.join(', ')}>
            {stops} {prime ? (stops === 1 ? 'silent stop' : 'silent stops') : (stops === 1 ? 'turn' : 'turns') + ' without text'}
          </span>}
          {quiet > 0 && <span className="entries-order-hint" title={'No model call on turns ' + summary.quietWindowTurns!.join(', ')}>
            {quiet} {quiet === 1 ? 'quiet window' : 'quiet windows'}
          </span>}
          {!plainReading && <div className="entries-filter-tabs entries-pane-tabs" role="group" aria-label="Filter entries">
            <button
              type="button"
              aria-pressed={filter === 'all'}
              onClick={() => setFilter('all')}
            >
              All <span className="entries-filter-count">{rows.length}</span>
            </button>
            <button
              type="button"
              aria-pressed={filter === 'moments'}
              onClick={() => setFilter('moments')}
            >
              Moments <span className="entries-filter-count">{moments.length}</span>
            </button>
          </div>}
        </div>
        <div className="entries-pane-actions">
          <button
            type="button"
            className="entries-font-toggle"
            title={fontStyle === 'serif' ? 'Reading font: Book serif (click for Clean sans)' : 'Reading font: Clean sans (click for Book serif)'}
            aria-label={fontStyle === 'serif' ? 'Switch reading font to sans-serif' : 'Switch reading font to book serif'}
            onClick={toggleFontStyle}
          >
            Aa · {fontStyle === 'serif' ? 'Book' : 'Sans'}
          </button>
          {ended ? null : followingLive ? (
            <span className="entries-live-badge" role="status">Following live</span>
          ) : (
            <button
              type="button"
              className="entries-follow-live"
              onClick={() => {
                setHighlightedId(null);
                onFollowLive();
                scrollToTop('smooth');
              }}
            >
              Follow live{newCount > 0 ? ` · ${newCount} new` : ''}
            </button>
          )}
          {onOpenFolder && (
            <button
              type="button"
              className="icon-button"
              title="Open journal folder"
              aria-label={openingFolder ? 'Opening folder…' : 'Open journal folder'}
              disabled={openingFolder}
              onClick={onOpenFolder}
            >
              <UiIcon name="folder" />
            </button>
          )}
        </div>
      </header>

      {visible.length > 1 && (
        <nav className="entries-turn-strip" aria-label="Jump to entry">
          {visible.map(row => {
            const hasMark = hasAnyMarker(row.markers);
            const active = selectedEntryId ? row.entryId === selectedEntryId : row.entryId === visible[0]?.entryId && followingLive;
            return (
              <button
                key={row.entryId}
                id={`entry-chip-${row.entryId}`}
                type="button"
                className="entries-turn-chip"
                data-active={active || undefined}
                data-moment={hasMark || undefined}
                data-note={row.customNote ? 'true' : undefined}
                title={`Turn ${row.turnId}${row.customNote ? ' · Reply to your note' : ''}${row.line ? ` — ${row.line}` : ''}`}
                onClick={() => jumpToRow(row)}
              >
                <span>#{row.turnId}</span>
                {hasMark && <i className="entries-chip-dot" />}
              </button>
            );
          })}
        </nav>
      )}

      <div
        ref={scrollRef}
        className="entries-stream-scroll"
        tabIndex={0}
        role="region"
        aria-label="Entries stream"
        onScroll={event => {
          if (programmaticScroll.current) return;
          const el = event.currentTarget;
          if (followingLive && el.scrollTop > 110 && rows.length > 0) {
            onPauseFollow();
          } else if (!followingLive && el.scrollTop <= 24 && newCount === 0) {
            onFollowLive();
          }
        }}
      >
        {rows.length > 0 && !ended && (
          writing ? (
            <div className="entries-stream-live-footer entries-stream-live-top" data-writing="true" role="status">
              <span className="entries-writing-dot" aria-hidden="true" />
              <span>
                {prime ? 'Processing' : 'Writing'} <strong>Turn {writing.turnId}</strong>
                {summary.customNote?.status === 'writing' ? ' · replying to your note' : ''} ({modelName} at step {writing.observedStep})…
              </span>
            </div>
          ) : summary.phase === 'running' ? (
            <div className="entries-stream-live-footer entries-stream-live-top" role="status">
              <span>
                Live step {summary.step} · {plainReading ? nextTurn : 'next entry at step ' + nextStep}
                {summary.customNote?.status === 'queued' ? ' · your queued note sends next' : ''}
              </span>
            </div>
          ) : null
        )}

        {visible.length > 0 ? (
          <div className="entries-stream-list">
            {visible.map(row => (
              <StreamEntryCard
                key={row.entryId}
                row={row}
                journal={journals[row.entryId]}
                writer={beneathByTurn?.[row.turnId]}
                fallbackSystemContract={defaultSystemContract}
                turnOf={id => turns.get(id) ?? null}
                highlightMoment={filter === 'moments' || highlightedId === row.entryId}
                selected={selectedEntryId === row.entryId}
                jumped={jumpedId === row.entryId}
                isLatest={row.entryId === latestEntryId}
                onFocusEntry={clickedRow => {
                  onSelectEntry?.(clickedRow, hasAnyMarker(clickedRow.markers));
                }}
                onJumpToEntryId={targetId => {
                  const target = rows.find(r => r.entryId === targetId);
                  if (target) {
                    if (filter === 'moments' && !hasAnyMarker(target.markers)) {
                      pendingJumpRef.current = { entryId: target.entryId, nonce: Date.now(), highlightMoment: false };
                      setFilter('all');
                      onSelectEntry?.(target, false);
                    } else {
                      jumpToRow(target);
                    }
                  }
                }}
              />
            ))}
          </div>
        ) : rows.length > 0 && filter === 'moments' ? (
          <div className="entries-stream-waiting">
            <strong>No moments yet</strong>
            <p>Entries where a wording marker fires appear here as the run writes. Switch to All to read every entry so far.</p>
          </div>
        ) : writing ? (
          <div className="entries-stream-waiting" data-writing="true" role="status">
            <strong>Turn {writing.turnId} · {prime ? 'in progress' : modelName + ' is writing'}…</strong>
            <p>Observed at step {writing.observedStep}. {plainReading ? 'If the writer produces text, the entry will appear here.' : 'The entry will appear right here at the top as soon as generation finishes.'}</p>
          </div>
        ) : plainReading && !summary.journalCount && (stops > 0 || quiet > 0 || ended || summary.phase === 'running') ? (
          <div className="entries-stream-waiting" role="status">
            <strong>{stops > 0 ? 'The writer stopped before the first token.' : ended || quiet > 0 ? 'No entries saved.' : 'Waiting for the first turn'}</strong>
            {quiet > 0 && <p>Quiet windows passed without a model call.</p>}
            {!ended && summary.phase === 'running' && <p>Step {summary.step} · {nextTurn}</p>}
          </div>
        ) : summary.phase === 'running' ? (
          <div className="entries-stream-waiting" role="status">
            <strong>Step {summary.step} of {turnEvery} — first entry writes at step {turnEvery}</strong>
            <div className="entries-step-bar" aria-hidden="true">
              <span style={{ width: `${Math.min(100, (summary.step / turnEvery) * 100)}%` }} />
            </div>
            <p>The reservoir steps once per second between entries. Just watch—each entry lands right here at the top automatically.</p>
          </div>
        ) : (
          <div className="entries-stream-waiting">
            <strong>{summary.journalCount > 0 ? 'Loading saved entries…' : 'Entries appear here as the run writes'}</strong>
            <p>{summary.journalCount > 0 ? 'Reading verified entries from disk…' : 'Press Start on the left to begin.'}</p>
          </div>
        )}
      </div>
    </section>
  );
}
