# Reservoir Scope 1.0.0 (`v1.0.0`)

**Date:** December 18, 2026  
**Scope:** Major Version 1 release of Reservoir Scope (`desktop/ReservoirScope` `1.0.0`), unifying the zero-setup Ollama Open-Time apparatus, orthogonal prompt-framing controls, mid-run operator note injection, and resizable two-pane Entries workspace, alongside the core six-reservoir oscillatory engine (`crates/reservoir-core/src/beneath.rs`) for research arms.

## Apparatus & Desktop Changes in 1.0.0

1. **Zero-scroll landing screen & auto-detected local models (`src/OpenTimeSetup.tsx`, `src/openTime.ts`):**
   - Queries loopback Ollama (`http://127.0.0.1:11434`) quietly on mount, skips embedding-only models, selects an installed writing model (preferring `gemma4`), and enables **`Start`** immediately on launch.
   - Upper-right **`Your saved runs`** flat ledger (`M/D/YYYY at h:mm am/pm`) above the live **`Exactly what the model is sent`** verbatim preview.
   - Three approachable V1 shortlist presets with concise three-line summaries:
     - **Coupled reservoir (`Recommended`, default):** `PLAIN_CONTRACT_V1` system prompt + `OPEN_TIME_NOTE_V1` turn note + `openTimeReadings: "after-note-v1"` after `---` + `state-residual` recalled older entry & latest entry (`memoryRecentExclusion: 5`) + 30% stochastic word drop after Turn 10 (`40` entries).
     - **Open room:** Same `state-residual` recall and 30% lossy erosion after Turn 10, without numerical readings (`readings: false`).
     - **Stepping away:** Empty system prompt (`null`) + `OPEN_TIME_AWAY_V1` turn note + `state-residual` recall and 30% lossy erosion after Turn 10.

2. **18 frozen Open-Time prompt versions & point-and-click research toggles (`crates/reservoir-core/src/sustained.rs`, `src/openTime.ts`):**
   - Full $3 \times 3 \times 2$ orthogonal matrix of **System prompt** (`Standing text`, `Empty (off)`, `automated_message:\n  agenda: cancelled`) $\times$ **Turn note** (`Open note`, `Stepping away`, `agenda: cancelled`) $\times$ return arity (1-entry vs 2-entry `-two-v1`), plus one-click **Coupling** toggles (`Reservoir readings`, `Lossy prior entries`).
   - `project_journal` (`src-tauri/src/sustained.rs`) projects `systemContract` (`string | null`) on every ordinary and operator-note journal turn.

3. **Live mid-run custom note injection (`Send a note`):**
   - `send_sustained_note` / `cancel_sustained_note` Tauri commands (registered in `build.rs` and `capabilities/main.json`) queue an operator note during active generation (`Queued for next turn` → `Sending now · Turn N` → `Answered · Turn N`), dispatch on the immediate next step, and preserve Open-Time returning memory, lossy word-dropping, and optional `openTimeReadings`.

4. **Resizable split-pane live workspace & glanceability pass (`src/MyReservoir.tsx`, `src/EntriesStreamPane.tsx`, `src/Progression.tsx`):**
   - Top navigation renamed `My reservoir` → **`Reservoir`**.
   - Independently scrollable left apparatus pane (glanceable `Sensory fill` & `Step` status, transport controls, **Send a note**, 1-click **Prompts in use**, 3D state surface, and spacious **Progression** table with stacked two-line `#4 recalled, #13` / `39/142 missing` and `fill %` / `1/N · cos` briefs).
   - Draggable vertical resize separator (`34%–74%`, default `58%`, persisted in `localStorage`) next to the large right **`Entries`** sidebar (`All` / `Moments` sentence-highlighted stream, `#Turn` jump chips, `Follow live`, one-click **`Copy`**, and inline `System prompt` + `Exact prompt sent` disclosures).

5. **Verification:**
   - Frontend: `tsc --noEmit` (`0` errors), `vitest run` (`87/87` files, `719` passing tests), `vite build`.
   - Rust (`--locked`): `reservoir-core` (`sustained_open_time` `17/17`) and `reservoir-scope-desktop` (`open_time` `6/6`, `check_ins` `12/12`, `send_note` `1/1`).
   - Live end-to-end macOS run on `gemma4:12b` via loopback Ollama: zero-scroll start, live mid-run note injection & reply verification, 41/41 verified saved entries (`39/41` Moments) through step `1201`.
