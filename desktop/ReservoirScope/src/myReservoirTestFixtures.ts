import { MyReservoirController } from './myReservoirController';
import { DEFAULT_SUSTAINED_CONFIG, type MyReservoirApi, type SustainedSummary, type SustainedUpdate, type SustainedJournal, type SustainedJournalRow, type SustainedManifest, type SustainedBundleReport } from './myReservoirTypes';
import type { SessionFrame } from './freshTypes';
export const reservoirFrame = (step: number): SessionFrame => ({ index: step - 1, step: String(step), time: step / 3, state: Array(32).fill(.125), input: Array(66).fill(.2), noise: Array(32).fill(0), fillPercent: 62, eigenvalues: Array(32).fill(.1), retentionUsed: .955, nextRetention: .95, semanticTurnId: null, explorationControls: null, control: null });
export const reservoirSummary = (patch: Partial<SustainedSummary> = {}): SustainedSummary => ({ sessionId: 'personal-1', generation: '1', revision: '1', config: DEFAULT_SUSTAINED_CONFIG, phase: 'ready', step: 0, durableStep: 0, simulatedTime: 0, elapsedSeconds: 0, usedBytes: 10000, journalCount: 0, turnCount: 0, canStart: true, canPause: false, canStop: true, canRetrySave: false, canRetryProvider: false, canRetryEmbedding: false, pendingEmbedding: null, canSkipFeedback: false, pendingLanguage: null, pendingSave: null, pendingApplication: null, diagnostics: [], ...patch });
export const row = (n = 1): SustainedJournalRow => ({ entryId: `journal-${n}`, turnId: n, attemptId: n, observedStep: n * 3, firstAppliedStep: n * 3 + 1, status: 'applied', textPreview: `Journal ${n}`, sha256: 'a'.repeat(64) });
export const journal = (n = 1): SustainedJournal => { const { textPreview: _preview, ...r } = row(n); return { ...r, promptVersion: 'reservoir-journal-v8', text: `Journal ${n}`, prompt: '<script>inert exact prompt</script>', rawReply: `Journal ${n}`, observation: { contract: 'test-observation', reservoirState: Array(32).fill(.1), seed: '18446744073709551615' }, memory: n > 1 ? { entryId: `journal-${n - 1}`, text: 'Prior applied text', sha256: 'a'.repeat(64) } : null, encodedFeatures: Array(48).fill(0), semanticVector: Array(48).fill(.1), saveReceipt: { entryId: r.entryId, sha256: r.sha256, relativePath: `journals/${r.entryId}.json` }, providerModel: null, stopReason: 'stop', tokenCount: null, providerComplete: true, configuredModel: null, requestStarted: false, application: { observedStep: r.observedStep, appliedStep: r.firstAppliedStep } }; };
export const bundle = (sessionId = 'personal-1'): SustainedBundleReport => ({ format: 'reservoir-sustained-bundle-v1', sessionId, manifestSha256: 'b'.repeat(64), checkpointSha256: 'c'.repeat(64), segmentCount: 3, step: 7, journalCount: 2, sizeBytes: 12345, verification: 'Exact replay of committed synthetic history; no provider authentication.', diagnostics: [] });
export const manifest = (sessionId = 'personal-1'): SustainedManifest => ({ format: 'reservoir-sustained-bundle-v1', sessionId, generation: '1', revision: '7', config: DEFAULT_SUSTAINED_CONFIG, phase: 'paused', step: 7, durableStep: 7, elapsedMillis: 1000, journalCount: 2, segmentCount: 3, lastSegmentSha256: 'd'.repeat(64), checkpointSha256: 'c'.repeat(64), previousCheckpointSha256: null, diagnostics: [] });
export function reservoirFixture() {
  let current: SustainedSummary | null = null, listener: ((u: SustainedUpdate) => void) | null = null, channelId = '', close: (() => void) | null = null, wanted = false, serial = 0, snapshots = 0n;
  const nextSequence = () => String(++snapshots);
  const update = (requestId: string): SustainedUpdate => ({ requestId, snapshotSequence: nextSequence(), summary: current, frame: current?.step ? reservoirFrame(current.step) : null, closeRequested: wanted });
  const api: MyReservoirApi = {
    openJournalFolder: async () => {},
    get: async (id, callback) => { listener = callback; channelId = id; return update(id); },
    create: async (id, config) => { serial++; current = reservoirSummary({ config, sessionId: `personal-${serial}`, generation: String(serial) }); return update(id); },
    action: async (action, id) => { if (current) current = { ...current, revision: String(Number(current.revision) + 1), phase: action === 'start' ? 'running' : action === 'stop' ? 'stopped' : 'paused', canStart: action !== 'start' && action !== 'stop', canPause: action === 'start', canStop: action !== 'stop' }; return update(id); },
    updateCheckInSettings: async (id, _sessionId, _generation, _revision, prompt, includeTelemetry) => { if (current?.checkIns) current = { ...current, revision: String(Number(current.revision) + 1), checkIns: { ...current.checkIns, settings: { revision: current.checkIns.settings.revision + 1, prompt, includeTelemetry } } }; return update(id); },
    extendLimits: async (id, _sessionId, _generation, _revision, limits) => { if (current) current = { ...current, revision: String(Number(current.revision) + 1), effectiveLimits: limits, limitExtensionCount: (current.limitExtensionCount ?? 0) + 1, phase: 'paused', canStart: true, canPause: false, canExtendLimits: true }; return update(id); },
    journals: async (requestId, sessionId, generation, offset, limit) => ({ requestId, sessionId, generation, revision: current!.revision, offset, total: current!.journalCount, hasMore: offset + limit < current!.journalCount, entries: Array.from({ length: current!.journalCount }, (_, i) => row(current!.journalCount - i)).slice(offset, offset + limit) }),
    journal: async (requestId, sessionId, generation, entryId) => ({ requestId, sessionId, generation, revision: current!.revision, journal: { ...journal(Number(entryId.split('-')[1])), promptVersion: current?.config.promptVersion ?? 'reservoir-journal-v8' } }),
    listenClose: async handler => { close = handler; return () => { close = null; }; },
    finishClose: async () => false, cancelClose: async () => { wanted = false; },
    export: async (requestId, sessionId, generation, revision) => ({ requestId, sessionId, generation, revision: revision ?? '7', bundle: bundle(sessionId) }),
    recovery: async requestId => ({ requestId, entries: [{ sessionId: 'personal-1', generation: '1', revision: '7', phase: 'paused', step: 7, durableStep: 7, journalCount: 2, diagnostic: 'Catalog only' }], complete: true }),
    inspect: async (requestId, sessionId) => ({ requestId, manifest: manifest(sessionId), checkpoint: { seed: '18446744073709551615', rngState: '12345678901234567890', text: '<script>inert</script>' }, report: bundle(sessionId) }),
    restore: async (id, sessionId, expectedGeneration) => { current = reservoirSummary({ sessionId, generation: String(Number(expectedGeneration) + 1), revision: '8', phase: 'paused', step: 7, durableStep: 7, simulatedTime: 7 / 3, journalCount: 2, turnCount: 2 }); return update(id); },
    sendNote: async (id, _sessionId, generation, prompt, includeContext = true) => {
      if (current) current = { ...current, customNote: { operationId: `note-${generation}-1`, prompt, includeContext, status: 'queued' } };
      return update(id);
    },
    cancelNote: async id => {
      if (current && current.customNote?.status === 'queued') current = { ...current, customNote: null };
      return update(id);
    },
  };
  const controller = new MyReservoirController(api);
  return { api, controller, update, nextSequence, push: (patch: Partial<SustainedSummary>) => { current = reservoirSummary({ ...current, ...patch }); listener?.(update(channelId)); }, channel: () => ({ listener: listener!, id: channelId }), close: () => { wanted = true; close?.(); } };
}
export async function settle() { for (let i = 0; i < 8; i++) await Promise.resolve(); }
