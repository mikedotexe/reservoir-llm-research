import { useId, useMemo, useState } from 'react';
import { hasAnyMarker, MARKER_KEYS, MARKER_LABELS } from './progressionMarkers';
import type { ProgressionRow } from './progressionLoader';

export type EntriesFilter = 'all' | 'moments';

/**
 * Left sidebar for Open-Time sessions (three-part layout): lists every entry with its
 * turn number, marker dots, and key sentence, with a "Moments" filter showing only entries
 * where a Progression marker fired. Clicking an entry opens it in the right-hand reader at
 * the sentence that tripped the marker.
 */
export default function EntriesSidebar({
  rows,
  totalCount,
  selectedEntryId,
  initialFilter = 'all',
  followingLive = true,
  newCount = 0,
  onFollowLive,
  onSelect,
}: {
  rows: ProgressionRow[];
  totalCount: number;
  selectedEntryId?: string | null;
  initialFilter?: EntriesFilter;
  followingLive?: boolean;
  newCount?: number;
  onFollowLive?: () => void;
  onSelect: (row: ProgressionRow, fromMoments: boolean) => void;
}) {
  const [filter, setFilter] = useState<EntriesFilter>(initialFilter);
  const headingId = useId();
  const moments = useMemo(() => rows.filter(row => hasAnyMarker(row.markers)), [rows]);
  const visible = filter === 'moments' ? moments : rows;

  return (
    <aside className="reservoir-entries-sidebar" aria-labelledby={headingId}>
      <header className="entries-sidebar-header">
        <div className="entries-sidebar-title-row">
          <h2 id={headingId}>
            Entries <small>{rows.length || totalCount}</small>
          </h2>
          {onFollowLive && (
            followingLive ? (
              <span className="entries-live-badge" role="status">Following live</span>
            ) : (
              <button type="button" className="entries-follow-live" onClick={onFollowLive}>
                Follow live{newCount > 0 ? ` · ${newCount} new` : ''}
              </button>
            )
          )}
        </div>
        <div className="entries-filter-tabs" role="group" aria-label="Filter entries">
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
      </header>
      {visible.length > 0 ? (
        <ol className="entries-sidebar-list">
          {visible.map(row => {
            const activeMarkers = MARKER_KEYS.filter(key => row.markers[key]);
            const isSelected = row.entryId === selectedEntryId;
            return (
              <li key={row.entryId}>
                <button
                  type="button"
                  aria-current={isSelected ? 'true' : undefined}
                  onClick={() => onSelect(row, filter === 'moments' || activeMarkers.length > 0)}
                >
                  <span className="entries-sidebar-meta">
                    <span className="entries-sidebar-turn-group">
                      <strong>Turn {row.turnId}</strong>
                      {row.customNote && <span className="entries-note-badge" title={`Your note: ${row.customNote}`}>Note</span>}
                    </span>
                    {activeMarkers.length > 0 && (
                      <span className="entries-sidebar-marks" aria-label={activeMarkers.map(k => MARKER_LABELS[k].short).join(', ')}>
                        {activeMarkers.map(key => (
                          <span
                            key={key}
                            className="open-time-mark"
                            data-kind={key}
                            data-on="true"
                            title={MARKER_LABELS[key].short}
                          />
                        ))}
                      </span>
                    )}
                  </span>
                  <span className="entries-sidebar-line">{row.line || '(no text)'}</span>
                </button>
              </li>
            );
          })}
        </ol>
      ) : (
        <p className="entries-sidebar-empty my-reservoir-small">
          {filter === 'moments'
            ? 'No moments yet. Entries where a wording marker fires appear here as the run writes.'
            : totalCount > 0
              ? 'Reading the saved entries…'
              : 'Entries appear here as the run writes.'}
        </p>
      )}
    </aside>
  );
}
