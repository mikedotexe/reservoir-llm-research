use reservoir_core::{
    attention_memory::{select, Entry, Request, Trace},
    math::{ReservoirEngine, ReservoirModel},
};
use serde_json::json;

const TRACE: Trace = [[0.04, -0.04, 0.0, 0.0]; 8];
const ZERO: Trace = [[0.0; 4]; 8];

fn entry(id: usize, embedding: [f64; 2], trace: Trace) -> Entry {
    Entry {
        id,
        text_sha256: format!("{id:064x}"),
        embedding: embedding.into(),
        trace,
    }
}

fn fixture() -> Request {
    let opposite = TRACE.map(|frame| frame.map(|x| -x));
    Request {
        seed: 50523,
        weight: 0.7,
        entries: vec![
            entry(1, [1.0, 0.0], opposite),
            entry(2, [0.0, 1.0], TRACE),
            entry(3, [1.0, 0.0], TRACE),
        ],
        exclude: vec![],
    }
}

#[test]
fn same_candidates_distinct_channels_and_no_self_match() {
    let mut r = fixture();
    let result = select(&r).unwrap();
    assert_eq!(result, select(&r).unwrap());
    assert_eq!(result.query_id, 3);
    assert_eq!(result.candidates.len(), 2);
    assert_eq!((result.semantic_id, result.hybrid_id), (1, 2));
    assert_eq!((result.direct_id, result.sham_id), (2, 1));
    let [a, b] = result.candidates.as_slice() else {
        panic!()
    };
    assert_eq!((a.semantic, b.semantic), (1.0, 0.0));
    assert_eq!((a.direct_attention, b.direct_attention), (-1.0, 1.0));
    assert_eq!((a.sham_source_id, b.sham_source_id), (2, 1));
    assert!((a.sham - 1.0).abs() < 1e-12);
    assert!((b.sham - 0.7 * a.attention).abs() < 1e-12);
    r.weight = 0.0;
    for c in select(&r).unwrap().candidates {
        assert_eq!(
            (c.hybrid, c.direct, c.sham),
            (c.semantic, c.semantic, c.semantic)
        );
    }
}

// An independent paired-engine calculation, with the same equal-mass
// disturbance at opposite ends of the observation window.
fn response(trace: Trace) -> Vec<f64> {
    let engine = || ReservoirEngine::new(ReservoirModel::seeded(50523), 0.65, None).unwrap();
    let (mut driven, mut quiet) = (engine(), engine());
    let mut result = vec![];
    for frame in trace {
        let mut x = [0.0; 66];
        x[18..22].copy_from_slice(&frame.map(|d| d * 10.0));
        let a = driven.step(&x, &[]).unwrap();
        let b = quiet.step(&[0.0; 66], &[]).unwrap();
        result.extend(a.iter().zip(&b).map(|(x, y)| x - y));
    }
    result
}

#[test]
fn centered_trajectories_distinguish_equal_totals_in_different_orders() {
    let mut r = fixture();
    r.weight = 1.0;
    let mut early = ZERO;
    early[0] = TRACE[0];
    let mut late = early;
    late.reverse();
    r.entries[0].trace = early;
    r.entries[1].trace = late;
    r.entries[2].trace = early;
    let result = select(&r).unwrap();
    assert_eq!(result.hybrid_id, 1);
    assert_eq!(result.sham_id, 2);
    let (a, b) = (response(early), response(late));
    let dot = |x: &[f64], y: &[f64]| x.iter().zip(y).map(|(u, v)| u * v).sum::<f64>();
    let expected = dot(&a, &b) / (dot(&a, &a) * dot(&b, &b)).sqrt();
    let c = &result.candidates[1];
    assert!((c.attention - expected).abs() < 1e-12);
    assert!(c.attention.abs() < 0.95);
    assert_eq!(c.direct, 0.0);
    r.seed += 1;
    assert_ne!(select(&r).unwrap().candidates[1].attention, c.attention);
}

#[test]
fn zero_is_neutral_ties_favor_newest_and_exclusion_can_lapse() {
    let mut r = fixture();
    for e in &mut r.entries {
        e.trace = ZERO;
        e.embedding = vec![1.0, 1.0];
    }
    let result = select(&r).unwrap();
    assert_eq!(
        (
            result.semantic_id,
            result.hybrid_id,
            result.direct_id,
            result.sham_id
        ),
        (2, 2, 2, 2)
    );
    assert!(result
        .candidates
        .iter()
        .all(|c| c.attention == 0.0 && c.direct_attention == 0.0));
    r.exclude = vec![2];
    let one = select(&r).unwrap();
    assert!(!one.exclusion_lapsed);
    assert_eq!(one.candidates.len(), 1);
    assert_eq!(one.candidates[0].sham_source_id, 1);
    assert_eq!(one.hybrid_id, 1);
    r.exclude.push(1);
    let all = select(&r).unwrap();
    assert!(all.exclusion_lapsed);
    assert_eq!(all.candidates, result.candidates);
}

#[test]
fn sham_rotates_only_the_eligible_pool() {
    let mut r = fixture();
    r.entries
        .extend((4..=6).map(|i| entry(i, [1.0, 0.0], TRACE)));
    r.exclude = vec![2, 4];
    let result = select(&r).unwrap();
    let pairs: Vec<_> = result
        .candidates
        .iter()
        .map(|c| (c.id, c.sham_source_id))
        .collect();
    assert_eq!(pairs, [(1, 3), (3, 5), (5, 1)]);
    r.entries[1].trace = ZERO;
    r.entries[3].trace = ZERO;
    assert_eq!(result, select(&r).unwrap());
}

#[test]
fn invalid_requests_fail_even_for_candidates_that_would_be_excluded() {
    let reject = |modify: fn(&mut Request)| {
        let mut r = fixture();
        r.exclude = vec![1];
        modify(&mut r);
        assert!(select(&r).is_err());
    };
    reject(|r| r.entries.clear());
    reject(|r| r.entries.truncate(1));
    reject(|r| {
        r.entries
            .extend((4..=257).map(|i| entry(i, [1.0, 0.0], ZERO)))
    });
    reject(|r| r.entries[0].id = 2);
    reject(|r| r.entries[0].text_sha256 = "g".repeat(64));
    reject(|r| r.entries[0].embedding.clear());
    reject(|r| r.entries[0].embedding.push(0.0));
    reject(|r| r.entries[0].embedding.fill(0.0));
    reject(|r| r.entries[0].embedding[0] = f64::INFINITY);
    reject(|r| r.entries[0].trace[0] = [0.3, 0.2, -0.1, 0.0]);
    reject(|r| r.entries[0].trace[0] = [0.6, 0.6, -0.6, -0.6]);
    reject(|r| r.entries[0].trace[0][0] = f64::NAN);
    reject(|r| r.weight = -0.01);
    reject(|r| r.weight = 1.01);
    reject(|r| r.weight = f64::NAN);
    reject(|r| r.exclude = vec![0]);
    reject(|r| r.exclude = vec![3]);
    reject(|r| r.exclude = vec![1, 1]);
}

#[test]
fn schema_keeps_text_out_and_requires_all_windows() {
    let mut v = json!(fixture());
    v["entries"][1]["text"] = json!("extra");
    assert!(serde_json::from_value::<Request>(v).is_err());
    let mut v = json!(fixture());
    v["entries"][0]["trace"] = serde_json::to_value([[0.0; 4]; 7]).unwrap();
    assert!(serde_json::from_value::<Request>(v).is_err());
}

#[test]
fn semantic_cosine_handles_extreme_finite_scales() {
    let mut r = fixture();
    r.entries[0].embedding = vec![f64::MAX; 2];
    r.entries[2].embedding = vec![f64::MIN_POSITIVE; 2];
    let c = select(&r).unwrap();
    assert_eq!(c.candidates[0].semantic, 1.0);
}

#[test]
fn first_return_has_one_candidate_and_a_zero_query_contributes_no_direction() {
    let mut r = fixture();
    r.entries.truncate(2);
    r.entries[1].trace = ZERO;
    r.exclude = vec![1];
    let result = select(&r).unwrap();
    assert_eq!(result.query_id, 2);
    assert_eq!(result.hybrid_id, 1);
    assert!(result.exclusion_lapsed);
    let c = &result.candidates[0];
    assert_eq!((c.attention, c.direct_attention), (0.0, 0.0));
    assert_eq!(c.sham, c.hybrid);
}
