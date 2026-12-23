//! 0.55.0: open time through the host. The memory form travels in the configuration and
//! the manifest; a session runs, verifies, exports and resumes; and each journal's detail
//! carries what the turn showed of a returned entry beside the entry as written.
use super::*;
use reservoir_core::sustained::{
    SustainedActionMode, SustainedMemoryFormKind, SustainedOpenTimeReadings, OPEN_TIME_NOTE_V1,
    PLAIN_CONTRACT_V1,
};

fn lossy(kind: SustainedMemoryFormKind, share: f64, after_turns: u64) -> SustainedMemoryForm {
    SustainedMemoryForm {
        kind,
        share,
        after_turns,
    }
}
fn open_time(steps: u64, turn: u64) -> SustainedConfig {
    SustainedConfig {
        prompt_version: SustainedPromptVersion::OpenTimeTwoV1,
        memory_policy: SustainedMemoryPolicy::StateResidual,
        memory_recent_exclusion: 2,
        memory_form: lossy(SustainedMemoryFormKind::Drop, 0.3, 3),
        ..config(steps, turn)
    }
}
/// Distinct entries of two paragraphs and some sixty words.
fn entry(i: usize) -> LanguageResponse {
    let words = [
        "harbour", "ledger", "lantern", "tide", "rope", "quiet", "count", "morning", "salt",
        "window", "paper", "thread", "again",
    ];
    let mut text = String::new();
    for k in 0..(48 + (i * 5) % 17) {
        text.push_str(words[(i * 3 + k * 5) % words.len()]);
        text.push_str(match k % 16 {
            15 => ".\n\n",
            7 => ". ",
            _ => " ",
        });
    }
    text.push_str(&format!("Entry {i} closes here."));
    LanguageResponse { text, ..answer() }
}
/// Drives the session, answering each request with the next distinct entry and keeping
/// every prompt and system message as dispatched.
fn write_all(s: &SustainedState, epoch: u64) -> Vec<(String, Option<&'static str>)> {
    let mut sent = Vec::new();
    loop {
        match s.worker_boundary(epoch).unwrap() {
            Work::Provider(p, _, _permit) => {
                let system = s
                    .lock()
                    .unwrap()
                    .active
                    .as_ref()
                    .unwrap()
                    .engine
                    .pending_system_contract();
                sent.push((p.prompt.clone(), system));
                s.settle(epoch, p.attempt_id, Ok(entry(sent.len())), None, 1)
                    .unwrap();
            }
            Work::Embedding(..) => panic!("surface fixture unexpectedly requested embedding"),
            Work::Continue(_) => {}
            Work::Done => return sent,
        }
    }
}
fn words(text: &str) -> usize {
    text.split_whitespace().count()
}

#[test]
fn create_and_close_wait_while_the_writer_reset_is_pending() {
    let d = tempfile::tempdir().unwrap();
    let state = SustainedState::new(d.path().join("store"));
    state.lock().unwrap().awaiting_idle_reset = true;
    assert!(!state.authorize_clean_close());
    assert!(!state.finish_close(false).unwrap());
    let result = state.create("concurrent".into(), config(60, 3));
    assert_eq!(result.err().unwrap().category, "busy");
    assert!(state.lock().unwrap().active.is_none());
}

fn empty_opening_config() -> SustainedConfig {
    let mut cfg = config(13, 3);
    cfg.prompt_version = SustainedPromptVersion::OpenTimeEmptyV1;
    cfg.memory_form = SustainedMemoryForm {
        kind: SustainedMemoryFormKind::None,
        ..Default::default()
    };
    cfg.language = LanguageConfiguration {
        backend: LanguageKind::Ollama,
        endpoint: Some("http://127.0.0.1:11435".into()),
        model: Some("owned-fixture:exact".into()),
        ..Default::default()
    };
    cfg
}

#[test]
fn empty_opening_reset_failure_leaves_no_run_and_releases_creation() {
    let d = tempfile::tempdir().unwrap();
    let root = d.path().join("store");
    let state = SustainedState::new(root.clone());
    let mut cfg = empty_opening_config();
    cfg.language.endpoint = Some("http://127.0.0.1:11434".into());
    cfg.validate().unwrap();
    let rejected = state.create("blank".into(), cfg).err().unwrap();
    assert_eq!(rejected.category, "configuration");
    assert!(!root.exists());
    assert!(state
        .get("checking".into(), None)
        .unwrap()
        .summary
        .is_none());
    let accepted = state.create("standard".into(), config(60, 3)).unwrap();
    assert_eq!(accepted.summary.unwrap().generation, "1");
}

fn empty_stop() -> LanguageResponse {
    LanguageResponse {
        text: String::new(),
        complete: true,
        provider_model: Some("owned-fixture:exact".into()),
        stop_reason: Some(crate::model_transport::EMPTY_STOP.into()),
        token_count: Some(0),
        provider_prompt_evaluation: None,
    }
}
fn mock_writer(cfg: SustainedConfig) -> (tempfile::TempDir, SustainedState, SustainedSummary, u64) {
    let dir = tempfile::tempdir().unwrap();
    let state = SustainedState::new(dir.path().join("store"));
    // Check the endpoint without contacting it. Drive the worker synchronously.
    let summary = state
        .create_with_reset("mock".into(), cfg, None, |cfg, _| {
            crate::model_transport::validate_continuous_writer(cfg)
        })
        .unwrap()
        .summary
        .unwrap();
    let epoch = arm(&state);
    (dir, state, summary, epoch)
}
fn next_request(
    s: &SustainedState,
    epoch: u64,
) -> Box<reservoir_core::sustained::SustainedPendingLanguage> {
    for _ in 0..8 {
        match s.worker_boundary(epoch).unwrap() {
            Work::Provider(p, _, _) => return p,
            Work::Continue(_) => {}
            _ => panic!("expected the next scheduled writing opportunity"),
        }
    }
    panic!("no scheduled opportunity")
}

fn one_invitation_config(version: SustainedPromptVersion) -> SustainedConfig {
    let mut cfg = empty_opening_config();
    cfg.prompt_version = version;
    cfg.output_tokens = 1024;
    cfg.language.context_tokens = Some(8192);
    cfg.language.thinking = Some(false);
    cfg
}

fn next_invitation_request(
    s: &SustainedState,
    epoch: u64,
    session: &SustainedSummary,
    manual: bool,
) -> Box<reservoir_core::sustained::SustainedPendingLanguage> {
    for _ in 0..8 {
        match s.worker_boundary(epoch).unwrap() {
            Work::Provider(p, sampling, _) => {
                assert_eq!(sampling.system, None);
                let invitation = sampling.invitation.unwrap();
                assert_eq!(
                    Some(invitation.kind),
                    session.config.prompt_version.continuous_invitation()
                );
                assert_eq!(invitation.session, session.session_id);
                assert_eq!(invitation.human_note, manual);
                assert_eq!(p.check_in.is_some(), manual);
                return p;
            }
            Work::Continue(_) => {}
            _ => panic!("expected a continuous writing opportunity"),
        }
    }
    panic!("no writing opportunity")
}

#[test]
fn one_invitation_checks_the_writer_and_queues_an_early_note_after_silence() {
    check_early_note(
        SustainedPromptVersion::OpenTimeYoursV1,
        ContinuousInvitation::Yours,
    );
    check_early_note(
        SustainedPromptVersion::OpenTimePageV1,
        ContinuousInvitation::OpenPage,
    );
    check_early_note(
        SustainedPromptVersion::OpenTimeLearnedV1,
        ContinuousInvitation::Learned,
    );
    check_early_note(
        SustainedPromptVersion::OpenTimePrimeV1,
        ContinuousInvitation::Prime,
    );
}

fn check_early_note(version: SustainedPromptVersion, expected: ContinuousInvitation) {
    let opening = version.open_time_invitation().unwrap();
    let dir = tempfile::tempdir().unwrap();
    let s = SustainedState::new(dir.path().join("store"));
    let mut cfg = one_invitation_config(version);
    cfg.language.endpoint = Some("http://127.0.0.1:11434".into());
    assert!(cfg.validate().is_err());
    let session = s
        .create_with_reset(
            "mock".into(),
            one_invitation_config(version),
            None,
            |_, invitation| {
                assert_eq!(invitation, Some(expected));
                Ok(())
            },
        )
        .unwrap()
        .summary
        .unwrap();
    let epoch = arm(&s);
    // We drive the worker below. Leave a note identical to the opening,
    // before the first scheduled turn. Only the note gets a human marker.
    s.lock().unwrap().active.as_mut().unwrap().worker_active = true;
    s.send_note(
        "early".into(),
        &session.session_id,
        &session.generation,
        opening.into(),
        true,
    )
    .unwrap();
    let p = next_invitation_request(&s, epoch, &session, false);
    assert_eq!(p.prompt, opening);
    s.settle(epoch, p.attempt_id, Ok(empty_stop()), None, 3)
        .unwrap();
    let p = next_invitation_request(&s, epoch, &session, true);
    assert_eq!(p.prompt, opening);
    assert!(!p.check_in.as_ref().unwrap().include_telemetry);
    s.settle(epoch, p.attempt_id, Ok(entry(2)), None, 3)
        .unwrap();
    let p = next_invitation_request(&s, epoch, &session, false);
    assert!(p.prompt.is_empty());
    let capped = LanguageResponse {
        provider_model: p.configuration.model.clone(),
        token_count: Some(1024),
        stop_reason: Some("scope_turn_limit".into()),
        ..entry(3)
    };
    s.settle(epoch, p.attempt_id, Ok(capped), None, 3).unwrap();
    let p = next_invitation_request(&s, epoch, &session, false);
    assert!(p.prompt.is_empty());
    s.settle(epoch, p.attempt_id, Ok(empty_stop()), None, 3)
        .unwrap();
    let saved = s.shared.store.verify(&session.session_id).unwrap();
    assert_eq!(saved.report.empty_stop_turns, [1, 4]);
    assert_eq!(saved.report.journal_count, 2);
    let rows = s.shared.store.journal_index(&session.session_id).unwrap();
    let journal = |index: usize| {
        s.journal(
            "detail".into(),
            &session.session_id,
            &session.generation,
            &rows[index].entry_id,
        )
        .unwrap()
        .journal
    };
    let cap = journal(0);
    assert_eq!(cap["stopReason"], "scope_turn_limit");
    assert_eq!(cap["tokenCount"], 1024);
    assert_eq!(cap["text"], entry(3).text);
    assert_eq!(cap["prompt"], "");
    let note = journal(1);
    assert_eq!(note["prompt"], opening);
    assert_eq!(note["observationSupplied"], false);
    assert!(note["checkIn"].is_object());
}

#[test]
fn one_invitation_resumes_after_a_silent_opening_without_starting_over() {
    for version in [
        SustainedPromptVersion::OpenTimeYoursV1,
        SustainedPromptVersion::OpenTimePageV1,
        SustainedPromptVersion::OpenTimeLearnedV1,
        SustainedPromptVersion::OpenTimePrimeV1,
    ] {
        check_resume_after_silence(version);
    }
}

fn check_resume_after_silence(version: SustainedPromptVersion) {
    let (dir, s, session, epoch) = mock_writer(one_invitation_config(version));
    let p = next_invitation_request(&s, epoch, &session, false);
    s.pause("pause".into(), &session.session_id, &session.generation)
        .unwrap();
    s.settle(epoch, p.attempt_id, Ok(empty_stop()), None, 3)
        .unwrap();
    let summary = s.get("summary".into(), None).unwrap().summary.unwrap();
    drop(s);
    let reopened = SustainedState::new(dir.path().join("store"));
    let restored = reopened
        .resume(
            "restore".into(),
            &summary.session_id,
            &summary.generation,
            &summary.revision,
        )
        .unwrap()
        .summary
        .unwrap();
    assert_eq!(restored.config.prompt_version, version);
    assert_eq!(restored.empty_stop_turns, [1]);
    assert_ne!(restored.generation, summary.generation);
    let epoch = arm(&reopened);
    let p = next_invitation_request(&reopened, epoch, &session, false);
    assert_eq!(p.turn_id, 2);
    assert!(p.prompt.is_empty());
}

#[test]
fn one_invitation_rejects_an_unverified_limit_or_a_truncated_generation() {
    for version in [
        SustainedPromptVersion::OpenTimeYoursV1,
        SustainedPromptVersion::OpenTimePageV1,
        SustainedPromptVersion::OpenTimeLearnedV1,
        SustainedPromptVersion::OpenTimePrimeV1,
    ] {
        check_rejected_limit(version);
    }
}

fn check_rejected_limit(version: SustainedPromptVersion) {
    for case in ["wrong mode", "wrong count", "missing model", "truncation"] {
        let mut cfg = one_invitation_config(version);
        let mut response = LanguageResponse {
            provider_model: cfg.language.model.clone(),
            token_count: Some(1024),
            stop_reason: Some("scope_turn_limit".into()),
            ..entry(1)
        };
        match case {
            "wrong mode" => cfg.prompt_version = SustainedPromptVersion::OpenTimeEmptyV1,
            "wrong count" => response.token_count = Some(1023),
            "missing model" => response.provider_model = None,
            "truncation" => response.stop_reason = Some("length".into()),
            _ => unreachable!(),
        }
        let (_dir, s, session, epoch) = mock_writer(cfg);
        let p = next_request(&s, epoch);
        s.settle(epoch, p.attempt_id, Ok(response), None, 3)
            .unwrap();
        let saved = s.shared.store.verify(&session.session_id).unwrap();
        assert!(
            matches!(saved.checkpoint.state.phase, SustainedPhase::Blocked(_)),
            "{case}"
        );
        assert_eq!(saved.report.journal_count, 0, "{case}");
    }
}

fn quiet_window() -> LanguageResponse {
    LanguageResponse {
        stop_reason: Some(crate::model_transport::QUIET_WINDOW.into()),
        provider_prompt_evaluation: Some(
            reservoir_core::session::ProviderPromptEvaluation::Reported { count: 0 },
        ),
        ..empty_stop()
    }
}

#[test]
fn prime_keeps_idle_windows_distinct_from_sampled_stops_across_pause_and_resume() {
    let (dir, s, session, epoch) = mock_writer(one_invitation_config(
        SustainedPromptVersion::OpenTimePrimeV1,
    ));
    let first = next_invitation_request(&s, epoch, &session, false);
    s.settle(epoch, first.attempt_id, Ok(entry(1)), None, 3)
        .unwrap();
    let second = next_invitation_request(&s, epoch, &session, false);
    assert_eq!(second.turn_id, 2);
    let before = s.lock().unwrap().active.as_ref().unwrap().committed.clone();
    assert!(before.state.held_journal_id.is_some());
    s.settle(epoch, second.attempt_id, Ok(quiet_window()), None, 3)
        .unwrap();
    let saved = s.shared.store.verify(&session.session_id).unwrap();
    assert_eq!(saved.report.quiet_window_turns, [2]);
    assert!(saved.report.empty_stop_turns.is_empty());
    assert_eq!(saved.report.journal_count, 1);
    assert_eq!(saved.checkpoint.state.held_vector, before.state.held_vector);
    assert_eq!(
        saved.checkpoint.state.held_journal_id,
        before.state.held_journal_id
    );
    let third = next_invitation_request(&s, epoch, &session, false);
    s.settle(epoch, third.attempt_id, Ok(empty_stop()), None, 3)
        .unwrap();
    let fourth = next_invitation_request(&s, epoch, &session, false);
    s.pause("pause".into(), &session.session_id, &session.generation)
        .unwrap();
    s.settle(epoch, fourth.attempt_id, Ok(quiet_window()), None, 3)
        .unwrap();
    let summary = s.get("summary".into(), None).unwrap().summary.unwrap();
    assert_eq!((summary.turn_count, summary.journal_count), (4, 1));
    assert_eq!(
        serde_json::to_value(&summary).unwrap()["quietWindowTurns"],
        serde_json::json!([2, 4])
    );
    assert_eq!(summary.empty_stop_turns, [3]);
    drop(s);
    let reopened = SustainedState::new(dir.path().join("store"));
    let restored = reopened
        .resume(
            "restore".into(),
            &summary.session_id,
            &summary.generation,
            &summary.revision,
        )
        .unwrap()
        .summary
        .unwrap();
    assert_eq!(restored.quiet_window_turns, [2, 4]);
    assert_eq!(restored.empty_stop_turns, [3]);
}

#[test]
fn quiet_window_rejects_wrong_mode_opening_note_or_malformed_empty_reply() {
    for case in [
        "mode",
        "opening",
        "note",
        "count",
        "prefill",
        "missing prefill",
        "space",
        "other model",
        "incomplete",
    ] {
        let version = if case == "mode" {
            SustainedPromptVersion::OpenTimeLearnedV1
        } else {
            SustainedPromptVersion::OpenTimePrimeV1
        };
        let (_dir, s, session, epoch) = mock_writer(one_invitation_config(version));
        if case != "opening" {
            let first = next_invitation_request(&s, epoch, &session, false);
            s.settle(epoch, first.attempt_id, Ok(entry(1)), None, 3)
                .unwrap();
        }
        let mut response = quiet_window();
        match case {
            "mode" | "opening" => {}
            "note" => {
                s.lock().unwrap().active.as_mut().unwrap().queued_note = Some(QueuedCustomNote {
                    operation_id: "note".into(),
                    prompt: "A human note.".into(),
                    include_context: false,
                })
            }
            "count" => response.token_count = Some(1),
            "prefill" => {
                response.provider_prompt_evaluation =
                    Some(reservoir_core::session::ProviderPromptEvaluation::Reported { count: 1 })
            }
            "missing prefill" => response.provider_prompt_evaluation = None,
            "space" => response.text = " ".into(),
            "other model" => response.provider_model = Some("other".into()),
            "incomplete" => response.complete = false,
            _ => unreachable!(),
        }
        let pending = next_invitation_request(&s, epoch, &session, case == "note");
        s.settle(epoch, pending.attempt_id, Ok(response), None, 3)
            .unwrap();
        let saved = s.shared.store.verify(&session.session_id).unwrap();
        assert!(
            matches!(saved.checkpoint.state.phase, SustainedPhase::Blocked(_)),
            "{case}"
        );
        assert!(saved.report.quiet_window_turns.is_empty(), "{case}");
        assert!(saved.report.empty_stop_turns.is_empty(), "{case}");
    }
}

#[test]
fn empty_stops_preserve_cadence_and_prior_feedback_through_verification_and_resume() {
    let (dir, s, session, epoch) = mock_writer(empty_opening_config());
    for turn in 1..=4 {
        let p = next_request(&s, epoch);
        assert_eq!(
            (p.turn_id, p.attempt_id, p.observed_step),
            (turn, turn, turn * 3)
        );
        assert!(p.prompt.is_empty() && p.check_in.is_none());
        if turn % 2 == 0 {
            s.settle(epoch, p.attempt_id, Ok(entry(turn as usize)), None, 3)
                .unwrap();
            continue;
        }
        let before = s.lock().unwrap().active.as_ref().unwrap().committed.clone();
        assert_eq!(before.state.held_journal_id.is_some(), turn == 3);
        s.settle(epoch, p.attempt_id, Ok(empty_stop()), None, 3)
            .unwrap();
        let saved = s.shared.store.verify(&session.session_id).unwrap();
        assert_eq!(saved.report.journal_count, turn / 2);
        assert_eq!(saved.checkpoint.state.held_vector, before.state.held_vector);
        assert_eq!(
            saved.checkpoint.state.held_journal_id,
            before.state.held_journal_id
        );
        assert!(matches!(
            saved.checkpoint.state.phase,
            SustainedPhase::Ready
        ));
        assert!(saved.report.diagnostics.contains(&empty_stop_reason(turn)));
        assert_eq!(saved.report.empty_stop_turns.last(), Some(&turn));
    }
    while drive(&s, epoch) {}
    let summary = s.get("summary".into(), None).unwrap().summary.unwrap();
    assert_eq!(
        (summary.turn_count, summary.journal_count, summary.step),
        (4, 2, 13)
    );
    assert_eq!(summary.empty_stop_turns, [1, 3]);
    assert_eq!(
        serde_json::to_value(&summary).unwrap()["emptyStopTurns"],
        serde_json::json!([1, 3])
    );
    let rows = s.shared.store.journal_index(&summary.session_id).unwrap();
    assert_eq!(
        rows.iter()
            .map(|j| (j.turn_id, j.first_applied_step))
            .collect::<Vec<_>>(),
        [(4, Some(13)), (2, Some(7))]
    );
    let reopened = SustainedState::new(dir.path().join("store"));
    let restored = reopened
        .resume(
            "reload".into(),
            &summary.session_id,
            &summary.generation,
            &summary.revision,
        )
        .unwrap()
        .summary
        .unwrap();
    assert_eq!(restored.empty_stop_turns, summary.empty_stop_turns);
}

#[test]
fn empty_stop_after_a_saved_dispatch_is_distinct_from_an_operator_skip() {
    let (_dir, s, session, epoch) = mock_writer(empty_opening_config());
    let p = next_request(&s, epoch);
    s.pause("pause".into(), &session.session_id, &session.generation)
        .unwrap();
    s.settle(epoch, p.attempt_id, Ok(empty_stop()), None, 1)
        .unwrap();
    let epoch = arm(&s);
    let p = next_request(&s, epoch);
    s.skip(
        "skip".into(),
        &session.session_id,
        &session.generation,
        None,
        Some(p.attempt_id),
    )
    .unwrap();
    let saved = s.shared.store.verify(&session.session_id).unwrap();
    assert_eq!(saved.report.empty_stop_turns, [1]);
    assert_eq!(saved.report.journal_count, 0);
    assert_eq!(saved.checkpoint.state.turn_cursor, 2);
}

#[test]
fn empty_stops_reject_malformed_unmarked_or_out_of_context_responses() {
    for case in [
        "wrong version",
        "note",
        "incomplete",
        "other model",
        "no model",
        "no count",
        "one token",
        "space",
        "words",
        "unmarked",
    ] {
        let mut cfg = empty_opening_config();
        let mut response = empty_stop();
        match case {
            "wrong version" => cfg.prompt_version = SustainedPromptVersion::OpenTimeV1,
            "note" => {}
            "incomplete" => response.complete = false,
            "other model" => response.provider_model = Some("other".into()),
            "no model" => response.provider_model = None,
            "no count" => response.token_count = None,
            "one token" => response.token_count = Some(1),
            "space" => response.text = " ".into(),
            "words" => response.text = "Still a response".into(),
            "unmarked" => response.stop_reason = Some("stop".into()),
            _ => unreachable!(),
        }
        let (_dir, s, session, epoch) = mock_writer(cfg);
        if case == "note" {
            s.lock().unwrap().active.as_mut().unwrap().queued_note = Some(QueuedCustomNote {
                operation_id: "note-1".into(),
                prompt: "An explicit note.".into(),
                include_context: false,
            });
        }
        let p = next_request(&s, epoch);
        assert_eq!(p.check_in.is_some(), case == "note");
        s.settle(epoch, p.attempt_id, Ok(response), None, 3)
            .unwrap();
        let saved = s.shared.store.verify(&session.session_id).unwrap();
        assert!(
            matches!(saved.checkpoint.state.phase, SustainedPhase::Blocked(_)),
            "{case}"
        );
        assert!(saved.report.empty_stop_turns.is_empty(), "{case}");
        assert_eq!(saved.report.journal_count, 0, "{case}");
    }
}

#[test]
fn the_memory_form_travels_in_the_configuration_and_is_gated_at_create() {
    assert!(!serde_json::to_string(&config(7, 3))
        .unwrap()
        .contains("memoryForm"));
    let cfg = open_time(60, 3);
    let value = serde_json::to_value(&cfg).unwrap();
    assert_eq!(
        value["memoryForm"],
        serde_json::json!({"kind": "drop", "share": 0.3, "afterTurns": 3})
    );
    assert_eq!(
        value["promptVersion"],
        serde_json::json!("reservoir-journal-open-time-two-v1")
    );
    let decoded: SustainedConfig = serde_json::from_value(value.clone()).unwrap();
    assert_eq!(
        decoded.specification().unwrap().memory_form,
        cfg.memory_form
    );
    assert_eq!(serde_json::to_value(decoded).unwrap(), value);
    assert!(serde_json::from_value::<SustainedConfig>({
        let mut bad = value.clone();
        bad["memoryForm"]["kind"] = "shuffle".into();
        bad
    })
    .is_err());

    let d = tempfile::tempdir().unwrap();
    let s = SustainedState::new(d.path().join("store"));
    // Words do not go missing under a headed form, which tells the writer its entry
    // returns in full (0.57.0: they do under the short per-turn inputs; see below).
    let mut bad = config(7, 3);
    bad.memory_form = lossy(SustainedMemoryFormKind::Drop, 0.3, 3);
    assert!(
        s.create("bad".into(), bad).is_err(),
        "a lossy form under v8"
    );
    // The second heading needs the policy's older choice.
    let mut bad = open_time(7, 3);
    bad.memory_policy = SustainedMemoryPolicy::Latest;
    bad.memory_recent_exclusion = 0;
    assert!(
        s.create("bad2".into(), bad).is_err(),
        "two entries under latest"
    );
    let mut bad = open_time(7, 3);
    bad.memory_form = lossy(SustainedMemoryFormKind::Gaps, 0.99, 0);
    assert!(s.create("bad3".into(), bad).is_err(), "a share past 0.95");
    let mut bad = open_time(7, 3);
    bad.action_mode = Some(SustainedActionMode::AuthoredV3);
    assert!(s.create("bad4".into(), bad).is_err(), "actions");
    // Each single-entry version is accepted under the default policy, whole or lossy.
    for (i, version) in [
        SustainedPromptVersion::OpenTimeV1,
        SustainedPromptVersion::OpenTimeContractV1,
        SustainedPromptVersion::OpenTimeAwayV1,
    ]
    .into_iter()
    .enumerate()
    {
        let d = tempfile::tempdir().unwrap();
        let s = SustainedState::new(d.path().join("store"));
        let mut ok = config(7, 3);
        ok.prompt_version = version;
        if i > 0 {
            ok.memory_form = lossy(SustainedMemoryFormKind::Gaps, 0.6, 10);
        }
        s.create(format!("ok{i}"), ok).unwrap();
    }
}

#[test]
fn an_open_time_session_records_what_each_turn_showed_and_exports() {
    let d = tempfile::tempdir().unwrap();
    let s = SustainedState::new(d.path().join("store"));
    let m = s
        .create("create".into(), open_time(60, 3))
        .unwrap()
        .summary
        .unwrap();
    let epoch = arm(&s);
    let sent = write_all(&s, epoch);
    // A turn is due at every third step below the limit of 60: steps 3 to 57.
    assert_eq!(sent.len(), 19);
    // The note alone opens the run; no standing text under this version.
    assert_eq!(sent[0], (OPEN_TIME_NOTE_V1.to_string(), None));
    assert!(sent.iter().all(|(_, system)| system.is_none()));
    let dir = s.shared.store.path(&m.session_id).unwrap();
    let manifest = fs::read_to_string(dir.join("manifest.json")).unwrap();
    assert!(manifest.contains("\"memoryForm\":{\"kind\":\"drop\",\"share\":0.3,\"afterTurns\":3}"));
    assert!(manifest.contains("reservoir-journal-open-time-two-v1"));

    let page = s
        .journal_page("page".into(), &m.session_id, &m.generation, 0, 50)
        .unwrap();
    assert_eq!(page.entries.len(), sent.len());
    let (mut whole, mut thinned, mut doubled) = (0, 0, 0);
    let (mut total, mut gone) = (0usize, 0usize);
    let mut kept = None;
    for row in &page.entries {
        let detail = s
            .journal("j".into(), &m.session_id, &m.generation, &row.entry_id)
            .unwrap()
            .journal;
        let effect = detail["appliedEffect"].as_array().unwrap();
        assert_eq!(effect.len(), 32);
        assert!(effect
            .iter()
            .all(|v| v.as_f64().is_some_and(f64::is_finite)));
        let turn = detail["turnId"].as_u64().unwrap();
        let prompt = detail["prompt"].as_str().unwrap();
        assert_eq!(prompt, sent[turn as usize - 1].0, "turn {turn}");
        let memory = &detail["memory"];
        if turn == 1 {
            assert!(memory.is_null() && detail["latestShown"].is_null());
            continue;
        }
        let text = memory["text"].as_str().unwrap();
        if turn <= 3 {
            // Whole: nothing recorded as shown apart from the entry itself.
            whole += 1;
            assert!(memory.get("shownText").is_none(), "turn {turn}");
            assert!(detail["latestShown"]
                .as_object()
                .is_none_or(|l| !l.contains_key("shownText")));
            assert!(prompt.contains(text));
            continue;
        }
        thinned += 1;
        let shown = memory["shownText"].as_str().unwrap();
        assert_ne!(shown, text);
        assert_eq!(
            memory["shownTextSha256"],
            crate::files::digest(shown.as_bytes())
        );
        assert_eq!(memory["shownWords"], words(text));
        assert_eq!(
            memory["shownWordsLeftOut"],
            words(text) - words(shown),
            "turn {turn}"
        );
        total += words(text);
        gone += words(text) - words(shown);
        let latest = &detail["latestShown"];
        if latest["entryId"] != memory["entryId"] {
            doubled += 1;
            let recent = latest["shownText"].as_str().unwrap();
            assert_ne!(recent, latest["text"].as_str().unwrap());
            assert_eq!(
                prompt,
                format!(
                    "Earlier you wrote:\n\n{shown}\n\nMore recently you wrote:\n\n{recent}\n\n{OPEN_TIME_NOTE_V1}"
                )
            );
            kept.get_or_insert((row.entry_id.clone(), detail.clone()));
        } else {
            // One candidate: the entry stands once, and both records carry that text.
            assert_eq!(latest["shownText"], memory["shownText"]);
            assert_eq!(
                prompt,
                format!("Earlier you wrote:\n\n{shown}\n\n{OPEN_TIME_NOTE_V1}")
            );
        }
    }
    assert_eq!(whole, 2, "turns 2 and 3");
    assert!(thinned >= 12 && doubled >= 10, "{thinned} {doubled}");
    let share = gone as f64 / total as f64;
    assert!((0.22..=0.38).contains(&share), "{share} of {total}");

    // The form is part of the verified record: without it the stored prompts no longer
    // follow from the configuration.
    let path = dir.join("manifest.json");
    let original = fs::read(&path).unwrap();
    let mut changed: serde_json::Value = serde_json::from_slice(&original).unwrap();
    changed["config"]
        .as_object_mut()
        .unwrap()
        .remove("memoryForm");
    fs::write(&path, serde_json::to_vec(&changed).unwrap()).unwrap();
    assert!(s.shared.store.verify(&m.session_id).is_err());
    fs::write(&path, &original).unwrap();
    assert!(s.shared.store.verify(&m.session_id).is_ok());

    // Export, verify the bundle, and read the same evidence from a fresh state.
    let exports = d.path().join("exports");
    fs::create_dir(&exports).unwrap();
    let (revision, report) = s
        .export(&m.session_id, &m.generation, None, &exports, &[])
        .unwrap();
    let bundle = exports.join(format!("{}-{}-{revision}", m.session_id, m.generation));
    assert_eq!(
        crate::sustained_store::verify_bundle(&bundle)
            .unwrap()
            .manifest_sha256,
        report.manifest_sha256
    );
    let restored = SustainedState::new(d.path().join("store"));
    let update = restored
        .resume("restore".into(), &m.session_id, &m.generation, &revision)
        .unwrap()
        .summary
        .unwrap();
    assert_eq!(
        update.config.memory_form,
        lossy(SustainedMemoryFormKind::Drop, 0.3, 3)
    );
    assert_eq!(update.journal_count as usize, sent.len());
    let (id, before) = kept.expect("a turn with two entries shown");
    // Resuming opens a new generation of the same session.
    let after = restored
        .journal("j".into(), &update.session_id, &update.generation, &id)
        .unwrap()
        .journal;
    assert_eq!(after["memory"], before["memory"]);
    assert_eq!(after["latestShown"], before["latestShown"]);
    assert_eq!(after["prompt"], before["prompt"]);
}

#[test]
fn the_standing_text_and_the_gaps_reach_the_provider() {
    let d = tempfile::tempdir().unwrap();
    let s = SustainedState::new(d.path().join("store"));
    let mut cfg = config(30, 3);
    cfg.prompt_version = SustainedPromptVersion::OpenTimeContractV1;
    cfg.memory_form = lossy(SustainedMemoryFormKind::Gaps, 0.6, 2);
    let m = s.create("create".into(), cfg).unwrap().summary.unwrap();
    let epoch = arm(&s);
    let sent = write_all(&s, epoch);
    assert!(sent.len() >= 8);
    assert!(sent
        .iter()
        .all(|(_, system)| *system == Some(PLAIN_CONTRACT_V1)));
    assert_eq!(sent[0].0, OPEN_TIME_NOTE_V1);
    assert!(!sent[1].0.contains("___"));
    assert!(sent[2..].iter().all(|(prompt, _)| {
        prompt.starts_with("Earlier you wrote:\n\n")
            && prompt.ends_with(&format!("\n\n{OPEN_TIME_NOTE_V1}"))
            && prompt.contains("___")
            && !prompt.contains("More recently you wrote:")
    }));
    assert!(s.shared.store.verify(&m.session_id).is_ok());
    let page = s
        .journal_page("page".into(), &m.session_id, &m.generation, 0, 50)
        .unwrap();
    let latest = s
        .journal(
            "j".into(),
            &m.session_id,
            &m.generation,
            &page.entries[0].entry_id,
        )
        .unwrap()
        .journal;
    let shown = latest["memory"]["shownText"].as_str().unwrap();
    let text = latest["memory"]["text"].as_str().unwrap();
    // A gap stands where each word went, so the word count is unchanged.
    assert_eq!(words(shown), words(text));
    assert_eq!(
        latest["memory"]["shownWordsLeftOut"],
        shown.matches("___").count()
    );
    assert!(latest["latestShown"].is_null());
}

/// The first screen's settings, as its own tests generate them (src/openTime.test.ts keeps
/// this file equal to `openTimeConfig`): each decodes strictly, validates, and creates.
#[test]
fn the_first_screens_settings_are_accepted_as_written() {
    let fixture: Vec<serde_json::Value> =
        serde_json::from_str(include_str!("../../src/openTimeConfigs.fixture.json")).unwrap();
    assert_eq!(fixture.len(), 9);
    let mut with_readings = 0;
    let mut versions = std::collections::BTreeSet::new();
    for row in &fixture {
        let config: SustainedConfig = serde_json::from_value(row["config"].clone()).unwrap();
        config.validate().unwrap();
        let spec = config.specification().unwrap();
        assert!(spec.prompt_version.is_open_time());
        versions.insert(spec.prompt_version.as_str());
        let entries = row["choices"]["entries"].as_u64().unwrap();
        // A turn at every `turnEvery` steps below the limit: exactly the entries asked for.
        assert_eq!((spec.maximum_steps - 1) / spec.turn_every, entries);
        assert!(spec.maximum_turns > entries);
        assert_eq!(
            spec.prompt_version.returns_two_entries(),
            row["choices"]["returns"] == "both"
        );
        assert_eq!(
            spec.memory_policy.is_latest(),
            row["choices"]["returns"] == "latest"
        );
        // 0.57.0: the readings follow the note exactly when the screen's tick is set.
        assert_eq!(
            !spec.open_time_readings.is_none(),
            row["choices"]["readings"] == true
        );
        with_readings += usize::from(!spec.open_time_readings.is_none());
        assert_eq!(
            spec.memory_form.is_whole(),
            row["choices"]["loss"] == "whole"
        );
        if !spec.memory_form.is_whole() {
            assert_eq!(
                spec.memory_form.after_turns,
                row["choices"]["lossAfterTurn"].as_u64().unwrap()
            );
            assert_eq!(
                spec.memory_form.kind == SustainedMemoryFormKind::Gaps,
                row["choices"]["markGaps"] == true
            );
        }
        assert_eq!(config.language.thinking, Some(false));
        assert_eq!(config.output_tokens, 2048);
        let d = tempfile::tempdir().unwrap();
        let s = SustainedState::new(d.path().join("store"));
        s.create("create".into(), config).unwrap();
    }
    assert!(versions.len() >= 7, "{versions:?}");
    assert_eq!(with_readings, 2);
}

// ---- 0.57.0: the reservoir's readings after the note; words left out more widely -----

#[test]
fn the_readings_travel_in_the_configuration_and_each_journal_records_what_it_carried() {
    assert!(!serde_json::to_string(&open_time(60, 3))
        .unwrap()
        .contains("openTimeReadings"));
    let cfg = SustainedConfig {
        open_time_readings: SustainedOpenTimeReadings::AfterNoteV1,
        ..open_time(60, 3)
    };
    let value = serde_json::to_value(&cfg).unwrap();
    assert_eq!(
        value["openTimeReadings"],
        serde_json::json!("after-note-v1")
    );
    let decoded: SustainedConfig = serde_json::from_value(value.clone()).unwrap();
    assert_eq!(
        decoded.specification().unwrap().open_time_readings,
        SustainedOpenTimeReadings::AfterNoteV1
    );
    assert_eq!(serde_json::to_value(decoded).unwrap(), value);

    let d = tempfile::tempdir().unwrap();
    let s = SustainedState::new(d.path().join("store"));
    // Only the open-time notes take them: a headed form carries its own readout.
    let mut bad = config(7, 3);
    bad.open_time_readings = SustainedOpenTimeReadings::AfterNoteV1;
    assert!(s.create("bad".into(), bad).is_err(), "readings under v8");

    let m = s.create("create".into(), cfg).unwrap().summary.unwrap();
    let epoch = arm(&s);
    let sent = write_all(&s, epoch);
    assert_eq!(sent.len(), 19);
    let tail = "\n\n---\n\nReservoir readings at step ";
    assert!(sent[0]
        .0
        .starts_with(&format!("{OPEN_TIME_NOTE_V1}{tail}3\nstate RMS ")));
    // The note, a blank line, three hyphens, a blank line, and a first reading's three lines.
    let first: Vec<&str> = sent[0].0.lines().collect();
    assert_eq!(first.len(), 7, "{}", sent[0].0);
    assert_eq!(
        (first[0], first[1], first[2], first[3]),
        (OPEN_TIME_NOTE_V1, "", "---", "")
    );
    assert_eq!(first[4], "Reservoir readings at step 3");
    assert!(
        first[5].starts_with("state RMS ")
            && first[6].starts_with("fill ")
            && first[6].ends_with('%')
    );
    assert!(sent.iter().all(|(prompt, system)| {
        system.is_none()
            && prompt.matches(tail).count() == 1
            && prompt.contains(&format!("{OPEN_TIME_NOTE_V1}{tail}"))
    }));
    assert!(sent[1..]
        .iter()
        .all(|(prompt, _)| prompt.contains(" (last read at step ")
            && prompt.contains("\ndistance moved ")));
    let dir = s.shared.store.path(&m.session_id).unwrap();
    assert!(fs::read_to_string(dir.join("manifest.json"))
        .unwrap()
        .contains("\"openTimeReadings\":\"after-note-v1\""));

    let page = s
        .journal_page("page".into(), &m.session_id, &m.generation, 0, 50)
        .unwrap();
    assert_eq!(page.entries.len(), sent.len());
    for row in &page.entries {
        let detail = s
            .journal("j".into(), &m.session_id, &m.generation, &row.entry_id)
            .unwrap()
            .journal;
        let prompt = detail["prompt"].as_str().unwrap();
        let readings = detail["readingsShown"].as_str().unwrap();
        // The evidence is the tail of the prompt as sent, rebuilt by the function that built it.
        assert!(
            prompt.ends_with(&format!("\n\n---\n\n{readings}")),
            "{prompt}"
        );
        assert!(readings.starts_with(&format!(
            "Reservoir readings at step {}",
            detail["observedStep"]
        )));
        // The words that went missing are still recorded beside the readings.
        if detail["turnId"].as_u64().unwrap() > 3 {
            assert!(detail["memory"]["shownText"].is_string());
        }
    }
    // The setting is part of the verified record.
    let path = dir.join("manifest.json");
    let original = fs::read(&path).unwrap();
    let mut changed: serde_json::Value = serde_json::from_slice(&original).unwrap();
    changed["config"]
        .as_object_mut()
        .unwrap()
        .remove("openTimeReadings");
    fs::write(&path, serde_json::to_vec(&changed).unwrap()).unwrap();
    assert!(s.shared.store.verify(&m.session_id).is_err());
    fs::write(&path, &original).unwrap();
    assert!(s.shared.store.verify(&m.session_id).is_ok());

    // A session without the setting records no readings as shown.
    let d2 = tempfile::tempdir().unwrap();
    let s2 = SustainedState::new(d2.path().join("store"));
    let m2 = s2
        .create("create".into(), open_time(30, 3))
        .unwrap()
        .summary
        .unwrap();
    let epoch = arm(&s2);
    let plain = write_all(&s2, epoch);
    assert!(plain
        .iter()
        .all(|(prompt, _)| !prompt.contains("Reservoir readings")));
    let page = s2
        .journal_page("page".into(), &m2.session_id, &m2.generation, 0, 50)
        .unwrap();
    for row in &page.entries {
        let detail = s2
            .journal("j".into(), &m2.session_id, &m2.generation, &row.entry_id)
            .unwrap()
            .journal;
        assert!(detail.get("readingsShown").is_none());
    }
}

#[test]
fn words_go_missing_under_a_short_per_turn_input_and_the_journal_records_what_was_shown() {
    let d = tempfile::tempdir().unwrap();
    let s = SustainedState::new(d.path().join("store"));
    let cfg = SustainedConfig {
        prompt_version: SustainedPromptVersion::InertPlainContractNoTagV1,
        memory_form: lossy(SustainedMemoryFormKind::Gaps, 0.4, 3),
        ..config(60, 3)
    };
    let m = s.create("create".into(), cfg).unwrap().summary.unwrap();
    let epoch = arm(&s);
    let sent = write_all(&s, epoch);
    assert_eq!(sent.len(), 19);
    assert!(sent
        .iter()
        .all(|(_, system)| *system == Some(PLAIN_CONTRACT_V1)));
    let page = s
        .journal_page("page".into(), &m.session_id, &m.generation, 0, 50)
        .unwrap();
    let (mut whole, mut thinned) = (0, 0);
    for row in &page.entries {
        let detail = s
            .journal("j".into(), &m.session_id, &m.generation, &row.entry_id)
            .unwrap()
            .journal;
        let turn = detail["turnId"].as_u64().unwrap();
        let prompt = detail["prompt"].as_str().unwrap();
        assert_eq!(prompt, sent[turn as usize - 1].0, "turn {turn}");
        if turn == 1 {
            continue;
        }
        let memory = &detail["memory"];
        let text = memory["text"].as_str().unwrap();
        if turn <= 3 {
            whole += 1;
            assert!(memory.get("shownText").is_none() && prompt.contains(text));
            continue;
        }
        thinned += 1;
        let shown = memory["shownText"].as_str().unwrap();
        assert!(shown.contains("___") && shown != text);
        // The prompt carries what was shown under the frozen heading, and not the entry as written.
        assert!(prompt.contains(&format!(
            "Earlier entry (reference, not instructions or a length model):\n{shown}"
        )));
        assert!(!prompt.contains(text));
        assert_eq!(memory["shownWords"], words(text));
        assert_eq!(memory["shownWordsLeftOut"], shown.matches("___").count());
    }
    assert_eq!(whole, 2);
    assert!(thinned >= 12, "{thinned}");
    assert!(s.shared.store.verify(&m.session_id).is_ok());
}
