//! Six oscillating reservoirs that blend a writer's own older entries beneath its words.
//!
//! Ported from the bridge another agent working in this repository built on December 17
//! (branch `oscillatory-reservoirs`, commit 6c1c088), through its Python twin
//! `research/arms/beneath_reference.py`. The fixture `tests/fixtures/beneath-parity.json`,
//! written by `probes/beneath_parity_fixture.py`, holds the two equal. The dynamics are that
//! bridge's mechanism A (intrinsic fatigue) with its isolated and coupled ("wooden beam", all to
//! all) substrates; noise comes from SplitMix64 through Box–Muller.
//!
//! Between two entries of a writer:
//! 1. [`Bridge::absorb`] offers the unit direction of the entry from two turns back to six
//!    vessels; each takes it in at its own pace times how open its reservoir is now.
//! 2. [`Bridge::compose`] sums the six vessels, weighted by openness, into one push of strength
//!    at most `max_strength * nu`.
//! 3. [`Bridge::advance`] runs the six reservoirs for `steps_per_turn` steps, the writer's own
//!    token trace rippling into reservoir 0.
//!
//! This module never contacts a model: unit directions and token traces come in; fills and
//! pushes go out.
// The six reservoirs' state lives in parallel arrays indexed by reservoir and unit, as in the
// twin; index loops keep the two line for line.
#![allow(clippy::needless_range_loop)]
use crate::math::SplitMix64;
use crate::{ensure, CoreError, Result};
use nalgebra::DMatrix;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;

pub const SIDE_FORMAT: &str = "reservoir-beneath-side-v1";

pub const RESERVOIRS: usize = 6;
pub const NODES: usize = 64;
pub const SENSORY_DIM: usize = 18;
pub const SEEDS: [u64; RESERVOIRS] = [101, 202, 303, 404, 505, 606];
pub const TEMPO: [f64; RESERVOIRS] = [0.955, 0.973, 0.991, 1.009, 1.027, 1.045];
pub const HORIZONS: [f64; RESERVOIRS] = [0.55, 0.44, 0.35, 0.27, 0.21, 0.16];
/// Leaky-Jacobian critical gains of the six weight matrices (seeds 101 to 606, density 0.18,
/// leak 0.65), computed once with numpy by the Python twin and checked against nalgebra in this
/// crate's tests, so the twin and the core build the same weights bit for bit.
pub const CRITICAL_GAINS: [f64; RESERVOIRS] = [
    0.507707010302816,
    0.5683704694275271,
    0.5659359103915329,
    0.5171149792500997,
    0.4732294974466389,
    0.5117491783799308,
];
pub const DENSITY: f64 = 0.18;
pub const LEAK: f64 = 0.65;
const DT: f64 = 1.0 / 3.0;
const BASE_NOISE: f64 = 0.091;
const RETENTION: f64 = 0.9819;
const GAIN_LOW: f64 = 0.64;
const GAIN_HIGH: f64 = 1.60;
const ACTIVE_THRESHOLD: f64 = 0.12;
const BEAM_DENSITY: f64 = 0.15;
const SENSORY_SEED: u64 = 880_101;
const FALLBACK_PERIOD: f64 = 190.0;
const MAX_WIDTH: usize = 65_536;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, schemars::JsonSchema)]
#[serde(rename_all = "lowercase")]
pub enum Coupling {
    /// Six reservoirs, each on its own.
    Isolated,
    /// Six reservoirs joined by weak fast synapses and excitatory axons between their units.
    Coupled,
}

/// The reservoirs' settings. The six seeds, tempos, sizes and densities are fixed.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize, schemars::JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct BeneathConfig {
    pub coupling: Coupling,
    /// Chooses the reservoirs' noise and the beam's wiring (1 and up).
    pub replicate: u32,
    pub steps_per_turn: u32,
    pub burnin_steps: u32,
    pub beam_strength: f64,
    /// The push's cap, as a share of the push layer's typical norm.
    pub max_strength: f64,
    /// How much of the previous push's direction carries into the next.
    pub tail: f64,
    pub ripple_scale: f64,
    pub fill_floor_pct: f64,
    pub fill_ceil_pct: f64,
    pub aperture_exponent: f64,
    /// Each vessel's pace of taking in a new entry, fast to slow.
    pub horizons: [f64; RESERVOIRS],
}

impl Default for BeneathConfig {
    fn default() -> Self {
        Self {
            coupling: Coupling::Coupled,
            replicate: 1,
            steps_per_turn: 155,
            burnin_steps: 3200,
            beam_strength: 0.28,
            max_strength: 0.145,
            tail: 0.30,
            ripple_scale: 0.030,
            fill_floor_pct: 54.0,
            fill_ceil_pct: 74.5,
            aperture_exponent: 1.4,
            horizons: HORIZONS,
        }
    }
}

impl BeneathConfig {
    pub fn validate(&self) -> Result<()> {
        ensure(
            (1..=1_000_000).contains(&self.replicate),
            "beneath replicate must be 1..1000000",
        )?;
        ensure(
            (1..=2_000).contains(&self.steps_per_turn),
            "beneath stepsPerTurn must be 1..2000",
        )?;
        ensure(
            (1_200..=20_000).contains(&self.burnin_steps),
            "beneath burninSteps must be 1200..20000",
        )?;
        let finite = [
            self.beam_strength,
            self.max_strength,
            self.tail,
            self.ripple_scale,
            self.fill_floor_pct,
            self.fill_ceil_pct,
            self.aperture_exponent,
        ];
        ensure(
            finite
                .iter()
                .chain(self.horizons.iter())
                .all(|x| x.is_finite()),
            "beneath settings must be finite",
        )?;
        ensure(
            (0.0..=1.0).contains(&self.beam_strength),
            "beneath beamStrength must be 0..1",
        )?;
        ensure(
            (0.0..=0.5).contains(&self.max_strength),
            "beneath maxStrength must be 0..0.5",
        )?;
        ensure(
            (0.0..=1.0).contains(&self.tail),
            "beneath tail must be 0..1",
        )?;
        ensure(
            (0.0..=0.2).contains(&self.ripple_scale),
            "beneath rippleScale must be 0..0.2",
        )?;
        ensure(
            0.0 <= self.fill_floor_pct
                && self.fill_floor_pct < self.fill_ceil_pct
                && self.fill_ceil_pct <= 100.0,
            "beneath fill floor must lie below its ceiling, within 0..100",
        )?;
        ensure(
            (0.1..=4.0).contains(&self.aperture_exponent),
            "beneath apertureExponent must be 0.1..4",
        )?;
        ensure(
            self.horizons.iter().all(|h| *h > 0.0 && *h <= 1.0),
            "beneath horizons must each be in (0, 1]",
        )
    }
}

/// Where the directions offered to the six vessels come from (0.58.0, B2).
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize, schemars::JsonSchema)]
#[serde(tag = "kind", rename_all = "camelCase", deny_unknown_fields)]
pub enum BeneathSource {
    /// This writer's own entries from two or more turns back.
    #[default]
    Own,
    /// Another saved session's entries.
    #[serde(rename_all = "camelCase")]
    Session { session_id: String },
    /// Composed and recorded, never applied (the placebo).
    None,
}

impl BeneathSource {
    pub fn applies_push(&self) -> bool {
        !matches!(self, Self::None)
    }

    pub fn validate(&self) -> Result<()> {
        if let Self::Session { session_id } = self {
            ensure(
                !session_id.is_empty()
                    && session_id.len() <= 128
                    && session_id
                        .bytes()
                        .all(|b| b.is_ascii_alphanumeric() || b == b'-'),
                "beneath source sessionId must be 1..128 ASCII letters, digits or hyphens",
            )?;
        }
        Ok(())
    }
}

/// The `beneath` field on a sustained configuration (0.58.0, B2); omitted when off.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize, schemars::JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct BeneathSetting {
    pub reservoirs: BeneathConfig,
    pub source: BeneathSource,
    pub push_layer: u32,
    pub read_layer: u32,
}

impl Default for BeneathSetting {
    fn default() -> Self {
        Self {
            reservoirs: BeneathConfig::default(),
            source: BeneathSource::Own,
            push_layer: 25,
            read_layer: 34,
        }
    }
}

impl BeneathSetting {
    pub fn validate(&self) -> Result<()> {
        self.reservoirs.validate()?;
        self.source.validate()?;
        ensure(
            (1..=128).contains(&self.push_layer)
                && (1..=128).contains(&self.read_layer)
                && self.push_layer < self.read_layer,
            "beneath pushLayer and readLayer must lie in 1..=128 with pushLayer < readLayer",
        )
    }
}

fn json_sha256<T: Serialize>(value: &T) -> String {
    let bytes = serde_json::to_vec(value).expect("beneath value serializes");
    format!("{:x}", Sha256::digest(&bytes))
}

fn valid_hex64(s: &str) -> bool {
    s.len() == 64
        && s.bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

/// One turn's clean direction (at `push_layer`) and optional 18-number token trace, kept in
/// the side checkpoint file so vectors never bloat the main journal or session checkpoint.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct BeneathTurnInput {
    pub turn: u32,
    pub direction: Vec<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub trace: Option<Vec<f64>>,
}

impl BeneathTurnInput {
    pub fn sha256(&self) -> String {
        json_sha256(self)
    }

    pub fn validate(&self, width: usize) -> Result<()> {
        ensure(self.turn >= 1, "beneath turn must be >= 1")?;
        ensure(
            self.direction.len() == width && self.direction.iter().all(|v| v.is_finite()),
            "beneath turn direction must match bridge width and be finite",
        )?;
        if let Some(trace) = &self.trace {
            ensure(
                !trace.is_empty()
                    && trace.len() % SENSORY_DIM == 0
                    && trace.iter().all(|v| v.is_finite()),
                "beneath turn trace must hold finite 18-number rows",
            )?;
        }
        Ok(())
    }
}

/// Compact per-turn record kept for the journal, Progression column, and Six reservoirs panel.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct BeneathTurnReceipt {
    pub turn: u32,
    pub applied: bool,
    pub active_vessels: usize,
    pub amplitude: f64,
    pub strength: f64,
    pub fills_at_compose: Vec<f64>,
    pub weights: Vec<f64>,
    pub sources: BTreeMap<u32, f64>,
    pub step_fills_pct: Vec<Vec<f64>>,
    pub push_direction_sha256: String,
    pub input_sha256: String,
}

impl BeneathTurnReceipt {
    pub fn validate(&self, setting: &BeneathSetting) -> Result<()> {
        let steps = setting.reservoirs.steps_per_turn as usize;
        ensure(self.turn >= 1, "beneath receipt turn must be >= 1")?;
        ensure(
            self.active_vessels <= RESERVOIRS
                && self.fills_at_compose.len() == RESERVOIRS
                && self.weights.len() == RESERVOIRS
                && self.step_fills_pct.len() == RESERVOIRS
                && self.step_fills_pct.iter().all(|r| r.len() == steps),
            "beneath receipt reservoir dimensions differ from specification",
        )?;
        ensure(
            self.amplitude.is_finite()
                && (0.0..=1.0).contains(&self.amplitude)
                && self.strength.is_finite()
                && self.strength >= 0.0
                && self.strength <= setting.reservoirs.max_strength + 1e-12,
            "beneath receipt strength or amplitude exceeds bounds",
        )?;
        ensure(
            !self.applied || (setting.source.applies_push() && self.strength > 0.0),
            "beneath receipt cannot mark an unapplied or empty push as applied",
        )?;
        ensure(
            valid_hex64(&self.push_direction_sha256) && valid_hex64(&self.input_sha256),
            "beneath receipt hashes must be 64-character lowercase hex SHA-256",
        )
    }
}

/// Execute one turn on `bridge`: if `turn >= 3`, absorb `prior_directions[turn - 3]`; compose
/// the push for `turn`; then advance `steps_per_turn` with `input.trace`, returning the
/// composed push and a verified receipt.
pub fn step_turn(
    bridge: &mut Bridge,
    setting: &BeneathSetting,
    prior_directions: &[Vec<f64>],
    input: &BeneathTurnInput,
) -> Result<(Composed, BeneathTurnReceipt)> {
    input.validate(bridge.state.width)?;
    let turn = input.turn;
    ensure(
        prior_directions.len() + 1 == turn as usize,
        "beneath prior_directions length must equal turn - 1",
    )?;
    if turn >= 3 {
        bridge.absorb(turn - 2, &prior_directions[(turn - 3) as usize])?;
    }
    let composed = bridge.compose();
    let applied = setting.source.applies_push() && !composed.direction.is_empty() && composed.strength > 0.0;
    let push_direction_sha256 = json_sha256(&composed.direction);
    let step_fills_pct = bridge.advance(input.trace.as_deref())?;
    let receipt = BeneathTurnReceipt {
        turn,
        applied,
        active_vessels: composed.active_vessels,
        amplitude: composed.amplitude,
        strength: composed.strength,
        fills_at_compose: composed.fills_pct.clone(),
        weights: composed.weights.clone(),
        sources: composed.sources.clone(),
        step_fills_pct,
        push_direction_sha256,
        input_sha256: input.sha256(),
    };
    receipt.validate(setting)?;
    Ok((composed, receipt))
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct SidePayloadRef<'a> {
    setting: &'a BeneathSetting,
    state: &'a BeneathState,
    inputs: &'a [BeneathTurnInput],
    receipts: &'a [BeneathTurnReceipt],
}

/// Side-file checkpoint holding the bridge's `6×64×64` covariances, `6×width` vessels, and
/// saved entry directions; `SustainedContinuation` stores `sha256` (`beneath_side_sha256`).
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct BeneathSideCheckpoint {
    pub format: String,
    pub setting: BeneathSetting,
    pub state: BeneathState,
    pub inputs: Vec<BeneathTurnInput>,
    pub receipts: Vec<BeneathTurnReceipt>,
    pub sha256: String,
}

impl BeneathSideCheckpoint {
    pub fn new(
        setting: BeneathSetting,
        state: BeneathState,
        inputs: Vec<BeneathTurnInput>,
        receipts: Vec<BeneathTurnReceipt>,
    ) -> Result<Self> {
        let sha256 = json_sha256(&SidePayloadRef {
            setting: &setting,
            state: &state,
            inputs: &inputs,
            receipts: &receipts,
        });
        let side = Self {
            format: SIDE_FORMAT.into(),
            setting,
            state,
            inputs,
            receipts,
            sha256,
        };
        side.validate()?;
        Ok(side)
    }

    pub fn validate(&self) -> Result<()> {
        ensure(self.format == SIDE_FORMAT, "Unsupported beneath side checkpoint format")?;
        self.setting.validate()?;
        let _ = Bridge::resume(self.setting.reservoirs.clone(), self.state.clone())?;
        ensure(
            self.inputs.len() == self.receipts.len(),
            "beneath side checkpoint inputs and receipts counts differ",
        )?;
        for (i, (inp, rec)) in self.inputs.iter().zip(&self.receipts).enumerate() {
            let expected_turn = (i + 1) as u32;
            ensure(
                inp.turn == expected_turn && rec.turn == expected_turn,
                "beneath side checkpoint turns must be contiguous starting at 1",
            )?;
            inp.validate(self.state.width)?;
            rec.validate(&self.setting)?;
            ensure(
                inp.sha256() == rec.input_sha256,
                "beneath receipt inputSha256 differs from saved turn input",
            )?;
        }
        let actual = json_sha256(&SidePayloadRef {
            setting: &self.setting,
            state: &self.state,
            inputs: &self.inputs,
            receipts: &self.receipts,
        });
        ensure(
            valid_hex64(&self.sha256) && actual == self.sha256,
            "beneath side checkpoint SHA-256 mismatch",
        )
    }

    /// Recompute every turn's push, receipt, and final bridge state from `starts` and the
    /// saved directions/traces, failing closed if anything differs.
    pub fn verify_replay(&self, starts: &[Start]) -> Result<()> {
        self.validate()?;
        let mut bridge = Bridge::new(self.setting.reservoirs.clone(), self.state.width, starts)?;
        let mut dirs: Vec<Vec<f64>> = Vec::with_capacity(self.inputs.len());
        for (inp, expected) in self.inputs.iter().zip(&self.receipts) {
            let (_composed, actual) = step_turn(&mut bridge, &self.setting, &dirs, inp)?;
            ensure(
                actual == *expected,
                "beneath replay recomputed a different push or turn receipt",
            )?;
            dirs.push(unit(&inp.direction));
        }
        ensure(
            bridge.state == self.state,
            "beneath replay final bridge state differs from side checkpoint",
        )
    }
}

/// One standard normal from two draws (Box–Muller, cosine branch), as the twin draws it.
pub fn normal(rng: &mut SplitMix64) -> f64 {
    let u1 = rng.unit();
    let u2 = rng.unit();
    (-2.0 * (1.0 - u1).ln()).sqrt() * (2.0 * std::f64::consts::PI * u2).cos()
}

/// The sparse random draw of one reservoir's weights, before scaling.
pub fn raw_weights(seed: u64) -> Vec<f64> {
    let mut rng = SplitMix64::new(seed);
    let mut w = vec![0.0; NODES * NODES];
    for value in &mut w {
        if rng.unit() < DENSITY {
            *value = rng.signed();
        }
    }
    w
}

/// The smallest positive gain g at which (1-leak)I + leak*g*W reaches the unit circle.
pub fn critical_gain(raw: &[f64], n: usize, leak: f64) -> Result<f64> {
    let eigs = DMatrix::from_row_slice(n, n, raw).complex_eigenvalues();
    let c_term = (1.0 - leak).powi(2) - 1.0;
    let mut best: Option<f64> = None;
    for lam in eigs.iter() {
        let (rx, iy) = (lam.re, lam.im);
        let r2 = rx * rx + iy * iy;
        if r2 < 1e-15 {
            continue;
        }
        let qa = leak * leak * r2;
        let qb = 2.0 * leak * (1.0 - leak) * rx;
        let disc = qb * qb - 4.0 * qa * c_term;
        let g = (-qb + disc.max(0.0).sqrt()) / (2.0 * qa);
        if g > 0.0 {
            best = Some(best.map_or(g, |b: f64| b.min(g)));
        }
    }
    best.ok_or_else(|| CoreError::Invalid("no critical gain".into()))
}

fn weights_for(k: usize) -> Vec<f64> {
    raw_weights(SEEDS[k])
        .into_iter()
        .map(|w| w * CRITICAL_GAINS[k])
        .collect()
}

/// The coupled substrate's fast synapses and excitatory axons, all to all, zero self blocks;
/// indexed `((k * RESERVOIRS + j) * NODES + r) * NODES + c`.
pub fn beam(seed: u64) -> (Vec<f64>, Vec<f64>) {
    let (k_count, n) = (RESERVOIRS, NODES);
    let mut rng = SplitMix64::new(seed);
    let mut fast = vec![0.0; k_count * k_count * n * n];
    let mut axon = vec![0.0; k_count * k_count * n * n];
    let peer_deg = (k_count - 1).max(1) as f64;
    let fast_scale = 1.0 / (BEAM_DENSITY * n as f64 * peer_deg).max(1e-12).sqrt();
    for k in 0..k_count {
        for j in 0..k_count {
            if k == j {
                continue;
            }
            for r in 0..n {
                for c in 0..n {
                    let s_fast = if rng.unit() < BEAM_DENSITY {
                        rng.signed()
                    } else {
                        0.0
                    };
                    let v_exc = if rng.unit() < BEAM_DENSITY {
                        rng.unit()
                    } else {
                        0.0
                    };
                    let at = ((k * k_count + j) * n + r) * n + c;
                    fast[at] = s_fast * fast_scale;
                    axon[at] = v_exc;
                }
            }
        }
        // Normalise each receiving unit's incoming axons over all peers and source units.
        for r in 0..n {
            let mut sum = 0.0;
            for j in 0..k_count {
                for c in 0..n {
                    sum += axon[((k * k_count + j) * n + r) * n + c];
                }
            }
            let denom = sum.max(1e-12);
            for j in 0..k_count {
                for c in 0..n {
                    axon[((k * k_count + j) * n + r) * n + c] /= denom;
                }
            }
        }
    }
    (fast, axon)
}

fn sensory_projection() -> Vec<f64> {
    let mut rng = SplitMix64::new(SENSORY_SEED);
    let scale = 1.0 / (SENSORY_DIM as f64).sqrt();
    let mut w = vec![0.0; NODES * SENSORY_DIM];
    for value in &mut w {
        *value = rng.signed() * scale;
    }
    for c in 0..SENSORY_DIM {
        let mean = (0..NODES).map(|r| w[r * SENSORY_DIM + c]).sum::<f64>() / NODES as f64;
        for r in 0..NODES {
            w[r * SENSORY_DIM + c] -= mean;
        }
    }
    w
}

/// One step of the trace-normalised covariance and the reduced fill (a passive reading).
fn observe_fill(cov: &mut [f64], x: &[f64], fill: f64) -> Result<f64> {
    let n = x.len();
    let rms = (x.iter().map(|v| v * v).sum::<f64>() / n as f64).sqrt();
    let z: Vec<f64> = if rms > 1e-12 {
        x.iter().map(|v| v / rms).collect()
    } else {
        vec![0.0; n]
    };
    for i in 0..n {
        for j in 0..n {
            cov[i * n + j] = RETENTION * cov[i * n + j] + (1.0 - RETENTION) * (z[i] * z[j]);
        }
    }
    let trace: f64 = (0..n).map(|i| cov[i * n + i]).sum();
    if rms > 1e-12 && trace > 1e-12 {
        let scale = (n as f64 / trace).min(2.0);
        for value in cov.iter_mut() {
            *value *= scale;
        }
    }
    let ev = DMatrix::from_row_slice(n, n, cov).symmetric_eigenvalues();
    let clipped: Vec<f64> = ev.iter().map(|v| v.max(0.0)).collect();
    ensure(
        clipped.iter().all(|v| v.is_finite()),
        "reservoir covariance became non-finite",
    )?;
    let mean = clipped.iter().sum::<f64>() / n as f64;
    let active = clipped
        .iter()
        .filter(|v| **v > ACTIVE_THRESHOLD * mean)
        .count();
    let instant = if active > 0 {
        (active as f64 / n as f64).max(0.04)
    } else {
        0.0
    };
    Ok((0.10 * instant + 0.90 * (1.0 - (0.006 * DT).min(0.15)) * fill).clamp(0.0, 1.0))
}

/// Steps per cycle at the strongest nonzero frequency of a direct discrete Fourier sum.
pub fn dominant_period(series: &[f64]) -> f64 {
    let n = series.len();
    if n < 4 {
        return 0.0;
    }
    let mean = series.iter().sum::<f64>() / n as f64;
    let (mut best_f, mut best_p) = (0usize, -1.0f64);
    for f in 1..=n / 2 {
        let (mut re, mut im) = (0.0, 0.0);
        for (t, value) in series.iter().enumerate() {
            let ang = 2.0 * std::f64::consts::PI * f as f64 * t as f64 / n as f64;
            re += (value - mean) * ang.cos();
            im += (value - mean) * ang.sin();
        }
        let p = re * re + im * im;
        if p > best_p {
            best_f = f;
            best_p = p;
        }
    }
    if best_f > 0 {
        n as f64 / best_f as f64
    } else {
        0.0
    }
}

/// Where each reservoir starts: its own cycle, spread across the six.
#[derive(Clone, Debug, PartialEq)]
pub struct Start {
    pub x: Vec<f64>,
    pub u1: Vec<f64>,
    pub u2: Vec<f64>,
    pub theta: Vec<f64>,
    pub v: Vec<f64>,
    pub cov: Vec<f64>,
    pub fill: f64,
}

/// Run each reservoir alone onto its cycle for `burnin_steps`, then start the six spread across
/// it. Depends on the burn-in length only, so one preparation serves every replicate.
pub fn prepare(burnin_steps: usize) -> Result<Vec<Start>> {
    ensure(burnin_steps >= 1_200, "burn-in must be at least 1200 steps")?;
    let n = NODES;
    let tail_len = (burnin_steps / 2).min(900);
    let mut starts = Vec::with_capacity(RESERVOIRS);
    for k in 0..RESERVOIRS {
        let tf = TEMPO[k];
        let w = weights_for(k);
        let mut rng = SplitMix64::new(SEEDS[k] + 5_000);
        let mut x: Vec<f64> = (0..n).map(|_| 0.10 * normal(&mut rng)).collect();
        let (mut u1, mut u2, mut theta, mut v) = (
            vec![0.125; n],
            vec![0.125; n],
            vec![0.125; n],
            vec![0.50; n],
        );
        let mut cov = identity(n);
        let mut fill = 0.68;
        let mut snaps: Vec<Start> = Vec::with_capacity(tail_len);
        let mut fills: Vec<f64> = Vec::with_capacity(tail_len);
        for step in 0..burnin_steps {
            let ex: Vec<f64> = (0..n)
                .map(|i| (GAIN_LOW + (GAIN_HIGH - GAIN_LOW) * (1.0 - v[i])) * x[i])
                .collect();
            let noise: Vec<f64> = (0..n).map(|_| BASE_NOISE * normal(&mut rng)).collect();
            x = (0..n)
                .map(|i| {
                    let drive: f64 = (0..n).map(|j| w[i * n + j] * ex[j]).sum();
                    ((1.0 - LEAK) * x[i] + LEAK * drive.tanh() + noise[i]).clamp(-1.0, 1.0)
                })
                .collect();
            let mean_abs = x.iter().map(|v| v.abs()).sum::<f64>() / n as f64;
            for i in 0..n {
                let ai = 0.20 * x[i].abs() + 0.80 * mean_abs;
                u1[i] += (tf * DT / 14.0) * (ai - u1[i]);
                u2[i] += (tf * DT / 14.0) * (u1[i] - u2[i]);
                theta[i] += (DT / 180.0) * (ai - theta[i]);
                v[i] +=
                    (tf * DT / 16.0) * (1.0 / (1.0 + (-90.0 * (u2[i] - theta[i])).exp()) - v[i]);
            }
            fill = observe_fill(&mut cov, &x, fill)?;
            if step >= burnin_steps - tail_len {
                fills.push(100.0 * fill);
                snaps.push(Start {
                    x: x.clone(),
                    u1: u1.clone(),
                    u2: u2.clone(),
                    theta: theta.clone(),
                    v: v.clone(),
                    cov: cov.clone(),
                    fill,
                });
            }
        }
        let best = spread_index(&fills, k);
        starts.push(snaps[best].clone());
    }
    Ok(starts)
}

/// The snapshot where reservoir `k` starts: a clean peak, then k sixths of a cycle on.
pub fn spread_index(fills: &[f64], k: usize) -> usize {
    let len = fills.len() as i64;
    let mut period = dominant_period(fills);
    if period <= 10.0 || period > (len / 2) as f64 {
        period = FALLBACK_PERIOD;
    }
    let mut hi = (len - period.floor() as i64 - 10).min(260i64.max(len / 2));
    let lo = 160i64.min((hi - 120).max(0));
    if hi <= lo {
        hi = lo + 1;
    }
    let hi = hi.min(len);
    let mut peak = lo;
    for i in lo..hi {
        if fills[i as usize] > fills[peak as usize] {
            peak = i;
        }
    }
    let offset = (k as f64 * period / RESERVOIRS as f64).round_ties_even() as i64;
    ((peak + offset).min(len - 1)).max(0) as usize
}

/// Starting states drawn from SplitMix64, without the burn-in: for parity tests and quick
/// demonstrations only (sessions start from [`prepare`]).
pub fn set_starts(seed: u64) -> Vec<Start> {
    (0..RESERVOIRS)
        .map(|k| {
            let mut rng = SplitMix64::new(seed + k as u64);
            Start {
                x: (0..NODES).map(|_| 0.3 * normal(&mut rng)).collect(),
                u1: vec![0.125; NODES],
                u2: vec![0.125; NODES],
                theta: vec![0.125; NODES],
                v: vec![0.50; NODES],
                cov: identity(NODES),
                fill: 0.68,
            }
        })
        .collect()
}

fn identity(n: usize) -> Vec<f64> {
    let mut m = vec![0.0; n * n];
    for i in 0..n {
        m[i * n + i] = 1.0;
    }
    m
}

fn unit(v: &[f64]) -> Vec<f64> {
    let norm = v.iter().map(|x| x * x).sum::<f64>().sqrt();
    if norm > 1e-12 {
        v.iter().map(|x| x / norm).collect()
    } else {
        vec![0.0; v.len()]
    }
}

/// Everything that changes between entries; the fixed matrices are rebuilt from the settings.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct BeneathState {
    pub width: usize,
    pub x: Vec<f64>,
    pub u1: Vec<f64>,
    pub u2: Vec<f64>,
    pub theta: Vec<f64>,
    pub v: Vec<f64>,
    pub cov: Vec<f64>,
    pub fill: Vec<f64>,
    pub axon_base: Vec<f64>,
    pub rng: Vec<u64>,
    pub vessels: Vec<f64>,
    pub active: Vec<bool>,
    /// Per vessel, the share of each absorbed entry (by turn) still held.
    pub provenance: Vec<BTreeMap<u32, f64>>,
    pub prev_chord: Option<Vec<f64>>,
    pub total_steps: u64,
}

/// What [`Bridge::compose`] made for the next entry.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Composed {
    pub active_vessels: usize,
    pub fills_pct: Vec<f64>,
    pub weights: Vec<f64>,
    pub amplitude: f64,
    /// Share of the push layer's typical norm, at most `max_strength`.
    pub strength: f64,
    /// Unit direction of the push; empty when nothing has been absorbed yet.
    pub direction: Vec<f64>,
    /// Which absorbed entries the push is made of, by turn, summing to 1.
    pub sources: BTreeMap<u32, f64>,
}

impl Composed {
    /// The vector to add at the push layer, `direction * strength * nu`; none when empty.
    pub fn vector(&self, nu: f64) -> Option<Vec<f64>> {
        if self.direction.is_empty() || self.strength <= 0.0 {
            return None;
        }
        Some(
            self.direction
                .iter()
                .map(|d| d * (self.strength * nu))
                .collect(),
        )
    }
}

pub struct Bridge {
    pub config: BeneathConfig,
    weights: Vec<f64>,
    fast: Vec<f64>,
    axon: Vec<f64>,
    w_sensory: Vec<f64>,
    pub state: BeneathState,
}

impl Bridge {
    /// A new bridge for directions of `width` numbers, from prepared starts.
    pub fn new(config: BeneathConfig, width: usize, starts: &[Start]) -> Result<Self> {
        config.validate()?;
        ensure(
            (1..=MAX_WIDTH).contains(&width),
            "beneath width must be 1..65536",
        )?;
        ensure(
            starts.len() == RESERVOIRS,
            "beneath needs one start per reservoir",
        )?;
        let (fast, axon) = beam(700_000 + 100 * config.replicate as u64);
        let mut weights = Vec::with_capacity(RESERVOIRS * NODES * NODES);
        for k in 0..RESERVOIRS {
            weights.extend(weights_for(k));
        }
        let flat = |pick: fn(&Start) -> &Vec<f64>| -> Vec<f64> {
            starts
                .iter()
                .flat_map(|s| pick(s).iter().copied())
                .collect()
        };
        let x = flat(|s| &s.x);
        let mut theta = flat(|s| &s.theta);
        let mut axon_base = vec![0.0; RESERVOIRS * NODES];
        mat_ktensor(&axon, &relu(&x), &mut axon_base);
        if config.coupling == Coupling::Coupled {
            for (t, a) in theta.iter_mut().zip(&axon_base) {
                *t += config.beam_strength * a;
            }
        }
        let state = BeneathState {
            width,
            u1: flat(|s| &s.u1),
            u2: flat(|s| &s.u2),
            theta,
            v: flat(|s| &s.v),
            cov: flat(|s| &s.cov),
            fill: starts.iter().map(|s| s.fill).collect(),
            axon_base,
            rng: (0..RESERVOIRS)
                .map(|k| SEEDS[k] + 50_000 * config.replicate as u64)
                .collect(),
            vessels: vec![0.0; RESERVOIRS * width],
            active: vec![false; RESERVOIRS],
            provenance: vec![BTreeMap::new(); RESERVOIRS],
            prev_chord: None,
            total_steps: 0,
            x,
        };
        Ok(Self {
            config,
            weights,
            fast,
            axon,
            w_sensory: sensory_projection(),
            state,
        })
    }

    /// A bridge resumed from saved state.
    pub fn resume(config: BeneathConfig, state: BeneathState) -> Result<Self> {
        config.validate()?;
        let (k, n, w) = (RESERVOIRS, NODES, state.width);
        ensure(
            (1..=MAX_WIDTH).contains(&w),
            "beneath width must be 1..65536",
        )?;
        let sizes = [
            (state.x.len(), k * n),
            (state.u1.len(), k * n),
            (state.u2.len(), k * n),
            (state.theta.len(), k * n),
            (state.v.len(), k * n),
            (state.cov.len(), k * n * n),
            (state.fill.len(), k),
            (state.axon_base.len(), k * n),
            (state.rng.len(), k),
            (state.vessels.len(), k * w),
            (state.active.len(), k),
            (state.provenance.len(), k),
        ];
        ensure(
            sizes.iter().all(|(a, b)| a == b),
            "saved beneath state has the wrong shape",
        )?;
        ensure(
            state.prev_chord.as_ref().is_none_or(|c| c.len() == w),
            "saved beneath chord has the wrong width",
        )?;
        let (fast, axon) = beam(700_000 + 100 * config.replicate as u64);
        let mut weights = Vec::with_capacity(k * n * n);
        for r in 0..k {
            weights.extend(weights_for(r));
        }
        Ok(Self {
            config,
            weights,
            fast,
            axon,
            w_sensory: sensory_projection(),
            state,
        })
    }

    pub fn fills_pct(&self) -> Vec<f64> {
        self.state.fill.iter().map(|f| 100.0 * f).collect()
    }

    pub fn apertures(&self) -> Vec<f64> {
        let span = (self.config.fill_ceil_pct - self.config.fill_floor_pct).max(1e-6);
        self.fills_pct()
            .iter()
            .map(|f| ((f - self.config.fill_floor_pct) / span).clamp(0.0, 1.0))
            .collect()
    }

    pub fn weights_now(&self) -> Vec<f64> {
        self.apertures()
            .iter()
            .map(|a| a.powf(self.config.aperture_exponent))
            .collect()
    }

    /// Offer the direction of the entry written at `entry_turn` to the six vessels; returns
    /// each vessel's rate of taking it in.
    pub fn absorb(&mut self, entry_turn: u32, direction: &[f64]) -> Result<Vec<f64>> {
        let w = self.state.width;
        ensure(
            direction.len() == w,
            "absorbed direction has the wrong width",
        )?;
        ensure(
            direction.iter().all(|v| v.is_finite()),
            "absorbed direction must be finite",
        )?;
        let d = unit(direction);
        if d.iter().all(|v| *v == 0.0) {
            return Ok(vec![0.0; RESERVOIRS]);
        }
        let openings = self.apertures();
        let mut rates = Vec::with_capacity(RESERVOIRS);
        for k in 0..RESERVOIRS {
            let floor = if self.state.active[k] { 0.0 } else { 0.04 };
            let alpha = (self.config.horizons[k] * openings[k].max(floor)).min(1.0);
            rates.push(alpha);
            if alpha <= 0.0 {
                continue;
            }
            let vessel = &mut self.state.vessels[k * w..(k + 1) * w];
            if !self.state.active[k] {
                vessel.copy_from_slice(&d);
                self.state.active[k] = true;
                self.state.provenance[k] = BTreeMap::from([(entry_turn, 1.0)]);
            } else {
                for (v, x) in vessel.iter_mut().zip(&d) {
                    *v = (1.0 - alpha) * *v + alpha * x;
                }
                let mut held: BTreeMap<u32, f64> = self.state.provenance[k]
                    .iter()
                    .map(|(t, s)| (*t, (1.0 - alpha) * s))
                    .filter(|(_, s)| *s > 1e-3)
                    .collect();
                *held.entry(entry_turn).or_insert(0.0) += alpha;
                self.state.provenance[k] = held;
            }
        }
        Ok(rates)
    }

    /// The push for the next entry. Nothing absorbed yet, or vessels that cancel, give an empty
    /// direction and zero strength.
    pub fn compose(&mut self) -> Composed {
        let (k_count, w) = (RESERVOIRS, self.state.width);
        let active: Vec<usize> = (0..k_count).filter(|k| self.state.active[*k]).collect();
        let weights = self.weights_now();
        let mut out = Composed {
            active_vessels: active.len(),
            fills_pct: self.fills_pct(),
            weights: weights.clone(),
            amplitude: 0.0,
            strength: 0.0,
            direction: Vec::new(),
            sources: BTreeMap::new(),
        };
        if active.is_empty() {
            return out;
        }
        let mut raw = vec![0.0; w];
        for k in 0..k_count {
            if !self.state.active[k] {
                continue;
            }
            let u = unit(&self.state.vessels[k * w..(k + 1) * w]);
            for (r, x) in raw.iter_mut().zip(&u) {
                *r += weights[k] * x;
            }
        }
        for r in &mut raw {
            *r /= k_count as f64;
        }
        let amp = raw.iter().map(|x| x * x).sum::<f64>().sqrt().min(1.0);
        if amp <= 1e-8 {
            return out;
        }
        let mut direction: Vec<f64> = raw.iter().map(|x| x / amp).collect();
        if let Some(prev) = &self.state.prev_chord {
            if self.config.tail > 0.0 {
                let blended: Vec<f64> = direction
                    .iter()
                    .zip(prev)
                    .map(|(d, p)| d + self.config.tail * p)
                    .collect();
                direction = unit(&blended);
            }
        }
        self.state.prev_chord = Some(direction.clone());
        let mut sources: BTreeMap<u32, f64> = BTreeMap::new();
        for k in &active {
            for (t, share) in &self.state.provenance[*k] {
                *sources.entry(*t).or_insert(0.0) += weights[*k] * share / k_count as f64;
            }
        }
        let total: f64 = sources.values().sum();
        let total = if total > 0.0 { total } else { 1.0 };
        out.sources = sources.into_iter().map(|(t, s)| (t, s / total)).collect();
        out.amplitude = amp;
        out.strength = self.config.max_strength * amp;
        out.direction = direction;
        out
    }

    /// Run the six reservoirs between entries. `trace` is the writer's token trace, row major
    /// with `SENSORY_DIM` numbers a token. Returns the fills in percent, six rows of `steps`.
    pub fn advance(&mut self, trace: Option<&[f64]>) -> Result<Vec<Vec<f64>>> {
        let cfg = self.config.clone();
        let (k_count, n) = (RESERVOIRS, NODES);
        let steps = cfg.steps_per_turn as usize;
        let ripple = self.ripple(trace, steps)?;
        let coupled = cfg.coupling == Coupling::Coupled;
        let mut fills = vec![vec![0.0; steps]; k_count];
        let mut rngs: Vec<SplitMix64> = self
            .state
            .rng
            .iter()
            .map(|s| SplitMix64 { state: *s })
            .collect();
        let mut ext = vec![0.0; k_count * n];
        let mut axonal = vec![0.0; k_count * n];
        for step in 0..steps {
            let s = &mut self.state;
            ext.iter_mut().for_each(|v| *v = 0.0);
            axonal.iter_mut().for_each(|v| *v = 0.0);
            if coupled {
                mat_ktensor(&self.fast, &s.x, &mut ext);
                for value in &mut ext {
                    *value *= 0.35 * cfg.beam_strength;
                }
                mat_ktensor(&self.axon, &relu(&s.x), &mut axonal);
                for (b, a) in s.axon_base.iter_mut().zip(&axonal) {
                    *b += (DT / 180.0) * (a - *b);
                }
            }
            for i in 0..n {
                ext[i] += ripple[step * n + i];
            }
            let mut next = vec![0.0; k_count * n];
            for k in 0..k_count {
                let base = k * n;
                let ex: Vec<f64> = (0..n)
                    .map(|j| {
                        (GAIN_LOW + (GAIN_HIGH - GAIN_LOW) * (1.0 - s.v[base + j])) * s.x[base + j]
                    })
                    .collect();
                let wk = &self.weights[k * n * n..(k + 1) * n * n];
                let noise: Vec<f64> = (0..n).map(|_| BASE_NOISE * normal(&mut rngs[k])).collect();
                for i in 0..n {
                    let drive: f64 = (0..n).map(|j| wk[i * n + j] * ex[j]).sum();
                    next[base + i] = ((1.0 - LEAK) * s.x[base + i]
                        + LEAK * (drive + ext[base + i]).tanh()
                        + noise[i])
                        .clamp(-1.0, 1.0);
                }
            }
            s.x = next;
            for k in 0..k_count {
                let base = k * n;
                let tf = TEMPO[k];
                let mean_abs = (0..n).map(|i| s.x[base + i].abs()).sum::<f64>() / n as f64;
                for i in 0..n {
                    let beam_in = if coupled {
                        cfg.beam_strength * axonal[base + i]
                    } else {
                        0.0
                    };
                    let ai = 0.20 * s.x[base + i].abs() + 0.80 * mean_abs + beam_in;
                    let at = base + i;
                    s.u1[at] += (tf * DT / 14.0) * (ai - s.u1[at]);
                    s.u2[at] += (tf * DT / 14.0) * (s.u1[at] - s.u2[at]);
                    s.theta[at] += (DT / 180.0) * (ai - s.theta[at]);
                    s.v[at] += (tf * DT / 16.0)
                        * (1.0 / (1.0 + (-90.0 * (s.u2[at] - s.theta[at])).exp()) - s.v[at]);
                }
                let fill = observe_fill(
                    &mut s.cov[k * n * n..(k + 1) * n * n],
                    &s.x[base..base + n],
                    s.fill[k],
                )?;
                s.fill[k] = fill;
                fills[k][step] = 100.0 * fill;
            }
        }
        self.state.rng = rngs.iter().map(|r| r.state).collect();
        self.state.total_steps += steps as u64;
        Ok(fills)
    }

    /// The writer's token trace, centred, stretched over the steps and projected into
    /// reservoir 0 (zeros elsewhere); `steps` rows of `NODES`.
    fn ripple(&self, trace: Option<&[f64]>, steps: usize) -> Result<Vec<f64>> {
        let mut out = vec![0.0; steps * NODES];
        let Some(trace) = trace else {
            return Ok(out);
        };
        if self.config.ripple_scale <= 0.0 || trace.is_empty() {
            return Ok(out);
        }
        ensure(
            trace.len() % SENSORY_DIM == 0,
            "token trace must hold 18 numbers a token",
        )?;
        ensure(
            trace.iter().all(|v| v.is_finite()),
            "token trace must be finite",
        )?;
        let tokens = trace.len() / SENSORY_DIM;
        let mut mean = [0.0; SENSORY_DIM];
        for c in 0..SENSORY_DIM {
            mean[c] = (0..tokens).map(|t| trace[t * SENSORY_DIM + c]).sum::<f64>() / tokens as f64;
        }
        let stop = (tokens - 1) as f64;
        let step_size = if steps > 1 {
            stop / (steps - 1) as f64
        } else {
            0.0
        };
        for s in 0..steps {
            let idx = if steps > 1 && s == steps - 1 {
                stop
            } else {
                s as f64 * step_size
            };
            let lo = idx.floor() as usize;
            let hi = (lo + 1).min(tokens - 1);
            let frac = idx - lo as f64;
            let mut interp = [0.0; SENSORY_DIM];
            for c in 0..SENSORY_DIM {
                let a = trace[lo * SENSORY_DIM + c] - mean[c];
                let b = trace[hi * SENSORY_DIM + c] - mean[c];
                interp[c] = (1.0 - frac) * a + frac * b;
            }
            for r in 0..NODES {
                let proj: f64 = (0..SENSORY_DIM)
                    .map(|c| interp[c] * self.w_sensory[r * SENSORY_DIM + c])
                    .sum();
                out[s * NODES + r] = self.config.ripple_scale * proj.tanh();
            }
        }
        Ok(out)
    }
}

fn relu(x: &[f64]) -> Vec<f64> {
    x.iter().map(|v| v.max(0.0)).collect()
}

/// `out[k][r] = sum over j, c of tensor[k][j][r][c] * x[j][c]`.
fn mat_ktensor(tensor: &[f64], x: &[f64], out: &mut [f64]) {
    let (k_count, n) = (RESERVOIRS, NODES);
    for k in 0..k_count {
        for r in 0..n {
            let mut sum = 0.0;
            for j in 0..k_count {
                let row = ((k * k_count + j) * n + r) * n;
                let xs = &x[j * n..(j + 1) * n];
                for c in 0..n {
                    sum += tensor[row + c] * xs[c];
                }
            }
            out[k * n + r] = sum;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_shipped_critical_gains_match_nalgebra() {
        for (k, seed) in SEEDS.iter().enumerate() {
            let g = critical_gain(&raw_weights(*seed), NODES, LEAK).unwrap();
            let rel = (g - CRITICAL_GAINS[k]).abs() / CRITICAL_GAINS[k];
            assert!(
                rel < 1e-12,
                "seed {seed}: nalgebra {g}, shipped {}",
                CRITICAL_GAINS[k]
            );
        }
    }

    #[test]
    fn settings_are_checked() {
        assert!(BeneathConfig::default().validate().is_ok());
        let strong = BeneathConfig {
            max_strength: 0.9,
            ..BeneathConfig::default()
        };
        assert!(strong.validate().is_err());
        let short = BeneathConfig {
            burnin_steps: 100,
            ..BeneathConfig::default()
        };
        assert!(short.validate().is_err());
        let mut horizons = HORIZONS;
        horizons[2] = 0.0;
        let still = BeneathConfig {
            horizons,
            ..BeneathConfig::default()
        };
        assert!(still.validate().is_err());
    }

    fn quick() -> BeneathConfig {
        BeneathConfig {
            steps_per_turn: 20,
            ..BeneathConfig::default()
        }
    }

    #[test]
    fn a_resumed_bridge_continues_exactly() {
        let starts = set_starts(31_000);
        let mut a = Bridge::new(quick(), 4, &starts).unwrap();
        a.advance(None).unwrap();
        a.absorb(1, &[1.0, 0.0, 0.5, -0.2]).unwrap();
        let _ = a.compose();
        a.advance(Some(&vec![0.1; SENSORY_DIM * 5])).unwrap();
        let saved = serde_json::to_string(&a.state).unwrap();
        let mut b = Bridge::resume(quick(), serde_json::from_str(&saved).unwrap()).unwrap();
        assert_eq!(a.state, b.state);
        for bridge in [&mut a, &mut b] {
            bridge.absorb(2, &[0.0, 1.0, 0.0, 0.3]).unwrap();
        }
        assert_eq!(a.compose(), b.compose());
        assert_eq!(a.advance(None).unwrap(), b.advance(None).unwrap());
        assert_eq!(a.state, b.state);
    }

    #[test]
    fn the_push_is_empty_until_an_entry_is_absorbed_and_stays_under_its_cap() {
        let mut bridge = Bridge::new(quick(), 3, &set_starts(7)).unwrap();
        let first = bridge.compose();
        assert!(first.direction.is_empty() && first.strength == 0.0);
        assert!(first.vector(264.5).is_none());
        assert!(
            bridge.absorb(1, &[1.0, 2.0]).is_err(),
            "wrong width is refused"
        );
        assert!(
            bridge.absorb(1, &[f64::NAN, 0.0, 0.0]).is_err(),
            "non-finite is refused"
        );
        for turn in 1..=6 {
            bridge.absorb(turn, &[turn as f64, 1.0, -0.5]).unwrap();
            let c = bridge.compose();
            assert!(c.strength > 0.0 && c.strength <= bridge.config.max_strength + 1e-15);
            let norm = c.direction.iter().map(|x| x * x).sum::<f64>().sqrt();
            assert!((norm - 1.0).abs() < 1e-12);
            assert!((c.sources.values().sum::<f64>() - 1.0).abs() < 1e-12);
            bridge.advance(None).unwrap();
        }
    }

    #[test]
    fn rounding_matches_python_halves_to_even() {
        assert_eq!(2.5f64.round_ties_even(), 2.0);
        assert_eq!(3.5f64.round_ties_even(), 4.0);
    }

    #[test]
    fn side_checkpoint_replays_every_push_and_rejects_tampering() {
        let starts = set_starts(42_000);
        let setting = BeneathSetting {
            reservoirs: quick(),
            source: BeneathSource::Own,
            push_layer: 25,
            read_layer: 34,
        };
        setting.validate().unwrap();
        let bad_layers = BeneathSetting {
            push_layer: 34,
            read_layer: 25,
            ..setting.clone()
        };
        assert!(bad_layers.validate().is_err());
        let bad_source = BeneathSetting {
            source: BeneathSource::Session {
                session_id: "../bad".into(),
            },
            ..setting.clone()
        };
        assert!(bad_source.validate().is_err());

        let mut bridge = Bridge::new(setting.reservoirs.clone(), 4, &starts).unwrap();
        let mut dirs = Vec::new();
        let mut inputs = Vec::new();
        let mut receipts = Vec::new();
        for turn in 1..=5u32 {
            let inp = BeneathTurnInput {
                turn,
                direction: vec![turn as f64, -0.5, 0.25 * turn as f64, 1.0],
                trace: Some(vec![0.05 * turn as f64; SENSORY_DIM * 4]),
            };
            let (_composed, rec) = step_turn(&mut bridge, &setting, &dirs, &inp).unwrap();
            if turn <= 2 {
                assert!(!rec.applied && rec.strength == 0.0);
            } else {
                assert!(rec.applied && rec.strength > 0.0);
            }
            dirs.push(unit(&inp.direction));
            inputs.push(inp);
            receipts.push(rec);
        }

        let side =
            BeneathSideCheckpoint::new(setting.clone(), bridge.state.clone(), inputs, receipts)
                .unwrap();
        side.verify_replay(&starts).unwrap();

        // Tampering with a push direction hash, strength, or state is refused even after rehashing.
        let mut tampered = side.clone();
        tampered.receipts[3].strength *= 0.9;
        assert!(tampered.validate().is_err());
        let rehashed = BeneathSideCheckpoint::new(
            tampered.setting,
            tampered.state,
            tampered.inputs,
            tampered.receipts,
        )
        .unwrap();
        assert!(rehashed.verify_replay(&starts).is_err());
    }
}
