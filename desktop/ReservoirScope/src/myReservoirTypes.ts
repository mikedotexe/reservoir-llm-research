import type {ExperimentRequest, ExperimentProbeRequest, ExperimentReceipt, ExperimentProbeReceipt} from './experiments';
import type { SonarQuestion } from './compactSonar';
import type { SonarConfig, SonarDirection, SonarSign, SonarScanRef, SonarProbe } from './sonar';
import type { LanguageConfiguration, SessionFrame } from './freshTypes';

export const EMPTY_OPENING = 'reservoir-journal-open-time-empty-v1';
export const ONE_INVITATION = 'reservoir-journal-open-time-yours-v1';
export const OPEN_PAGE = 'reservoir-journal-open-time-page-v1';
export const LEARNED_MEMORY = 'reservoir-journal-open-time-learned-v1';
export const RESERVOIR_LED = 'reservoir-journal-open-time-prime-v1';
export const ONE_INVITATION_LIMIT = 1024;
export const isLearnedPrompt = (version?: string) => version === LEARNED_MEMORY || version === RESERVOIR_LED;
export const isOpeningOnlyPrompt = (version?: string) => version === ONE_INVITATION || version === OPEN_PAGE || isLearnedPrompt(version);
export const isContinuousPrompt = (version?: string) => version === EMPTY_OPENING || isOpeningOnlyPrompt(version);
export const isMetalEndpoint = (url: string) => /^http:\/\/(localhost|127\.0\.0\.1|\[::1\]):11435\/?$/.test(url);
export type SustainedPromptVersion = typeof EMPTY_OPENING | typeof ONE_INVITATION | typeof OPEN_PAGE | typeof LEARNED_MEMORY | typeof RESERVOIR_LED | 'reservoir-journal-v1' | 'reservoir-journal-v2' | 'reservoir-journal-v3' | 'reservoir-journal-v4' | 'reservoir-journal-v5' | 'reservoir-journal-v6' | 'reservoir-journal-v7' | 'reservoir-journal-v8' | 'reservoir-journal-actions-v1' | 'reservoir-journal-actions-v2' | 'reservoir-journal-actions-v3'
  | 'reservoir-journal-inert-v1' | 'reservoir-journal-inert-no-memory-v1' | 'reservoir-journal-inert-plain-contract-v1' | 'reservoir-journal-inert-inviting-contract-v1'
  | 'reservoir-journal-inert-open-contract-v1' | 'reservoir-journal-inert-inviting-varied-contract-v1'
  | 'reservoir-journal-inert-effect-v1' | 'reservoir-journal-inert-plain-contract-effect-v1'
  | 'reservoir-journal-inert-no-tag-v1' | 'reservoir-journal-inert-plain-contract-no-tag-v1' | 'reservoir-journal-inert-plain-contract-scrambled-tag-v1'
  | 'reservoir-journal-inert-plain-contract-two-v1' | 'reservoir-journal-inert-plain-contract-two-no-tag-v1'
  | 'reservoir-journal-open-time-v1' | 'reservoir-journal-open-time-contract-v1' | 'reservoir-journal-open-time-away-v1'
  | 'reservoir-journal-open-time-agenda-v1' | 'reservoir-journal-open-time-away-contract-v1' | 'reservoir-journal-open-time-away-agenda-v1'
  | 'reservoir-journal-open-time-cancelled-v1' | 'reservoir-journal-open-time-cancelled-contract-v1' | 'reservoir-journal-open-time-cancelled-agenda-v1'
  | 'reservoir-journal-open-time-solo-v1' | 'reservoir-journal-open-time-solo-contract-v1' | 'reservoir-journal-open-time-solo-agenda-v1'
  | 'reservoir-journal-open-time-two-v1' | 'reservoir-journal-open-time-contract-two-v1' | 'reservoir-journal-open-time-away-two-v1'
  | 'reservoir-journal-open-time-agenda-two-v1' | 'reservoir-journal-open-time-away-contract-two-v1' | 'reservoir-journal-open-time-away-agenda-two-v1'
  | 'reservoir-journal-open-time-cancelled-two-v1' | 'reservoir-journal-open-time-cancelled-contract-two-v1' | 'reservoir-journal-open-time-cancelled-agenda-two-v1'
  | 'reservoir-journal-open-time-solo-two-v1' | 'reservoir-journal-open-time-solo-contract-two-v1' | 'reservoir-journal-open-time-solo-agenda-two-v1';
/** Open time (0.55.0 / 0.58.0 / 1.1.0): a short note, what returns under "Earlier you wrote:", and optional system framing (empty, standing contract, or `agenda: cancelled`). The `-two` versions put the reservoir's chosen older entry before the latest one. */
export const OPEN_TIME_PROMPT_VERSIONS: SustainedPromptVersion[] = [
  EMPTY_OPENING, ONE_INVITATION, OPEN_PAGE, LEARNED_MEMORY, RESERVOIR_LED,
  'reservoir-journal-open-time-v1', 'reservoir-journal-open-time-contract-v1', 'reservoir-journal-open-time-away-v1',
  'reservoir-journal-open-time-agenda-v1', 'reservoir-journal-open-time-away-contract-v1', 'reservoir-journal-open-time-away-agenda-v1',
  'reservoir-journal-open-time-cancelled-v1', 'reservoir-journal-open-time-cancelled-contract-v1', 'reservoir-journal-open-time-cancelled-agenda-v1',
  'reservoir-journal-open-time-solo-v1', 'reservoir-journal-open-time-solo-contract-v1', 'reservoir-journal-open-time-solo-agenda-v1',
  'reservoir-journal-open-time-two-v1', 'reservoir-journal-open-time-contract-two-v1', 'reservoir-journal-open-time-away-two-v1',
  'reservoir-journal-open-time-agenda-two-v1', 'reservoir-journal-open-time-away-contract-two-v1', 'reservoir-journal-open-time-away-agenda-two-v1',
  'reservoir-journal-open-time-cancelled-two-v1', 'reservoir-journal-open-time-cancelled-contract-two-v1', 'reservoir-journal-open-time-cancelled-agenda-two-v1',
  'reservoir-journal-open-time-solo-two-v1', 'reservoir-journal-open-time-solo-contract-two-v1', 'reservoir-journal-open-time-solo-agenda-two-v1',
];
export const isOpenTimePrompt = (version: unknown): boolean => (OPEN_TIME_PROMPT_VERSIONS as unknown[]).includes(version);
/** S-010 frame arms: lean per-turn input modeled on the beings' own, with or without the earlier entry or a standing contract. Research sessions; not offered as a fresh default. */
export const FRAME_ARM_PROMPT_VERSIONS: SustainedPromptVersion[] = ['reservoir-journal-inert-v1', 'reservoir-journal-inert-no-memory-v1', 'reservoir-journal-inert-plain-contract-v1', 'reservoir-journal-inert-inviting-contract-v1', 'reservoir-journal-inert-open-contract-v1', 'reservoir-journal-inert-inviting-varied-contract-v1', 'reservoir-journal-inert-effect-v1', 'reservoir-journal-inert-plain-contract-effect-v1', 'reservoir-journal-inert-no-tag-v1', 'reservoir-journal-inert-plain-contract-no-tag-v1', 'reservoir-journal-inert-plain-contract-scrambled-tag-v1', 'reservoir-journal-inert-plain-contract-two-v1', 'reservoir-journal-inert-plain-contract-two-no-tag-v1'];
export const isSustainedPromptVersion = (value: unknown): value is SustainedPromptVersion => value === 'reservoir-journal-v1' || value === 'reservoir-journal-v2' || value === 'reservoir-journal-v3' || value === 'reservoir-journal-v4' || value === 'reservoir-journal-v5' || value === 'reservoir-journal-v6' || value === 'reservoir-journal-v7' || value === 'reservoir-journal-v8' || value === 'reservoir-journal-actions-v1' || value === 'reservoir-journal-actions-v2' || value === 'reservoir-journal-actions-v3' || (FRAME_ARM_PROMPT_VERSIONS as unknown[]).includes(value) || isOpenTimePrompt(value);
export const effectivePromptVersion = (config: SustainedConfig): SustainedPromptVersion => config.promptVersion === undefined ? 'reservoir-journal-v1' : config.promptVersion;
export const effectiveOutputTokens = (config: SustainedConfig): number => config.outputTokens === undefined ? 256 : config.outputTokens;
export const effectiveRequestDeadline = (config: SustainedConfig): number => config.requestDeadlineSeconds === undefined ? 60 : config.requestDeadlineSeconds;
/** Fresh Ollama sessions sample at 0.7; omitted historical values keep greedy decoding. */
export const DEFAULT_WRITING_TEMPERATURE = 0.7;
export const effectiveTemperature = (config: SustainedConfig): number => config.language?.temperature == null ? 0 : config.language.temperature;
/** Omitted historical values keep mechanism v1: no field noise and feedback ×1. */
export const effectiveSensoryNoise = (config: SustainedConfig): number => config.sensoryNoiseAmplitude === undefined ? 0 : config.sensoryNoiseAmplitude;
export const effectiveFeedbackScale = (config: SustainedConfig): number => config.feedbackScale === undefined ? 1 : config.feedbackScale;
/** Difference-signal channel (0.35.0): omitted values are the as-built defaults (gain 0 keeps the earlier mechanism exactly). */
export const effectiveDifferenceGain = (config: SustainedConfig): number => config.differenceGain === undefined ? 0 : config.differenceGain;
export const effectiveDifferenceTau = (config: SustainedConfig): number => config.differenceTau === undefined ? 3 : config.differenceTau;
export const effectiveDifferenceDeadBand = (config: SustainedConfig): number => config.differenceDeadBand === undefined ? 0.02 : config.differenceDeadBand;
export const effectiveDifferenceClip = (config: SustainedConfig): number => config.differenceClip === undefined ? 0.2 : config.differenceClip;
export const effectiveDifferenceWatchdog = (config: SustainedConfig): boolean => config.differenceWatchdog === undefined ? true : config.differenceWatchdog;
export const effectiveDifferenceWatchdogFillStd = (config: SustainedConfig): number => config.differenceWatchdogFillStd === undefined ? 10 : config.differenceWatchdogFillStd;
/** Watchdog warm-up (0.36.0): steps before the fill ring counts; omitted is 0, as built. */
export const effectiveDifferenceWatchdogWarmup = (config: SustainedConfig): number => config.differenceWatchdogWarmup === undefined ? 0 : config.differenceWatchdogWarmup;
export const validDifferenceControls = (config: SustainedConfig): boolean => {
  const gain = effectiveDifferenceGain(config), tau = effectiveDifferenceTau(config), band = effectiveDifferenceDeadBand(config), clip = effectiveDifferenceClip(config), std = effectiveDifferenceWatchdogFillStd(config), warmup = effectiveDifferenceWatchdogWarmup(config);
  return Number.isFinite(gain) && gain >= -1 && gain <= 1 && Number.isFinite(tau) && tau >= 0 && tau <= 1000 && Number.isFinite(band) && band >= 0 && band <= 1 && Number.isFinite(clip) && clip > 0 && clip <= 5 && Number.isFinite(std) && std >= 0 && std <= 100 && Number.isInteger(warmup) && warmup >= 0 && warmup <= 10000000;
};
/** Which earlier entry a turn returns (0.36.0): omitted keeps the latest applied entry, as built. */
export type SustainedMemoryPolicy = 'latest' | 'state-aligned' | 'random' | 'state-residual' | 'random-older';
export const MEMORY_POLICIES: SustainedMemoryPolicy[] = ['latest', 'state-aligned', 'random', 'state-residual', 'random-older'];
export const effectiveMemoryPolicy = (config: SustainedConfig): SustainedMemoryPolicy => config.memoryPolicy === undefined ? 'latest' : config.memoryPolicy;
/** The two policies that choose among the entries older than the latest (0.37.0); the recent-return window and the two-entry prompt version apply to these only. */
export const choosesOlder = (config: SustainedConfig): boolean => effectiveMemoryPolicy(config) === 'state-residual' || effectiveMemoryPolicy(config) === 'random-older';
/** The prompt versions whose slot carries two entries, the chosen older one and the latest (0.38.0; without a context line, 0.39.0); they need an older-entry policy. */
export const returnsTwoEntries = (version: SustainedPromptVersion): boolean => version === 'reservoir-journal-inert-plain-contract-two-v1' || version === 'reservoir-journal-inert-plain-contract-two-no-tag-v1'
  || (isOpenTimePrompt(version) && version.endsWith('-two-v1'));
export const validMemoryPolicy = (config: SustainedConfig): boolean => (config.memoryPolicy === undefined || (MEMORY_POLICIES as unknown[]).includes(config.memoryPolicy))
  && (!returnsTwoEntries(effectivePromptVersion(config)) || choosesOlder(config));
/** Recent-return window (0.38.0): turns during which a returned entry stays out of the older-entry policies' candidates; omitted is 0, as built. */
export const effectiveMemoryRecentExclusion = (config: SustainedConfig): number => config.memoryRecentExclusion === undefined ? 0 : config.memoryRecentExclusion;
export const validMemoryRecentExclusion = (config: SustainedConfig): boolean => {
  const k = effectiveMemoryRecentExclusion(config);
  return Number.isInteger(k) && k >= 0 && k <= 256 && (k === 0 || choosesOlder(config));
};
/** How a returned entry is shown (0.55.0): whole (omitted, as built), or with a share of its words left out on every turn after `afterTurns`; `gaps` puts ___ where each stood. Only under the invitations `takesLossyMemory` names. */
export interface SustainedMemoryForm { kind: 'whole' | 'drop' | 'gaps' | 'none' | 'shards'; share?: number; afterTurns?: number }
/**
 * The invitations under which words may be left out of what returns (0.57.0; until then the
 * open-time notes alone): the open-time notes, and the short per-turn inputs that return an
 * entry. The headed readout forms tell the writer that its entry returns in full, so words
 * are not left out under them. Mirrors the engine's `takes_lossy_memory`; Rust decides.
 */
export const takesLossyMemory = (version: SustainedPromptVersion): boolean => isOpenTimePrompt(version)
  || ((FRAME_ARM_PROMPT_VERSIONS as unknown[]).includes(version) && version !== 'reservoir-journal-inert-no-memory-v1');
/** Whether an open-time turn also carries the reservoir's readings after its note (0.57.0). */
export const sendsOpenTimeReadings = (config: SustainedConfig): boolean => config.openTimeReadings === 'after-note-v1';
export const validOpenTimeReadings = (config: SustainedConfig): boolean => config.openTimeReadings === undefined
  || (config.openTimeReadings === 'after-note-v1' && !isContinuousPrompt(effectivePromptVersion(config)) && isOpenTimePrompt(effectivePromptVersion(config)));

/** Six oscillating reservoirs blending older entries beneath the words (0.58.0, B2/B5); omitted when off. */
export interface BeneathConfig {
  coupling: 'isolated' | 'coupled';
  replicate: number;
  stepsPerTurn: number;
  burninSteps: number;
  beamStrength: number;
  maxStrength: number;
  tail: number;
  rippleScale: number;
  fillFloorPct: number;
  fillCeilPct: number;
  apertureExponent: number;
  horizons: [number, number, number, number, number, number];
}
export type BeneathSource = { kind: 'own' } | { kind: 'session'; sessionId: string } | { kind: 'none' };
export interface BeneathSetting {
  reservoirs: BeneathConfig;
  source: BeneathSource;
  pushLayer: number;
  readLayer: number;
}
export interface BeneathBraggSummary {
  active: boolean;
  top_turn: number | null;
  gap_turns?: number | null;
  resonance: number;
  share?: number;
  crystal_fidelity?: number | null;
}
export interface BeneathWorldPlacedCell {
  coords: [number, number, number] | number[];
  material: 'glass' | 'baffle' | string;
  turn?: number;
}
export interface BeneathWorldBond {
  a: number;
  b: number;
  strength: number;
}
export interface BeneathWorldActionReceipt {
  turn?: number;
  kind: string;
  raw?: string | null;
  valid?: boolean;
  summary?: string;
  body?: number;
  impulse?: number;
  regime?: string;
  matched_turn?: number | null;
}
export interface BeneathRestReceipt {
  rested: boolean;
  rest_ticks: number;
  crest_shift_deg?: number;
  wake_reason?: string;
  woke_seat?: number | null;
  woke_memory_turn?: number | null;
  wake_resonance?: number;
}
export interface BeneathReconsolidationReceipt {
  reconsolidated: boolean;
  breath: number;
  weight_before?: number;
  weight_after?: number;
  boost_factor?: number;
  trigger?: string;
  resonance?: number;
}
export interface BeneathGeometrySummary {
  engine?: 'six' | 'cube3d' | 'torus3d' | 'chronotope3d';
  crystal_voxels?: number;
  spin_order?: number | string;
  crystal_episodes?: number;
  daemon_50hz?: boolean;
  wall_ticks?: number;
  proper_time_sec?: number;
  metabolic_tau_sec?: number;
  tempo_multiplier?: number;
  silence_sec?: number;
  hyperbolic_wave_energy?: number;
  hyperbolic_echo_amp?: number;
  last_novelty_flash?: number;
  last_kerr_gate?: number;
  h1_neocortex_norm?: number;
  h6_hippocampus_norm?: number;
  kerr_landmarks_count?: number;
  soc_beta_mean?: number;
  soc_j_eff?: number;
  avalanche_count?: number;
  last_avalanche_size?: number;
  avalanche_powerlaw_tau?: number;
  sleep_consolidations?: number;
  orbital_L_retention?: number;
  orbital_revolutions?: number[];
  last_parallax_rad?: number;
  beacon_positions?: number[][];
  crystallized_landmark?: string | null;
  planet_drift_step?: number;
  planet_weight_shift?: number;
  planet_weight_shift_total?: number;
  planet_min_dist?: number;
  planet_mean_dist?: number;
  planet_closest_pair?: string;
  planet_positions?: number[][];
  planet_velocities?: number[][];
  placed_cells?: BeneathWorldPlacedCell[];
  bonds?: BeneathWorldBond[];
  ambient_room_noise?: number;
  ambient_field_rms?: number;
  ambient_gain_level?: number;
  ambient_gain?: number;
  last_action?: BeneathWorldActionReceipt | null;
  kuramoto_r?: number | null;
  winding_w?: number;
  j_theta?: number;
  crest_angle_deg?: number;
  open_seats?: number;
  shielded_dark_seats?: number;
  vessel_diversity?: number;
  continuous_kv_tokens?: number;
  custom_note_injected?: string | null;
  inline_gestures?: string[];
  last_rest?: BeneathRestReceipt | null;
  last_reconsolidation?: BeneathReconsolidationReceipt | null;
}
export type BeneathIntervention = 'layers' | 'output' | 'none';
export interface BeneathMemorySummary {
  gap_ticks?: number;
  prefix_tokens?: number;
  context_limit?: number;
  rolls?: number;
  kv_requests?: number;
  kv_misses?: number;
  kv_restored?: number;
  transition_writes?: number;
  read_steps?: number;
  leader_changes?: number;
  draw_checks?: number;
  draw_changes?: number;
  peak_shift_ppm?: number;
  model_only_start?: boolean;
  one_invitation?: number;
  open_page?: number;
  learned_memory?: number;
  prime_mover?: number;
  /** 0 quiet, 1 opening, 2 reservoir, 3 continuation, 4 operator note. */
  prime_event?: number;
  prime_ticks?: number;
  prime_peak?: number;
  prime_pages?: number;
  prime_draw_checks?: number;
  prime_draw_changes?: number;
  /** Older pages and associations available before this segment was sampled. */
  learned_pages?: number;
  learned_examples?: number;
  learned_steps?: number;
  learned_draw_checks?: number;
  learned_draw_changes?: number;
  /** Up to eight one-based sampled token positions in this segment. */
  learned_changed_positions?: number[];
  gestures_enabled?: boolean;
  enabled?: boolean;
  spatial?: number;
  landmarks?: number;
  habit_before?: number;
  habit_after?: number;
  habit_restored?: number;
  before?: number;
  after?: number;
  queries?: number;
  boosts?: number;
  sampled_matches?: number;
  attempts?: number;
  boundary?: string;
  stop_mask_steps?: number;
  bracket_mask_steps?: number;
  stop_penalty_steps?: number;
}
export interface BeneathTurnSummary {
  memory?: BeneathMemorySummary;
  /** Writer-local turn. Source and Bragg references also use this numbering. */
  turn: number;
  served_name?: string;
  reply_sha256?: string;
  /** Request seed reduced modulo 2^31 by the local writer. */
  seed?: number;
  recorded_at_ms?: number;
  /** Path used during generation. Peak layer coefficients are separate from the legacy strength. */
  intervention?: BeneathIntervention;
  layer_strength?: number;
  read_amplitude?: number;
  applied: boolean;
  engine?: 'six' | 'cube3d' | 'torus3d' | 'chronotope3d';
  world_actions?: boolean;
  strength: number;
  amplitude?: number;
  sources?: Record<string, number>;
  fills_at_compose?: number[];
  closeness_to_older?: number | null;
  closest_older_turn?: number | null;
  hesitation_mean?: number | null;
  surprise_mean?: number | null;
  bragg?: BeneathBraggSummary | null;
  geometry?: BeneathGeometrySummary | null;
  action?: BeneathWorldActionReceipt | null;
}
export interface BeneathWriterStatus {
  model_only_flow?: number;
  model_only_start?: boolean;
  one_invitation?: number;
  open_page?: number;
  learned_memory?: number;
  prime_mover?: number;
  session: string | null;
  served_name?: string;
  /** Configured path. Individual turns may run without any intervention. */
  intervention?: BeneathIntervention;
  engine?: 'six' | 'cube3d' | 'torus3d' | 'chronotope3d';
  world_actions?: boolean;
  push_layer?: number;
  read_layer?: number;
  writing_turn?: number | null;
  turns?: number;
  strengths?: number[];
  fills_last_turn_every_fifth?: number[][] | null;
  source?: 'own' | 'none';
  coupling?: 'coupled' | 'isolated';
  max_strength?: number;
  latest_sources?: Record<string, number>;
  latest_bragg?: BeneathBraggSummary | null;
  latest_geometry?: BeneathGeometrySummary | null;
  per_turn?: BeneathTurnSummary[];
}
export const validBeneath = (config: SustainedConfig): boolean => config.beneath === undefined
  || (isOpenTimePrompt(effectivePromptVersion(config)) && !config.actionMode && !config.openTimeReadings
    && Number.isInteger(config.beneath.pushLayer) && Number.isInteger(config.beneath.readLayer)
    && config.beneath.pushLayer >= 1 && config.beneath.pushLayer < config.beneath.readLayer && config.beneath.readLayer <= 128);
export const effectiveMemoryForm = (config: SustainedConfig): SustainedMemoryForm => config.memoryForm === undefined ? { kind: 'whole' } : config.memoryForm;
/** Mirrors the engine's rule for immediate form feedback; Rust remains authoritative. */
export const validMemoryForm = (config: SustainedConfig): boolean => {
  const form = effectiveMemoryForm(config), share = form.share ?? 0, after = form.afterTurns ?? 0;
  if (isContinuousPrompt(effectivePromptVersion(config))) return form.kind === 'none' && share === 0 && after === 0 && !config.actionMode;
  if (form.kind === 'whole') return share === 0 && after === 0;
  if (form.kind === 'none') {
    return share === 0 && Number.isInteger(after) && after >= 0 && after <= 100000
      && takesLossyMemory(effectivePromptVersion(config)) && !config.actionMode;
  }
  return (form.kind === 'drop' || form.kind === 'gaps' || form.kind === 'shards') && Number.isFinite(share) && share >= .01 && share <= .95
    && Number.isInteger(after) && after >= 0 && after <= 100000 && takesLossyMemory(effectivePromptVersion(config)) && !config.actionMode;
};
export function validFieldControls(config: SustainedConfig): boolean {
  const noise = effectiveSensoryNoise(config), scale = effectiveFeedbackScale(config);
  const model = config.embeddingModel;
  const seed = config.embeddingProjectionSeed;
  return (config.textAdmission === undefined || config.textAdmission === 'utf8-v1' && !!model)
    && Number.isFinite(noise) && noise >= 0 && noise <= 1 && Number.isFinite(scale) && scale >= 0 && scale <= 2
    && (model == null || model.trim().length > 0 && model === model.trim() && model.length <= 256)
    && (seed == null || seed === '' || /^(0|[1-9][0-9]*)$/.test(seed));
}
export const embeddingConfigurationError = (config: SustainedConfig): string | null => config.embeddingModel != null && config.language.backend !== 'ollama'
  ? 'Embedding text reduction requires My local Ollama model. Choose local model writing or Surface statistics.' : null;
export function validWritingLimits(config: SustainedConfig): boolean {
  const output = effectiveOutputTokens(config), deadline = effectiveRequestDeadline(config);
  const context = config.language?.contextTokens, temperature = config.language?.temperature;
  const openingOnly = isOpeningOnlyPrompt(effectivePromptVersion(config));
  return Number.isInteger(output) && output >= 256 && output <= (openingOnly ? ONE_INVITATION_LIMIT : 2048)
    && (!openingOnly || (!config.checkInSchedule && !config.language.thinking && config.language.backend === 'ollama' && isMetalEndpoint(config.language.endpoint ?? '')))
    && Number.isInteger(deadline) && deadline >= 60 && deadline <= 600
    && (context == null || Number.isInteger(context) && context >= 512 && context <= 32768 && context > output)
    && (temperature == null || Number.isFinite(temperature) && temperature >= 0 && temperature <= 2);
}

export interface SustainedCheckInSchedule {
  intervalSeconds: number; endAfterSeconds: number; prompt: string; includeTelemetry: boolean;
}
export interface SustainedCheckInSettings { revision: number; prompt: string; includeTelemetry: boolean }
export interface SustainedCheckInEvidence {
  operatorId?: string;
  ordinal: number; scheduledSeconds: number; admittedElapsedMillis: number;
  settingsRevision: number; prompt: string; includeTelemetry: boolean;
}
export interface SustainedCheckInSlot {
  ordinal: number; scheduledSeconds: number; status: string;
  admittedElapsedMillis?: number | null; entryId?: string | null; attemptId?: number | null;
  settingsRevision?: number | null; prompt?: string | null; includeTelemetry?: boolean | null;
}
export interface SustainedCheckIns {
  intervalSeconds: number; endAfterSeconds: number; settings: SustainedCheckInSettings;
  canEdit: boolean; complete: boolean; slots: SustainedCheckInSlot[];
  settingsHistory?: (SustainedCheckInSettings & { elapsedMillis?: number })[];
}
export interface SustainedActionControls { leak: number; recurrentGain: number; feedbackScale: number }
export type SustainedAuthoredRequest = {kind:'experiment';experiment:ExperimentRequest} | {kind:'probeExperiment';probe:ExperimentProbeRequest} | { kind: 'none' } | { kind: 'pulse'; direction: 'uniform' | 'alternating' | 'axis0' | 'axis1'; strength: number }
  | { kind: 'tune'; parameter: keyof SustainedActionControls; value: number } | { kind: 'release' } | { kind: 'probe'; vector: number[] } | { kind: 'readPeers' } | { kind: 'scan' } | {kind:'scanQuestion';question:SonarQuestion} | { kind: 'probeScan'; direction: SonarDirection; sign: SonarSign };
export interface SustainedReservoirInput { disposition: 'send' | 'withhold' | 'rejected'; rawDirective: string | null; rejection: string | null }
export type SustainedInquirySource = 'journal' | 'dynamics' | 'both';
export type SustainedInquiryRequest = { kind: 'open'; source: SustainedInquirySource; question: string } | { kind: 'continue' } | { kind: 'close' };
export interface SustainedInquiryDecision { rawDirective: string | null; request: SustainedInquiryRequest | null; rejection: string | null }
export interface SustainedInquiryReceipt {
  journalId: string; appliedStep: number; status: 'opened' | 'replaced' | 'continued' | 'closed' | 'rejected';
  inquiryId: string | null; previousInquiryId: string | null; rejection: string | null; decision: SustainedInquiryDecision;
}
export interface SustainedInquiryJournal {
  journalId: string; observedStep: number; appliedStep: number; bodySha256: string; bodyBytes: number; excerpt: string; excerptTruncated: boolean; checkIn: boolean;
}
export interface SustainedInquiryObservation { step: number; rms: number; sensoryFill: number; state: number[] }
export interface SustainedInquiry {
  id: string; question: string; source: SustainedInquirySource; openedJournalId: string; openedObservedStep: number; openedAppliedStep: number;
  lastContinuedStep: number; continuationCount: number; baseline: SustainedInquiryObservation; openingControls: SustainedActionControls; history: SustainedInquiryJournal[];
}
export interface SustainedContinuityState {
  meaningfulReceipts: SustainedActionReceipt[];
  inputTransitions: { journalId: string; appliedStep: number; disposition: SustainedReservoirInput['disposition'] }[];
  journalWindow: SustainedInquiryJournal[]; activeInquiry: SustainedInquiry | null; latestInquiryReceipt: SustainedInquiryReceipt | null;
}
export interface SustainedControlDiagnostic { candidateCount: number; candidate: { line: number; excerpt: string; truncated: boolean } | null; explanation: string }
export interface SustainedControlDiagnostics { next: SustainedControlDiagnostic; reservoirInput: SustainedControlDiagnostic; inquiry: SustainedControlDiagnostic }
export interface SustainedActionDecision { body: string; rawTail: string | null; request: SustainedAuthoredRequest | null; rejection: string | null; reservoirInput?: SustainedReservoirInput; inquiry?: SustainedInquiryDecision; diagnostics?: SustainedControlDiagnostics }
export interface SustainedPeerConfig { version: 'latest-applied-v1'; group: string; participant: string; peers: string[] }
export interface SustainedPeerEntry {
  sessionId: string; journalId: string; configuredModel: string | null; providerModel: string | null;
  observedStep: number; appliedStep: number; checkIn: boolean; manifestSha256: string; checkpointSha256: string;
  journalObjectSha256: string; rawReplySha256: string; bodySha256: string; bodyBytes: number;
  excerpt: string; excerptSha256: string; truncated: boolean;
}
export interface SustainedPeerRead { journalId: string; appliedStep: number; snapshot: {
  attemptId: number; observedStep: number; capturedAtMs: string;
  peers: { participant: string; entry: SustainedPeerEntry | null; unavailable: string | null }[];
} }
export interface SustainedActionReceipt {
  experiment?: ExperimentReceipt; experimentProbe?: ExperimentProbeReceipt;
  sonarQuestion?: SonarScanRef;
  sonarScan?: SonarScanRef;
  sonarProbe?: SonarProbe;
  peerRead?: SustainedPeerRead;
  diagnostics?: SustainedControlDiagnostics;
  journalId: string; attemptId: number; observedStep: number; appliedStep: number;
  status: 'applied' | 'unchanged' | 'rejected'; request: SustainedAuthoredRequest | null; rawTail: string | null; rejection: string | null;
  reservoirInput?: SustainedReservoirInput;
  inquiry?: SustainedInquiryReceipt;
  probe?: { requestedVector: number[]; appliedVector: number[]; stateDeltaVector: number[] };
  controlsBefore: SustainedActionControls; controlsAfter: SustainedActionControls;
  stateDeltaL2: number; stateDeltaMaxAbs: number; clippedCoordinates: number;
}
export interface SustainedActionState {
  controls: SustainedActionControls; latestReceipt: SustainedActionReceipt | null; recentReceipts: SustainedActionReceipt[];
  decisionCount: number; appliedCount: number; rejectedCount: number;
  continuity?: SustainedContinuityState;
}
export interface SustainedActions {
  peerRead?: SustainedPeerRead;
  state: SustainedActionState; durableStep: number;
  pending?: { attemptId: number; entryId: string; observedStep: number; intendedStep?: number | null; phase: 'saving' | 'prepared'; durablePrepared: boolean; decision: Pick<SustainedActionDecision, 'request' | 'rejection' | 'reservoirInput' | 'inquiry' | 'diagnostics'> } | null;
}
export interface SustainedConfig {
  reservoirNodes?: number; recurrentGain?: number;
  sonar?: SonarConfig;
  peerReading?: SustainedPeerConfig;
  /** Omission retains the historical policies; explicit choices are immutable per session. */
  textAdmission?: 'utf8-v1';
  controlFeedback?: 'diagnostic-v1';
  checkInSchedule?: SustainedCheckInSchedule;
  /** Explicit new-session capability. Omitted historical sessions never execute authored actions. */
  actionMode?: 'authored-v1' | 'authored-v2' | 'authored-v3';
  /** Omitted historical configuration retains v1; only fresh defaults select v8. */
  promptVersion?: SustainedPromptVersion;
  /** Omitted historical budgets retain 256 tokens / 60 seconds. */
  outputTokens?: number; requestDeadlineSeconds?: number;
  seed: string; turnEvery: number; maximumSteps: number; maximumTurns: number; maximumDurationSeconds: number;
  storageBudgetBytes: number; paceMs: number; leak: number; noiseAmplitude: number; initialRetention: number;
  regulationEnabled: boolean; language: LanguageConfiguration;
  /** Omitted historical configuration keeps mechanism v1; fresh defaults select field noise 0.5 and feedback ×0.4. */
  sensoryNoiseAmplitude?: number; feedbackScale?: number;
  differenceGain?: number; differenceTau?: number; differenceDeadBand?: number; differenceClip?: number; differenceWatchdog?: boolean; differenceWatchdogFillStd?: number;
  /** 0.36.0: watchdog warm-up steps (omitted is 0) and the earlier-entry policy (omitted is latest). */
  differenceWatchdogWarmup?: number; memoryPolicy?: SustainedMemoryPolicy;
  /** 0.38.0: recent-return window in turns (omitted is 0, as built); only with the state-residual or random-older policy. */
  memoryRecentExclusion?: number;
  /** 0.55.0: words left out of what returns (omitted is whole, as built); 0.57.0: under any invitation `takesLossyMemory` names. */
  memoryForm?: SustainedMemoryForm;
  /** 0.57.0: after an open-time note and a line of three hyphens, the reservoir's readings (omitted is none, as built); only with the open-time prompt versions. */
  openTimeReadings?: 'after-note-v1';
  /** 0.58.0: six oscillating reservoirs blending older entries beneath the words (omitted is off, as built); only with the open-time prompt versions. */
  beneath?: BeneathSetting;
  /** Text reduction (S-010 Part B): an embedding model name selects the embedding codec; omitted keeps the surface codec. */
  embeddingModel?: string | null; embeddingProjectionSeed?: string | null;
}
export const DEFAULT_EMBEDDING_MODEL = 'nomic-embed-text';
export const effectiveCodec = (config: SustainedConfig): 'surface' | 'embedding' => config.embeddingModel ? 'embedding' : 'surface';
export const DEFAULT_SUSTAINED_CONFIG: SustainedConfig = {
  promptVersion: 'reservoir-journal-v8', seed: '20260909', turnEvery: 30, maximumSteps: 10800, maximumTurns: 360, maximumDurationSeconds: 21600,
  storageBudgetBytes: 268435456, paceMs: 1000, leak: .65, noiseAmplitude: .02, initialRetention: .955,
  regulationEnabled: true, language: { backend: 'scripted' },
  outputTokens: 1024, requestDeadlineSeconds: 180,
  sensoryNoiseAmplitude: .5, feedbackScale: .4, differenceGain: 0, differenceTau: 3, differenceDeadBand: .02, differenceClip: .2, differenceWatchdog: true, differenceWatchdogFillStd: 10,
  differenceWatchdogWarmup: 0, memoryPolicy: 'latest', memoryRecentExclusion: 0,
};
export interface SustainedLimits { maximumSteps: number; maximumTurns: number; maximumDurationSeconds: number }
export interface SustainedCustomNote {
  operationId: string;
  prompt: string;
  includeContext: boolean;
  status: 'queued' | 'writing' | 'answered' | 'failed';
  attemptId?: number | null;
  turnId?: number | null;
  entryId?: string | null;
}
export interface SustainedSummary {
  /** Confirmed zero-token stops recorded in this session. A gap alone is insufficient. */
  emptyStopTurns?: number[];
  /** Confirmed reservoir windows that closed without a model call. */
  quietWindowTurns?: number[];
  originalConfig?: SustainedConfig; configurationRevision?: number;
  configurationHistory?: { revision: number; step: number; config: SustainedConfig }[];
  checkIns?: SustainedCheckIns;
  customNote?: SustainedCustomNote | null;
  actions?: SustainedActions;
  effectiveLimits?: SustainedLimits; canExtendLimits?: boolean; limitExtensionCount?: number;
  sessionId: string; generation: string; revision: string; config: SustainedConfig; phase: string;
  step: number; durableStep: number; simulatedTime: number; elapsedSeconds: number; usedBytes: number;
  journalCount: number; turnCount: number; canStart: boolean; canPause: boolean; canStop: boolean; canRetrySave: boolean;
  canRetryProvider: boolean; canRetryEmbedding?: boolean; canSkipFeedback: boolean;
  pendingEmbedding?: { attemptId: number; observedStep: number; responseText: string; reason: string | null; state: 'prepared' | 'requesting' | 'blocked' } | null;
  pendingLanguage: { operationId: string; turnId: number; attemptId: number; observedStep: number; endpoint: string; model: string; state: 'prepared' | 'requesting' | 'blocked' } | null;
  pendingSave: { entryId: string; attemptId: number; observedStep: number } | null; diagnostics: string[];
  pendingApplication: { entryId: string; attemptId: number; observedStep: number; intendedStep: number } | null;
}
export interface SustainedUpdate { requestId: string; snapshotSequence: string; summary: SustainedSummary | null; frame: SessionFrame | null; closeRequested: boolean }
export type SustainedAction = 'start' | 'pause' | 'stop' | 'retrySave' | 'retryProvider' | 'retryEmbedding' | 'skipFeedback';
export interface SustainedBundleReport { emptyStopTurns?: number[]; quietWindowTurns?: number[]; format: string; sessionId: string; manifestSha256: string; checkpointSha256: string; segmentCount: number; step: number; journalCount: number; sizeBytes: number; verification: string; diagnostics: string[] }
export interface SustainedExport { requestId: string; sessionId: string; generation: string; revision: string; bundle: SustainedBundleReport | null }
export interface SustainedManifest { format: string; sessionId: string; generation: string; revision: string; config: SustainedConfig; phase: string; step: number; durableStep: number; elapsedMillis: number; journalCount: number; segmentCount: number; lastSegmentSha256: string | null; checkpointSha256: string; previousCheckpointSha256: string | null; diagnostics: string[] }
export interface SustainedRecoveryEntry { sessionId: string; generation: string | null; revision: string | null; phase: string | null; step: number | null; durableStep: number | null; journalCount: number | null; diagnostic: string | null }
export interface SustainedRecoveryPage { requestId: string; entries: SustainedRecoveryEntry[]; complete: boolean }
export type ProviderPromptEvaluation = { status: 'reported'; count: string } | { status: 'unusable'; reason: 'wrongType' | 'negative' | 'nonInteger' | 'outOfRange' | 'duplicateField' };
export interface RetainedProviderResponses { total: number; truncated: boolean; entries: { attemptId: string; observedStep: string; complete: boolean; stopReason: string | null; stopReasonTruncated: boolean; tokenCount: string | null; providerPromptEvaluation?: ProviderPromptEvaluation | null; responseText?: string; responseTextTruncated?: boolean }[] }
export interface SustainedRecoveryDetail { requestId: string; manifest: SustainedManifest; checkpoint: unknown; report: SustainedBundleReport; receivedResponses?: RetainedProviderResponses }
export interface SustainedJournalRow {
  entryId: string; turnId: number; attemptId: number; observedStep: number; firstAppliedStep: number | null;
  status: 'savedPendingApplication' | 'applied' | 'skipped'; textPreview: string; sha256: string;
  actionReceipt?: SustainedActionReceipt | null;
}
export interface JournalMeasurementReference {
  currentStep: number; previousStep: number | null; comparisonAvailable: boolean;
  rows: { key: string; label: string; unit: 'dimensionless' | 'percent'; current: number; previous: number | null; delta: number | null }[];
}
export interface SustainedMemoryEvidence {
  entryId: string; text: string; sha256: string;
  suppliedText?: string; suppliedTextSha256?: string;
  /** V3 supplies a bounded UTF-8-safe prefix; raw response identity remains separate. */
  suppliedTextTruncated?: boolean; fullBodyBytes?: number; fullBodySha256?: string;
  /** 0.55.0: under a lossy memory form, the entry as the prompt carried it, with the count of its words and of those left out. */
  shownText?: string; shownTextSha256?: string; shownWords?: number; shownWordsLeftOut?: number;
}
export interface SustainedJournal extends Omit<SustainedJournalRow, 'textPreview'> {
  checkIn?: SustainedCheckInEvidence;
  action?: SustainedActionDecision | null;
  actionReceipt?: SustainedActionReceipt | null;
  bodySha256?: string | null;
  observationSupplied?: boolean; systemContract?: string | null;
  /** 0.57.0: the reservoir readings this turn's prompt carried after its note, exactly as sent; absent when none were. */
  readingsShown?: string;
  providerPromptEvaluation?: ProviderPromptEvaluation | null;
  /** Sampling evidence; both absent for historical greedy journals. */
  temperature?: number | null; samplingSeed?: string | null; thinking?: boolean | null;
  /** Present only under the embedding codec. */
  feedbackProvenance?: { kind: string; model: string; digest?: string | null; dimensions: number; embeddingSha256: string; projectionSeed: number } | null;
  text: string; prompt: string; promptVersion: SustainedPromptVersion; rawReply: string; observation: unknown; measurementReference?: JournalMeasurementReference | null;
  memory: SustainedMemoryEvidence | null;
  /** 0.38.0: the latest applied entry, also shown under the two-entry prompt version; absent or null otherwise. */
  latestShown?: SustainedMemoryEvidence | null;
  /** The memory policy's recorded choice at this turn; null under `latest`. `age` counts the entries applied after the chosen one. */
  memoryChoice?: { policy: SustainedMemoryPolicy; entryId: string; age: number; candidates: number; score?: number; excludedRecent?: number } | null;
  /** Difference from the same step without feedback, while retained in the application ledger. */
  appliedEffect?: number[];
  encodedFeatures: number[]; semanticVector: number[]; saveReceipt: { entryId: string; sha256: string; relativePath: string };
  providerModel: string | null; stopReason: string | null; tokenCount: number | null; providerComplete: boolean;
  configuredModel: string | null; requestStarted: boolean; application: unknown | null;
  timing?: { attemptId: number; dispatchedAtMs: string | null; receivedAtMs: string | null; transportDurationMs: number | null; publishedAtMs: string | null };
}
export interface SustainedJournalPage { requestId: string; sessionId: string; generation: string; revision: string; total: number; offset: number; hasMore: boolean; entries: SustainedJournalRow[] }
export interface SustainedJournalResult { requestId: string; sessionId: string; generation: string; revision: string; journal: SustainedJournal }
export interface MyReservoirApi {
  openJournalFolder(sessionId: string, generation: string): Promise<void>;
  get(requestId: string, onUpdate: (update: SustainedUpdate) => void): Promise<SustainedUpdate>;
  create(requestId: string, config: SustainedConfig): Promise<SustainedUpdate>;
  action(action: SustainedAction, requestId: string, sessionId: string, generation: string, expectedEntryId?: string | null, expectedAttemptId?: number | null): Promise<SustainedUpdate>;
  updateCheckInSettings(requestId: string, sessionId: string, generation: string, expectedRevision: string, prompt: string, includeTelemetry: boolean): Promise<SustainedUpdate>;
  extendLimits(requestId: string, sessionId: string, generation: string, expectedRevision: string, limits: SustainedLimits): Promise<SustainedUpdate>;
  journals(requestId: string, sessionId: string, generation: string, offset: number, limit: number): Promise<SustainedJournalPage>;
  journal(requestId: string, sessionId: string, generation: string, entryId: string): Promise<SustainedJournalResult>;
  listenClose(handler: () => void): Promise<() => void>;
  finishClose(allowDiscard: boolean): Promise<boolean>;
  cancelClose(): Promise<void>;
  export(requestId: string, sessionId: string, generation: string, expectedRevision?: string): Promise<SustainedExport>;
  recovery(requestId: string): Promise<SustainedRecoveryPage>;
  inspect(requestId: string, sessionId: string): Promise<SustainedRecoveryDetail>;
  restore(requestId: string, sessionId: string, expectedGeneration: string, expectedRevision: string): Promise<SustainedUpdate>;
  sendNote?(requestId: string, sessionId: string, generation: string, prompt: string, includeContext?: boolean): Promise<SustainedUpdate>;
  cancelNote?(requestId: string, sessionId: string, generation: string): Promise<SustainedUpdate>;
  beneathStatus?(endpoint: string): Promise<BeneathWriterStatus | null>;
}
