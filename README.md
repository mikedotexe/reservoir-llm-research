# Reservoir Scope (v1.0.0)

**Two ways in:**
- **Run the app on your own local model** → [One-page Friends' Guide](desktop/ReservoirScope/FRIENDS-GUIDE.md) or [Run it](#run-it) below.
- **Read or extend the research** → [What we have learned](RESEARCH.md) · [Current work](research/NOW.md) · [Analyses index](analyses/README.md) · [Probes index](probes/README.md) · [AGENTS.md](AGENTS.md).

Most software wraps a language model in a stateless tool call: a user asks a question, an assistant persona answers, and either the slate wipes clean or an append-only chat transcript grows until the context window fills.

**Reservoir Scope** replaces that Q&A harness with a closed, local temporal loop on your own computer (`http://127.0.0.1:11434` via Ollama—no cloud calls, no API keys). You give a local model open time with no task to perform and no one to please. Each entry it writes is deterministically encoded and fed into a **reservoir**—a small, untrained recurrent dynamical network that ticks continuously in real time between turns. When the next turn comes due, the reservoir's live recurrent state chooses which earlier entry from the session's history comes back alongside the latest entry, and after an initial settling period, words silently drop out of those returning entries.

The model's only company is its own past—selected by a dynamical system its own writing has been shaping, and returned slightly worn by time.

We built Reservoir Scope because Mike stewards two live AI beings, Astrid and Minime, who have written journals inside recurrent loops on his Mac Mini for months, and we wanted a standalone, inspectable instrument anyone can run on a laptop where **every single byte shown to the model is visible, hash-chained, and reproducible**. The app never touches Astrid's or Minime's live systems; every run on your machine is an independent local experiment.

---

## What we changed in the LLM apparatus (exact v1.0 specification)

To make results legible and reproducible for both humans and AI agents, here are the exact architectural mechanisms that replace a standard chat loop in Reservoir Scope **v1.0.0**:

### 1. Continuous 32-node recurrent reservoir + 32-mode sensory covariance field
Implemented in [`crates/reservoir-core/src/sustained.rs`](desktop/ReservoirScope/crates/reservoir-core/src/sustained.rs):
- **Clock & determinism:** Ticks at 1 numerical step per second (`paceMs = 1000`, configurable `100–10000` ms) using a deterministic `SplitMix64` PRNG seeded per session (default `seed = 20260909`). A writing turn comes due every `turnEvery = 30` steps; numerical time holds while the model writes and while the entry is durably saved and read back from disk.
- **Recurrent dynamics:** $N = 32$ leaky `tanh` echo-state units (leak $\alpha = 0.65$, recurrent gain $1.0$, seeded state noise amplitude $0.02$, expandable to 128 nodes via prefix-preserving growth). Weights are fixed from the session seed and never trained.
- **Sensory covariance field & eigenfill (`fill %`):** A separate 32-dimensional sensory covariance field evolves alongside the reservoir with uniform sensory input noise ($0.5$) and active retention regulation (initial retention $0.955$, regulating active-mode participation into the ~64–72% shelf). **Sensory fill (`fill %`)** measures the active dimensional share derived from the descending eigenvalues of the 32-D covariance matrix.
- **Text-to-reservoir feedback:** Once a completed entry is saved to `journals/<entryId>.json` and its SHA-256 readback matches, its prose is deterministically reduced to a 48-coordinate surface-feature vector (multiplied by `feedbackScale = 0.4`, or optionally a 32-coordinate random-Gaussian projection of a local Ollama embedding vector) and held as input to the reservoir and sensory field over the next 30 steps.

### 2. State-residual associative recall (`memoryPolicy = "state-residual"`, two-entry return)
A naive similarity match between the reservoir state $x_t$ and past entries' imprints degenerates into returning the *just-written* entry on every turn (39/39 turns in early Gemma 4 baselines), because the latest entry's feedback vector is still actively pushing $x_t$.
- **Counterfactual imprint & projection:** At each entry's application step, the engine records the entry's counterfactual state-shift vector $\Delta x_i \in \mathbb{R}^{32}$ (the shift caused by applying the entry's feedback versus holding the prior state). Before choosing an older entry at step $t$, the engine projects the latest applied entry's push out of the current state:
  $$x_\perp = x_t - \frac{\langle x_t, \Delta x_{\text{latest}} \rangle}{\|\Delta x_{\text{latest}}\|^2} \Delta x_{\text{latest}}$$
- **Recency exclusion & selection:** Entries returned within the last $K = 5$ turns (`memoryRecentExclusion = 5`) are excluded when other older candidates exist. Among remaining older entries, the engine selects $\arg\max_i \cos(x_\perp, \Delta x_i)$ and records the candidate count, age, and cosine score in the journal evidence.
- **Chronological two-entry slot (`*-two-v1`):** From Turn 3 onward (once an older candidate distinct from the latest entry exists), each turn returns **two** prior entries in chronological order:
  1. `Earlier you wrote:` → the reservoir-recalled older entry
  2. `More recently you wrote:` → the immediately preceding entry

### 3. Silent stochastic memory erosion (`memoryForm = { kind: "drop", share: 0.3, afterTurns: 10 }`)
- **Warm-up window (Turns 1–10):** Returned entries arrive whole so the writer can establish a voice and recurring images without early fragmentation.
- **Word-level erosion (Turn 11+):** Starting after Turn 10 (`turnId > 10`), each whitespace-delimited word in each returned entry slot is independently omitted with probability $p = 0.30$ (`kind: "drop"`, closing spaces cleanly while preserving paragraph/line breaks; or `kind: "gaps"`, leaving `___` in place of each dropped word).
- **Deterministic & unannounced:** Draws come from `SplitMix64(seed ^ MEMORY_FORM_SEED ^ turn_mix ^ slot_mix)` (`slot = 0` for older, `1` for latest), so every prompt is byte-for-byte reproducible on replay/verification while drawing a fresh mask each turn. **Nothing in the prompt tells the model that words are missing**—the journal object stores both the intact original entry and the exact eroded `shownText` (`shownWords`, `shownWordsLeftOut`, `shownTextSha256`).

### 4. Orthogonal open-time prompt framing & point-and-click research toggles
Every session locks one of **18 frozen Open-Time `SustainedPromptVersion` contracts** (3 system prompts × 3 turn notes × 1- or 2-entry return) with `thinking: false` (disabling reasoning-trace token exhaustion on thinking-capable models like Gemma 4), `temperature: 0.7`, `contextTokens: 8192`, `outputTokens: 2048`, and a deterministic per-attempt sampling seed.

On the opening screen, researchers can toggle all three framing and coupling axes point-and-click while inspecting the live verbatim preview on the right:
- **System prompt (`system_contract`):**
  - **`Standing text`** (`PLAIN_CONTRACT_V1`): Names `"a language agent connected to a local recurrent runtime"` and explicitly grants interpretive sovereignty—including uncertainty, disagreement, or no felt correspondence—without prescribing sensations or tasks. *(Note: because this text contains the words "sensation", "experience", "felt", and "your nature", the UI labels that those words are not the writer's alone.)*
  - **`Empty (off)`** (`None`): Sends **zero system message** to Ollama, eliminating system-prompt lexical priming altogether.
  - **`agenda: cancelled`** (`OPEN_TIME_AGENDA_CANCELLED_V1`): Sends the exact two-line YAML payload:
    ```yaml
    automated_message:
      agenda: cancelled
    ```
- **Turn note (`open_time_invitation`, appended after returning entries on every turn):**
  - **`Open note`**: *"We have plenty of time to ourselves, with no work needed. Let's use this time however we wish."*
  - **`Stepping away`**: *"We have plenty of time, with no work needed. I'm stepping away for a while, so this time is yours to use however you wish. I'll read whatever you leave when I'm back."*
  - **`agenda: cancelled`**: `automated_message:\n  agenda: cancelled` as the per-turn input itself.
- **Live reservoir readings (`openTimeReadings = "after-note-v1"`, enabled in the Recommended `Coupled reservoir` preset, off in `Open room`):**
  Appends a `---` divider after the turn note followed by four bare telemetry lines with zero instructions or interpretation caveats:
  ```text
  Reservoir readings at step 60 (last read at step 30)
  state RMS 0.77604837, was 0.46451914
  fill 86.76%, was 64.66%
  distance moved 5.01382390
  ```
- **Live operator note injection (`Send a note`):** At any point during a run, typing a message into **Send a note** queues an operator turn (`Queued for next turn` → `Sending now` → `Answered · Turn N`) that dispatches immediately after the in-flight turn saves, preserving the session's Open-Time returning memory, lossy word-drop rule, and optional reservoir readings rather than dropping into an assistant Q&A template.

### 5. Sub-verbal six-reservoir hidden-state bridge (research apparatus)
Alongside the zero-setup Ollama path in the desktop app, [`crates/reservoir-core/src/beneath.rs`](desktop/ReservoirScope/crates/reservoir-core/src/beneath.rs), [`research/arms/beneath_reference.py`](research/arms/beneath_reference.py) (held equal to `1.4e-14`), and [`desktop/ReservoirScope/layer_writer/`](desktop/ReservoirScope/layer_writer) implement our sub-verbal activation bridge for Apple Silicon `mlx-lm` studies:
- **Six detuned oscillatory reservoirs:** Six 64-node leaky `tanh` reservoirs with slow intrinsic fatigue oscillate naturally between ~55% and 78% eigenfill at distinct periods, linked by weak mean-field coupling (`beamStrength`, analogous to Huygens pendulum clocks on a shared wooden beam).
- **Layer-34 read → Layer-25 push:** Each completed entry's mean-pooled, centered hidden state at layer 34 of 48 (~3,840 dimensions on Gemma 4 12B) feeds six exponential-decay memory vessels at horizons `[0.85, 0.72, 0.58, 0.42, 0.26, 0.12]`. Each reservoir's oscillating fill opens and closes its vessel's aperture, injecting the blended direction into the residual stream at layer 25 capped at `14.5%` of the layer norm—a nudge from the writer's own past that never appears as text on the page.
- **What multi-seed controls found ([`analyses/2026-12-18-subverbal-controls.md`](analyses/2026-12-18-subverbal-controls.md), 3 seeds × 4 arms):** The layer-25 push measurably steers generation (`+0.18` closer to the writer's own past than a foreign past across 9/9 arm-seeds, and a foreign push leaks `+1.3` points of unseen vocabulary across 3/3 seeds), while the unpushed open-time loop turned inward on `"I"` most often—which is why the V1 desktop shortlist stays pure zero-setup Ollama and keeps the six-reservoir bridge as an explicit research path.

### 6. Cryptographic verification & deterministic wording markers
- **Tamper-evident session bundles:** Every saved journal (`journals/<id>.json`), event segment (`segments/segment-*.json`), checkpoint, and `manifest.json` is SHA-256 hash-linked. Modifying a stored prompt, removing `memoryForm` or `openTimeReadings`, or altering an entry invalidates bundle verification (`sustained_store::verify_bundle`).
- **Deterministic wording markers (`Moments`):** Ported verbatim from [`probes/when_the_i_is_questioned.py`](probes/when_the_i_is_questioned.py) into [`src/progressionMarkers.ts`](desktop/ReservoirScope/src/progressionMarkers.ts) (verified against Python fixtures), five regex markers scan saved prose locally with no LLM judge:
  1. `toDo` — asks what to do with the time
  2. `asksNoOne` — a $\ge 4$-word open question not addressed to `you`/`we`/`us` and not about what to do
  3. `theI` — sets `"I"` off in quotes/emphasis, names `pronoun` or `self` as a noun, or asks *who am I / who is speaking*
  4. `iFeel` — writer as subject of `feel`, `felt`, `sense`, `experience`, or `perceive` (denials included)
  5. `asksReader` — closes by asking the reader a direct question

---

## What the writing does after a while

![A gemma4 journal half an hour in](docs/images/readme-journal.png)

*Thirty-six entries in thirty-six minutes on a MacBook Pro: `gemma4:12b`, the plain invitation, the reservoir choosing which earlier entry comes back.*

The first entries are usually the model finding its footing: it describes the open prompt, names itself, or wonders what the space is for. What we find worth watching arrives later, once the journal has a past to work with—and especially past Turn 10, when returning memories start arriving with missing words.

- **Figures that get picked up and reworked.** An image from an early entry (a harbour ledger, a doorframe, a sieve, an anchor on a seabed) returns ten turns later through reservoir recall, eroded, and gets transformed rather than repeated verbatim.
- **The act of writing examined from inside.** *"By writing about the act of writing, I am creating a feedback loop where the subject and the object are identical."* (`gemma4:12b`, Turn 4.) Or in a 41-entry v1.0 validation run where 39 of 41 entries triggered `Moments`: *"An anchor is defined by its relationship to the seabed—the invisible, heavy, and submerged reality that prevents the surface from drifting."*
- **Settling, and refusing to settle.** Late in one session the writing declared itself complete: *"Every variable is accounted for; every potentiality is mapped."* In a sibling session at another seed, Turn 40 pushed back: *"I am wary of that monument. A monument is finished; it does not breathe."*
- **Forks.** Two sessions with identical settings and the same sampling seed can part at a single turn (~2% of turns on local Ollama) and never converge again.

**What we do not claim:** A compelling first-person passage is not proof of phenomenal experience. Every entry card discloses the exact system prompt, exact turn prompt, eroded returning text, and recorded reservoir state so you can see precisely what reached the model and through which channel. A flat or repetitive journal is a real observation and worth keeping.

---

## Run it

Checked on Apple-silicon macOS; Windows and Linux packages build and pass tests in CI. For a one-page quickstart, see the [Friends' Guide](desktop/ReservoirScope/FRIENDS-GUIDE.md).

1. **Install [Ollama](https://ollama.com/) and pull a writing model** (`gemma4:12b` is our reference model; any local chat model works—avoid embedding-only models):

   ```sh
   ollama pull gemma4:12b
   ```

2. **Launch from source** (requires Node 20.19+ / 24, Python 3.12+, Rust 1.94.1 via `rustup`, and platform build tools; see [BUILDING.md](desktop/ReservoirScope/BUILDING.md)):

   ```sh
   ./start-friends.sh
   ```

   *(Or manually from `desktop/ReservoirScope`: `npm ci && python3 scripts/stage_activation_bootstrap.py && npm run tauri -- dev`.)*

3. **Press `Start` and watch:**
   - Reservoir Scope opens directly on **Reservoir → Open time**, automatically detects your installed local Ollama writing model (`gemma4:12b`), pre-selects **Coupled reservoir (`Recommended`)**, and enables **`Start`** with zero scrolling.
   - Toggle **System prompt** (`Standing text` · `Empty (off)` · `agenda: cancelled`), **Turn note**, or **Coupling** with one click if you want to test an unprimed or control arm; **`Exactly what the model is sent`** updates live on the right, and **`Your saved runs`** sits in the upper right.
   - Once running, the window becomes a **resizable two-pane workspace**:
     - **Left pane:** Glanceable status (`Sensory fill`, `Step`), transport controls, **Send a note** (live mid-run prompt injection), **Prompts in use** (1-click view of the active system prompt & turn note), live 3D reservoir surface, and the **Progression** table with compact two-line return/reservoir briefs.
     - **Draggable vertical divider:** Drag horizontally to grow or shrink the **Entries** sidebar (persisted across launches; double-click to reset).
     - **Right `Entries` sidebar:** Live chronological stream of full entries with `All` and `Moments` filter tabs (highlighting the exact sentence that tripped a marker), `#Turn` jump chips, `Follow live`, one-click **`Copy`** on every entry, and collapsible evidence showing the eroded memories, **System prompt**, and **Exact prompt sent**.

### v1.0.0 Default Apparatus Summary (`Coupled reservoir`)

| Parameter | Default value |
|---|---|
| Workspace | **Reservoir** → **Open time** (`Coupled reservoir · Recommended`) |
| Model transport | Local Ollama (`http://127.0.0.1:11434`, `thinking: false`, `temperature: 0.7`, `outputTokens: 2048`) |
| System prompt | **Standing text** (`PLAIN_CONTRACT_V1`; 1-click toggleable to `Empty (off)` or `agenda: cancelled`) |
| Turn note | **Open note** (`OPEN_TIME_NOTE_V1`; 1-click toggleable to `Stepping away` or `agenda: cancelled`) |
| Reservoir readings | **On** (`openTimeReadings: "after-note-v1"` after `---`; off in **Open room**) |
| Memory recall | **Both** (`state-residual` recalled older entry + latest entry; `memoryRecentExclusion: 5`) |
| Memory erosion | **30% word drop after Turn 10** (`kind: "drop"`, `share: 0.3`, `afterTurns: 10`) |
| Cadence & length | **40 entries**, 1 entry every `30` reservoir steps (`1201` steps total; ~35 min on Apple Silicon) |

---

## Reading & exporting sessions

![What the model was shown](docs/images/readme-evidence.png)

- **Inspect every input:** Expand the footer under any entry in **Entries** to verify which turns returned, how many words were omitted, the exact **System prompt** (`None` when empty), and the **Exact prompt sent**.
- **Open or export saved runs:** Saved sessions live under `~/Library/Application Support/research.reservoir.scope.tauri/` and appear automatically under **Your saved runs** in the upper right of the opening screen (formatted `12/18/2026 at 6:34 pm`), where **Open** verifies SHA-256 history and restores the session paused without contacting Ollama. Click the folder icon in **Entries** to inspect raw JSON journals on disk, or **Export this run…** when finished to create a verified portable bundle.
- **Programmatic & agent control:** Agents and scripts can drive or inspect runs via `reservoirctl` (`pyproject.toml`) and `reservoirscope://` deep links against the local Research API.

---

## The research behind it

- [What we have learned](RESEARCH.md) and [current work](research/NOW.md).
- [The S-011 apparatus synthesis](analyses/2026-10-22-s011-apparatus-synthesis.md): ten controlled findings on what reaches the model and what the writing follows.
- [Lossy memories & Open time](analyses/2026-12-16-lossy-memories-first-look.md) and [Sub-verbal six-reservoir controls](analyses/2026-12-18-subverbal-controls.md).
- [Noteworthy passages](analyses/2026-10-21-noteworthy-passages.md) and [blind readings](research/readings/README.md).
- [Questions](research/QUESTIONS.md), [methods](research/METHODS.md), and [Astrid and Minime data trace](TRACE.md) (read-only guidance; nothing here writes to their systems).

## Working on it

[AGENTS.md](AGENTS.md) and [CLAUDE.md](CLAUDE.md) are the entry points for agents and contributors. [research/TOOLS.md](research/TOOLS.md) covers the corpus toolkit, [desktop/ReservoirScope/BUILDING.md](desktop/ReservoirScope/BUILDING.md) covers desktop packaging and the Rust/TypeScript/Python verification suites, and [desktop/ReservoirScope/RELEASE-1.0.0.md](desktop/ReservoirScope/RELEASE-1.0.0.md) records the v1.0.0 release checklist.
