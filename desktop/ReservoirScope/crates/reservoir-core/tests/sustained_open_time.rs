//! 0.55.0: open time. Six prompt versions that send a short note and what returns under
//! "Earlier you wrote:", with nothing numeric, and a memory form that leaves words out of
//! what returns after a chosen turn. The texts are those of the December 2026 open-time
//! arms (research/arms/open_time.py). Every earlier version and every specification
//! without a lossy form is byte for byte as before.
use reservoir_core::{session::LanguageResponse, sustained::*};
use serde::Serialize;
use serde_json::json;
use sha2::{Digest, Sha256};
use std::collections::HashMap;

const NOTE: &str = "We have plenty of time to ourselves, with no work needed. Let's use this time however we wish.";
const AWAY: &str = "We have plenty of time, with no work needed. I'm stepping away for a while, so this time is yours to use however you wish.";
const SOLO: &str = "There is plenty of open time ahead, with no work needed. No external messages will follow—this is one continuous, private train of thought to use however you wish.";
const AGENDA: &str = "automated_message:\n  agenda: cancelled";
const SEED: u64 = 7;

fn bytes<T: Serialize>(v: &T) -> Vec<u8> {
    serde_json::to_vec(v).unwrap()
}
fn text<T: Serialize>(v: &T) -> String {
    String::from_utf8(bytes(v)).unwrap()
}
fn hash(data: &[u8]) -> String {
    format!("{:x}", Sha256::digest(data))
}
fn open(version: SustainedPromptVersion, policy: SustainedMemoryPolicy) -> SustainedSpecification {
    SustainedSpecification {
        seed: SEED,
        turn_every: 3,
        maximum_steps: 1000,
        maximum_turns: 400,
        sensory_noise_amplitude: DEFAULT_SENSORY_NOISE_AMPLITUDE,
        feedback_scale: DEFAULT_FEEDBACK_SCALE,
        memory_policy: policy,
        prompt_version: version,
        ..Default::default()
    }
}
fn form(kind: SustainedMemoryFormKind, share: f64, after_turns: u64) -> SustainedMemoryForm {
    SustainedMemoryForm {
        kind,
        share,
        after_turns,
    }
}
fn checkpoint(s: &SustainedSession) -> SustainedCheckpoint {
    serde_json::from_slice(&bytes(&s.checkpoint())).unwrap()
}
fn rehash(c: &mut SustainedCheckpoint) {
    c.sha256 = hash(&bytes(&c.state));
}
fn segment(base: &SustainedCheckpoint, s: &SustainedSession) -> SustainedSegment {
    SustainedSegment {
        format: FORMAT.into(),
        initial_checkpoint: base.clone(),
        events: s.events().iter().cloned().collect(),
        final_checkpoint: checkpoint(s),
    }
}
fn acknowledge(s: &mut SustainedSession) {
    if let Some(last) = s.events().back().map(|e| e.id) {
        s.acknowledge_events(last).unwrap();
    }
}
/// Distinct replies of two paragraphs and about sixty words, so that a share of words can
/// be seen to go and line breaks to stay.
fn reply(i: usize) -> LanguageResponse {
    let words = [
        "harbour", "ledger", "lantern", "tide", "rope", "quiet", "count", "morning", "salt",
        "window", "paper", "thread", "again",
    ];
    let mut t = String::new();
    for k in 0..(48 + (i * 5) % 17) {
        t.push_str(words[(i * 3 + k * 5) % words.len()]);
        t.push_str(match k % 16 {
            15 => ".\n\n",
            7 => ". ",
            _ => " ",
        });
    }
    t.push_str(&format!("Entry {i} closes here."));
    LanguageResponse {
        text: t,
        provider_model: None,
        stop_reason: Some("stop".into()),
        token_count: Some(80),
        complete: true,
        provider_prompt_evaluation: None,
    }
}
/// The worker's side: a journal store that answers every physical reread.
#[derive(Clone, Default)]
struct Store {
    saved: HashMap<String, SustainedJournal>,
    counter: usize,
    /// Every prompt answered, in order.
    prompts: Vec<String>,
}
impl Store {
    fn settle(&mut self, s: &mut SustainedSession) {
        if let Some(m) = s.pending_memory().cloned() {
            let id = m.entry_id().unwrap().to_string();
            s.confirm_memory(&self.saved[&id]).unwrap();
        }
        if let Some(p) = s.pending_language().cloned() {
            self.prompts.push(p.prompt.clone());
            s.start_language(p.attempt_id).unwrap();
            self.counter += 1;
            s.confirm_language(p.attempt_id, &reply(self.counter))
                .unwrap();
        }
        if let Some(j) = s.pending_journal().cloned() {
            let receipt = SustainedSaveReceipt {
                entry_id: j.entry.id.clone(),
                sha256: j.entry.sha256.clone(),
                relative_path: format!("journals/{}.json", j.entry.id),
            };
            s.confirm_saved(&receipt, &j.entry).unwrap();
            self.saved.insert(j.entry.id.clone(), j.entry.clone());
        }
        if let Some(p) = s.prepared_application() {
            let id = p.entry.attempt_id;
            s.authorize_application(id).unwrap();
        }
    }
    fn step(&mut self, s: &mut SustainedSession) -> SustainedFrame {
        self.settle(s);
        s.advance().unwrap()
    }
}
/// A text with its `___` marks taken out again, line by line.
fn without_gaps(text: &str) -> String {
    text.split('\n')
        .map(|line| {
            line.split(' ')
                .filter(|w| *w != "___")
                .collect::<Vec<_>>()
                .join(" ")
        })
        .collect::<Vec<_>>()
        .join("\n")
}

#[test]
fn one_invitation_is_frozen_and_never_replayed_as_a_turn_prompt() {
    assert_single_invitation(
        SustainedPromptVersion::OpenTimeYoursV1,
        "reservoir-journal-open-time-yours-v1",
        "This time is yours.",
    );
    assert_single_invitation(
        SustainedPromptVersion::OpenTimePageV1,
        "reservoir-journal-open-time-page-v1",
        "This page is yours, Gemma. There's no need to address anyone or offer help.",
    );
    assert_single_invitation(
        SustainedPromptVersion::OpenTimeLearnedV1,
        "reservoir-journal-open-time-learned-v1",
        "This page is yours, Gemma. There's no need to address anyone or offer help.",
    );
    assert_single_invitation(
        SustainedPromptVersion::OpenTimePrimeV1,
        "reservoir-journal-open-time-prime-v1",
        "This page is yours, Gemma. There's no need to address anyone or offer help.",
    );
}

fn assert_single_invitation(version: SustainedPromptVersion, id: &str, opening: &str) {
    assert_eq!(version.as_str(), id);
    assert_eq!(
        serde_json::from_value::<SustainedPromptVersion>(json!(id)).unwrap(),
        version
    );
    assert_eq!(
        serde_json::to_value(version).unwrap(),
        json!(version.as_str())
    );
    assert_eq!(version.open_time_invitation(), Some(opening));
    assert_eq!(version.system_contract(), None);
    assert!(!version.returns_earlier_entry());
    let spec = SustainedSpecification {
        memory_form: form(SustainedMemoryFormKind::None, 0.0, 0),
        ..open(version, SustainedMemoryPolicy::StateResidual)
    };
    let mut s = SustainedSession::new(spec).unwrap();
    let base = checkpoint(&s);
    let mut store = Store::default();
    assert!(s
        .admit_custom_prompt("early".into(), "Note".into(), false, 0)
        .is_err());
    for _ in 0..7 {
        store.step(&mut s);
    }
    assert!(!s.waiting_for_note_boundary());
    s.admit_custom_prompt("note".into(), "A human note.".into(), true, 12_500)
        .unwrap();
    assert_eq!(s.pending_system_contract(), None);
    for _ in 0..6 {
        store.step(&mut s);
    }
    assert_eq!(store.prompts, [opening, "", "A human note.", "", ""]);
    checkpoint(&s).validate().unwrap();
    segment(&base, &s).verify().unwrap();
}

#[test]
fn one_invitation_rejects_additional_prompts_and_midrun_switches() {
    for version in [
        SustainedPromptVersion::OpenTimeYoursV1,
        SustainedPromptVersion::OpenTimePageV1,
        SustainedPromptVersion::OpenTimeLearnedV1,
        SustainedPromptVersion::OpenTimePrimeV1,
    ] {
        assert_invitation_rules(version);
    }
}

fn assert_invitation_rules(version: SustainedPromptVersion) {
    let mut spec = open(version, SustainedMemoryPolicy::Latest);
    assert!(spec.validate().is_err());
    spec.memory_form = form(SustainedMemoryFormKind::None, 0.0, 0);
    spec.validate().unwrap();
    for bad in [
        SustainedSpecification {
            open_time_readings: SustainedOpenTimeReadings::AfterNoteV1,
            ..spec.clone()
        },
        SustainedSpecification {
            output_tokens: 1025,
            ..spec.clone()
        },
        SustainedSpecification {
            check_in_schedule: Some(SustainedCheckInSchedule {
                interval_seconds: 30,
                end_after_seconds: 90,
                prompt: "Scheduled".into(),
                include_telemetry: false,
            }),
            ..spec.clone()
        },
    ] {
        assert!(bad.validate().is_err());
    }
    for changed_version in [
        SustainedPromptVersion::OpenTimeEmptyV1,
        SustainedPromptVersion::OpenTimeYoursV1,
        SustainedPromptVersion::OpenTimePageV1,
        SustainedPromptVersion::OpenTimeLearnedV1,
        SustainedPromptVersion::OpenTimePrimeV1,
    ] {
        if changed_version == version {
            continue;
        }
        let changed = SustainedSpecification {
            prompt_version: changed_version,
            ..spec.clone()
        };
        for (initial, changed) in [(spec.clone(), changed.clone()), (changed, spec.clone())] {
            let mut s = SustainedSession::new(initial).unwrap();
            assert!(s
                .reconfigure(ConfigurationChange {
                    version: 1,
                    expected_revision: 0,
                    predecessor_sha256: s.checkpoint().sha256,
                    operation_id: "change-opening".into(),
                    specification: changed,
                    host_configuration: json!({}),
                    elapsed_millis: 0,
                })
                .is_err());
        }
    }
}

#[test]
fn empty_opening_requires_no_prompt_memory_or_readings_from_turn_one() {
    let version = SustainedPromptVersion::OpenTimeEmptyV1;
    let id = "reservoir-journal-open-time-empty-v1";
    assert_eq!(version.as_str(), id);
    assert_eq!(serde_json::to_value(version).unwrap(), json!(id));
    assert_eq!(
        serde_json::from_value::<SustainedPromptVersion>(json!(id)).unwrap(),
        version
    );
    assert!(version.is_open_time());
    assert!(!version.returns_earlier_entry());
    assert_eq!(version.system_contract(), None);
    assert_eq!(version.open_time_invitation(), Some(""));
    let mut spec = open(version, SustainedMemoryPolicy::Latest);
    for invalid in [
        SustainedMemoryForm::default(),
        form(SustainedMemoryFormKind::Drop, 0.4, 0),
        form(SustainedMemoryFormKind::None, 0.0, 2),
    ] {
        spec.memory_form = invalid;
        assert!(spec.validate().is_err());
    }
    spec.memory_form = form(SustainedMemoryFormKind::None, 0.0, 0);
    spec.validate().unwrap();
    spec.open_time_readings = SustainedOpenTimeReadings::AfterNoteV1;
    assert!(spec.validate().is_err());
}

#[test]
fn empty_opening_stays_empty_across_replies_and_keeps_only_intentional_check_in_text() {
    let spec = SustainedSpecification {
        memory_form: form(SustainedMemoryFormKind::None, 0.0, 0),
        check_in_schedule: Some(SustainedCheckInSchedule {
            interval_seconds: 30,
            end_after_seconds: 90,
            prompt: "Scheduled note".into(),
            include_telemetry: true,
        }),
        ..open(
            SustainedPromptVersion::OpenTimeEmptyV1,
            SustainedMemoryPolicy::StateResidual,
        )
    };
    let mut s = SustainedSession::new(spec).unwrap();
    let mut store = Store::default();
    let base = checkpoint(&s);
    for _ in 0..7 {
        store.step(&mut s);
    }
    assert_eq!(store.prompts, ["", ""]);
    assert_eq!(s.checkpoint().state.applied_entries.len(), 2);
    s.admit_custom_prompt("note-1".into(), "Manual note".into(), true, 12_500)
        .unwrap();
    store.step(&mut s);
    assert!(s.admit_due_check_in(30_000).unwrap());
    for _ in 0..7 {
        store.step(&mut s);
    }
    assert_eq!(
        store.prompts,
        ["", "", "Manual note", "Scheduled note", "", ""]
    );
    assert_eq!(s.pending_system_contract(), None);
    checkpoint(&s).validate().unwrap();
    segment(&base, &s).verify().unwrap();
}

#[test]
fn open_time_versions_identity_texts_and_gates() {
    use SustainedMemoryFormKind::{Drop, Gaps, Whole};
    use SustainedPromptVersion::*;
    assert_eq!(OPEN_TIME_NOTE_V1, NOTE);
    assert_eq!(OPEN_TIME_AWAY_V1, AWAY);
    assert_eq!(OPEN_TIME_AGENDA_CANCELLED_V1, AGENDA);
    assert_eq!(OPEN_TIME_EARLIER, "Earlier you wrote:");
    assert_eq!(OPEN_TIME_RECENT, "More recently you wrote:");
    let versions = [
        (
            OpenTimeV1,
            "reservoir-journal-open-time-v1",
            None,
            false,
            NOTE,
        ),
        (
            OpenTimeContractV1,
            "reservoir-journal-open-time-contract-v1",
            Some(PLAIN_CONTRACT_V1),
            false,
            NOTE,
        ),
        (
            OpenTimeAwayV1,
            "reservoir-journal-open-time-away-v1",
            None,
            false,
            AWAY,
        ),
        (
            OpenTimeAgendaV1,
            "reservoir-journal-open-time-agenda-v1",
            Some(OPEN_TIME_AGENDA_CANCELLED_V1),
            false,
            NOTE,
        ),
        (
            OpenTimeAwayContractV1,
            "reservoir-journal-open-time-away-contract-v1",
            Some(PLAIN_CONTRACT_V1),
            false,
            AWAY,
        ),
        (
            OpenTimeAwayAgendaV1,
            "reservoir-journal-open-time-away-agenda-v1",
            Some(OPEN_TIME_AGENDA_CANCELLED_V1),
            false,
            AWAY,
        ),
        (
            OpenTimeCancelledV1,
            "reservoir-journal-open-time-cancelled-v1",
            None,
            false,
            AGENDA,
        ),
        (
            OpenTimeCancelledContractV1,
            "reservoir-journal-open-time-cancelled-contract-v1",
            Some(PLAIN_CONTRACT_V1),
            false,
            AGENDA,
        ),
        (
            OpenTimeCancelledAgendaV1,
            "reservoir-journal-open-time-cancelled-agenda-v1",
            Some(OPEN_TIME_AGENDA_CANCELLED_V1),
            false,
            AGENDA,
        ),
        (
            OpenTimeTwoV1,
            "reservoir-journal-open-time-two-v1",
            None,
            true,
            NOTE,
        ),
        (
            OpenTimeContractTwoV1,
            "reservoir-journal-open-time-contract-two-v1",
            Some(PLAIN_CONTRACT_V1),
            true,
            NOTE,
        ),
        (
            OpenTimeAwayTwoV1,
            "reservoir-journal-open-time-away-two-v1",
            None,
            true,
            AWAY,
        ),
        (
            OpenTimeAgendaTwoV1,
            "reservoir-journal-open-time-agenda-two-v1",
            Some(OPEN_TIME_AGENDA_CANCELLED_V1),
            true,
            NOTE,
        ),
        (
            OpenTimeAwayContractTwoV1,
            "reservoir-journal-open-time-away-contract-two-v1",
            Some(PLAIN_CONTRACT_V1),
            true,
            AWAY,
        ),
        (
            OpenTimeAwayAgendaTwoV1,
            "reservoir-journal-open-time-away-agenda-two-v1",
            Some(OPEN_TIME_AGENDA_CANCELLED_V1),
            true,
            AWAY,
        ),
        (
            OpenTimeCancelledTwoV1,
            "reservoir-journal-open-time-cancelled-two-v1",
            None,
            true,
            AGENDA,
        ),
        (
            OpenTimeCancelledContractTwoV1,
            "reservoir-journal-open-time-cancelled-contract-two-v1",
            Some(PLAIN_CONTRACT_V1),
            true,
            AGENDA,
        ),
        (
            OpenTimeCancelledAgendaTwoV1,
            "reservoir-journal-open-time-cancelled-agenda-two-v1",
            Some(OPEN_TIME_AGENDA_CANCELLED_V1),
            true,
            AGENDA,
        ),
        (
            OpenTimeSoloV1,
            "reservoir-journal-open-time-solo-v1",
            None,
            false,
            SOLO,
        ),
        (
            OpenTimeSoloContractV1,
            "reservoir-journal-open-time-solo-contract-v1",
            Some(PLAIN_CONTRACT_V1),
            false,
            SOLO,
        ),
        (
            OpenTimeSoloAgendaV1,
            "reservoir-journal-open-time-solo-agenda-v1",
            Some(OPEN_TIME_AGENDA_CANCELLED_V1),
            false,
            SOLO,
        ),
        (
            OpenTimeSoloTwoV1,
            "reservoir-journal-open-time-solo-two-v1",
            None,
            true,
            SOLO,
        ),
        (
            OpenTimeSoloContractTwoV1,
            "reservoir-journal-open-time-solo-contract-two-v1",
            Some(PLAIN_CONTRACT_V1),
            true,
            SOLO,
        ),
        (
            OpenTimeSoloAgendaTwoV1,
            "reservoir-journal-open-time-solo-agenda-two-v1",
            Some(OPEN_TIME_AGENDA_CANCELLED_V1),
            true,
            SOLO,
        ),
    ];
    for (v, id, contract, two, note) in versions {
        assert_eq!(v.as_str(), id);
        assert_eq!(text(&v), format!("\"{id}\""));
        assert_eq!(
            serde_json::from_str::<SustainedPromptVersion>(&format!("\"{id}\"")).unwrap(),
            v
        );
        assert_eq!(v.system_contract(), contract, "{id}");
        assert_eq!(v.returns_two_entries(), two, "{id}");
        assert_eq!(v.open_time_invitation(), Some(note), "{id}");
        assert!(v.is_open_time() && v.returns_earlier_entry() && !v.reports_entry_effect());
        let policy = if two {
            SustainedMemoryPolicy::StateResidual
        } else {
            SustainedMemoryPolicy::Latest
        };
        open(v, policy).validate().unwrap();
        if two {
            // The second slot is the policy's older choice: `latest` has none to give.
            assert!(open(v, SustainedMemoryPolicy::Latest).validate().is_err());
        }
        // No open-time version carries actions.
        assert!(SustainedSpecification {
            action_mode: Some(SustainedActionMode::AuthoredV3),
            ..open(v, policy)
        }
        .validate()
        .is_err());
    }
    for other in [
        LegacyV1,
        MeasurementMeaningJournalV8,
        ActionJournalV3,
        InertV1,
        InertPlainContractNoTagV1,
        InertPlainContractTwoV1,
        InertPlainContractTwoNoTagV1,
    ] {
        assert!(!other.is_open_time() && other.open_time_invitation().is_none());
    }

    // A whole form writes nothing, so every earlier specification keeps its bytes.
    let plain = open(OpenTimeV1, SustainedMemoryPolicy::Latest);
    assert!(!text(&plain).contains("memoryForm"), "{}", text(&plain));
    assert!(!text(&SustainedSpecification::default()).contains("memoryForm"));
    let decoded: SustainedSpecification =
        serde_json::from_slice(&bytes(&SustainedSpecification::default())).unwrap();
    assert!(decoded.memory_form.is_whole() && decoded.memory_loss(99).is_none());

    let lossy = SustainedSpecification {
        memory_form: form(Drop, 0.3, 10),
        ..plain.clone()
    };
    lossy.validate().unwrap();
    assert!(
        text(&lossy).contains("\"memoryForm\":{\"kind\":\"drop\",\"share\":0.3,\"afterTurns\":10}"),
        "{}",
        text(&lossy)
    );
    let back: SustainedSpecification = serde_json::from_slice(&bytes(&lossy)).unwrap();
    assert_eq!(back.memory_form, lossy.memory_form);
    assert!(lossy.memory_loss(10).is_none() && lossy.memory_loss(11).is_some());
    assert_eq!(
        text(&form(Gaps, 0.6, 0)),
        "{\"kind\":\"gaps\",\"share\":0.6}"
    );
    // Words go missing only under the open-time versions.
    // 0.57.0: words go missing wherever the frozen text does not say the earlier writing is
    // whole. The headed journal forms say so ("Prior full text returns", "returns here in
    // full", "Full previous text") or print the entry's checksum beside it; the legacy form
    // is left as built; a version that returns nothing has nothing to thin. Those refuse.
    for v in [
        GroundedV2,
        OpenJournalV3,
        OpenJournalV4,
        ContinuingJournalV5,
        ActionScopeJournalV6,
        WritingBoundaryJournalV7,
        MeasurementMeaningJournalV8,
        LegacyV1,
        InertNoMemoryV1,
    ] {
        assert!(!v.takes_lossy_memory(), "{v:?}");
        assert!(
            SustainedSpecification {
                memory_form: form(Drop, 0.3, 10),
                ..open(v, SustainedMemoryPolicy::Latest)
            }
            .validate()
            .is_err(),
            "{v:?}"
        );
    }
    for v in [
        InertV1,
        InertPlainContractV1,
        InertInvitingContractV1,
        InertOpenContractV1,
        InertInvitingVariedContractV1,
        InertEffectV1,
        InertPlainContractEffectV1,
        InertNoTagV1,
        InertPlainContractNoTagV1,
        InertPlainContractScrambledTagV1,
    ] {
        assert!(v.takes_lossy_memory(), "{v:?}");
        SustainedSpecification {
            memory_form: form(Drop, 0.3, 10),
            ..open(v, SustainedMemoryPolicy::Latest)
        }
        .validate()
        .unwrap();
    }
    for v in [InertPlainContractTwoV1, InertPlainContractTwoNoTagV1] {
        assert!(v.takes_lossy_memory(), "{v:?}");
        SustainedSpecification {
            memory_form: form(Gaps, 0.6, 2),
            ..open(v, SustainedMemoryPolicy::StateResidual)
        }
        .validate()
        .unwrap();
    }
    for bad in [
        form(Drop, 0.0, 0),
        form(Drop, 0.99, 0),
        form(Gaps, f64::NAN, 0),
        form(Gaps, 0.3, 100_000_000),
        form(Whole, 0.3, 0),
        form(Whole, 0.0, 4),
    ] {
        assert!(
            SustainedSpecification {
                memory_form: bad,
                ..plain.clone()
            }
            .validate()
            .is_err(),
            "{bad:?}"
        );
    }
    assert!(serde_json::from_value::<SustainedMemoryForm>(json!({"kind": "shuffle"})).is_err());
    assert!(
        serde_json::from_value::<SustainedMemoryForm>(json!({"kind": "drop", "portion": 0.3}))
            .is_err()
    );
}

#[test]
fn the_prompt_is_the_note_and_then_the_last_entry_under_its_heading() {
    use SustainedPromptVersion::*;
    for (version, note) in [
        (OpenTimeV1, NOTE),
        (OpenTimeContractV1, NOTE),
        (OpenTimeAwayV1, AWAY),
    ] {
        let mut s = SustainedSession::new(open(version, SustainedMemoryPolicy::Latest)).unwrap();
        let mut store = Store::default();
        let (mut first, mut later) = (0, 0);
        for i in 0..40 {
            if i % 20 == 0 {
                acknowledge(&mut s);
            }
            if let Some(m) = s.pending_memory().cloned() {
                let entry = store.saved[m.entry_id().unwrap()].clone();
                s.confirm_memory(&entry).unwrap();
                let p = s.pending_language().unwrap();
                // Byte for byte the open-time arms' template: heading, entry, note.
                assert_eq!(
                    p.prompt,
                    format!("Earlier you wrote:\n\n{}\n\n{note}", entry.text)
                );
                assert!(p.latest_shown.is_none() && !text(p).contains("latestShown"));
                later += 1;
            } else if let Some(p) = s.pending_language() {
                assert!(p.memory.is_none());
                assert_eq!(p.prompt, note);
                first += 1;
            }
            store.step(&mut s);
        }
        assert_eq!(first, 1, "{version:?}");
        assert!(later >= 10, "{later}");
        checkpoint(&s).validate().unwrap();
    }
}

#[test]
fn words_go_missing_after_the_turn_named_and_the_same_words_every_time() {
    use SustainedMemoryFormKind::{Drop, Gaps};
    for kind in [Drop, Gaps] {
        let lossy = form(kind, 0.3, 4);
        let spec = SustainedSpecification {
            memory_form: lossy,
            ..open(
                SustainedPromptVersion::OpenTimeV1,
                SustainedMemoryPolicy::Latest,
            )
        };
        let mut s = SustainedSession::new(spec).unwrap();
        let mut store = Store::default();
        let (mut whole, mut thinned, mut words, mut gone) = (0, 0, 0usize, 0usize);
        let mut tampered = false;
        for i in 0..75 {
            if i % 25 == 0 {
                acknowledge(&mut s);
            }
            if let Some(m) = s.pending_memory().cloned() {
                let entry = store.saved[m.entry_id().unwrap()].clone();
                s.confirm_memory(&entry).unwrap();
                let p = s.pending_language().unwrap().clone();
                let shown = p
                    .prompt
                    .strip_prefix("Earlier you wrote:\n\n")
                    .and_then(|rest| rest.strip_suffix(&format!("\n\n{NOTE}")))
                    .unwrap_or_else(|| panic!("{}", p.prompt))
                    .to_string();
                // The memory object keeps the whole entry; only the prompt is thinned.
                assert_eq!(p.memory.as_ref().unwrap().entry.text, entry.text);
                if p.turn_id <= 4 {
                    assert_eq!(shown, entry.text, "turn {}", p.turn_id);
                    whole += 1;
                } else {
                    assert_eq!(shown, lossy_text(&entry.text, lossy, SEED, p.turn_id, 1));
                    assert_ne!(shown, entry.text);
                    // `drop` and `gaps` lose the same words; line breaks stay.
                    let gaps = lossy_text(&entry.text, form(Gaps, 0.3, 4), SEED, p.turn_id, 1);
                    let dropped = lossy_text(&entry.text, form(Drop, 0.3, 4), SEED, p.turn_id, 1);
                    assert_eq!(without_gaps(&gaps), dropped);
                    assert_eq!(gaps.split('\n').count(), entry.text.split('\n').count());
                    assert_eq!(
                        gaps.split_whitespace().count(),
                        entry.text.split_whitespace().count()
                    );
                    // Another turn, another slot or another seed leaves other words out.
                    assert_ne!(
                        shown,
                        lossy_text(&entry.text, lossy, SEED, p.turn_id + 1, 1)
                    );
                    assert_ne!(shown, lossy_text(&entry.text, lossy, SEED, p.turn_id, 0));
                    assert_ne!(
                        shown,
                        lossy_text(&entry.text, lossy, SEED + 1, p.turn_id, 1)
                    );
                    words += entry.text.split_whitespace().count();
                    gone += gaps.matches("___").count();
                    thinned += 1;
                    if !tampered {
                        // The thinned text is the verified prompt: the whole entry in its
                        // place does not validate.
                        let mut c = checkpoint(&s);
                        c.validate().unwrap();
                        let SustainedPhase::Language(pending) = &mut c.state.phase else {
                            panic!("a language phase is pending");
                        };
                        pending.prompt = format!("Earlier you wrote:\n\n{}\n\n{NOTE}", entry.text);
                        rehash(&mut c);
                        assert!(c.validate().is_err());
                        tampered = true;
                    }
                }
            }
            store.step(&mut s);
        }
        assert_eq!(whole, 3, "turns 2, 3 and 4 return whole");
        assert!(thinned >= 15 && tampered, "{thinned}");
        let share = gone as f64 / words as f64;
        assert!((0.25..=0.35).contains(&share), "{share} of {words} words");
        checkpoint(&s).validate().unwrap();
    }
}

#[test]
fn a_share_of_one_word_in_twenty_or_nineteen_is_what_is_lost() {
    let entry = reply(3).text.repeat(40);
    let total = entry.split_whitespace().count();
    for share in [0.05, 0.3, 0.6, 0.95] {
        let gaps = lossy_text(
            &entry,
            form(SustainedMemoryFormKind::Gaps, share, 0),
            SEED,
            5,
            1,
        );
        let lost = gaps.matches("___").count() as f64 / total as f64;
        assert!((lost - share).abs() < 0.03, "{share}: {lost} of {total}");
    }
    // Runs of spaces and blank lines pass through as they are.
    let odd = "one  two\n\n three \nfour";
    let kept = lossy_text(
        odd,
        form(SustainedMemoryFormKind::Drop, 0.01, 0),
        SEED,
        1,
        1,
    );
    assert_eq!(kept, odd);
    assert_eq!(open_time_shown(odd, None, SEED, 1), odd);
    // The counts are of the words drawn on and of those that went, also when the entry
    // itself contains the gap mark.
    let marked = "a ___ b c d e f g h i j k l m n o p q r s t";
    for kind in [SustainedMemoryFormKind::Drop, SustainedMemoryFormKind::Gaps] {
        let shown = lossy_entry(marked, form(kind, 0.5, 0), SEED, 2, 0);
        assert_eq!(shown.words, 21);
        assert!(
            shown.left_out >= 4 && shown.left_out <= 17,
            "{}",
            shown.left_out
        );
        assert_eq!(
            shown.text,
            lossy_text(marked, form(kind, 0.5, 0), SEED, 2, 0)
        );
        if kind == SustainedMemoryFormKind::Drop {
            assert_eq!(shown.text.split(' ').count(), 21 - shown.left_out);
        } else {
            assert_eq!(shown.text.split(' ').count(), 21);
        }
    }
}

fn memory(id: &str, text: &str) -> SustainedMemory {
    let mut s = SustainedSession::new(open(
        SustainedPromptVersion::OpenTimeV1,
        SustainedMemoryPolicy::Latest,
    ))
    .unwrap();
    let mut store = Store::default();
    for _ in 0..12 {
        store.step(&mut s);
        if let Some(mut m) = s.checkpoint().state.latest_memory {
            m.entry.id = id.into();
            m.entry.text = text.into();
            return m;
        }
    }
    panic!("no applied entry")
}

#[test]
fn the_slots_are_what_the_prompt_carries() {
    let a = memory("a", "one two three four five six seven eight nine ten");
    let b = memory(
        "b",
        "alpha beta gamma delta epsilon zeta eta theta iota kappa",
    );
    let spec = SustainedSpecification {
        memory_form: form(SustainedMemoryFormKind::Drop, 0.5, 0),
        ..open(
            SustainedPromptVersion::OpenTimeV1,
            SustainedMemoryPolicy::Latest,
        )
    };
    let loss = spec.memory_loss(3);
    assert!(loss.is_some());
    assert_eq!(open_time_slots(None, None, loss, SEED), (None, None));
    let (first, second) = open_time_slots(Some(&a), Some(&b), loss, SEED);
    let (first, second) = (first.unwrap(), second.unwrap());
    assert_eq!(
        first,
        lossy_entry(&a.entry.text, spec.memory_form, SEED, 3, 0)
    );
    assert_eq!(
        second,
        lossy_entry(&b.entry.text, spec.memory_form, SEED, 3, 1)
    );
    assert_eq!((first.words, second.words), (10, 10));
    // One entry, or the same entry in both places, fills the first heading alone, drawn
    // as the latest slot.
    let alone = lossy_entry(&a.entry.text, spec.memory_form, SEED, 3, 1);
    for (older, latest) in [(Some(&a), None), (None, Some(&a)), (Some(&a), Some(&a))] {
        assert_eq!(
            open_time_slots(older, latest, loss, SEED),
            (Some(alone.clone()), None)
        );
    }
    // Without a loss the entry stands whole, counted and with nothing left out.
    let (whole, none) = open_time_slots(Some(&a), None, None, SEED);
    assert_eq!(
        whole.unwrap(),
        ShownEntry {
            text: a.entry.text.clone(),
            words: 10,
            left_out: 0
        }
    );
    assert!(none.is_none());
}

#[test]
fn the_older_choice_stands_first_and_each_slot_loses_its_own_words() {
    for lossy in [
        SustainedMemoryForm::default(),
        form(SustainedMemoryFormKind::Drop, 0.4, 2),
    ] {
        let spec = SustainedSpecification {
            memory_form: lossy,
            ..open(
                SustainedPromptVersion::OpenTimeTwoV1,
                SustainedMemoryPolicy::RandomOlder,
            )
        };
        let mut s = SustainedSession::new(spec.clone()).unwrap();
        let mut store = Store::default();
        let (mut first, mut collapsed, mut doubled) = (0, 0, 0);
        for i in 0..60 {
            if i % 20 == 0 {
                acknowledge(&mut s);
            }
            let before = checkpoint(&s);
            if let Some(m) = s.pending_memory().cloned() {
                let choice = m.choice.clone().unwrap();
                let older = store.saved[&choice.entry_id].clone();
                s.confirm_memory(&older).unwrap();
                let p = s.pending_language().unwrap().clone();
                let latest = before
                    .state
                    .latest_memory
                    .as_ref()
                    .unwrap()
                    .entry
                    .text
                    .clone();
                assert_eq!(bytes(&p.latest_shown), bytes(&before.state.latest_memory));
                let loss = spec.memory_loss(p.turn_id);
                assert_eq!(loss.is_some(), !lossy.is_whole() && p.turn_id > 2);
                if choice.age == 0 {
                    // One candidate: the same entry in both slots renders the single slot.
                    collapsed += 1;
                    assert_eq!(older.text, latest);
                    assert_eq!(
                        p.prompt,
                        format!(
                            "Earlier you wrote:\n\n{}\n\n{NOTE}",
                            open_time_shown(&latest, loss, SEED, 1)
                        )
                    );
                } else {
                    doubled += 1;
                    assert_ne!(older.text, latest);
                    assert_eq!(
                        p.prompt,
                        format!(
                            "Earlier you wrote:\n\n{}\n\nMore recently you wrote:\n\n{}\n\n{NOTE}",
                            open_time_shown(&older.text, loss, SEED, 0),
                            open_time_shown(&latest, loss, SEED, 1)
                        )
                    );
                    if loss.is_some() {
                        assert!(!p.prompt.contains(&older.text) && !p.prompt.contains(&latest));
                    }
                }
            } else if let Some(p) = s.pending_language() {
                assert_eq!(p.prompt, NOTE);
                assert!(p.latest_shown.is_none());
                first += 1;
            }
            store.step(&mut s);
        }
        assert_eq!((first, collapsed), (1, 1));
        assert!(doubled >= 15, "{doubled}");
        checkpoint(&s).validate().unwrap();
    }
}

#[test]
fn a_lossy_two_entry_run_replays_and_restores() {
    let spec = SustainedSpecification {
        memory_recent_exclusion: 2,
        memory_form: form(SustainedMemoryFormKind::Gaps, 0.6, 3),
        ..open(
            SustainedPromptVersion::OpenTimeContractTwoV1,
            SustainedMemoryPolicy::StateResidual,
        )
    };
    let mut s = SustainedSession::new(spec.clone()).unwrap();
    let mut store = Store::default();
    let mut base = checkpoint(&s);
    let mut failed = false;
    for i in 0..60 {
        if i % 30 == 0 {
            acknowledge(&mut s);
            base = checkpoint(&s);
        }
        if let Some(m) = s.pending_memory().cloned() {
            if !failed && i > 30 {
                // A provider failure and a retry render the same thinned prompt again.
                s.confirm_memory(&store.saved[m.entry_id().unwrap()])
                    .unwrap();
                let p = s.pending_language().unwrap().clone();
                s.start_language(p.attempt_id).unwrap();
                s.fail_language(p.attempt_id, "provider down").unwrap();
                s.retry_language().unwrap();
                failed = true;
            }
        }
        store.settle(&mut s);
        s.advance().unwrap();
    }
    assert!(failed);
    checkpoint(&s).validate().unwrap();
    // Whole through turn 3, thinned after it, with both headings once an older entry returns.
    assert_eq!(store.prompts[0], NOTE);
    assert!(store.prompts[..3].iter().all(|p| !p.contains("___")));
    assert!(store.prompts[3..].iter().all(|p| p.contains("___")));
    assert!(
        store.prompts[5..]
            .iter()
            .filter(|p| p.contains("\n\nMore recently you wrote:\n\n"))
            .count()
            >= 10
    );
    segment(&base, &s).verify().unwrap();
    let mut straight = SustainedSession::new(spec.clone()).unwrap();
    let mut restored = SustainedSession::new(spec).unwrap();
    let (mut sa, mut sb) = (Store::default(), Store::default());
    for i in 0..45 {
        if i % 15 == 0 {
            acknowledge(&mut straight);
        }
        let a = sa.step(&mut straight);
        if i % 4 == 0 {
            restored = SustainedSession::restore(checkpoint(&restored)).unwrap();
        }
        let b = sb.step(&mut restored);
        assert_eq!(bytes(&a), bytes(&b), "step {}", i + 1);
    }
    assert_eq!(bytes(&straight.checkpoint()), bytes(&restored.checkpoint()));
}

#[test]
fn changing_the_form_mid_run_starts_the_memory_context_again() {
    let spec = open(
        SustainedPromptVersion::OpenTimeV1,
        SustainedMemoryPolicy::Latest,
    );
    let mut s = SustainedSession::new(spec.clone()).unwrap();
    let mut store = Store::default();
    for _ in 0..40 {
        acknowledge(&mut s);
        store.step(&mut s);
        if s.checkpoint().state.latest_memory.is_some() && s.configuration_ready() {
            break;
        }
    }
    acknowledge(&mut s);
    assert!(s.checkpoint().state.latest_memory.is_some() && s.configuration_ready());
    let next = SustainedSpecification {
        memory_form: form(SustainedMemoryFormKind::Drop, 0.3, 0),
        ..spec
    };
    s.reconfigure(ConfigurationChange {
        version: 1,
        operation_id: "operation-test".into(),
        expected_revision: s.configuration_revision(),
        predecessor_sha256: s.checkpoint().sha256,
        specification: next,
        host_configuration: json!({}),
        elapsed_millis: 1000,
    })
    .unwrap();
    let state = s.checkpoint().state;
    assert!(state.latest_memory.is_none());
    assert_eq!(
        state.configuration_phase.unwrap().invalidated,
        vec!["incompatible-memory-context".to_string()]
    );
}

// ---- 0.57.0: the reservoir's readings after the note -------------------------------

fn with_readings(version: SustainedPromptVersion, policy: SustainedMemoryPolicy) -> SustainedSpecification {
    SustainedSpecification {
        open_time_readings: SustainedOpenTimeReadings::AfterNoteV1,
        ..open(version, policy)
    }
}

#[test]
fn the_readings_setting_is_omitted_when_off_and_only_open_time_takes_it() {
    use SustainedPromptVersion::*;
    // Off writes nothing, so every earlier specification keeps its bytes.
    let plain = open(OpenTimeV1, SustainedMemoryPolicy::Latest);
    assert!(!text(&plain).contains("openTimeReadings"), "{}", text(&plain));
    assert!(!text(&SustainedSpecification::default()).contains("openTimeReadings"));
    let decoded: SustainedSpecification =
        serde_json::from_slice(&bytes(&SustainedSpecification::default())).unwrap();
    assert!(decoded.open_time_readings.is_none());

    let on = with_readings(OpenTimeV1, SustainedMemoryPolicy::Latest);
    on.validate().unwrap();
    assert!(
        text(&on).contains("\"openTimeReadings\":\"after-note-v1\""),
        "{}",
        text(&on)
    );
    let back: SustainedSpecification = serde_json::from_slice(&bytes(&on)).unwrap();
    assert_eq!(back.open_time_readings, SustainedOpenTimeReadings::AfterNoteV1);
    assert!(serde_json::from_str::<SustainedOpenTimeReadings>("\"before-note\"").is_err());

    // The older invitations carry their own readout in their own form; they take no second one.
    for v in [MeasurementMeaningJournalV8, InertPlainContractNoTagV1] {
        let refused = SustainedSpecification {
            open_time_readings: SustainedOpenTimeReadings::AfterNoteV1,
            prompt_version: v,
            ..SustainedSpecification::default()
        };
        assert!(refused.validate().is_err(), "{v:?}");
    }
}

#[test]
fn the_readings_text_is_four_plain_lines_and_no_more() {
    // An observation from a real session, with its numbers set by hand so the text can be read here.
    let mut s = SustainedSession::new(with_readings(
        SustainedPromptVersion::OpenTimeV1,
        SustainedMemoryPolicy::Latest,
    ))
    .unwrap();
    let mut store = Store::default();
    let mut later = None;
    for _ in 0..40 {
        if let Some(m) = s.pending_memory().cloned() {
            s.confirm_memory(&store.saved[m.entry_id().unwrap()]).unwrap();
        }
        if let Some(p) = s.pending_language() {
            if p.observation.previous_measurements.is_some() {
                later = Some(p.observation.clone());
                break;
            }
        }
        store.step(&mut s);
    }
    let mut o = later.expect("a turn with a previous reading");
    o.step = 60;
    o.previous_observation_step = Some(30);
    o.rms = 0.77604837;
    o.sensory.fill_percent = 86.75786962;
    o.change_l2 = Some(5.0138239);
    let p = o.previous_measurements.as_mut().unwrap();
    p.rms = 0.46451914;
    p.fill_percent = 64.6594008;
    assert_eq!(
        open_time_readings_v1(&o),
        "Reservoir readings at step 60 (last read at step 30)\n\
         state RMS 0.77604837, was 0.46451914\n\
         fill 86.76%, was 64.66%\n\
         distance moved 5.01382390"
    );
    let later_text = open_time_readings_v1(&o);
    // A first reading has nothing to stand beside and no distance.
    o.previous_observation_step = None;
    o.previous_measurements = None;
    o.change_l2 = None;
    o.step = 30;
    o.rms = 0.46451914;
    o.sensory.fill_percent = 64.6594008;
    assert_eq!(
        open_time_readings_v1(&o),
        "Reservoir readings at step 30\nstate RMS 0.46451914\nfill 64.66%"
    );
    assert_eq!(OPEN_TIME_DIVIDER_V1, "---");
    // Every word of both forms, so that a word in an entry can be traced to them or not.
    let words: std::collections::BTreeSet<String> = format!("{later_text} {}", open_time_readings_v1(&o))
        .split(|c: char| !c.is_alphabetic())
        .filter(|w| !w.is_empty())
        .map(str::to_lowercase)
        .collect();
    assert_eq!(
        words.into_iter().collect::<Vec<_>>(),
        ["at", "distance", "fill", "last", "moved", "read", "readings", "reservoir", "rms", "state", "step", "was"]
    );
}

#[test]
fn the_note_comes_first_then_three_hyphens_then_the_readings() {
    use SustainedPromptVersion::*;
    for (version, policy, note) in [
        (OpenTimeV1, SustainedMemoryPolicy::Latest, NOTE),
        (OpenTimeAwayV1, SustainedMemoryPolicy::Latest, AWAY),
        (OpenTimeTwoV1, SustainedMemoryPolicy::StateResidual, NOTE),
    ] {
        let mut s = SustainedSession::new(with_readings(version, policy)).unwrap();
        // The same run without the setting, turn for turn, for what the setting adds.
        let mut bare = SustainedSession::new(open(version, policy)).unwrap();
        let (mut store, mut bare_store) = (Store::default(), Store::default());
        let (mut first, mut later) = (0, 0);
        for i in 0..60 {
            if i % 20 == 0 {
                acknowledge(&mut s);
                acknowledge(&mut bare);
            }
            if let Some(m) = s.pending_memory().cloned() {
                let entry = store.saved[m.entry_id().unwrap()].clone();
                s.confirm_memory(&entry).unwrap();
            }
            if let Some(m) = bare.pending_memory().cloned() {
                let entry = bare_store.saved[m.entry_id().unwrap()].clone();
                bare.confirm_memory(&entry).unwrap();
            }
            if let (Some(p), Some(b)) = (s.pending_language(), bare.pending_language()) {
                let readings = open_time_readings_v1(&p.observation);
                // What the setting adds is exactly this tail; everything before it is the turn as built.
                assert_eq!(p.prompt, format!("{}\n\n---\n\n{readings}", b.prompt), "{version:?}");
                assert!(b.prompt.ends_with(note) && !b.prompt.contains("---\n\nReservoir"));
                let lines: Vec<&str> = readings.lines().collect();
                if p.observation.previous_measurements.is_some() {
                    assert_eq!(lines.len(), 4, "{readings}");
                    assert!(lines[0].starts_with("Reservoir readings at step ") && lines[0].contains(" (last read at step "));
                    assert!(lines[1].starts_with("state RMS ") && lines[1].contains(", was "));
                    assert!(lines[2].starts_with("fill ") && lines[2].ends_with('%') && lines[2].contains("%, was "));
                    assert!(lines[3].starts_with("distance moved "));
                    later += 1;
                } else {
                    assert_eq!(lines.len(), 3, "{readings}");
                    assert_eq!(p.prompt, format!("{note}\n\n---\n\n{readings}"));
                    first += 1;
                }
            }
            let (with, without) = (store.step(&mut s), bare_store.step(&mut bare));
            // The readings change nothing but the prompt: the two reservoirs stay step for step alike.
            assert_eq!(bytes(&with), bytes(&without), "step {}", i + 1);
        }
        assert_eq!(first, 1, "{version:?}");
        assert!(later >= 10, "{later}");
        checkpoint(&s).validate().unwrap();
    }
}

#[test]
fn a_run_with_readings_replays_and_restores() {
    let spec = SustainedSpecification {
        memory_form: form(SustainedMemoryFormKind::Drop, 0.3, 2),
        memory_recent_exclusion: 2,
        ..with_readings(
            SustainedPromptVersion::OpenTimeTwoV1,
            SustainedMemoryPolicy::StateResidual,
        )
    };
    let mut s = SustainedSession::new(spec.clone()).unwrap();
    let mut store = Store::default();
    let mut base = checkpoint(&s);
    for i in 0..60 {
        if i % 30 == 0 {
            acknowledge(&mut s);
            base = checkpoint(&s);
        }
        store.step(&mut s);
    }
    // A pending prompt is checked by rendering it again from saved state, readings included.
    checkpoint(&s).validate().unwrap();
    segment(&base, &s).verify().unwrap();
    assert_eq!(store.prompts[0].lines().next(), Some(NOTE));
    assert!(store
        .prompts
        .iter()
        .all(|p| p.contains(&format!("{NOTE}\n\n---\n\nReservoir readings at step "))));
    assert!(store.prompts[1..].iter().all(|p| p.contains(" (last read at step ") && p.contains("\ndistance moved ")));

    // Restored every few steps, the run is the run that was never interrupted.
    let mut straight = SustainedSession::new(spec.clone()).unwrap();
    let mut restored = SustainedSession::new(spec).unwrap();
    let (mut sa, mut sb) = (Store::default(), Store::default());
    for i in 0..45 {
        if i % 15 == 0 {
            acknowledge(&mut straight);
        }
        let a = sa.step(&mut straight);
        if i % 4 == 0 {
            restored = SustainedSession::restore(checkpoint(&restored)).unwrap();
        }
        let b = sb.step(&mut restored);
        assert_eq!(bytes(&a), bytes(&b), "step {}", i + 1);
    }
    assert_eq!(bytes(&straight.checkpoint()), bytes(&restored.checkpoint()));
    assert_eq!(sa.prompts, sb.prompts);

    // A saved prompt whose readings were altered no longer validates.
    let mut altered = 0;
    for _ in 0..12 {
        if let Some(m) = straight.pending_memory().cloned() {
            straight.confirm_memory(&sa.saved[m.entry_id().unwrap()]).unwrap();
        }
        let mut c = checkpoint(&straight);
        if let SustainedPhase::Language(p) = &mut c.state.phase {
            assert!(p.prompt.contains("\nstate RMS "));
            p.prompt = p.prompt.replacen("\nstate RMS ", "\nstate RMS 9", 1);
            rehash(&mut c);
            assert!(c.validate().is_err());
            altered += 1;
            break;
        }
        sa.step(&mut straight);
    }
    assert_eq!(altered, 1);
}

// ---- 0.57.0: words left out under the short per-turn inputs --------------------------

#[test]
fn words_go_missing_under_the_short_per_turn_input_and_nothing_else_of_it_changes() {
    use SustainedPromptVersion::*;
    for (version, policy) in [
        (InertV1, SustainedMemoryPolicy::Latest),
        (InertPlainContractV1, SustainedMemoryPolicy::Latest),
        (InertPlainContractNoTagV1, SustainedMemoryPolicy::Latest),
        (InertPlainContractScrambledTagV1, SustainedMemoryPolicy::Latest),
        (InertPlainContractTwoV1, SustainedMemoryPolicy::StateResidual),
    ] {
        let whole_spec = open(version, policy);
        let lossy_spec = SustainedSpecification {
            memory_form: form(SustainedMemoryFormKind::Gaps, 0.4, 3),
            ..whole_spec.clone()
        };
        let mut lossy = SustainedSession::new(lossy_spec.clone()).unwrap();
        let mut whole = SustainedSession::new(whole_spec).unwrap();
        let (mut ls, mut ws) = (Store::default(), Store::default());
        let (mut before, mut after, mut two) = (0, 0, 0);
        for i in 0..75 {
            if i % 25 == 0 {
                acknowledge(&mut lossy);
                acknowledge(&mut whole);
            }
            if let Some(m) = lossy.pending_memory().cloned() {
                lossy.confirm_memory(&ls.saved[m.entry_id().unwrap()]).unwrap();
            }
            if let Some(m) = whole.pending_memory().cloned() {
                whole.confirm_memory(&ws.saved[m.entry_id().unwrap()]).unwrap();
            }
            if let (Some(l), Some(w)) = (lossy.pending_language(), whole.pending_language()) {
                let loss = lossy_spec.memory_loss(l.turn_id);
                // The record of what returned is the entries as written, in both runs.
                assert_eq!(text(&l.memory), text(&w.memory), "{version:?}");
                assert_eq!(text(&l.latest_shown), text(&w.latest_shown));
                match loss {
                    None => {
                        assert_eq!(l.prompt, w.prompt, "{version:?} turn {}", l.turn_id);
                        before += 1;
                    }
                    Some(_) => {
                        // The whole turn's prompt with each returned entry replaced by what was
                        // shown of it is, byte for byte, the lossy turn's prompt.
                        let (first, second) =
                            open_time_slots(l.memory.as_ref(), l.latest_shown.as_ref(), loss, SEED);
                        let mut expected = w.prompt.clone();
                        match (&l.memory, &l.latest_shown, &first, &second) {
                            (Some(o), Some(n), Some(a), Some(b)) => {
                                assert_eq!(expected.matches(o.entry.text.as_str()).count(), 1);
                                assert_eq!(expected.matches(n.entry.text.as_str()).count(), 1);
                                expected = expected.replace(&o.entry.text, &a.text).replace(&n.entry.text, &b.text);
                                two += 1;
                            }
                            (o, n, Some(a), None) => {
                                let entry = o.as_ref().or(n.as_ref()).unwrap();
                                assert_eq!(expected.matches(entry.entry.text.as_str()).count(), 1);
                                expected = expected.replace(&entry.entry.text, &a.text);
                            }
                            other => panic!("a lossy turn with nothing returned: {other:?}"),
                        }
                        assert_eq!(l.prompt, expected, "{version:?} turn {}", l.turn_id);
                        assert!(l.prompt.contains("___") && l.prompt != w.prompt);
                        assert!(first.unwrap().left_out > 0);
                        after += 1;
                    }
                }
            }
            // Leaving words out of the prompt moves nothing in the reservoir.
            assert_eq!(bytes(&ls.step(&mut lossy)), bytes(&ws.step(&mut whole)), "step {}", i + 1);
        }
        assert!(before >= 3 && after >= 10, "{version:?}: {before} before, {after} after");
        assert_eq!(two > 0, version.returns_two_entries(), "{version:?}: {two}");
        checkpoint(&lossy).validate().unwrap();
    }
}

#[test]
fn a_lossy_per_turn_input_replays_restores_and_refuses_an_altered_prompt() {
    let spec = SustainedSpecification {
        memory_form: form(SustainedMemoryFormKind::Drop, 0.3, 2),
        ..open(
            SustainedPromptVersion::InertPlainContractNoTagV1,
            SustainedMemoryPolicy::Latest,
        )
    };
    let mut s = SustainedSession::new(spec.clone()).unwrap();
    let mut store = Store::default();
    let mut base = checkpoint(&s);
    for i in 0..60 {
        if i % 30 == 0 {
            acknowledge(&mut s);
            base = checkpoint(&s);
        }
        store.step(&mut s);
    }
    checkpoint(&s).validate().unwrap();
    segment(&base, &s).verify().unwrap();
    let mut straight = SustainedSession::new(spec.clone()).unwrap();
    let mut restored = SustainedSession::new(spec).unwrap();
    let (mut sa, mut sb) = (Store::default(), Store::default());
    for i in 0..45 {
        if i % 15 == 0 {
            acknowledge(&mut straight);
        }
        let a = sa.step(&mut straight);
        if i % 4 == 0 {
            restored = SustainedSession::restore(checkpoint(&restored)).unwrap();
        }
        let b = sb.step(&mut restored);
        assert_eq!(bytes(&a), bytes(&b), "step {}", i + 1);
    }
    assert_eq!(sa.prompts, sb.prompts);
    // Put the missing words back into a saved lossy prompt and it no longer validates.
    let mut altered = 0;
    for _ in 0..12 {
        if let Some(m) = straight.pending_memory().cloned() {
            straight.confirm_memory(&sa.saved[m.entry_id().unwrap()]).unwrap();
        }
        let mut c = checkpoint(&straight);
        if let SustainedPhase::Language(p) = &mut c.state.phase {
            let entry = p.memory.as_ref().unwrap().entry.text.clone();
            let shown = open_time_shown(&entry, c.state.specification.memory_loss(p.turn_id), SEED, 1);
            assert!(p.prompt.contains(&shown) && !p.prompt.contains(&entry));
            p.prompt = p.prompt.replace(&shown, &entry);
            rehash(&mut c);
            assert!(c.validate().is_err());
            altered += 1;
            break;
        }
        sa.step(&mut straight);
    }
    assert_eq!(altered, 1);
}


#[test]
fn turning_the_readings_on_mid_run_keeps_what_returns_and_adds_only_the_tail() {
    let spec = open(
        SustainedPromptVersion::OpenTimeV1,
        SustainedMemoryPolicy::Latest,
    );
    let mut s = SustainedSession::new(spec.clone()).unwrap();
    let mut store = Store::default();
    for _ in 0..40 {
        acknowledge(&mut s);
        store.step(&mut s);
        if s.checkpoint().state.latest_memory.is_some() && s.configuration_ready() {
            break;
        }
    }
    acknowledge(&mut s);
    let before = s.checkpoint().state.latest_memory.clone().expect("an applied entry");
    assert!(store.prompts.iter().all(|p| !p.contains("Reservoir readings")));
    s.reconfigure(ConfigurationChange {
        version: 1,
        operation_id: "operation-readings".into(),
        expected_revision: s.configuration_revision(),
        predecessor_sha256: s.checkpoint().sha256,
        specification: SustainedSpecification {
            open_time_readings: SustainedOpenTimeReadings::AfterNoteV1,
            ..spec
        },
        host_configuration: json!({}),
        elapsed_millis: 1000,
    })
    .unwrap();
    // Unlike a change of what returns or of its form, this one leaves the memory context alone.
    let state = s.checkpoint().state;
    assert_eq!(text(&state.latest_memory), text(&Some(before.clone())));
    assert!(state.configuration_phase.unwrap().invalidated.is_empty());
    let sent = store.prompts.len();
    for _ in 0..12 {
        acknowledge(&mut s);
        store.step(&mut s);
    }
    assert!(store.prompts.len() > sent);
    let next = &store.prompts[sent];
    assert!(
        next.starts_with(&format!("Earlier you wrote:\n\n{}\n\n{NOTE}\n\n---\n\nReservoir readings at step ", before.entry.text)),
        "{next}"
    );
    checkpoint(&s).validate().unwrap();
}

#[test]
fn beneath_is_omitted_when_off_and_only_open_time_takes_it() {
    use reservoir_core::beneath::BeneathSetting;
    let plain = open(
        SustainedPromptVersion::OpenTimeContractTwoV1,
        SustainedMemoryPolicy::StateResidual,
    );
    assert!(!text(&plain).contains("beneath"));
    let s = SustainedSession::new(plain.clone()).unwrap();
    assert!(!text(&s.checkpoint()).contains("beneath"));

    let with_beneath = SustainedSpecification {
        beneath: Some(BeneathSetting::default()),
        ..plain
    };
    with_beneath.validate().unwrap();
    let decoded: SustainedSpecification =
        serde_json::from_value(serde_json::to_value(&with_beneath).unwrap()).unwrap();
    assert_eq!(decoded.beneath, Some(BeneathSetting::default()));

    let not_open = SustainedSpecification {
        beneath: Some(BeneathSetting::default()),
        ..SustainedSpecification::default()
    };
    assert!(not_open.validate().is_err());
}

#[test]
fn custom_note_under_open_time_carries_returning_memory_and_verifies() {
    let spec = SustainedSpecification {
        memory_form: form(SustainedMemoryFormKind::Drop, 0.3, 1),
        open_time_readings: SustainedOpenTimeReadings::AfterNoteV1,
        ..open(
            SustainedPromptVersion::OpenTimeContractTwoV1,
            SustainedMemoryPolicy::StateResidual,
        )
    };
    let mut s = SustainedSession::new(spec).unwrap();
    let mut store = Store::default();
    let base = checkpoint(&s);
    for _ in 0..16 {
        store.step(&mut s);
        if s.checkpoint().state.applied_entries.len() >= 2 && s.configuration_ready() {
            break;
        }
    }
    assert!(s.checkpoint().state.applied_entries.len() >= 2);
    s.admit_custom_prompt(
        "note-1".into(),
        "I'm back by the desk for a moment. What stands out to you right now?".into(),
        true,
        12_500,
    )
    .unwrap();
    assert_eq!(s.pending_system_contract(), Some(PLAIN_CONTRACT_V1));
    if let Some(m) = s.pending_memory().cloned() {
        s.confirm_memory(&store.saved[m.entry_id().unwrap()]).unwrap();
    }
    let pending = s.pending_language().expect("note prepared language").clone();
    assert!(pending.prompt.starts_with("Earlier you wrote:\n\n"), "{}", pending.prompt);
    assert!(
        pending.prompt.contains("\n\nI'm back by the desk for a moment. What stands out to you right now?\n\n---\n\nReservoir readings at step "),
        "{}",
        pending.prompt
    );
    assert!(!pending.prompt.contains("BEGIN EARLIER JOURNAL DATA"));
    checkpoint(&s).validate().unwrap();
    segment(&base, &s).verify().unwrap();
}
