//! Offline memory search for a measured journal experiment. The last entry is
//! the query. All policies share the same eligible older entries and return their IDs
//! and scores. The caller binds each measurement to its text and model.
//!
//! The recurrent descriptor uses the first four feedback slots, one step per
//! window, with fresh zero state and no noise per entry. Gain 10 amplifies small
//! probability differences before tanh. Subtracting a zero-input rollout from
//! every post-step state removes the common bias trajectory. Concatenating all
//! eight differences preserves early responses as well as the final state.
use crate::{
    ensure,
    math::{ReservoirEngine, ReservoirModel},
    Result,
};
use serde::{Deserialize, Serialize};

pub type Trace = [[f64; 4]; 8];
const LEAK: f64 = 0.65;
const GAIN: f64 = 10.0;
const TOLERANCE: f64 = 1e-5;

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Entry {
    pub id: usize,
    /// A provenance label. The selector never receives the original bytes.
    pub text_sha256: String,
    pub embedding: Vec<f64>,
    /// Observed minus expected mass in four bins, in chronological order.
    pub trace: Trace,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Request {
    pub seed: u64,
    pub weight: f64,
    /// Chronological, contiguous IDs starting at 1.
    pub entries: Vec<Entry>,
    /// IDs of older entries to omit unless this would empty the candidate set.
    pub exclude: Vec<usize>,
}

#[derive(Debug, Serialize, PartialEq)]
pub struct Candidate {
    pub id: usize,
    pub semantic: f64,
    pub attention: f64,
    pub direct_attention: f64,
    pub sham_source_id: usize,
    pub hybrid: f64,
    pub direct: f64,
    pub sham: f64,
}

#[derive(Debug, Serialize, PartialEq)]
pub struct Selection {
    pub query_id: usize,
    pub exclusion_lapsed: bool,
    pub semantic_id: usize,
    pub hybrid_id: usize,
    pub direct_id: usize,
    pub sham_id: usize,
    pub candidates: Vec<Candidate>,
}

fn validate(request: &Request) -> Result<()> {
    ensure(
        (0.0..=1.0).contains(&request.weight),
        "Attention weight must be in [0,1]",
    )?;
    let n = request.entries.len();
    ensure((2..=256).contains(&n), "Expected 2–256 entries")?;
    let width = request.entries[0].embedding.len();
    ensure((1..=8192).contains(&width), "Invalid embedding width")?;
    for (i, e) in request.entries.iter().enumerate() {
        ensure(e.id == i + 1, "Expected contiguous IDs starting at 1")?;
        ensure(
            e.text_sha256.len() == 64 && e.text_sha256.bytes().all(|b| b.is_ascii_hexdigit()),
            "Invalid text SHA-256",
        )?;
        ensure(
            e.embedding.len() == width
                && e.embedding.iter().all(|x| x.is_finite())
                && e.embedding.iter().any(|x| *x != 0.0),
            "Expected finite nonzero embeddings of equal width",
        )?;
        for frame in &e.trace {
            // Positive and negative mass cannot each exceed one unit.
            ensure(
                frame.iter().all(|x| x.abs() <= 1.0)
                    && frame.iter().sum::<f64>().abs() <= TOLERANCE
                    && frame.iter().map(|x| x.abs()).sum::<f64>() <= 2.0 + TOLERANCE,
                "Invalid attention probability differences",
            )?;
        }
    }
    ensure(
        request.exclude.len() < n
            && request
                .exclude
                .iter()
                .enumerate()
                .all(|(i, id)| (1..n).contains(id) && !request.exclude[..i].contains(id)),
        "Exclusions must be distinct older entry IDs",
    )
}

fn rollout(model: &ReservoirModel, trace: &Trace) -> Result<Vec<f64>> {
    let mut engine = ReservoirEngine::new(model.clone(), LEAK, None)?;
    let mut input = vec![0.0; model.input_count];
    let mut states = Vec::with_capacity(model.node_count * trace.len());
    for frame in trace {
        for (slot, value) in input[18..22].iter_mut().zip(frame) {
            *slot = GAIN * value;
        }
        states.extend(engine.step(&input, &[])?);
    }
    Ok(states)
}

// Rescale before taking products to handle very small or large finite inputs.
// A zero trace has no direction and contributes a neutral score.
fn cosine(a: &[f64], b: &[f64]) -> f64 {
    let scale = |v: &[f64]| v.iter().map(|x| x.abs()).fold(0.0, f64::max);
    let (sa, sb) = (scale(a), scale(b));
    if sa == 0.0 || sb == 0.0 {
        return 0.0;
    }
    let (mut dot, mut aa, mut bb) = (0.0, 0.0, 0.0);
    for (x, y) in a.iter().zip(b) {
        let (x, y) = (x / sa, y / sb);
        dot += x * y;
        aa += x * x;
        bb += y * y;
    }
    (dot / (aa * bb).sqrt()).clamp(-1.0, 1.0)
}

/// Compare a semantic baseline with three blends. Hybrid uses recurrent
/// trajectories, direct uses raw traces, and sham rotates the hybrid trace
/// assignments by one among eligible IDs. Sham coincides with hybrid when
/// only one entry is eligible. A score tie always chooses the newest entry.
pub fn select(request: &Request) -> Result<Selection> {
    validate(request)?;
    let (query, older) = request.entries.split_last().expect("validated length");
    let exclusion_lapsed = request.exclude.len() == older.len();
    let model = ReservoirModel::seeded(request.seed);
    let bias = rollout(&model, &[[0.0; 4]; 8])?;
    let response = |entry: &Entry| -> Result<Vec<f64>> {
        let mut states = rollout(&model, &entry.trace)?;
        for (x, baseline) in states.iter_mut().zip(&bias) {
            *x -= baseline;
        }
        Ok(states)
    };
    let target = response(query)?;
    let eligible = older
        .iter()
        .filter(|e| exclusion_lapsed || !request.exclude.contains(&e.id));
    let mut scores = Vec::new();
    for e in eligible {
        let semantic = cosine(&query.embedding, &e.embedding);
        let attention = cosine(&target, &response(e)?);
        let direct = cosine(query.trace.as_flattened(), e.trace.as_flattened());
        scores.push((e.id, semantic, attention, direct));
    }
    let mut candidates = Vec::with_capacity(scores.len());
    for (i, &(id, semantic, attention, direct_attention)) in scores.iter().enumerate() {
        let (sham_source_id, _, reassigned, _) = scores[(i + 1) % scores.len()];
        let blend = |score| (1.0 - request.weight) * semantic + request.weight * score;
        candidates.push(Candidate {
            id,
            semantic,
            attention,
            direct_attention,
            sham_source_id,
            hybrid: blend(attention),
            direct: blend(direct_attention),
            sham: blend(reassigned),
        });
    }
    let best = |score: fn(&Candidate) -> f64| {
        candidates
            .iter()
            .reduce(|a, b| if score(b) >= score(a) { b } else { a })
            .expect("eligible set is nonempty")
            .id
    };
    Ok(Selection {
        query_id: query.id,
        exclusion_lapsed,
        semantic_id: best(|c| c.semantic),
        hybrid_id: best(|c| c.hybrid),
        direct_id: best(|c| c.direct),
        sham_id: best(|c| c.sham),
        candidates,
    })
}
