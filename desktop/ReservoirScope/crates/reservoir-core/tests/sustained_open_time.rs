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
const AWAY: &str = "We have plenty of time, with no work needed. I'm stepping away for a while, so this time is yours to use however you wish. I'll read whatever you leave when I'm back.";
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
fn open_time_versions_identity_texts_and_gates() {
    use SustainedMemoryFormKind::{Drop, Gaps, Whole};
    use SustainedPromptVersion::*;
    assert_eq!(OPEN_TIME_NOTE_V1, NOTE);
    assert_eq!(OPEN_TIME_AWAY_V1, AWAY);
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
    for v in [MeasurementMeaningJournalV8, InertPlainContractNoTagV1] {
        assert!(SustainedSpecification {
            memory_form: form(Drop, 0.3, 10),
            ..open(v, SustainedMemoryPolicy::Latest)
        }
        .validate()
        .is_err());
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
