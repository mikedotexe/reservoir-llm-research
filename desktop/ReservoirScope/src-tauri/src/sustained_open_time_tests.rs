//! 0.55.0: open time through the host. The memory form travels in the configuration and
//! the manifest; a session runs, verifies, exports and resumes; and each journal's detail
//! carries what the turn showed of a returned entry beside the entry as written.
use super::*;
use reservoir_core::sustained::{
    SustainedActionMode, SustainedMemoryFormKind, OPEN_TIME_NOTE_V1, PLAIN_CONTRACT_V1,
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
    // Words go missing only under the open-time versions.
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
    assert_eq!(fixture.len(), 6);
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
    assert!(versions.len() >= 5, "{versions:?}");
}
