import { Channel, invoke, isTauri } from '@tauri-apps/api/core';
import { listen } from '@tauri-apps/api/event';
import type { BeneathWriterStatus, MyReservoirApi, SustainedUpdate } from './myReservoirTypes';

async function command<T>(name: string, args: Record<string, unknown>): Promise<T> {
  if (!isTauri()) throw new Error('Open the desktop app to create and retain your reservoir.');
  return invoke<T>(name, args);
}
export async function readBeneathWriterStatus(endpoint: string): Promise<BeneathWriterStatus | null> {
  if (!isTauri()) return null;
  try {
    return await invoke<BeneathWriterStatus | null>('beneath_writer_status', { endpoint });
  } catch {
    return null;
  }
}
export async function startBeneathWriter(endpoint = 'http://127.0.0.1:11435'): Promise<{ status: string; alreadyRunning: boolean; beneath?: BeneathWriterStatus | null }> {
  return command('start_beneath_writer', { endpoint });
}
export const myReservoirApi: MyReservoirApi = {
  openJournalFolder: (sessionId, generation) => command('open_sustained_journal_folder', { sessionId, generation }),
  get: (requestId, onUpdate) => command('get_sustained', { requestId, onUpdate: isTauri() ? new Channel<SustainedUpdate>(onUpdate) : undefined }),
  create: (requestId, config) => command('create_sustained', { requestId, config }),
  action: (action, requestId, sessionId, generation, expectedEntryId = null, expectedAttemptId = null) => command(({ start: 'start_sustained', pause: 'pause_sustained', stop: 'stop_sustained', retrySave: 'retry_sustained_save', retryProvider: 'retry_sustained_language', retryEmbedding: 'retry_sustained_embedding', skipFeedback: 'skip_sustained_feedback' })[action], { requestId, sessionId, generation, ...(action === 'skipFeedback' ? { expectedEntryId, expectedAttemptId } : {}) }),
  updateCheckInSettings: (requestId, sessionId, generation, expectedRevision, prompt, includeTelemetry) => command('update_sustained_check_in_settings', { requestId, sessionId, generation, expectedRevision, prompt, includeTelemetry }),
  extendLimits: (requestId, sessionId, generation, expectedRevision, limits) => command('extend_sustained_limits', { requestId, sessionId, generation, expectedRevision, limits }),
  journals: (requestId, sessionId, generation, offset, limit) => command('list_sustained_journals', { requestId, sessionId, generation, offset, limit }),
  journal: (requestId, sessionId, generation, entryId) => command('get_sustained_journal', { requestId, sessionId, generation, entryId }),
  listenClose: async handler => isTauri() ? listen('sustained-close-requested', handler) : () => {},
  finishClose: allowDiscard => command('finish_sustained_close', { allowDiscard }),
  cancelClose: () => command('cancel_sustained_close', {}),
  export: (requestId, sessionId, generation, expectedRevision) => command('export_sustained', { requestId, sessionId, generation, expectedRevision }),
  recovery: requestId => command('list_sustained_recovery', { requestId }),
  inspect: (requestId, sessionId) => command('inspect_sustained_recovery', { requestId, sessionId }),
  restore: (requestId, sessionId, expectedGeneration, expectedRevision) => command('resume_sustained', { requestId, sessionId, expectedGeneration, expectedRevision }),
  sendNote: (requestId, sessionId, generation, prompt, includeContext = true) => command('send_sustained_note', { requestId, sessionId, generation, prompt, includeContext }),
  cancelNote: (requestId, sessionId, generation) => command('cancel_sustained_note', { requestId, sessionId, generation }),
  beneathStatus: endpoint => readBeneathWriterStatus(endpoint),
};
