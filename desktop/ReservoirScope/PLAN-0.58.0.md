# Beneath the words: the six-reservoir bridge in Reservoir Scope (0.58.0)

## Context

Mike, December 18: "Let's ultrathink about how we want to integrate this into Reservoir
Scope, i think there's meat there", and "let's continue to investigate this autonomously from
what agy is doing".

**What agy built** (branch `oscillatory-reservoirs`, commits `155947b` and `6c1c088`; Python,
MLX, laptop only):

- **Six reservoirs.** Six 64-node reservoirs whose fill swings between about 55% and 78% on its
  own, through slow fatigue.
- **Coupling.** A weak link between their units, the "beam", makes them fall into step.
- **The bridge to Gemma 4 12B.**
  - The writer is shown what Open time shows: the standing text, the note, and the last entry
    whole under "Earlier you wrote:".
  - Entries two or more turns back go into six running blends ("vessels"), each at its own
    pace, gated by the reservoirs' fills.
  - The blend is added at layer 25 while the model writes: about 7% of that layer's usual size
    on average, never more than 14.5%.
  - The writer's own token signals ripple back into one reservoir.
- **First run.** One chain per arm. Entries written under a stronger push read closer to the
  older entries: 0.62 against 0.44.

**Why it belongs in the app.** Open time has two memory channels today:

1. **The page:** the last entry comes back whole, or with words missing.
2. **The reservoir's choice:** which older entry comes back.

This adds a third: older entries return inside the model, beneath the words, through reservoirs
a person can watch breathe and fall into step. It is Mike's "hazy lineage" (December 17), and
the most direct form of his "reservoir hooked up".

**What the app has today** (read-only map of commit `091fa15`):

- **One writer path.** Each Open time entry goes through one closure wired to Ollama
  (`src-tauri/src/sustained.rs`, the `Provider` type and `SustainedState::new`). The backend
  kinds are only `Scripted` and `Ollama` (`crates/reservoir-core/src/stage.rs`, `LanguageKind`),
  and a reply carries text and counts only.
- **A frozen activation experiment.** `activation_worker/` steers a pinned Qwen3-4B (tap 17,
  gain 0 or 0.01 only). Its worker identity is qualified, and a new identity requires
  requalification (`shared/reservoir-scope/activation-experiment.md`).
- **Machinery that experiment already built**, worth reusing:
  - a bundled CPython with uv;
  - a hash-locked runtime: mlx 0.32.4 and mlx-lm 0.31.3, whose wheel includes `gemma4.py`
    (checked);
  - model downloads checked for provenance (`activation_setup/driver.py`);
  - a JSON-lines owned worker (`src-tauri/src/activation.rs`);
  - the admission lock and a memory guard (`execution_admission.rs`).
- **The live drawing** keeps only the latest frame, sent every 100 ms, and draws 32 nodes
  (`src/MyReservoirVisuals.tsx`, `src/surfaceMath.ts`).

**Running beside this plan, independently of agy.** The controls (`probes/subverbal_controls.py`
on branch `subverbal-controls`; predictions committed in `66d97c6`, reading in `2225657`): three
seeds, a placebo tide, and a foreign past. Their results set the wording and defaults, not the
architecture.

**Decided with Mike (December 18):**

1. **Model.** Gemma 4 12B bf16 only, the research build; other builds come later.
2. **Where the reservoirs live.** In the Rust core, with a Python twin held equal by a test.
3. **Scope.** The whole path: a person switches it on in Open time and runs it.

**Found after the push (must come first).** CI run 50371686431 on `091fa15`:

- **Results.** Windows passed. Linux failed one test of 347; macOS was cancelled when Linux
  failed.
- **The failing test.** `research_service::tests::effective_limits_survive_changes_cloning_and_retained_reads`
  panicked at `src-tauri/src/research_tests.rs:330`: "Another process owns this research data
  directory".
- **The race.** The test's `wait` returns when the operation reads "completed", but the
  operation's thread (`research_service.rs`, `submit`, the `std::thread::spawn` holding
  `this = self.clone()`) still holds the service, and with it the `flock` on `owner.lock`, for
  a moment longer. On a slow runner the test's `drop(s)` and immediate `ResearchService::new`
  land in that window.
- **Not a regression.** The test is unchanged since November 15, the push touched neither file,
  and the previous run passed.

## What a person does and sees

1. **Switch it on.** Open time's card gains a switch, "Older entries beneath the words"
   (Apple silicon only; elsewhere it is shown disabled, with the reason). First use offers to
   install the layer writer and its model, stating the download size and asking first.
   Reservoirs: "in step" (coupled, the default) or "each on its own".
2. **Watch it.** Beside the journal, a **Six reservoirs** panel shows:
   - the six fills, drawn over the 155 steps between entries, with the 55–78% band;
   - how in step they are;
   - the push being applied to the entry now being written;
   - which older entries that push is made of.
3. **Read it.** Progression gains a **Beneath** column: each entry's push strength and its
   main source entries.
4. **Combine it.** It works alongside words going missing and the reservoir's recall; each is
   its own switch.
5. **Research controls.** Under All settings → research, the push can be made of:
   - its own past (the default);
   - another saved session's past;
   - nothing: composed and recorded, never applied.

   Also there: the strength cap and the coupling.

**What the model is shown does not change**; the texts are Open time's, byte for byte. The
reader's label is plain: "Six reservoirs blend this writer's own entries from two or more turns
back and add that blend inside the model while it writes. The page it is shown stays whole."
No inner-life words, and no claim beyond what the controls show.

## Design

- **The activation experiment stays untouched.** A sibling package, `layer_writer/`, runs on the
  same runtime and lock. It speaks its own protocol, `reservoir-layer-writer/1`:
  - `inspect` and `initialize`;
  - `write {messages, maxTokens, seed, temperature, push?: {layer, vector, scale}}`, which
    renders with the tokenizer's chat template and adds the push at every position from the
    last prompt token on;
  - `read`, which reads the written entry cleanly in the same request and returns mean
    activations at layers 25 and 34, plus the 18-number token trace (16 main directions,
    hesitation, surprise);
  - `cancel` and `shutdown`.

  The Gemma 4 layer hook and the signal definitions come from `research/arms/native_memory.py`
  (`load_model`, `write`, `read_ids`, `inputs`, `signals`).
- **The reservoirs live in the core.** A new `crates/reservoir-core/src/beneath.rs` ports agy's
  fatigue mechanism, beam coupling, vessels, blend, strength and ripple
  (`oscillatory_reservoirs/core.py`, `ensemble.py`, `subverbal.py`).
  - The fill uses the core's existing reduced-fill estimator in `math.rs`, which agy's observer
    was written to follow.
  - Noise comes from the core's SplitMix64 through Box–Muller.
  - A Python reference, `research/arms/beneath_reference.py`, is adapted from agy's code and
    credited. It uses the same generator and is held to the Rust code by a parity fixture, as
    the Progression markers are.
- **The setting.** A new `beneath` field on the sustained configuration: coupling, cap, tail,
  ripple, horizons, steps per turn, source (own / another session / none) and layers.
  - When the setting is off it is omitted, so every existing session's hashes stay the same.
  - It is valid only with the layer writer and the open-time versions.
- **The host.**
  - A new `LanguageKind::LayerWriter`, dispatched in the provider closure.
  - `Sampling` carries an optional push; `LanguageResponse` carries an optional layer receipt.
  - **Each turn:** the core turns the returned means into directions (minus the shipped
    centres), takes in the entry from two turns back, advances 155 steps with the ripple, and
    composes the next push.
  - **Records:** strength, openings, the six step histories and the provenance go to the
    journal record; vectors go to a side file.
  - **Replay** recomputes every push from the saved directions and checks its hash.
  - **Admission:** the session holds the GPU and owns its worker, under the activation
    experiment's memory guard.
- **The model.** Gemma 4 12B bf16, `mlx-community/gemma-4-12B-it-bf16`, the build our research
  uses (22 GB). It ships with its grounding (centres at 25 and 34, ν₂₅, 16 directions and the
  signal statistics, about 300 KB), pinned to the model's manifest hash and taken from the
  research files the bridge used.
- **The frame.** The update channel sends each turn's six step histories once (6×155 numbers),
  so the panel can draw them without needing a frame every 100 ms.

## Tranches (about 19 hours)

- **B0, CI on `main`** (about 30 minutes, first).
  - **Rerun.** Rerun the failed and cancelled jobs of run 50371686431 with no change, to
    confirm it was the race.
  - **The fix.** In `src-tauri/src/research_tests.rs`, a `reopen(dir)` helper retries
    `ResearchService::new` while it returns "conflict", for up to 30 s at 20 ms intervals, and
    is used at its three reopen sites (lines 179, 291, 326). It is test-only; the service is
    unchanged.
  - **Check and push.** Run `cargo test --locked -p reservoir-scope-desktop research_` a few
    times, then the whole crate, and commit. Push this one fix to `main` when it passes, on
    approval of this plan, then watch the CI.
- **B1, the controls (writing since 12:19, on their own, about 26 s an entry).**
  - **Status.** Stage a at seed 20260909: by turn 11 all three arms open with the first run's
    words.
  - **Reading.** When stage b ends (about 14:00), read with
    `probes/subverbal_controls_reading.py --first-run ... --json ...`. Write
    `analyses/2026-12-18-subverbal-controls.md`'s results and commit locally.
  - **What it decides.** The panel's wording, and whether "in step" stays the default.
- **B2, core reservoirs** (about 4 h).
  - `beneath.rs` and `beneath_reference.py`, with the parity fixture: fills, vessels and blends
    equal to 1e-9 over 3 turns × 155 steps.
  - The `beneath` spec field, checkpoint and replay.
  - Tests that the existing sessions' hashes are unchanged.
- **B3, layer writer** (about 5 h).
  - The worker package and its protocol tests with a fake backend (as `activation_worker`'s
    have).
  - The model manifest and the grounding resource.
  - The setup flow extended to install it.
  - **First step:** a real smoke test that the app's runtime (mlx-lm 0.31.3, transformers 5.3.0)
    loads Gemma 4 12B and the hook works. If it can't, the layer writer gets its own lock.
- **B4, host** (about 4 h). Backend kind and dispatch, the push and the receipt, the beneath
  record and replay, admission, and support in the research API and the arm runner.
- **B5, screen** (about 3 h). The card switch and install flow, the Six reservoirs panel, the
  Progression column, and the frame history.
  - **Mike, December 18: a three-part layout for My reservoir**, like the Claude app:
    - **Left:** a sidebar listing the entries (turn, first line, markers).
    - **Middle:** the current content: the live reservoir surface, the Six reservoirs panel
      and the Progression.
    - **Right:** a large reader that can be closed. It shows the selected entry, or each entry
      as it arrives when "follow live" is on.
- **B6, real runs and record** (about 3 h).
  - The 12B in the app, 14 entries each: beneath on and coupled, on and isolated, and off.
  - The same specification run through the Python reference.
  - `RELEASE-0.58.0.md`, STATUS, GETTING-STARTED, the board card and a log entry.

All work happens in a new worktree and branch from `main`, with a local commit per tranche.
Model runs wait for the GPU: agy and the controls run share it.

## Verification

- **Unit.**
  - Rust against the Python reference: parity of fills, vessels, blends and strength.
  - Worker protocol and push arithmetic with a fake backend.
  - Prompts byte-identical with beneath on and off.
  - Every older version's prompt and checkpoint hash unchanged.
  - `cargo test` per crate, `npm test`, `npm run build`, and the Python suite at the CI's
    Python 3.12.
- **Real.**
  - An in-app 14-entry run: pushes within the cap, step histories drawn, the replay verifies,
    and export works.
  - The research instrument given the same directions recomputes the same pushes.
- **CI.** The core compiles and tests on all three hosts; the worker's tests need no MLX.

## Not in this milestone

- Other builds (a 4-bit 12B, the 31B), which follow once the 12B path works.
- Any change to the activation experiment.
- Merging agy's branch, which is Mike's call. The port is from commit `6c1c088` and credits it.
- Pushing the milestone, which waits for Mike. Only B0's test fix goes to `main` on this plan's
  approval.
