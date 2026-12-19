import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { copyEntryText, ShownWithWordsMissing } from './MyReservoirJournals';
import type { EntriesFilter } from './EntriesSidebar';
import { openTimePromptsOfConfig } from './openTime';
import { returnedBrief } from './Progression';
import type { ProgressionRow } from './progressionLoader';
import { hasAnyMarker, MARKER_KEYS, MARKER_LABELS, type MarkerKey } from './progressionMarkers';
import type { SustainedJournal, SustainedSummary } from './myReservoirTypes';
import UiIcon from './UiIcon';

const GLANCE_MARKER_LABELS: Record<MarkerKey, string> = {
  toDo: 'to-do',
  asksNoOne: 'open ?',
  theI: '“I”',
  iFeel: 'feel',
  asksReader: 'asks you',
};

function glanceEvidenceSummary(row: ProgressionRow, turnOf: (entryId: string) => number | null): string {
  const ret = returnedBrief(row, turnOf);
  const parts: string[] = [];
  if (!row.returned.firstEntryId) {
    parts.push('First turn');
  } else {
    parts.push(ret.primary);
    if (ret.sub) parts.push(ret.sub);
  }
  if (row.fillPercent !== null) parts.push(`fill ${row.fillPercent.toFixed(1)}%`);
  return parts.join(' · ');
}

function StreamEntryCard({
  row,
  journal,
  fallbackSystemContract,
  turnOf,
  highlightMoment,
  selected,
  onFocusEntry,
}: {
  row: ProgressionRow;
  journal?: SustainedJournal;
  fallbackSystemContract: string | null;
  turnOf: (entryId: string) => number | null;
  highlightMoment: boolean;
  selected: boolean;
  onFocusEntry?: (row: ProgressionRow) => void;
}) {
  const [copied, setCopied] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);
  const body = journal ? (journal.action?.body ?? journal.text) : row.line;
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
      onClick={() => onFocusEntry?.(row)}
    >
      <header className="entries-card-header">
        <div className="entries-card-meta">
          <strong>Turn {row.turnId}</strong>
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
          {glanceEvidenceSummary(row, turnOf)}
        </summary>
        {journal ? (
          <div className="entries-card-evidence-body">
            {journal.memory && <ShownWithWordsMissing memory={journal.memory} label="Earlier entry as shown" />}
            {journal.latestShown && <ShownWithWordsMissing memory={journal.latestShown} label="Latest entry as shown" />}
            <h5>System prompt</h5>
            {(journal.systemContract !== undefined ? journal.systemContract : fallbackSystemContract) ? (
              <pre tabIndex={0}>{journal.systemContract !== undefined ? journal.systemContract : fallbackSystemContract}</pre>
            ) : (
              <p className="my-reservoir-small">None (empty — no system prompt sent).</p>
            )}
            <h5>Exact prompt sent</h5>
            <pre tabIndex={0}>{journal.prompt}</pre>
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
  followingLive,
  newCount = 0,
  selectedEntryId,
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
  followingLive: boolean;
  newCount?: number;
  selectedEntryId?: string | null;
  initialFilter?: EntriesFilter;
  openingFolder?: boolean;
  ended?: boolean;
  onFollowLive: () => void;
  onPauseFollow: () => void;
  onSelectEntry?: (row: ProgressionRow, fromMoments: boolean) => void;
  onOpenFolder?: () => void;
}) {
  const [filter, setFilter] = useState<EntriesFilter>(initialFilter);
  const [highlightedId, setHighlightedId] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const programmaticScroll = useRef(false);
  const headingId = useId();

  const moments = useMemo(() => rows.filter(row => hasAnyMarker(row.markers)), [rows]);
  const turns = useMemo(() => new Map(rows.map(row => [row.entryId, row.turnId])), [rows]);
  const defaultSystemContract = useMemo(() => openTimePromptsOfConfig(summary.config)?.systemText ?? null, [summary.config]);
  const visible = filter === 'moments' ? moments : rows;
  const modelName = summary.config.language.backend === 'scripted'
    ? 'example writer'
    : summary.config.language.model || 'local model';
  const writing = summary.pendingLanguage?.state === 'requesting' ? summary.pendingLanguage : null;
  const turnEvery = Math.max(1, summary.config.turnEvery || 30);
  const nextStep = Math.ceil((summary.step + 1) / turnEvery) * turnEvery;

  const scrollToBottom = (behavior: ScrollBehavior = 'smooth') => {
    const el = scrollRef.current;
    if (!el) return;
    programmaticScroll.current = true;
    if (typeof el.scrollTo === 'function') {
      el.scrollTo({ top: el.scrollHeight, behavior });
    } else {
      el.scrollTop = el.scrollHeight;
    }
    setTimeout(() => { programmaticScroll.current = false; }, 350);
  };

  useEffect(() => {
    if (!followingLive) return;
    scrollToBottom(rows.length <= 1 ? 'auto' : 'smooth');
  }, [followingLive, rows.length, writing?.turnId]);

  const jumpToRow = (row: ProgressionRow) => {
    const fromMoments = filter === 'moments' || hasAnyMarker(row.markers);
    setHighlightedId(fromMoments ? row.entryId : null);
    onSelectEntry?.(row, fromMoments);
    const el = typeof document !== 'undefined' ? document.getElementById(`entry-card-${row.entryId}`) : null;
    const container = scrollRef.current;
    if (el && container) {
      programmaticScroll.current = true;
      const top = Math.max(0, el.offsetTop - container.offsetTop - 12);
      if (typeof container.scrollTo === 'function') {
        container.scrollTo({ top, behavior: 'smooth' });
      } else {
        container.scrollTop = top;
      }
      setTimeout(() => { programmaticScroll.current = false; }, 350);
    }
  };

  return (
    <section className="reservoir-entries-pane" aria-labelledby={headingId}>
      <header className="entries-pane-header">
        <div className="entries-pane-title-group">
          <h2 id={headingId}>Entries</h2>
          <div className="entries-filter-tabs entries-pane-tabs" role="group" aria-label="Filter entries">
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
          </div>
        </div>
        <div className="entries-pane-actions">
          {followingLive ? (
            <span className="entries-live-badge" role="status">Following live</span>
          ) : (
            <button
              type="button"
              className="entries-follow-live"
              onClick={() => {
                setHighlightedId(null);
                onFollowLive();
                scrollToBottom('smooth');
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
            const active = selectedEntryId ? row.entryId === selectedEntryId : row.entryId === visible[visible.length - 1]?.entryId && followingLive;
            return (
              <button
                key={row.entryId}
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
          const distFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
          if (followingLive && distFromBottom > 110 && rows.length > 0) {
            onPauseFollow();
          } else if (!followingLive && distFromBottom <= 24 && newCount === 0) {
            onFollowLive();
          }
        }}
      >
        {visible.length > 0 ? (
          <div className="entries-stream-list">
            {visible.map(row => (
              <StreamEntryCard
                key={row.entryId}
                row={row}
                journal={journals[row.entryId]}
                fallbackSystemContract={defaultSystemContract}
                turnOf={id => turns.get(id) ?? null}
                highlightMoment={filter === 'moments' || highlightedId === row.entryId}
                selected={selectedEntryId === row.entryId}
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
            <strong>Turn {writing.turnId} · {modelName} is writing…</strong>
            <p>Observed at step {writing.observedStep}. The entry will appear right here as soon as generation finishes.</p>
          </div>
        ) : summary.phase === 'running' ? (
          <div className="entries-stream-waiting" role="status">
            <strong>Step {summary.step} of {turnEvery} — first entry writes at step {turnEvery}</strong>
            <div className="entries-step-bar" aria-hidden="true">
              <span style={{ width: `${Math.min(100, (summary.step / turnEvery) * 100)}%` }} />
            </div>
            <p>The reservoir steps once per second between entries. Just watch—each entry lands here automatically.</p>
          </div>
        ) : (
          <div className="entries-stream-waiting">
            <strong>{summary.journalCount > 0 ? 'Loading saved entries…' : 'Entries appear here as the run writes'}</strong>
            <p>{summary.journalCount > 0 ? 'Reading verified entries from disk…' : 'Press Start on the left to begin.'}</p>
          </div>
        )}

        {rows.length > 0 && !ended && (
          writing ? (
            <div className="entries-stream-live-footer" data-writing="true" role="status">
              <span className="entries-writing-dot" aria-hidden="true" />
              <span>
                Writing <strong>Turn {writing.turnId}</strong>
                {summary.customNote?.status === 'writing' ? ' · replying to your note' : ''} ({modelName} at step {writing.observedStep})…
              </span>
            </div>
          ) : summary.phase === 'running' ? (
            <div className="entries-stream-live-footer" role="status">
              <span>
                Live step {summary.step} · next entry at step {nextStep}
                {summary.customNote?.status === 'queued' ? ' · your queued note sends next' : ''}
              </span>
            </div>
          ) : null
        )}
        <div ref={bottomRef} />
      </div>
    </section>
  );
}
