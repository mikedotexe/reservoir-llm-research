import { samePeerConfig } from './peerReading';
import { checkInConfigurationError, checkInTimes, validCheckInPrompt } from './checkInSchedule';
import { validActionReceipt, validActionSummary, validAuthoredActionConfig, validJournalAction } from './authoredActions';
import { extensionError, sessionLimits, validSessionLimits } from './sustainedLimits';
import { errorText } from './api';
import { myReservoirApi } from './myReservoirApi';
import { embeddingConfigurationError, effectivePromptVersion, effectiveOutputTokens, effectiveRequestDeadline, isSustainedPromptVersion, validDifferenceControls, validFieldControls, validMemoryPolicy, validMemoryForm, validOpenTimeReadings, validMemoryRecentExclusion, validWritingLimits } from './myReservoirTypes';
import type { SessionFrame } from './freshTypes';
import type { MyReservoirApi, SustainedLimits, SustainedAction, SustainedActionReceipt, SustainedConfig, SustainedJournal, SustainedJournalPage, SustainedSummary, SustainedUpdate, SustainedBundleReport, SustainedRecoveryPage, SustainedRecoveryDetail } from './myReservoirTypes';

export interface MyReservoirState {
  summary: SustainedSummary | null; frame: SessionFrame | null; connected: boolean; busy: string | null;
  error: string; message: string; closeRequested: boolean;
  page: SustainedJournalPage | null; journal: SustainedJournal | null; journalRevision: string | null; journalPosition: number | null;
  readingPage: boolean; readingJournal: boolean; openingJournalFolder: boolean; journalError: string; followLatest: boolean; seenJournalCount: number;
  exported: SustainedBundleReport | null; exportRevision: string | null;
  recovery: SustainedRecoveryPage | null; recovered: SustainedRecoveryDetail | null; recoveryBusy: boolean; recoveryError: string; recoveryMessage: string;
}
const empty = (): MyReservoirState => ({ summary: null, frame: null, connected: false, busy: null, error: '', message: '', closeRequested: false, page: null, journal: null, journalRevision: null, journalPosition: null, readingPage: false, readingJournal: false, openingJournalFolder: false, journalError: '', followLatest: true, seenJournalCount: 0, exported: null, exportRevision: null, recovery: null, recovered: null, recoveryBusy: false, recoveryError: '', recoveryMessage: '' });
const ordinal = (value: string) => typeof value === 'string' && /^[0-9]{1,20}$/.test(value);
const snapshotOrdinal = (value: string) => typeof value === 'string' && /^[1-9][0-9]{0,19}$/.test(value) && BigInt(value) <= 18446744073709551615n;
const bounded = (value: number, maximum = 1_000_000) => Number.isSafeInteger(value) && value >= 0 && value <= maximum;
const finite = (values: number[] | null, size?: number) => Array.isArray(values) && (size === undefined || values.length === size) && values.every(Number.isFinite);
function check(update: SustainedUpdate) {
  const s = update.summary, f = update.frame;
  if (typeof update.closeRequested !== 'boolean' || !update.requestId) throw new Error('The session update has no valid request identity.');
  if (!snapshotOrdinal(update.snapshotSequence)) throw new Error('The session update has no canonical snapshot sequence.');
  if (!s) { if (f) throw new Error('A state frame has no owning session.'); return; }
  if (!s.config || !isSustainedPromptVersion(effectivePromptVersion(s.config))) throw new Error('The session has an unsupported journal prompt version.');
  if (!validAuthoredActionConfig(s.config) || !validActionSummary(s)) throw new Error('The session has invalid reservoir action settings or saved results.');
  if (!validWritingLimits(s.config)) throw new Error('The session has invalid retained writing limits.');
  if (checkInConfigurationError(s.config)) throw new Error('The session has invalid scheduled conversation settings.');
  if (s.checkIns) {
    const schedule = s.config.checkInSchedule, c = s.checkIns;
    const times = schedule ? checkInTimes(schedule) : [];
    if (!schedule || c.intervalSeconds !== schedule.intervalSeconds || c.endAfterSeconds !== schedule.endAfterSeconds || !bounded(c.settings.revision) || !validCheckInPrompt(c.settings.prompt) || typeof c.settings.includeTelemetry !== 'boolean' || typeof c.canEdit !== 'boolean' || typeof c.complete !== 'boolean' || !Array.isArray(c.slots) || c.slots.length !== times.length || c.slots.some((slot, index) => slot.ordinal !== index + 1 || slot.scheduledSeconds !== times[index] || !['pending', 'prepared', 'requesting', 'failed', 'saved', 'applied', 'skipped', 'missed', 'cancelled'].includes(slot.status))) throw new Error('The scheduled conversation progress does not match this session.');
  }
  if (!s.sessionId || !ordinal(s.generation) || !ordinal(s.revision) || !bounded(s.step) || !bounded(s.durableStep) || s.durableStep > s.step || !bounded(s.journalCount, 10000) || !bounded(s.turnCount, 10000) || s.journalCount > s.turnCount || !bounded(s.usedBytes, Number.MAX_SAFE_INTEGER) || ![s.simulatedTime, s.elapsedSeconds].every(value => Number.isFinite(value) && value >= 0) || !Array.isArray(s.diagnostics)) throw new Error('The sustained session update has invalid identity or bounded measurements.');
  const embedding = s.pendingEmbedding;
  if ((s.canRetryEmbedding !== undefined && typeof s.canRetryEmbedding !== 'boolean')
    || (embedding != null && (!bounded(embedding.attemptId, 10000) || embedding.attemptId === 0
      || !bounded(embedding.observedStep) || embedding.observedStep !== s.step
      || typeof embedding.responseText !== 'string' || embedding.responseText.length > 1048576
      || (embedding.reason !== null && typeof embedding.reason !== 'string')
      || !['prepared', 'requesting', 'blocked'].includes(embedding.state)
      || !!s.pendingLanguage || !!s.pendingSave || !!s.pendingApplication))
    || (s.canRetryEmbedding && (!embedding || embedding.state === 'requesting'))) throw new Error('The session has invalid retained encoding state.');
  if (s.effectiveLimits && (!validSessionLimits(s.effectiveLimits) || Object.entries(s.effectiveLimits).some(([key, value]) => value < s.config[key as keyof SustainedLimits]))) throw new Error('The session has invalid extended limits.');
  if (s.limitExtensionCount !== undefined && !bounded(s.limitExtensionCount)) throw new Error('The session has an invalid extension count.');
  if (s.customNote != null) {
    const n = s.customNote;
    if (!n.operationId || typeof n.prompt !== 'string' || !n.prompt.trim() || typeof n.includeContext !== 'boolean' || !['queued', 'writing', 'answered', 'failed'].includes(n.status)
      || (n.attemptId != null && !bounded(n.attemptId, 10000)) || (n.turnId != null && !bounded(n.turnId, 10000)) || (n.entryId != null && typeof n.entryId !== 'string')) {
      throw new Error('The session has invalid custom note status.');
    }
  }
  if (f && (f.step !== String(s.step) || !finite(f.state, s.config.reservoirNodes ?? 32) || !finite(f.input, 66) || !finite(f.noise, s.config.reservoirNodes ?? 32) || f.eigenvalues !== null && !finite(f.eigenvalues, 32) || f.fillPercent !== null && (!Number.isFinite(f.fillPercent) || f.fillPercent < 0 || f.fillPercent > 100) || f.time !== null && !Number.isFinite(f.time))) throw new Error('The current state does not match the session clock and exact vector sizes.');
}
function same(s: SustainedSummary | null, other: { sessionId: string; generation: string }) { return !!s && s.sessionId === other.sessionId && s.generation === other.generation; }
export function configurationAt(summary: SustainedSummary, observedStep: number): SustainedConfig {
  return summary.configurationHistory?.slice().reverse().find(h => h.step < observedStep)?.config ?? summary.originalConfig ?? summary.config;
}
function validRow(row: { entryId: string; turnId: number; attemptId: number; observedStep: number; firstAppliedStep: number | null; status: string; sha256: string; actionReceipt?: SustainedActionReceipt | null }, config: SustainedConfig) {
  return !!row.entryId && bounded(row.turnId, 10000) && bounded(row.attemptId, 10000) && bounded(row.observedStep) && (row.firstAppliedStep === null || bounded(row.firstAppliedStep) && row.firstAppliedStep > row.observedStep) && ['savedPendingApplication', 'applied', 'skipped'].includes(row.status) && /^[a-f0-9]{64}$/.test(row.sha256) && (row.status === 'applied') === (row.firstAppliedStep !== null)
    && (!row.actionReceipt || row.firstAppliedStep !== null && validActionReceipt(row.actionReceipt, row.firstAppliedStep, config) && row.actionReceipt.journalId === row.entryId && row.actionReceipt.appliedStep === row.firstAppliedStep && row.actionReceipt.attemptId === row.attemptId && row.actionReceipt.observedStep === row.observedStep);
}

/** The backend alone advances time. UI subscriptions and journal reading never start or pause it. */
export class MyReservoirController {
  private state = empty(); private listeners = new Set<() => void>();
  private serial = 0; private identityEpoch = 0; private channelEpoch = 0; private connectEpoch = 0; private pageEpoch = 0; private journalEpoch = 0;
  private recoveryEpoch = 0;
  // Process-local IPC order; never a persisted revision or numerical clock.
  private snapshotSequence = 0n;
  private active = false; private selectedId: string | null = null; private lastApplicationRead = '';
  private followRefreshNeeded = false;
  constructor(private api: MyReservoirApi = myReservoirApi) {}
  snapshot = () => this.state;
  subscribe = (listener: () => void) => { this.listeners.add(listener); return () => { this.listeners.delete(listener); }; };
  private set(patch: Partial<MyReservoirState>) { this.state = { ...this.state, ...patch }; this.listeners.forEach(fn => fn()); }
  private id() { return `personal-${++this.serial}`; }
  setActive(active: boolean) { const entered = active && !this.active; this.active = active; if (entered && this.state.summary?.journalCount && this.state.followLatest) void this.journals(0, true); }
  private accept(update: SustainedUpdate, replacement = false) {
    check(update); const summary = update.summary, sequence = BigInt(update.snapshotSequence);
    if (sequence <= this.snapshotSequence) return false;
    if (!summary) {
      if (this.state.summary) return false;
      this.snapshotSequence = sequence;
      this.set({ connected: true, closeRequested: update.closeRequested }); return true;
    }
    const existing = this.state.summary, matched = same(existing, summary);
    if (!replacement && !matched || matched && BigInt(summary.revision) < BigInt(existing!.revision)) return false;
    const revision = summary.configurationRevision ?? 0, previousRevision = existing?.configurationRevision ?? 0;
    if (matched && revision < previousRevision) return false;
    const configurationChanged = matched && revision > previousRevision;
    if (configurationChanged && (!summary.originalConfig || summary.configurationHistory?.length !== revision || summary.configurationHistory.some((h, i) => h.revision !== i + 1 || !bounded(h.step) || h.step > summary.step))) throw new Error('The configuration change lacks its recorded history.');
    if (matched && !configurationChanged && JSON.stringify(summary.config.sonar) !== JSON.stringify(existing!.config.sonar)) throw new Error('The session changed its saved response-scanning capability.');
    if (matched && !configurationChanged && !samePeerConfig(summary.config.peerReading, existing!.config.peerReading)) throw new Error('The session changed its saved peer-reading group.');
    if (matched && !configurationChanged && (summary.config.controlFeedback !== existing!.config.controlFeedback || summary.config.textAdmission !== existing!.config.textAdmission)) throw new Error('The session changed its saved text admission or control feedback policy.');
    if (matched && !configurationChanged && summary.config.actionMode !== existing!.config.actionMode) throw new Error('The session changed its reservoir action capability.');
    if (matched && !configurationChanged && effectivePromptVersion(summary.config) !== effectivePromptVersion(existing!.config)) throw new Error('The session changed its retained journal prompt version.');
    if (matched && !configurationChanged && (effectiveOutputTokens(summary.config) !== effectiveOutputTokens(existing!.config)
      || effectiveRequestDeadline(summary.config) !== effectiveRequestDeadline(existing!.config)
      || (summary.config.language.contextTokens ?? null) !== (existing!.config.language.contextTokens ?? null))) throw new Error('The session changed its retained writing limits.');
    if (matched && !configurationChanged && Object.entries(sessionLimits(summary)).some(([key, value]) => value < sessionLimits(existing!)[key as keyof SustainedLimits])) throw new Error('The session reduced a previously accepted run limit.');
    this.snapshotSequence = sequence;
    const changed = !matched || configurationChanged, grew = summary.journalCount > (existing?.journalCount ?? 0);
    if (changed) { this.identityEpoch++; this.pageEpoch++; this.journalEpoch++; this.selectedId = null; this.lastApplicationRead = ''; }
    // Numerical frames are immutable within an owning generation and step.
    // Watchdog/status updates must not re-upload unchanged GPU buffers. Null is
    // still authoritative (for example on recovery); it never revives old data.
    const priorFrame = this.state.frame;
    const frame = matched && update.frame && priorFrame?.step === update.frame.step ? priorFrame : update.frame;
    this.set({ summary, frame, connected: true, closeRequested: update.closeRequested,
      ...(changed ? { busy: null, page: null, journal: null, journalRevision: null, journalPosition: null, readingPage: false, readingJournal: false, openingJournalFolder: false, journalError: '', followLatest: true, seenJournalCount: 0, exported: null, exportRevision: null } : {}) });
    if (!this.active) return true;
    if ((changed || grew) && summary.journalCount && this.state.followLatest) {
      if (this.state.readingPage) this.followRefreshNeeded = true;
      else void this.journals(0, true);
    }
    const j = this.state.journal, refresh = j && j.status === 'savedPendingApplication' && summary.step > j.observedStep ? `${summary.sessionId}:${j.entryId}:${summary.step}` : '';
    if (refresh && refresh !== this.lastApplicationRead && !this.state.readingJournal) { this.lastApplicationRead = refresh; void this.readJournal(j!.entryId); }
    return true;
  }
  async connect() {
    const epoch = ++this.connectEpoch, channel = ++this.channelEpoch, identity = this.identityEpoch, requestId = this.id();
    let attached = false; const queued: SustainedUpdate[] = [];
    const receive = (update: SustainedUpdate) => { if (channel !== this.channelEpoch || update.requestId !== requestId) return; if (!attached) { queued.splice(0, queued.length, update); return; } try { this.accept(update); } catch (error) { this.set({ error: errorText(error) }); } };
    try {
      const result = await this.api.get(requestId, receive);
      if (epoch !== this.connectEpoch || channel !== this.channelEpoch || identity !== this.identityEpoch) return;
      if (result.requestId !== requestId) throw new Error('Session attachment did not match this request.');
      this.accept(result, true); attached = true;
      for (const update of queued) this.accept(update);
    } catch (error) { if (epoch === this.connectEpoch && channel === this.channelEpoch) this.set({ error: errorText(error) }); }
  }
  async create(config: SustainedConfig) {
    if (this.state.busy) return false;
    if (!isSustainedPromptVersion(effectivePromptVersion(config))) { this.set({ error: 'The selected journal prompt version is unsupported.' }); return false; }
    if (!validAuthoredActionConfig(config)) { this.set({ error: 'Reservoir actions need their matching writing invitation.' }); return false; }
    if (!validWritingLimits(config)) { this.set({ error: 'Review the writing limits before creating a session.' }); return false; }
    const embeddingError = embeddingConfigurationError(config);
    if (embeddingError) { this.set({ error: embeddingError }); return false; }
    if (!validFieldControls(config)) { this.set({ error: 'Review the sensory noise and feedback scale before creating a session.' }); return false; }
    if (!validDifferenceControls(config)) { this.set({ error: 'Review the difference-signal settings before creating a session.' }); return false; }
    if (!validMemoryPolicy(config)) { this.set({ error: 'Review the earlier-entry policy before creating a session.' }); return false; }
    if (!validMemoryRecentExclusion(config)) { this.set({ error: 'Review the recent-return window before creating a session.' }); return false; }
    if (!validMemoryForm(config)) { this.set({ error: 'Words can be left out of what returns at a share from 0.01 to 0.95, under an open-time note or the plain journal, and not with reservoir actions.' }); return false; }
    if (!validOpenTimeReadings(config)) { this.set({ error: 'The reservoir’s readings follow the note only under an open-time invitation.' }); return false; }
    const scheduleError = checkInConfigurationError(config);
    if (scheduleError) { this.set({ error: scheduleError }); return false; }
    const identity = this.identityEpoch, requestId = this.id(), prior = this.state.summary;
    this.set({ busy: 'create', error: '', message: '' }); let accepted = false;
    try {
      const result = await this.api.create(requestId, config);
      if (identity !== this.identityEpoch) return false;
      if (result.requestId !== requestId || !result.summary || same(prior, result.summary)) throw new Error('Creation did not return a new session identity.');
      if (!this.accept(result, true)) throw new Error('A newer session snapshot superseded this replacement.');
      this.channelEpoch++; accepted = true;
      this.set({ message: 'Your session is prepared locally. Start explicitly when ready.' }); return true;
    } catch (error) { if (identity === this.identityEpoch) this.set({ error: errorText(error) }); return false; }
    finally { this.set({ busy: null }); if (accepted) void this.connect(); }
  }
  async action(action: SustainedAction) {
    const summary = this.state.summary; if (!summary || this.state.busy) return false;
    const available = { start: summary.canStart, pause: summary.canPause, stop: summary.canStop, retrySave: summary.canRetrySave, retryProvider: summary.canRetryProvider, retryEmbedding: summary.canRetryEmbedding, skipFeedback: summary.canSkipFeedback };
    if (!available[action]) { this.set({ error: 'This action is not available at the current backend boundary.' }); return false; }
    const epoch = this.identityEpoch, requestId = this.id(); this.set({ busy: action, error: '', message: '' });
    try {
      const result = await this.api.action(action, requestId, summary.sessionId, summary.generation, summary.pendingApplication?.entryId ?? summary.pendingSave?.entryId ?? null, summary.pendingApplication?.attemptId ?? summary.pendingSave?.attemptId ?? summary.pendingLanguage?.attemptId ?? summary.pendingEmbedding?.attemptId ?? null);
      if (epoch !== this.identityEpoch) return false;
      if (result.requestId !== requestId || !result.summary || !same(summary, result.summary)) throw new Error('The action result did not match this session generation.');
      this.accept(result); return true;
    } catch (error) { if (epoch === this.identityEpoch) this.set({ error: errorText(error) }); return false; }
    finally { if (epoch === this.identityEpoch) this.set({ busy: null }); }
  }
  async sendNote(prompt: string, includeContext = true) {
    const summary = this.state.summary;
    if (!summary || this.state.busy) return false;
    if (!validCheckInPrompt(prompt)) { this.set({ error: 'Enter a note within the text limit before sending.' }); return false; }
    if (!this.api.sendNote) { this.set({ error: 'Note sending is unavailable in this environment.' }); return false; }
    const epoch = this.identityEpoch, requestId = this.id();
    this.set({ busy: 'sendNote', error: '', message: '', followLatest: true });
    try {
      const result = await this.api.sendNote(requestId, summary.sessionId, summary.generation, prompt, includeContext);
      if (epoch !== this.identityEpoch) return false;
      if (result.requestId !== requestId || !result.summary || !same(summary, result.summary)) throw new Error('The note update did not match this session generation.');
      this.accept(result);
      if (this.state.summary?.journalCount && !this.state.readingPage) void this.journals(0, true);
      return true;
    } catch (error) { if (epoch === this.identityEpoch) this.set({ error: errorText(error) }); return false; }
    finally { if (epoch === this.identityEpoch) this.set({ busy: null }); }
  }
  async cancelNote() {
    const summary = this.state.summary;
    if (!summary || this.state.busy || !this.api.cancelNote) return false;
    const epoch = this.identityEpoch, requestId = this.id();
    this.set({ busy: 'cancelNote', error: '', message: '' });
    try {
      const result = await this.api.cancelNote(requestId, summary.sessionId, summary.generation);
      if (epoch !== this.identityEpoch) return false;
      if (result.requestId !== requestId || !result.summary || !same(summary, result.summary)) throw new Error('The note cancellation did not match this session generation.');
      this.accept(result); return true;
    } catch (error) { if (epoch === this.identityEpoch) this.set({ error: errorText(error) }); return false; }
    finally { if (epoch === this.identityEpoch) this.set({ busy: null }); }
  }
  async extendLimits(limits: SustainedLimits, expectedRevision: string) {
    const summary = this.state.summary; if (!summary || this.state.busy) return false;
    if (!summary.canExtendLimits) { this.set({ error: 'Pause and resolve pending work before extending this session.' }); return false; }
    if (summary.revision !== expectedRevision) { this.set({ error: 'The session changed. Review its current limits before saving.' }); return false; }
    const invalid = extensionError(sessionLimits(summary), limits);
    if (invalid) { this.set({ error: invalid }); return false; }
    const epoch = this.identityEpoch, requestId = this.id(); this.set({ busy: 'extendLimits', error: '', message: '' });
    try {
      const result = await this.api.extendLimits(requestId, summary.sessionId, summary.generation, expectedRevision, limits);
      if (epoch !== this.identityEpoch) return false;
      if (result.requestId !== requestId || !result.summary || !same(summary, result.summary)) throw new Error('The extension result did not match this session generation.');
      this.accept(result);
      this.set({ message: this.state.summary?.canStart
        ? `Extended limits saved. Choose ${this.state.summary.step === 0 ? 'Start' : 'Resume'} when you are ready to continue.`
        : 'Extended limits saved. Another limit or pending boundary still holds this session; review it before continuing.' }); return true;
    } catch (error) { if (epoch === this.identityEpoch) this.set({ error: errorText(error) }); return false; }
    finally { if (epoch === this.identityEpoch) this.set({ busy: null }); }
  }
  async updateCheckInSettings(prompt: string, includeTelemetry: boolean, expectedRevision: string) {
    const summary = this.state.summary; if (!summary || this.state.busy) return false;
    if (!summary.checkIns?.canEdit) { this.set({ error: 'Pause and let any writing or save settle before editing future check-ins.' }); return false; }
    if (summary.revision !== expectedRevision) { this.set({ error: 'The session changed. Review the current check-in settings before saving.' }); return false; }
    if (!validCheckInPrompt(prompt) || typeof includeTelemetry !== 'boolean') { this.set({ error: 'Enter a nonempty conversational prompt within the text limit.' }); return false; }
    const epoch = this.identityEpoch, requestId = this.id(); this.set({ busy: 'updateCheckInSettings', error: '', message: '' });
    try {
      const result = await this.api.updateCheckInSettings(requestId, summary.sessionId, summary.generation, expectedRevision, prompt, includeTelemetry);
      if (epoch !== this.identityEpoch) return false;
      if (result.requestId !== requestId || !result.summary || !same(summary, result.summary)) throw new Error('The prompt update did not match this session generation.');
      this.accept(result);
      this.set({ message: 'Future check-in settings saved. Prepared check-ins and retries keep their original settings. Resume when ready.' }); return true;
    } catch (error) { if (epoch === this.identityEpoch) this.set({ error: errorText(error) }); return false; }
    finally { if (epoch === this.identityEpoch) this.set({ busy: null }); }
  }
  /** Read a fixed batch without changing the journal selection, worker, or numerical clock. */
  async loadCheckInAnswers(): Promise<SustainedJournal[]> {
    const summary = this.state.summary;
    if (!summary?.checkIns) return [];
    const epoch = this.identityEpoch, slots = summary.checkIns.slots.filter(slot => slot.entryId), answers: SustainedJournal[] = [];
    for (let offset = 0; offset < slots.length; offset += 4) {
      const chunk = await Promise.all(slots.slice(offset, offset + 4).map(async slot => {
        const requestId = this.id(), result = await this.api.journal(requestId, summary.sessionId, summary.generation, slot.entryId!);
        const j = result.journal, context = j.checkIn;
        if (epoch !== this.identityEpoch) throw new Error('The session changed while loading the reading. Open it again for the current session.');
        if (result.requestId !== requestId || !same(summary, result) || !ordinal(result.revision) || BigInt(result.revision) < BigInt(summary.revision) || j.entryId !== slot.entryId || !validRow(j, configurationAt(summary, j.observedStep)) || !validJournalAction(j, configurationAt(summary, j.observedStep)) || !isSustainedPromptVersion(j.promptVersion) || j.promptVersion !== effectivePromptVersion(configurationAt(summary, j.observedStep)) || j.saveReceipt.entryId !== j.entryId || j.saveReceipt.sha256 !== j.sha256 || !context || context.ordinal !== slot.ordinal || context.scheduledSeconds !== slot.scheduledSeconds || context.settingsRevision !== slot.settingsRevision || context.includeTelemetry !== slot.includeTelemetry || context.prompt !== slot.prompt) throw new Error('A check-in answer did not match its saved identity and context.');
        return j;
      }));
      answers.push(...chunk);
    }
    return answers;
  }
  async openJournalFolder() {
    const summary = this.state.summary;
    if (!summary || this.state.openingJournalFolder) return;
    const identity = this.identityEpoch;
    this.set({ openingJournalFolder: true, journalError: '' });
    try { await this.api.openJournalFolder(summary.sessionId, summary.generation); }
    catch (error) { if (identity === this.identityEpoch) this.set({ journalError: errorText(error) }); }
    finally { if (identity === this.identityEpoch) this.set({ openingJournalFolder: false }); }
  }
  async journals(offset = 0, follow = false) {
    const summary = this.state.summary; if (!summary || !bounded(offset, 10000)) return;
    if (!follow) this.pinJournal();
    const epoch = ++this.pageEpoch, identity = this.identityEpoch, requestId = this.id();
    let accepted = false; this.followRefreshNeeded = false;
    this.set({ readingPage: true, journalError: '' });
    try {
      const result = await this.api.journals(requestId, summary.sessionId, summary.generation, offset, 20);
      if (epoch !== this.pageEpoch || identity !== this.identityEpoch) return;
      if (result.requestId !== requestId || !same(summary, result) || !ordinal(result.revision) || result.offset !== offset || !bounded(result.total, 10000) || result.entries.length > 20 || new Set(result.entries.map(e => e.entryId)).size !== result.entries.length || result.entries.some(row => !validRow(row, configurationAt(summary, row.observedStep)))) throw new Error('Journal page did not match the selected session and bounded request.');
      this.set({ page: result }); accepted = true;
      if (follow && this.state.followLatest) {
        this.set({ seenJournalCount: result.total });
        const latest = result.entries[0]; if (latest && (this.state.journal?.entryId !== latest.entryId || this.state.journal.status !== latest.status)) void this.readJournal(latest.entryId);
      }
    } catch (error) { if (epoch === this.pageEpoch && identity === this.identityEpoch) this.set({ journalError: errorText(error) }); }
    finally { if (epoch === this.pageEpoch && identity === this.identityEpoch) { this.set({ readingPage: false }); const refresh = this.followRefreshNeeded; this.followRefreshNeeded = false; if (accepted && refresh && this.active && this.state.followLatest) void this.journals(0, true); } }
  }
  /**
   * `knownPosition` (0.55.1) is the entry's saved ordinal as a caller read it from a list
   * page, for an entry this reader's own page does not hold: the Progression opens any
   * entry of a long run, and without it the reader showed no position and its earlier and
   * later arrows stayed off. The reader's own page wins when it lists the entry, and the
   * history paging checks an ordinal against the saved identity before it moves by it.
   */
  selectJournal(entryId: string, knownPosition: number | null = null) { this.pageEpoch++; this.followRefreshNeeded = false; this.set({ followLatest: false, readingPage: false, seenJournalCount: this.state.summary?.journalCount ?? 0 }); return this.readJournal(entryId, undefined, knownPosition); }
  refreshJournals() {
    const page = this.state.page, anchor = page?.entries[0];
    if (!page || !anchor) return this.journals(0);
    const position = page.total - page.offset;
    return this.anchoredHistory(anchor, position, position, page);
  }
  pageJournals(direction: 'older' | 'newer') {
    const { page, summary } = this.state;
    if (!page || !summary || !page.entries.length || this.state.readingPage) return;
    const top = page.total - page.offset, total = Math.max(summary.journalCount, page.total);
    if (direction === 'older') {
      const last = page.entries.length - 1, position = top - last;
      if (position <= 1) return;
      // One visible boundary entry overlaps, so the new window has an exact
      // identity anchor even as newly saved journals shift newest-first offsets.
      return this.anchoredHistory(page.entries[last], position, position, page);
    }
    if (top >= total) return;
    return this.anchoredHistory(page.entries[0], top, Math.min(total, top + 19), page);
  }
  async adjacentJournal(direction: 'earlier' | 'later') {
    const { summary, page, journal, journalPosition, readingPage, readingJournal } = this.state;
    if (!summary || !page || !journal || readingPage || readingJournal) return;
    const index = page.entries.findIndex(entry => entry.entryId === journal.entryId);
    // The saved ordinal belongs to the selected identity, not the list window
    // or turn/attempt IDs (failed attempts can create gaps in those IDs).
    const position = journalPosition ?? (index >= 0 ? page.total - page.offset - index : null);
    if (position === null) { this.set({ journalError: 'Choose an entry on a history page to establish its reading position.' }); return; }
    const targetPosition = position + (direction === 'earlier' ? -1 : 1);
    const total = Math.max(summary.journalCount, page.total);
    if (targetPosition < 1 || targetPosition > total) return;
    const neighbor = index >= 0 ? page.entries[index + (direction === 'earlier' ? 1 : -1)] : undefined;
    if (neighbor) { await this.selectJournal(neighbor.entryId); return; }
    await this.anchoredHistory(journal, position, Math.min(total, position + 1), page, targetPosition);
  }
  private async anchoredHistory(anchor: { entryId: string; sha256: string }, position: number, top: number, prior: SustainedJournalPage, targetPosition?: number) {
    const summary = this.state.summary; if (!summary) return;
    this.pinJournal();
    const epoch = ++this.pageEpoch, identity = this.identityEpoch;
    let total = Math.max(summary.journalCount, prior.total);
    this.set({ readingPage: true, journalError: '' });
    try {
      for (let attempt = 0; attempt < 2; attempt++) {
        const offset = Math.max(0, total - top), requestId = this.id();
        const result = await this.api.journals(requestId, summary.sessionId, summary.generation, offset, 20);
        if (epoch !== this.pageEpoch || identity !== this.identityEpoch) return;
        if (result.requestId !== requestId || !same(summary, result) || !ordinal(result.revision) || BigInt(result.revision) < BigInt(prior.revision) || result.offset !== offset || !bounded(result.total, 10000) || result.total < prior.total || result.entries.length > 20 || result.offset + result.entries.length > result.total || new Set(result.entries.map(entry => entry.entryId)).size !== result.entries.length || result.entries.some(entry => !validRow(entry, configurationAt(summary, entry.observedStep)))) throw new Error('The history window did not match this session. Your page and selected journal are unchanged.');
        const index = result.entries.findIndex(entry => entry.entryId === anchor.entryId);
        if (index >= 0 && (result.entries[index].sha256 !== anchor.sha256 || result.total - result.offset - index !== position)) throw new Error('The history anchor did not match its saved identity and position. Your page and selected journal are unchanged.');
        if (result.total - result.offset !== top) {
          // At most one offset correction; a busy writer never causes an
          // unbounded page scan or silently changes the requested window.
          if (attempt === 0 && result.total > total) { total = result.total; continue; }
          throw new Error('New writing shifted the history window again. Your page and selected journal are unchanged; try again.');
        }
        const target = targetPosition === undefined ? undefined : result.entries[top - targetPosition];
        if (index < 0 || targetPosition !== undefined && !target) throw new Error('The history anchor or neighboring entry is unavailable. Your page and selected journal are unchanged; try again.');
        if (target) await this.readJournal(target.entryId, result);
        else this.set({ page: result });
        return;
      }
    } catch (error) {
      if (epoch === this.pageEpoch && identity === this.identityEpoch) this.set({ journalError: errorText(error) });
    } finally {
      if (epoch === this.pageEpoch && identity === this.identityEpoch) this.set({ readingPage: false });
    }
  }
  private async readJournal(entryId: string, acceptedPage?: SustainedJournalPage, knownPosition: number | null = null) {
    const summary = this.state.summary; if (!summary) return;
    const page = acceptedPage ?? this.state.page, index = page?.entries.findIndex(entry => entry.entryId === entryId) ?? -1;
    const row = page && index >= 0 ? page.entries[index] : null;
    const offered = knownPosition !== null && Number.isSafeInteger(knownPosition) && knownPosition >= 1 && knownPosition <= Math.max(summary.journalCount, page?.total ?? 0) ? knownPosition : null;
    const position = row && page ? page.total - page.offset - index : this.state.journal?.entryId === entryId ? this.state.journalPosition ?? offered : offered;
    const expectedHash = row?.sha256 ?? (this.state.journal?.entryId === entryId ? this.state.journal.sha256 : null);
    const epoch = ++this.journalEpoch, identity = this.identityEpoch, requestId = this.id(); this.selectedId = entryId;
    this.set({ readingJournal: true, journalError: '' });
    try {
      const result = await this.api.journal(requestId, summary.sessionId, summary.generation, entryId);
      if (epoch !== this.journalEpoch || identity !== this.identityEpoch || this.selectedId !== entryId) return;
      const j = result.journal;
      if (result.requestId !== requestId || !same(summary, result) || !ordinal(result.revision) || j.entryId !== entryId || !isSustainedPromptVersion(j.promptVersion) || j.promptVersion !== effectivePromptVersion(configurationAt(summary, j.observedStep)) || !validRow(j, configurationAt(summary, j.observedStep)) || !validJournalAction(j, configurationAt(summary, j.observedStep)) || !finite(j.encodedFeatures) || !finite(j.semanticVector) || j.saveReceipt.entryId !== entryId || j.saveReceipt.sha256 !== j.sha256 || expectedHash !== null && j.sha256 !== expectedHash) throw new Error('Journal detail did not match its identity and saved evidence.');
      this.set({ journal: j, journalRevision: result.revision, journalPosition: position, ...(acceptedPage ? { page: acceptedPage } : {}) });
    } catch (error) { if (epoch === this.journalEpoch && identity === this.identityEpoch) this.set({ journalError: errorText(error) }); }
    finally { if (epoch === this.journalEpoch && identity === this.identityEpoch) this.set({ readingJournal: false }); }
  }
  followLatest() { this.pinJournal(); this.set({ followLatest: true }); return this.journals(0, true); }
  pinJournal() {
    // Pin the visible entry, including while an automatic latest read is in
    // flight. This stops reading-follow behavior, never the numerical worker.
    this.pageEpoch++; this.journalEpoch++; this.followRefreshNeeded = false;
    this.selectedId = this.state.journal?.entryId ?? null;
    this.set({ followLatest: false, readingPage: false, readingJournal: false, seenJournalCount: this.state.summary?.journalCount ?? 0 });
  }
  refreshJournal() { if (this.state.journal) return this.readJournal(this.state.journal.entryId); }
  async export() {
    const s = this.state.summary; if (!s || this.state.busy) return;
    const epoch = this.identityEpoch, requestId = this.id(); this.set({ busy: 'export', error: '', message: '' });
    try {
      const result = await this.api.export(requestId, s.sessionId, s.generation, s.revision);
      if (epoch !== this.identityEpoch) return;
      if (result.requestId !== requestId || !same(s, result) || result.revision !== s.revision || result.bundle && !validReport(result.bundle, s.sessionId)) throw new Error('Export did not match the selected session snapshot.');
      this.set(result.bundle ? { exported: result.bundle, exportRevision: result.revision, message: 'Committed session exported into a new immutable bundle directory.' } : { message: 'Export cancelled. The session and selected journal remain available.' });
    } catch (error) { if (epoch === this.identityEpoch) this.set({ error: errorText(error) }); }
    finally { if (epoch === this.identityEpoch) this.set({ busy: null }); }
  }
  async recovery() {
    const epoch = ++this.recoveryEpoch, requestId = this.id(); this.set({ recoveryBusy: true, recoveryError: '', recoveryMessage: '' });
    try {
      const result = await this.api.recovery(requestId);
      if (epoch !== this.recoveryEpoch) return;
      if (result.requestId !== requestId || !Array.isArray(result.entries) || result.entries.length > 1000 || typeof result.complete !== 'boolean') throw new Error('Recovery catalog did not match the bounded request.');
      this.set({ recovery: result });
    } catch (error) { if (epoch === this.recoveryEpoch) this.set({ recoveryError: errorText(error) }); }
    finally { if (epoch === this.recoveryEpoch) this.set({ recoveryBusy: false }); }
  }
  async inspect(sessionId: string) {
    const epoch = ++this.recoveryEpoch, requestId = this.id(); this.set({ recoveryBusy: true, recoveryError: '', recoveryMessage: '' });
    try {
      const result = await this.api.inspect(requestId, sessionId);
      if (epoch !== this.recoveryEpoch) return;
      if (result.requestId !== requestId || result.manifest.sessionId !== sessionId || !ordinal(result.manifest.generation) || !ordinal(result.manifest.revision) || !validReport(result.report, sessionId) || result.manifest.checkpointSha256 !== result.report.checkpointSha256 || result.manifest.step !== result.report.step) throw new Error('Recovery inspection did not match the selected session and checkpoint.');
      this.set({ recovered: result });
    } catch (error) { if (epoch === this.recoveryEpoch) this.set({ recoveryError: errorText(error) }); }
    finally { if (epoch === this.recoveryEpoch) this.set({ recoveryBusy: false }); }
  }
  async restore() {
    const recovered = this.state.recovered; if (!recovered || this.state.busy || this.state.recoveryBusy) return;
    const m = recovered.manifest, epoch = ++this.recoveryEpoch, identity = this.identityEpoch, requestId = this.id(); let accepted = false;
    this.set({ busy: 'restore', recoveryBusy: true, recoveryError: '', recoveryMessage: '' });
    try {
      const result = await this.api.restore(requestId, m.sessionId, m.generation, m.revision);
      if (epoch !== this.recoveryEpoch || identity !== this.identityEpoch) return;
      if (result.requestId !== requestId || !result.summary || result.summary.sessionId !== m.sessionId || result.summary.generation === m.generation || ['running', 'awaitingLanguage', 'waitingForEmbedding', 'savingJournal'].includes(result.summary.phase)) throw new Error('Recovery did not restore this session into a new held generation.');
      if (effectivePromptVersion(result.summary.config) !== effectivePromptVersion(m.config)) throw new Error('Recovery changed the inspected journal prompt version.');
      if (!this.accept(result, true)) throw new Error('A newer session snapshot superseded this replacement.');
      this.channelEpoch++; accepted = true; this.set({ recoveryMessage: result.summary.checkIns?.complete ? 'Completed scheduled conversations restored for reading. No new writing was started.' : result.summary.pendingEmbedding ? 'Completed writing restored without starting execution. Review the retained response, then Retry encoding explicitly.' : 'Verified continuation restored without starting execution. Review its boundary, then Start explicitly.' });
    } catch (error) { if (epoch === this.recoveryEpoch) this.set({ recoveryError: errorText(error) }); }
    finally { if (epoch === this.recoveryEpoch) this.set({ busy: null, recoveryBusy: false }); if (accepted) void this.connect(); }
  }
  /**
   * 0.55.1: opens a saved run in one step. It inspects the run (which verifies its saved
   * history) and, only if that succeeded for this run, restores it held. The host verifies
   * the history again before restoring, and refuses while another session is not stopped.
   */
  async open(sessionId: string) {
    if (this.state.busy || this.state.recoveryBusy) return false;
    await this.inspect(sessionId);
    const recovered = this.state.recovered;
    if (this.state.recoveryError || !recovered || recovered.manifest.sessionId !== sessionId) return false;
    await this.restore();
    return !this.state.recoveryError && this.state.summary?.sessionId === sessionId;
  }
  async exportRecovery() {
    const recovered = this.state.recovered; if (!recovered || this.state.recoveryBusy || this.state.busy) return;
    const m = recovered.manifest, epoch = ++this.recoveryEpoch, requestId = this.id(); this.set({ recoveryBusy: true, recoveryError: '', recoveryMessage: '' });
    try {
      const result = await this.api.export(requestId, m.sessionId, m.generation, m.revision);
      if (epoch !== this.recoveryEpoch) return;
      if (result.requestId !== requestId || result.sessionId !== m.sessionId || result.generation !== m.generation || result.revision !== m.revision || result.bundle && (!validReport(result.bundle, m.sessionId) || result.bundle.manifestSha256 !== recovered.report.manifestSha256)) throw new Error('Recovery export did not match the inspected immutable snapshot.');
      this.set({ recoveryMessage: result.bundle ? `Committed history through step ${result.bundle.step} exported · manifest SHA-256 ${result.bundle.manifestSha256}. Unsaved work is not included.` : 'Recovery export cancelled. The inspected session remains selected.' });
    } catch (error) { if (epoch === this.recoveryEpoch) this.set({ recoveryError: errorText(error) }); }
    finally { if (epoch === this.recoveryEpoch) this.set({ recoveryBusy: false }); }
  }
  async listenClose() { const stop = await this.api.listenClose(() => { this.set({ closeRequested: true }); void this.connect(); }); await this.connect(); return stop; }
  async returnToApp() {
    try {
      await this.api.cancelClose(); this.set({ closeRequested: false, error: '' });
      // Replace the old channel and obtain a post-cancellation sequence so an
      // in-flight closeRequested snapshot cannot reopen the dismissed review.
      await this.connect();
    } catch (error) { this.set({ error: errorText(error) }); }
  }
  async finishClose(allowDiscard: boolean) {
    if (this.state.busy) return;
    this.set({ busy: 'close', error: '' });
    try { if (!await this.api.finishClose(allowDiscard)) this.set({ error: 'The backend still requires a persistence or close decision. Retained evidence remains available.' }); }
    catch (error) { this.set({ error: errorText(error) }); }
    finally { this.set({ busy: null }); }
  }
}
function validReport(report: SustainedBundleReport, sessionId: string) { return report.sessionId === sessionId && /^[a-f0-9]{64}$/.test(report.manifestSha256) && /^[a-f0-9]{64}$/.test(report.checkpointSha256) && bounded(report.step) && bounded(report.journalCount, 10000) && bounded(report.sizeBytes, Number.MAX_SAFE_INTEGER) && typeof report.verification === 'string'; }
export const myReservoirController = new MyReservoirController();
