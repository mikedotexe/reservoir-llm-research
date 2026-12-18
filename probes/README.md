# Probes Index

`probes/` holds standalone experiment runners, reading scripts, parity fixture generators, and historical probes. Files are kept in place (not moved) so links inside the 158+ dated accounts in `analyses/` remain valid.

## Active Research Lines (December 2026)

### 1. Open Time, Lossy Memory & Progression Markers
- `probes/when_the_i_is_questioned.py` — Canonical wording-marker reference (`toDo`, `asksNoOne`, `theI`, `iFeel`, `asksReader`) held equal to the desktop app's `src/progressionMarkers.ts`.
- `probes/progression_marker_fixture.py` — Generates the JS/Python marker parity fixture.
- `probes/run_excerpts.py` — Extracts the most inward sentences and endings from any run folder.

### 2. Beneath the Words (Six Oscillatory Reservoirs at Layer 25)
- `probes/beneath_parity_fixture.py` — Generates `desktop/ReservoirScope/crates/reservoir-core/tests/fixtures/beneath-parity.json` holding `crates/reservoir-core/src/beneath.rs` equal to `research/arms/beneath_reference.py` (max diff `1.4e-14`).
- `probes/two_writers_one_room.py` & `probes/two_writers_reading.py` — Paired writers sharing a coupled six-reservoir room vs apart (with 6% natural tempo detuning).
- *(On branch `subverbal-controls`)* `probes/subverbal_controls.py` & `probes/subverbal_controls_reading.py` — Multi-seed controls (own vs foreign past, placebo tide).
- *(On branch `oscillatory-reservoirs`)* `probes/subverbal_reservoir_journal.py` & `probes/subverbal_linear_algebra_experiments.py` — Original six-reservoir bridge, Gemma 4 12B/31B runs, pause-only tangent-plane KV seeding, and note-cache Q-K pager.

### 3. Notes in Context (Lifelong KV Compression)
- `research/arms/note_cache.py` & `probes/journal_notes.py` — Keep the newest page whole and older pages as ~10–13 sentence-end KV notes.

### 4. Historical & Superseded Probes (October–November 2026)
Earlier probes (`s001`–`s024`, prefix continuation, telemetry attribution, codec diagnostics, and trace indexers) remain in `probes/` as permanent reproducible records tied to their dated accounts in `analyses/`.
