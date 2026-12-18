//! The core's beneath module against its Python twin. The fixture is written by
//! `probes/beneath_parity_fixture.py` over `research/arms/beneath_reference.py`; these tests
//! replay the same scripts and compare every recorded number:
//! - from set starting states (no burn-in), four 30-step turns, coupled and isolated: always run;
//! - from the core's own 1200-step preparation, four 60-step turns: `--ignored`, before a release
//!   (about two minutes in a debug build, where the eigensolver is slow).
use reservoir_core::beneath::{self, BeneathConfig, Bridge, Start};
use serde_json::Value;

/// The twin sums matrix products in numpy's order and the core in its own, so the reservoirs'
/// states may differ in their last bits; everything else is built identically. The reservoirs
/// shrink such differences rather than amplify them (largest seen: 1.4e-14).
const TOLERANCE: f64 = 1e-9;

fn fixture() -> Value {
    serde_json::from_str(include_str!("fixtures/beneath-parity.json")).unwrap()
}

struct Worst {
    diff: f64,
    at: String,
}

impl Worst {
    fn new() -> Self {
        Self {
            diff: 0.0,
            at: String::new(),
        }
    }
    fn check(&mut self, at: &str, ours: f64, theirs: f64) {
        let d = (ours - theirs).abs();
        assert!(d.is_finite(), "{at}: non-finite ({ours} against {theirs})");
        if d > self.diff {
            self.diff = d;
            self.at = at.to_owned();
        }
    }
    fn all(&mut self, at: &str, ours: &[f64], theirs: &Value) {
        let theirs = floats(theirs);
        assert_eq!(ours.len(), theirs.len(), "{at}: lengths differ");
        for (i, (a, b)) in ours.iter().zip(&theirs).enumerate() {
            self.check(&format!("{at}[{i}]"), *a, *b);
        }
    }
    fn assert_within(&self, what: &str) {
        eprintln!(
            "{what}: largest difference {:.3e} at {}",
            self.diff, self.at
        );
        assert!(
            self.diff <= TOLERANCE,
            "{what}: the core and its Python twin differ by {:.3e} at {}",
            self.diff,
            self.at
        );
    }
}

fn floats(v: &Value) -> Vec<f64> {
    v.as_array()
        .unwrap_or_else(|| panic!("not an array: {v}"))
        .iter()
        .map(|x| x.as_f64().unwrap())
        .collect()
}

fn replay(fixture: &Value, cases: &Value, starts: &[Start], worst: &mut Worst) {
    let width = fixture["width"].as_u64().unwrap() as usize;
    let nu = fixture["nu"].as_f64().unwrap();
    let directions: Vec<Vec<f64>> = fixture["directions"]
        .as_array()
        .unwrap()
        .iter()
        .map(floats)
        .collect();
    let traces: Vec<Vec<f64>> = fixture["traces"]
        .as_array()
        .unwrap()
        .iter()
        .map(floats)
        .collect();
    for case in cases.as_array().unwrap() {
        let config: BeneathConfig = serde_json::from_value(case["config"].clone()).unwrap();
        let name = format!("{:?}", config.coupling);
        let mut bridge = Bridge::new(config, width, starts).unwrap();
        for turn in case["turns"].as_array().unwrap() {
            let t = turn["turn"].as_u64().unwrap() as u32;
            let at = format!("{name} turn {t}");
            if t >= 3 {
                let rates = bridge.absorb(t - 2, &directions[(t - 3) as usize]).unwrap();
                worst.all(&format!("{at} rates"), &rates, &turn["rates"]);
            }
            let composed = bridge.compose();
            assert_eq!(
                composed.active_vessels as u64,
                turn["activeVessels"].as_u64().unwrap(),
                "{at} active vessels"
            );
            worst.all(
                &format!("{at} weights"),
                &composed.weights,
                &turn["weights"],
            );
            worst.check(
                &format!("{at} amplitude"),
                composed.amplitude,
                turn["amplitude"].as_f64().unwrap(),
            );
            worst.check(
                &format!("{at} strength"),
                composed.strength,
                turn["strength"].as_f64().unwrap(),
            );
            worst.all(
                &format!("{at} direction"),
                &composed.direction,
                &turn["direction"],
            );
            let theirs = turn["sources"].as_object().unwrap();
            assert_eq!(composed.sources.len(), theirs.len(), "{at} source count");
            for (k, v) in &composed.sources {
                worst.check(
                    &format!("{at} source {k}"),
                    *v,
                    theirs[&k.to_string()].as_f64().unwrap(),
                );
            }
            let push = composed.vector(nu).unwrap_or_default();
            worst.all(&format!("{at} push"), &push, &turn["push"]);
            let fills = bridge.advance(Some(&traces[(t - 1) as usize])).unwrap();
            for (k, row) in fills.iter().enumerate() {
                let fifth: Vec<f64> = row.iter().step_by(5).copied().collect();
                worst.all(
                    &format!("{at} fills {k}"),
                    &fifth,
                    &turn["fillsEveryFifth"][k],
                );
            }
            let last: Vec<f64> = fills.iter().map(|row| *row.last().unwrap()).collect();
            worst.all(&format!("{at} last fills"), &last, &turn["fillsLast"]);
            if turn.get("x").is_some() {
                worst.all(&format!("{at} x"), &bridge.state.x, &turn["x"]);
                worst.all(&format!("{at} v"), &bridge.state.v, &turn["v"]);
            }
        }
    }
}

#[test]
fn the_core_replays_the_python_twin_from_set_starts() {
    let fixture = fixture();
    assert_eq!(fixture["format"], "beneath-parity-v1");
    let starts = beneath::set_starts(fixture["setStartsSeed"].as_u64().unwrap());
    let mut worst = Worst::new();
    replay(&fixture, &fixture["setCases"], &starts, &mut worst);
    worst.assert_within("beneath parity from set starts");
}

#[test]
#[ignore = "about two minutes in a debug build; run with --ignored before a release"]
fn the_core_replays_the_python_twin_from_its_own_preparation() {
    let fixture = fixture();
    let starts = beneath::prepare(fixture["burninSteps"].as_u64().unwrap() as usize).unwrap();
    let mut worst = Worst::new();
    for (k, (ours, theirs)) in starts
        .iter()
        .zip(fixture["starts"].as_array().unwrap())
        .enumerate()
    {
        worst.check(
            &format!("start {k} fill"),
            ours.fill,
            theirs["fill"].as_f64().unwrap(),
        );
        worst.all(&format!("start {k} x"), &ours.x, &theirs["x"]);
        worst.all(&format!("start {k} v"), &ours.v, &theirs["v"]);
        let trace: f64 = (0..beneath::NODES)
            .map(|i| ours.cov[i * beneath::NODES + i])
            .sum();
        worst.check(
            &format!("start {k} cov trace"),
            trace,
            theirs["covTrace"].as_f64().unwrap(),
        );
    }
    replay(&fixture, &fixture["cases"], &starts, &mut worst);
    worst.assert_within("beneath parity from the core's preparation");
}

#[test]
fn the_fixed_matrices_match_the_twin() {
    let fixture = fixture();
    let m = &fixture["matrices"];
    let weights: f64 = (0..beneath::RESERVOIRS)
        .flat_map(|k| {
            beneath::raw_weights(beneath::SEEDS[k])
                .into_iter()
                .map(move |w| w * beneath::CRITICAL_GAINS[k])
        })
        .sum();
    let (fast, axon) = beneath::beam(700_200);
    let fast_sum: f64 = fast.iter().sum();
    let axon_sum: f64 = axon.iter().sum();
    for (ours, key) in [
        (weights, "weightsSum"),
        (fast_sum, "beamFastSum"),
        (axon_sum, "beamAxonSum"),
    ] {
        let theirs = m[key].as_f64().unwrap();
        assert!(
            (ours - theirs).abs() <= 1e-9 * theirs.abs().max(1.0),
            "{key}: core {ours}, twin {theirs}"
        );
    }
}
