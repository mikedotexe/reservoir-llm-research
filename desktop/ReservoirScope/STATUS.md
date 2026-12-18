# Reservoir Scope: current status and next work

**December 17, 2026 · 0.57.0 the note, then the readings (local branch
`scope-note-then-readings`, on top of 0.55.1; not merged, not pushed).** Two settings Mike
asked for the same evening, both a tick. Under an open-time note, the reservoir's
readings can follow the note: a blank line, `---`, and four short lines (the step, the
state's RMS, the fill, the distance moved since the last reading), with no heading,
caveat or instruction. It is off by default. And words going missing from what returns is
now one tick on the card and in the long form, and the engine accepts it under 12 more
invitations, the long form's Plain journal among them. It is still refused under the
headed readout forms, the default Current readout among them, because their text tells
the writer its entry "returns here in full"; changing that is a change of words and is
Mike's. No run on a model yet: whether a writer takes the readings up is the question
the form exists to ask. Open, raised by Mike the same evening and not yet discussed: that
the dimensions of the reservoir data should be configurable (today the reservoir has 32
to 128 nodes in the long form and 32 on the card, every entry reaches it as 48 numbers,
and the readings send four). [Release record](RELEASE-0.57.0.md).

**December 17, 2026 · 0.55.1 fewer folded regions (local branch `scope-fewer-collapses`,
not merged, not pushed).** Mike asked which of the app's many expand/collapse regions
should be shown, and which are important enough to need no fold. On an open-time session
the Progression and the live reservoir surface are now plain, and the folded or foldable
rows on screen went from 13 to 8. On the first screen, exactly what the model is sent
stands beside the choices, and saved runs are listed with one **Open** each. A run that
has nothing left to write offers **Export this run…** and **Set up another run**, which
begins from that run's own choices. The pass also found and fixed a defect present since
November 15: one session replacing another in the same window left the earlier journal
on screen. Checked in the running app with no model loaded; not yet run on a model, and
not built on Windows or Linux. [Release record](RELEASE-0.55.1.md).

**December 17, 2026 · 0.55.0 open time (merged into `main`, not packaged).** The app
opens on My reservoir with an **Open time** card: an installed Ollama model, one of
three notes, what comes back each turn (the last entry, an older entry the reservoir
recalls, or both), words going missing after a chosen turn, and a length. A
**Progression** panel reads the run as a sequence with five wording markers held to the
research probe, beside the reservoir's fill and choice at each turn. Six frozen prompt
versions and a `memoryForm` field; every earlier specification keeps its bytes. The
screen was trimmed: three workspaces in the header with the rest under **More**, and an
open-time session shown as journal, progression and the live reservoir. Two runs on
`gemma4:12b` (14 entries without the window, 6 through it): every prompt exactly the
frozen text, the loss at the set share from the set turn, both sessions replayed exactly,
one exported and verified, the panel equal to the probe row for row. Not packaged and not
a candidate; the Windows and Linux builds ran only in CI; the frozen instrument and the
0.54.0 package are unchanged. [Release record](RELEASE-0.55.0.md) · [First steps](GETTING-STARTED.md) ·
[First runs](../../analyses/2026-12-17-app-open-time-first-runs.md).

**November 16 · URL dispatch verified; source publication authorized.** The
extracted 0.54.0 integration app passed cold/warm macOS deep links through the
registered handler, including exact-entry selection and rejection of mutation
URLs. No existing run advanced. Apple notarization remains blocked on certificate
and credential setup. [Finalization evidence](RELEASE-0.54.0.md#november-16-finalization)
· [Signing handoff](NOTARIZATION.md).

**November 15, 2026 · 0.54.0 local API package.** Agent HTTP/CLI workflows,
scheduled growth and prompts, verified journal/export access, and the current blue
journal UI are integrated. Real-model qualification caught and fixed a Pause/resize
race. The app and standalone Python CLI are packaged with identity and verification
receipts. OS custom-scheme handoff remains unqualified; this is an ad-hoc-signed
local build. [Qualification](RELEASE-0.54.0.md) · [Agent guide](RESEARCH-API.md).

**November 15, 2026 · 0.54.0 development integration.** The separate
`codex/research-integration` worktree joins the completed research API and 0.53
journal UI checkpoints. New `experiments-v4` runs support growth with preserved
state and connections, dimension-aware copied results, complete command examples,
and read-only configuration/recipe/action validation through HTTP, CLI, and the
native workspace. Research journals share entry identity and matching saved action
results. Historical v3 contracts remain intact. This is an isolated development
candidate; the three existing experiments and sharing candidate are unchanged.
[Integration record](RELEASE-0.54.0.md) · [API usage](RESEARCH-API.md).

**November 15, 2026 · Development: agent research API.** The isolated
`codex/agent-research-api` branch adds authenticated loopback HTTP, a Python CLI,
native research controls, independent concurrent runs, recipes, stable journal
pages, verified exports, and recorded configuration phases. Future interventions
can grow the reservoir while preserving existing state/connections or admit a
custom prompt at a step or active-time boundary. Core, host, frontend, CLI, and
fake-provider workflow checks passed. OS custom-scheme handoff remains unverified
because the test browser blocked it. This is not a release or a deployment to the
three existing experiments. [Usage, contract, and qualification](RESEARCH-API.md).
**November 15, 2026 · 0.53.1 blue desktop theme.** Shared chrome and the journal
workspace use blue accents, minimal rounding and section dividers. Reading and
action behavior are unchanged. [Styling qualification](RELEASE-0.53.1.md).

**November 15, 2026 · 0.53.0 entry identity and outcomes.** The local preview
adds model/run identity beside Journal and a compact action strip linked to each
entry's receipt. Saved measurements load only by matching result identity and
origin; missing cached results stay explicit. Frontend and native build checks
pass. The three 0.51.0 experiments remain unchanged.
[Release and qualification](RELEASE-0.53.0.md).

**November 15, 2026 · 0.52.0 journal-first UI.** The local preview puts stable
journal reading first, groups controls beside it (or behind a compact-width
menu), and adds a quadrant fill view with an explicitly magnified detail scale.
Scheduled outcomes start expanded; occasional tools and diagnostics collapse.
Frontend checks pass. The three running 0.51.0 apps are unchanged.
[Release and qualification](RELEASE-0.52.0.md).

**November 15, 2026 · 0.51.0 parameterized experiments.** A new opt-in session can
choose numerical arguments, retain identified results, repeat from saved origins,
and separately apply a bounded measured impulse. Native scripted execution,
export/recovery and v1/v2/v3 replay passed; one pre-existing host wait-bound failure
passed on isolated rerun. This does not qualify model competence. The three
0.50.0 exploration sessions remain unchanged. [Release](RELEASE-0.51.0.md)
· [Contract](EXPERIMENTS.md).

**November 15, 2026 · 0.50.0 compact scanning and numerical questions.** The native
integration adds independent fresh-probe validation, signed-measurement fallback,
model-selected counterfactual questions and separately authorized question-vector
application. Historical v1 contracts remain frozen. Core, host, frontend, native
export/recovery and all nine export replay/scan checks passed. The short scripted
storage profile retained 28.69 MiB; long-run model/storage qualification remains
future work. The native app is preserved and its windows closed. No long model
run or live-being deployment is launched.
[Use and scope](SONAR-V2.md) · [release record](RELEASE-0.50.0.md).

**November 15, 2026 · 0.49.0 response scanner.** Optional copied input scans,
passive recurrent-state views and separately authorized measured-direction probes
are implemented on `codex/reservoir-sonar`. Earlier peer runs are paused/exported;
no new multi-hour run or being deployment is claimed.
[Instrument and scope](SONAR.md) · [qualification](RELEASE-0.49.0.md).

**November 15, 2026 · 0.48.0 explicit peer reading.** Fresh linked local sessions
can select `NEXT: READ_PEERS`. Each ordinary turn freezes preceding applied peer
entries; an explicit read exposes those labeled excerpts to later writing after
save/readback/application. Group membership is fixed, unavailable peers remain
explicit, and exports retain the observations. Historical sessions retain their
contracts. [Setup and semantics](PEER-READING.md) · [qualification](RELEASE-0.48.0.md).

**November 15, 2026 · 0.47.0 control feedback and Unicode admission.** New inquiry
selections provide specific rejection explanations and separate NEXT/input/inquiry
outcomes. New embedding selections admit Unicode text without passing it through
the surface codec. Both changes have explicit saved policy versions; omitted
historical policies retain earlier behavior. [Change record and checks](RELEASE-0.47.0.md).

**November 14, 2026 · 0.46.1 selectable request headroom.** New sessions may
explicitly choose a request deadline from 60 to 600 seconds. The default remains
180 seconds, historical omitted deadlines remain 60 seconds, and existing
sessions retain their saved value. This supports qualification on shared local
hardware without changing prompts, output limits or retry behavior.
[Checks and limits](RELEASE-0.46.1.md).

**November 14, 2026 · 0.46.0 continuing inquiry and input probes.** Ordinary
entries can retain a question, revisit bounded recent journal and reservoir
evidence, and explicitly continue, replace or close it. A bounded bespoke
48-coordinate PROBE enters the numerical input channels for one step, separately
from text withholding. Exact immediate recurrent effects and meaningful action
history return to later writing. The desktop exposes these records, and its
memory evidence identifies the actual supplied prefix. New local-model inquiry
setup uses at least 16,384 context tokens following a measured context stress
check; saved settings remain intact. Native failure/restart/
encoding-only retry, once-only inquiry/probe application and export passed;
both completed three-hour model exports replay under the new binary. V1/V2
contracts and saved sessions retain their earlier behavior. The 48-call wording
diagnostic is separate from runtime qualification and long-run model competence.
[Behavior](CONTINUITY-INQUIRY.md) · [checks and limits](RELEASE-0.46.0.md).

**November 14, 2026 · 0.45.0 semantic encoding recovery.** Completed writing is
saved before embedding. If encoding fails or the app restarts, Retry encoding
reuses the exact retained response without another writing request; explicit
Resume applies its saved text and NEXT choice once. Native failure/restart/retry
qualification recorded one writing request, two encoding requests, and one
applied action. The new export and both previous 0.44.0 exports passed offline
verification. Core, host and frontend checks passed. This resolves the recovery
limitation identified below; a longer semantic model study remains future work.
[Behavior, checks and limits](RELEASE-0.45.0.md) ·
[setup and recovery](GETTING-STARTED.md#use-semantic-text-input).

**November 14, 2026 · six-hour collection and input diagnostics.** The separate
0.42.0 run completed all six telemetry-enabled conversations and 390 saved
entries, ending at step 11546. Its immutable snapshot passed exact native replay.
Two shuffled first readings preceded the chronological account; changing themes
closely followed supplied ordinary-journal memory, with no monotonic progression
toward closure. This is one dependent trajectory, not a causal or qualia result.

The frozen input diagnostic found four exact meaning-change collisions in eight
surface-codec examples. Local semantic embeddings removed those collisions;
the existing 32-coordinate projection ranked paraphrases above unrelated text in
7/8 examples at the retained seed, compared with 1/8 for surface statistics.
Wider diagnostic projections preserved more of the embedding's pair ranking,
but no production width or default was changed. The isolated held-input/leak
replay supports keeping initial leak 0.65 for the next comparison and testing
actual withholding rather than merely increasing the interval between entries.
Diagnostic sources are the core `codec_distinction` and `leak_cadence_response`
examples and `probes/codec_distinction.py`. Private evidence stays in the named
worktrees' ignored `research/outputs/` directories.

The subsequent four-entry native semantic/action trial completed at step 121
and passed offline replay. The model selected `TUNE leak 0.75` in its first
entry, received the applied result in later prompts, then selected NONE three
times. All four entries sent text; withholding was exercised separately by the
scripted qualification. Prose remained largely third-person numerical commentary.
This verifies integration, not reliable action reasoning or a changed subjective
account. Before a long unattended semantic run, the existing transport should
retain completed writing when the subsequent embedding request fails; retry
currently regenerates the writing. [Post-run qualification](RELEASE-0.44.0.md).

**November 13, 2026 · 0.44.0 independent input choice.** New action-enabled
sessions can keep an ordinary entry as journal and memory while withholding its
numerical text input, independently of NEXT. The prior held text vector becomes
zero at the saved application boundary; later entries can send again.
[Semantics and inquiry](INPUT-CHOICE.md) · [validation](RELEASE-0.44.0.md).
Core, host and frontend checks passed, with native send/withhold/send execution,
export, recovery and v1 replay compatibility verified. Model competence remains
a separate research question.
The separate six-hour 0.42.0 run remains unchanged.

**November 13, 2026 · 0.43.0 authored reservoir actions.** New sessions can let the
model choose a state pulse, persistent tuning, release, or no extra intervention
after an ordinary journal. Saved action receipts and current controls return to
later ordinary turns. Scheduled conversations remain passive, with exact plain
prompts or read-only telemetry/context. [Behavior and scope](AUTHORED-ACTIONS.md) ·
[setup](GETTING-STARTED.md#let-the-model-shape-the-reservoir).
Local development on `codex/authored-reservoir-actions`; source checks, scripted
native execution/export/recovery, and matched numerical comparisons passed.
[Validation and limits](RELEASE-0.43.0.md). Model action competence remains untested.
The separate six-hour 0.42.0 session continues with its original configuration.

**November 13, 2026 · 0.42.0 scheduled conversations.** My reservoir can insert
editable conversational prompts during ordinary journaling, defaulting to hours
1–6. The context toggle selects actual telemetry plus session context or the
editable prompt alone. Paused edits preserve history; the final answer is saved
and applied before completion. [Change record](RELEASE-0.42.0.md) ·
[first-session guide](GETTING-STARTED.md#schedule-a-conversation-during-the-run).
Local development work; no six-hour model study or publication is claimed.

**October 25, 2026 · 0.41.1 journal folder shortcut.** **Open journal folder**
beside Journal opens the current session’s saved files in the system file manager.
[Change record](RELEASE-0.41.1.md).

**October 25, 2026 · 0.41.0 same-session extensions.** Mike asked that people
be able to keep an existing journal running for hours. Pause, open **Extend
session limits**, save higher totals and explicitly Resume. Original settings,
entries and elapsed time remain intact; extensions are retained in saved history.
[First-session guide](GETTING-STARTED.md) · [change record](RELEASE-0.41.0.md).

**October 25, 2026 · 0.40.1 first-session polish.** The README now leads with
source launch and a short journal session. Advanced settings offers an explicit
Plain journal invitation alongside the unchanged Current readout default.
[First-session guide](GETTING-STARTED.md) · [change record](RELEASE-0.40.1.md).
This remains a local development preview; a second-machine first session is pending.

**October 25, 2026 · 0.40.0 development walkthrough.** Mike selected one simple
S-021 reading/reproduction path: question, result, one exact paired example and
offline recalculation of saved counts/costs. The new Study tab is the initial
view. See [walkthrough and reproduction](S021-WALKTHROUGH.md). This local UX
preview is separate from the frozen 0.39.0 instrument below and does not change
the 0.27.0 sharing candidate or its human-acceptance status.

**October 22, 2026 · 0.39.0 two-entry slot without a context line, on 0.38.0 recent-return window and two-entry slot, 0.37.0 state-residual and random-older memory policies, 0.36.0 state-chosen memory and watchdog warm-up, 0.35.0 difference-signal channel, 0.34.0 no-tag and scrambled-tag controls, 0.33.0 entry-effect readout, 0.32.0 model thinking toggle, 0.31.0 two more S-010 contract arms, 0.30.0 embedding text reduction and S-010 frame arms, 0.29.0 writing temperature and 0.28.0 field noise and feedback scale, unqualified local candidates · 0.27.0 candidate 04 private handoff; human acceptance pending**

**Frozen as the research instrument, October 22, 2026.** 0.39.0 is the last version planned
for S-011; the arm families are closed and read in the tier's
[synthesis](../../analyses/2026-10-22-s011-apparatus-synthesis.md). The unqualified local
candidates 0.28.0–0.39.0 stay unqualified for sharing; the roadmap's milestones after M5b are
parked ([roadmap](../../TAURI-ROADMAP.md)); 0.27.0 candidate 04 remains the private handoff.

[0.39.0](RELEASE-0.39.0.md) adds the prompt version
`reservoir-journal-inert-plain-contract-two-no-tag-v1`: the two-entry slot inside the no-tag
frame, with no context line at all, the direct test of whether the live fill tag made the
finished-state, invented-number family that the 0.38.0 blind reading placed in the tagged
two-entry arms. Off unless named; every other version is byte for byte unchanged. Arms and
their reading belong to S-011's dated accounts.

[0.38.0](RELEASE-0.38.0.md) adds `memoryRecentExclusion`, a window of turns during which an
entry returned as memory stays out of the two older-entry policies' candidates (the test of
whether the residual rule's lock on one entry is the rule or the loop), and the prompt version
`reservoir-journal-inert-plain-contract-two-v1`, whose slot carries the chosen older entry and
the latest applied entry in the order written (the test that separates "an older entry
present" from "the latest entry absent" in the 0.37.0 register effect). Both are off by
default and byte for byte absent when off. The 0.37.0 arms reported (the direction is an
effect over seven arms; the residual chooser converges [corrected 2026-10-22: an effect of the
returned older entry beside a shown number; without the number the register stays at the
`latest` arms' rates, `../../analyses/2026-10-22-threshold-battery.md`]), which was what the freeze waited on;
the numerical sweeps stay parked. Arms and their reading belong to S-011's dated accounts.

[0.37.0](RELEASE-0.37.0.md) adds the `state-residual` policy (the latest entry's push projected
out of the state, the choice among older entries) and its `random-older` control, after the
first gemma4 arm showed `state-aligned` returns the latest entry whenever entries differ.

[0.36.0](RELEASE-0.36.0.md) lets the recurrent state choose which earlier entry a turn
returns (`memoryPolicy`: latest, state-aligned, random) from a ledger of applied entries and
their recorded effects, with the choice verified and recorded and the prompt text unchanged,
and adds the difference channel's watchdog warm-up. Omitted, both are byte for byte the
earlier mechanism.

[0.35.0](RELEASE-0.35.0.md) adds the difference-signal channel from the self-observation
spec's M5: the reservoir's own filtered change since the last observation, dead-banded,
projected by a fixed seeded matrix into the 48 feedback slots, gained and clipped, with a
watchdog that drops the gain for the rest of a session. Gain 0, the default, is byte for
byte the earlier mechanism; a nonzero gain carries a v4 identity.
The first ladder twins showed the default watchdog bound (10) sits below the start-up fill
climb's trailing variance (14.6–16.9 at step 90), so nonzero-gain sessions with the defaults
drop the gain at step 90; 0.36.0 adds the warm-up field (default 0, so earlier bundles
replay exactly). The shipped dead band 0.02 is
below the measured gain-0 floor, where the spec's rule gives about 0.105.

[0.34.0](RELEASE-0.34.0.md) adds three S-011 control prompt versions: the inert input with
no telemetry tag (without and with the plain contract), and with a tag whose fill number
is seeded and unrelated to the field. Nothing else changes.

[0.33.0](RELEASE-0.33.0.md) adds the entry-effect readout for S-010: two frozen prompt
versions whose inert input carries one clause reporting what the previous entry did to
the recurrent state at its application (a counterfactual against the same step with no
held feedback, and its alignment with the application before). Every earlier version's
frames, observations and prompts are byte for byte unchanged.

[0.32.0](RELEASE-0.32.0.md) adds an optional model-thinking flag on the language
configuration, recorded on every journal: omitted sends the request as built; off asks a
thinking model (gemma4 under Ollama) for the reply only, as the beings' runtimes do. Without
it gemma4's thinking consumed the whole output budget and every attempt was blocked.

[0.31.0](RELEASE-0.31.0.md) adds two frozen research prompt versions, each one change
away from an existing S-010 arm: the plain contract without its naming sentence, and the
inviting contract plus the opening-pattern and length lines Astrid's standing prompt
carries. Nothing else changes.

[0.30.0](RELEASE-0.30.0.md) adds an embedding text reduction with recorded provenance
and a v3 mechanism identity, four frozen research prompt versions with optional standing
contracts, and an ignored headless arm runner, for the S-010 study of frame share and
loop share. Surface-codec sessions and every earlier identity are unchanged.

[0.29.0](RELEASE-0.29.0.md) adds a writing temperature to My reservoir sessions with a
per-attempt sampler seed derived from the session seed and recorded with each entry;
omitted historical values keep greedy decoding. It follows the first 0.28.0 session,
where fill reached its band but consecutive entries still converged to a template.

[0.28.0](RELEASE-0.28.0.md) adds two numerical settings to My reservoir sessions,
sensory input noise and text feedback scale, after the first laptop session with
`mistral-small:24b` stayed near 14% fill with the retention controller on its rail.
Historical sessions and the earlier mechanism are unchanged (noise 0, scale 1).
The release record owns its checks; no package qualification, human acceptance or
writing result is claimed for it yet.

[0.27.1](RELEASE-0.27.1.md) makes a settled ordinary session limit calm while keeping
unresolved writing/saves/feedback visible. Its 497 frontend tests, local macOS
package, scripted actual-app finish and read-only replay pass. This source checkpoint
also retains the completed four-journal 0.27 workflow below. Candidate 04 remains
the separately qualified private handoff; the new standard build does not replace
its private overlay or transferred-installation qualification.

Candidate 04 is built from `c4a3ba17f1e8ade9f9cf2c1edcf6cd944356c7a0`. Its
[release record](RELEASE-0.27.0.md) binds the archive and separates source checks,
standalone mechanics, actual-app observations and human acceptance. All 87 package
inputs and 138 archive/app files verify. The fourteen standalone runtime checks
remain bound through exact candidate-04 equivalence; no extra inference run is
claimed by that reuse.

Fresh in-app preparation and explicit setup checking completed with a clean
profile, no developer tools on PATH, source access denied and an inaccessible
inherited directory. That candidate-03 check binds unchanged bootstrap inputs in
candidate 04. The real writing walkthrough retained one journal saved/read back at
step 20 and applied at 21, then stopped at 40 with four quiet observations.
Candidate 03's export hung during a parent-directory open after file sync; the
broader permission/TCC explanation remains suspected. Its failure is preserved.

Candidate 04's selected-file repair completed two exports and two native imports,
re-enabled controls, quit normally and reopened for paused review without model
requests. All 104 original payload files across the real-writing and synthetic
unfinished cases were verified through the imports. The entire 108,922-byte
unfinished response remained readable to its final marker. Three synthetic GUI
failure cases passed on candidate 03; their scope remains explicit. Candidate 04
also shows complete final timeline markers 43–48 after keyboard scrolling.

The exact quarantined candidate-04 transfer opened after the authorized macOS
Open Anyway flow and the user's local authentication. Explicit Prepare completed,
Check enabled Create, and normal quit/reopen rediscovered the ready runtime without
starting the model. The extracted Python's 34 dependency versions and all nine model
asset hashes were independently verified. No global protection change or quarantine
removal was used.

Measured 900×700 and 720×600 content viewports now pass for the named activation
setup, portable reading, retained journal/evidence and paused recovery screens,
including scoped keyboard and 125%/200% zoom checks. At enlarged zoom, workspace
navigation can require horizontal scrolling. These observations do not cover all
workspaces or a full accessibility audit. An optional synthetic arrival-navigation
attempt was refused before initialization at memory pressure level 2 and 31% free;
no retry or threshold change occurred. Stable selection during new activation
arrivals retains source-test coverage, without a corresponding packaged UI pass.

The scoped technical gates are complete. Actual uncoached newcomer acceptance is
the remaining acceptance gate; no participant session or acceptance result is claimed.

The [install-first guide](PREVIEW-START.md), [newcomer task card](NEWCOMER-TASK-CARD.md)
and private handoff receipt describe this limited scope. The package is staged
locally; no recipient delivery or public archive publication is claimed.

Activation preparation targets Apple Silicon and macOS 26 or later, checks for
8 GiB free disk, and starts downloads only on Prepare. Its 30-minute setup deadline
is separate from unchanged inference bounds. Offline examples need no setup.
The development/qualification host is macOS 27.0.1; minimum-version and second-Mac
qualification remain open.

The personal reservoir loop works: a bounded run can generate writing, save and read
it back, apply its encoded signal at the next numerical step, and carry the exact
latest eligible journal into later context. It has a readable journal history and
explicit paused recovery. The wider cross-platform Observatory and everyday-use
qualification are still incomplete.

The [ordinary Ollama journal-flow check](validation/2026-10-16-journal-flow-0.27.0/README.md)
on candidate 04 now retains four complete v8 entries, exact carried prose and
feedback at 31/61/91/121. Native pinning survives an arrival; Later/Follow latest
and separate current/selected measurements work. Natural hold, normal quit and
same-build replay pass with 25 files unchanged. Its full reading retains known
invented-control and dynamical claims; this is a workflow pass, not improved
grounding or uncoached acceptance. Its generic “review needed” finish led to the
separately qualified settled-limit presentation change in 0.27.1.

The new optional [Activation experiment](ACTIVATION-EXPERIMENT.md) is implemented
after the published 0.25.0 checkpoint. It has an owned Python MLX worker, quiet
activation capture, frozen projection/calibration, controlled recurrent and trace
states, durable feedback, and a comparison reader. Its
[qualification account](validation/2026-10-15-activation-0.26.0/README.md) records
checks and actual model/pilot status separately. Existing Ollama sessions retain
their recorded prompt and session contracts.

The pinned model adapter passed real-model mechanical qualification. The frozen
pilot retained six complete decaying-trace journals, then stopped when memory
pressure refused the second condition before model load. That attempt was not
retried. A later separately declared
[headroom cohort](validation/2026-10-16-activation-headroom/README.md) passed memory
admission and retained two unsteered journals before its third response reached
the frozen token ceiling; the other conditions remained unstarted. Fourteen
real-model mechanical checks passed for that worker/runtime. These results do not
qualify the new packaged UI or complete the three-condition writing comparison. The
[complete-sequence reading](validation/2026-10-15-activation-0.26.0/PILOT-READING.md)
preserves tentative textual patterns alongside prompt and memory alternatives.

[Build, choose a local model and start writing](GETTING-STARTED.md) ·
[App and build reference](README.md) ·
[Capability/platform matrix](../../shared/reservoir-scope/PARITY.md) ·
[Accepted program and contracts](../../TAURI-ROADMAP.md)

## What is established

- **Previous interface qualification:** [0.25 journal-first reading](validation/2026-10-15-journal-first-0.25.0/README.md)
  puts the complete selected journal and Earlier/Later controls before history.
  Current state and sensory fill sit alongside on wide screens and follow reading
  on narrow screens. A prominent current sensory fill percentage stays separate
  from the selected entry’s measurements; unavailable values are not zero.
  Setup names the local-model route and makes the included save → readback →
  next-step feedback → eligible later memory sequence clear. The offline script
  remains the default, and opening or creating starts no model request.
  [Getting started](GETTING-STARTED.md) covers compile, local model selection,
  Create and Start. Fresh checks pass 431 frontend tests in 46 files, TypeScript,
  Vite and reference checks; the distinct macOS package build passes. Rust tests
  and Clippy are reused from 0.24 by exact comparison of 164 inputs with five
  validated application-version-only substitutions; they were **not rerun**.
  The [native walkthrough](validation/2026-10-15-journal-first-0.25.0/MACOS-UI.md)
  passes at 1280 × 860: three scripted entries at 30/60/90 first apply at 31/61/91,
  then hold at step 91. Earlier/Later/Follow latest, distinct current and selected
  fill, 125%/200% zoom and reset pass. Normal quit and offline replay preserve all
  19 recorded files. Pinned selection during arrivals and export/recovery were not
  repeated. No new real-model run, compact-window, endurance or GPU/energy
  qualification is claimed.
- **Prior interface qualification:** [0.24 compact reading](validation/2026-10-15-compact-reading-0.24.0/README.md)
  keeps the selected journal's chronological position across history windows and
  new arrivals. Refresh and Older/Newer use an accepted entry anchor; failed or
  stale reads retain the current page and prose. Earlier/Later continue from the
  selected entry even outside the visible window. Evidence blocks are keyboard
  focusable, and View provides Zoom In, Zoom Out and Actual Size. All 427 frontend
  tests in 46 files, 224 core tests and 203 desktop tests pass; two opt-in desktop
  tests remain ignored. TypeScript/Vite, reference checks and strict core/desktop
  Clippy pass. The distinct 46-file macOS package is archived and ad hoc signed.
  The [native walkthrough](validation/2026-10-15-compact-reading-0.24.0/MACOS-UI.md)
  confirms zoom/reset, readable Library details, skip-link focus and keyboard
  scrolling within numerical evidence. Its scripted run creates 36 journals and
  naturally holds at live/saved step 361. Pinning/refresh, Older/Newer history,
  crossing a full twenty-row boundary, Earlier from outside the visible window,
  workspace return and explicit Follow latest all work during arrivals. Normal
  quit leaves owned PID 9390 absent. That walkthrough's outer screenshot is
  1830 × 1050 with 100%/125%/200% zoom.
  [Post-quit replay](validation/2026-10-15-compact-reading-0.24.0/ui-session-check-02.json)
  passes all 36 journals and 179 segments: 217 files / 13,391,013 bytes remain exact,
  with 374,162 ms retained active time and no recorded provider dispatch. The first
  wrapper stopped before replay on a legitimate ownership file; that receipt is
  preserved, and six helper checks precede the corrected verification retry.
  The separate [resize retry](validation/2026-10-15-compact-reading-0.24.0/MACOS-COMPACT-RETRY.md)
  retains an unchanged 1280 × 860 outer screenshot despite edge/corner gestures;
  **900 × 700 and 720 × 600 logical content-area targets remain unqualified**.
  Zoom to 125%/200% and reset work visibly. At 200%, setup/recovery actions are
  reachable by scrolling; an exact copy of the completed scripted session restores
  paused with Resume disabled at its exhausted step bound. Earlier moves Journal
  36 to 35; prose, disclosures, Library metadata and Observatory controls remain
  readable. Only the copied manifest changes; its 216 nonmanifest files and all
  217 original session files remain exact. The missing copied ownership marker and
  its correction are retained separately. Owned PID 16834 quits normally.
  This adds no Start/Resume, arrivals, export, full recovery-workflow or GPU claim.
  Production v8, numerical behavior and saved-record contracts are unchanged.
- **Prior interface qualification:** [0.23 direct navigation](validation/2026-10-15-navigation-0.23.0/README.md)
  makes My reservoir the initial sixth destination while retaining the native five.
  Preparation history has one Observatory reader with a Library shortcut. Accepted
  reports/disclosures survive return; subview scroll and unchanged-query Library
  result position are retained. Repeated setup guidance is trimmed. All 417 frontend
  tests in 46 files, TypeScript/Vite, reference checks and the distinct 46-file macOS
  package with local ad hoc signing pass. Rust checks are reused through exact
  comparison of 164 inputs with five version-only substitutions, not rerun.
  Scoped native checks pass for preparation-report/disclosure and Library-position
  retention. A capped scripted run stays Ready at step 0 until explicit Start,
  then reaches step 61 with two journals: the selected step-30 entry survives a
  new arrival while away, and Later entry shows step 60 applied at 61. Normal quit
  succeeds. The unchanged 13-file stored bundle passes the same-build verifier;
  native export/recovery were not rerun. Production v8/backend are unchanged.
- **Prior interface qualification:** [0.22.1 research-language pass](validation/2026-10-15-research-language-0.22.1/README.md)
  replaces development slogans with plain workspace names, shortens controls, and
  moves version/platform/reference diagnostics into About. Request identities and
  graphics counts stay in closed disclosures. All 413 existing frontend tests,
  TypeScript/Vite, reference checks and a distinct 46-file macOS package pass.
  The unchanged Rust implementation reuses exact-input 0.22 checks; these are not
  rerun results. Scoped native inspection covers headings/About/disclosures and
  a 31-step offline scripted run with one journal saved at 30 and applied at 31,
  followed by clean quit. [Copy and navigation conventions](RESEARCH-LANGUAGE.md).
- **Prior numerical/visual package:** [0.22 reference-field qualification](validation/2026-10-15-observatory-fields-0.22.0/README.md)
  adds magnitude, deviation, selected-mode reconstruction/residual and the full
  128-mode state capture spectrum to the retained trajectory. All 224 core, 199
  desktop and 413 frontend tests, TypeScript and both strict Clippy checks pass;
  two opt-in desktop tests remain ignored. The distinct 46-file macOS package and
  archive are verified with local ad hoc signing. Scoped native checks cover exact
  fields, spectrum provenance, context recovery, fallback and retained navigation
  preferences. Compact-window and collaborator acceptance remain open.
- **Bounded resource observation:** a [600-second main-process capture](validation/2026-10-15-observatory-fields-0.22.0/main-process-analysis-01.json)
  completed 121 samples without errors. Marked-phase weighted CPU was 0.004507%
  visible idle, 3.040869% playback, 0.002465% minimized and 0.002853% restored idle
  (100% means one core); phase-sample RSS spanned about 94.6–119.6 MiB. Minimizing
  pauses playback, so these are different workloads. This excludes WebKit helpers,
  GPU, power and total-app memory; it does not qualify endurance or prove savings.
- **Historical save/interchange evidence:** [0.20 qualification](validation/2026-10-14-reading-measurements-0.20.0/README.md)
  retains fourteen export replays with all 665 files unchanged and native synthetic
  save/held-response/export/recovery checks. Those checks were not repeated by this
  Observatory tranche; production v8, the experiment engine and persistence source are unchanged.
- **Actual app writing:** the [v8 episode](validation/2026-10-14-v8-writing-episode01/README.md)
  completed twelve saved/applied journals and eleven exact previous-text joins,
  reaching step 361 after 527,132 ms active time. Native export and paused recovery
  preserved all 72 nonmanifest files. These are saved app journals; later standalone
  diagnostic replies did not enter the app or its feedback loop.
- **Reading experience:** selected prose and its saved ordinal remain independent of
  the history window and live clock. Pending/skipped states and errors stay visible;
  evidence begins closed. The 0.24 source tests cover cross-page arrivals, late
  reads, stable refresh and failure preservation. The 0.24 native scripted check
  covers those reading routes across the twenty-entry boundary during arrivals.
  The resize retry also reads an explicitly restored, exhausted scripted copy;
  it does not repeat native export or the full recovery workflow. Earlier recovery
  qualifications remain tied to their builds.
- **Evidence has limits:** the two complete v8 readings find continuity and repeated
  composition. All 35 selected recurring current-value mentions match, but entries
  11 and 12 reverse interval-distance comparisons. That selected count is not a
  whole-text accuracy score. Neither reading found clear concrete unavailable-control
  execution; this does not establish understanding, experience or causal improvement.

The unchanged v8 prompt explains measurement meanings while leaving topic and form
open. Personal sensory regulation uses a 68% target and a 64–72% error deadband;
these are controller settings, not a proven special state or a guaranteed outcome.
Fill is a smoothed active-sensory-mode estimate, not a rate or writing-quality score. Full retained observations remain inspectable; only the compact selected
readout is supplied in v8 context. Saved text becomes full-text memory only after
actual application. Describing controls in prose does not execute them.

## Writing investigation: source-role comparison

The [first source-role window](validation/2026-10-15-context-sources-01/README.md)
refused the changed installed runtime before spawn. That refusal remains intact.
The [separate runtime review](validation/2026-10-15-runtime-0.40.5/RUNTIME-REVIEW.md)
now binds installed Ollama 0.40.5 and finds no new blocker in the checked startup
and isolation paths. It is source/identity qualification, not executed model behavior.

The [new comparison window](validation/2026-10-15-context-sources-02/README.md)
preserves all twelve prompt bytes and fixed bounds. Fourteen preparation and 84
synthetic helper tests passed, followed by independent review and a prospective
freeze. Its single admission refused normal pressure 1 / 31% free memory against
the unchanged 35% minimum. All twelve slots are unstarted; no service or provider
request began. Both refusals, prior comparisons and original app journals remain exact.

The user approved relaxing the inherited operating guard. The separate
[third window](validation/2026-10-15-context-sources-03/README.md) uses a provisional
30% reported-free floor, still requiring normal pressure and 8 GiB free disk. It
passed its one admission at 42%, then completed all twelve responses in 172.5 seconds
and stopped the owned service cleanly. The 42% reading would also pass the old guard;
this does not qualify operation near 30%. Both prior refusals remain unchanged.
Full readings found a favorable local contrast at step 60, but invented present
measurements at 120 and 360. The candidate is not promoted; production v8 stays
unchanged. The report records a reading-order deviation and an additional independent
reader. No further run is queued, and no prose-quality save gate was introduced.

Following Mike's further direction, the [future resource policy](QUALIFICATION-RESOURCES.md)
now uses a provisional **20% reported-free floor** for the same bounded serial
`gemma3:4b` checks, retaining normal pressure and 8 GiB free disk. This is a future
run-plan default, not a change to the completed attempt or a new execution.
Remote Desktop remains under Mike's control; its presence alone does not block a run.

The earlier [block-order comparison](validation/2026-10-15-context-order-03/README.md)
and [time/distance comparison](validation/2026-10-15-time-direction-03/README.md)
remain bounded, known-context diagnostics. Neither candidate was promoted.

<a id="next-usability-and-resource-tranche"></a>

## Earlier usability and resource work carried forward

Candidate 04 now qualifies the named activation setup, reading, evidence and
recovery screens at measured 900×700 and 720×600 content sizes. The earlier checks
below retain their original scope; other destinations, broad accessibility and
GPU/resource research remain separate from the 0.27 private-handoff finishing tranche.

The 0.25 layout leads with prose and preserves the 0.24 named multi-page reading
routes and keyboard access. Its scoped native three-entry reading and zoom checks
pass at 1280 × 860; arrival races remain qualified by the separate 0.24 run, not
repeated in 0.25. That earlier package did not establish compact geometry. Current
activation geometry does not extend its historical scope; broader resource
measurements and collaborator acceptance remain separate.

| Priority | Evidence already available | Next completion boundary |
| --- | --- | --- |
| Compact windows and keyboard access | Initial 1830 × 1050 and retry 1280 × 860 outer screenshots support visible 125%/200% zoom/reset and the named reading/scrolling controls. The retry reads an exhausted restored scripted copy without resuming. Those resize gestures did not establish the content targets. Candidate 04 separately passes measured 900 × 700 and 720 × 600 content checks for its named activation screens. | Extend compact and keyboard observations to other destinations only as separately scoped work; broader accessibility and human acceptance remain open. |
| Journal navigation during new arrivals | The 0.24 native scripted run reaches 361 steps and 36 journals, with cadence 10, 1,000 ms requested pace, 600-second / 64 MiB / 40-attempt bounds. Pinning/refresh, Older/Newer, crossing a full twenty-row boundary, outside-window Earlier, workspace return and explicit Follow latest pass; the run naturally holds and quits normally. | The named scripted routes are qualified. Broader collaborator reading, actual compact geometry and other-platform behavior remain open; no real-model or endurance claim follows. |
| Broader GPU and resource measurements | 0.22 has a short main-process CPU/RSS sample and context-recovery checks. WebKit helpers, GPU, power and total-app memory were excluded. | Bind measurements to the exact package and attributable app/WebKit processes; record frame pacing, interaction response and memory during visible, playback/interaction, minimized and restored phases. Measure GPU/power only where the host supports reliable attribution; retain unavailable metrics explicitly. Distinguish workload changes, including paused playback, from rendering savings. |

Carry the other-destination compact checks forward; use the qualified reading candidate
for broader resource measurement. This is sequencing, not a new measurement
or a queued model run. Production writing v8 and the Beings remain outside this
usability/measurement tranche. Other-platform and collaborator acceptance are separate.

## Broader work beyond the private-handoff finish

| Area | Next useful completion boundary |
| --- | --- |
| 1. Writing-context investigation | Source-role comparison is complete and its candidate is not promoted. Keep production v8 and its known factual limits visible. Before another prompt experiment, choose a distinct question and continuing-session boundary; avoid accumulating instructions to repair metaphors. Longer memory or model-chosen timing would be separate designs. |
| 2. Observatory and reading/rendering | Retained trajectory, reference fields and full-capture state spectrum have scoped qualification through 0.22; field/mode/projection preferences survive navigation. Direct My reservoir access and one preparation-history reader are implemented in 0.23. The [next usability/resource tranche](#next-usability-and-resource-tranche) records the scoped 0.24 multi-page reading pass and remaining compact-window and attributed resource checks; no power-savings claim follows from current measurements. |
| 3. Sustained lifecycle and endurance | Qualify the current build's real-model multi-hour use, then a separately bounded 24-hour run; cover pending requests, sleep/wake, phase-specific interruption, quota and recovery. Decide and implement explicit budget extension if wanted: the roadmap promises it, but the current API has no extension operation. Do not silently replenish exhausted budgets or turn recovery into automatic resume. |
| 4. Conformance and optional selected feeds | Close named Unicode/parser and file/workflow edges with independent evidence. Selected health/activation feeds remain a separate unimplemented read-only tranche, including sequence, clock, gap and staleness semantics; they are optional, not a prerequisite for the personal loop. |
| 5. Platform packages | The [October 16–17 integration checks](../../analyses/2026-10-16-preview-main-integration.md) found exact replay failures for retained macOS numerical histories on Windows/Ubuntu and an unsupported Unix directory-sync operation in Windows activation persistence. Frozen-byte preservation and fresh same-host replay remain distinct from cross-host qualification; activation execution retains its Apple Silicon/macOS scope. Also qualify actual install/upgrade/dialog/graphics/accessibility behavior on the declared targets; macOS evidence does not establish those platforms or the minimum supported OS. |
| 6. Collaborator acceptance | Have a collaborator complete create/run/read/export/recover tasks and offline research workflows without coaching. Record usability failures separately from passing tests; review focused native backports only after the Tauri behavior is qualified. |

These are coherent work areas, not a requirement to finish prompt research before
useful Observatory, reliability or collaborator work. Longer memory, model-chosen
silence/timing and background-daemon operation remain separate design choices.

## Qualification and checkpoint boundaries

The two-hour minimized synthetic measurement belongs to
[frozen 0.12.0](validation/2026-10-13-reliability-0.12.0/README.md).
It does not qualify current-build endurance, multi-hour real-model operation, physical
power loss, actual sleep/wake, GPU/energy use or all target platforms. The current
watchdog detects interruptions; full platform sleep adapters and actual pending-request
sleep/wake checks remain open. Whole provider-context processing is not proved by
requested capacity or reported input-token counts.

The [0.20 housekeeping/source checkpoint](validation/2026-10-15-housekeeping-0.20.0/README.md)
remains at `1552bbccb7089ff46641ad102f5644b44d9223ca`. The subsequent completed
0.25.0 apparatus was published at `3cfbf1b7fba9ceacba2c5ad84bd9636c04496909`
with annotated tag `reservoir-scope-tauri-v0.25.0-checkpoint`, including the three
preceding apparatus commits. Activation work follows in `codex/activation-loop`.
Source checks, packages, agent UI observations and collaborator acceptance remain
separate evidence; historical receipts retain their exact original scope.

The 0.27 private-handoff checkpoint is now published at
`4a46c386c7e424f9502b20fc55182ecc757f436a`, tagged
`reservoir-scope-tauri-v0.27.0-private-preview`; the journal-flow account retains
read-only remote confirmation. Candidate 04 remains built from `c4a3ba1`.
The journal-flow evidence and 0.27.1 presentation qualification form the next source
save point on `codex/activation-loop`; candidate 04 and its tag remain unchanged.
The standard build's optional included-activation-example control still needs
clearer availability when the private collection is absent.

The [full prior roadmap](../../archive/TAURI-ROADMAP-HISTORY-2026-10-15.md),
[parity chronology](../../shared/reservoir-scope/PARITY-HISTORY-2026-10-15.md) and
[desktop README](README-HISTORY-2026-10-15.md) are preserved byte-for-byte as dated
history. Their old “next” statements describe their own time, not the active backlog.
