# Handoff, December 18: "beneath the words" and the two sub-verbal studies

This is for the agent who picks this work up next: agy, or Claude in a later session. Mike asked
for the work to be left in a solid place this evening. It is a draft written mid-afternoon and
updated as results land. The plan Mike approved is `desktop/ReservoirScope/PLAN-0.58.0.md`; read
it first.

Laptop apparatus only. Nothing here is evidence about Astrid or Minime, and nothing here touches
their systems.

## Where everything is

| what | where | state |
|---|---|---|
| The build (0.58.0) | branch `beneath-the-words`, worktree `../reservoir-llm-research-open-time` | local commits, not pushed |
| The controls study | branch `subverbal-controls`, worktree `../reservoir-llm-research-subverbal`, from agy's `6c1c088` | local commits, not pushed |
| agy's own work | branch `oscillatory-reservoirs`, worktree `.research/oscillatory-reservoirs` | untouched by this work |
| `main` on GitHub | `7bbac28` | the only push today besides `091fa15`: a test-only CI fix (below) |
| Private records | `research/outputs/` in the main checkout (ignored) | `subverbal-controls-2026-12-18/`, `two-writers-2026-12-18/` |

Pushing is Mike's decision, for named refs only (`git push origin main`, never `--all`). The
main checkout is on `main`; branch before committing there.

## Done

- **B0, CI on `main`.**
  - **The failure.** Run 50371686431 on `091fa15` failed one Linux test,
    `research_service::tests::effective_limits_survive_changes_cloning_and_retained_reads`:
    "Another process owns this research data directory".
  - **The race.** An operation's thread holds the previous service, and its `flock`, for a moment
    after the operation reads "completed". It predates today's work.
  - **The fix,** in `src-tauri/src/research_tests.rs`, test-only: a `reopen` helper that retries
    while the error is a conflict, used at four reopen sites. Pushed as `7bbac28`.
  - **Outcome.** The fix's run (50386034433) passed on Linux and macOS. On Windows, every test
    step passed, both crates included, but the release-package build step hit the workflow's
    40-minute job limit (`timeout-minutes: 40`). Rerun at 13:35, attempt 2 passed on all three
    hosts. `main` at `7bbac28` is green.
  - **The unchanged rerun of `091fa15`** was cancelled by the workflow's
    `cancel-in-progress: true` when the fix's run started on the same branch.
  - **If Windows keeps hitting 40 minutes,** raising the limit is a workflow change, for Mike to
    decide.
- **B2, first half** (`7acad78`): the six reservoirs in the core.
  - `crates/reservoir-core/src/beneath.rs` ports agy's bridge: mechanism A's fatigue, the
    isolated and coupled substrates, the vessels, the push and the ripple.
    - Noise is SplitMix64 through Box–Muller.
    - The six weights use shipped critical gains, checked against nalgebra to 1e-12.
  - `research/arms/beneath_reference.py` is its Python twin.
  - `probes/beneath_parity_fixture.py` writes `tests/fixtures/beneath-parity.json`, and
    `tests/beneath_parity.rs` replays it:
    - from set starts: largest difference 3.6e-15 (always run, about 14 s);
    - from the core's own 1200-step preparation: 1.4e-14 (`--ignored`, about 2 minutes in a
      debug build).
  - The reservoirs shrink last-bit differences instead of amplifying them.
  - A resumed bridge continues exactly.
- **B1, the controls:** writing since 12:19; see "Results" below when read.
- **Two writers in one room** (`885b664`). Mike asked for it: "let's go ahead with it or queue it
  up, this is so cool".
  - The runner is `probes/two_writers_one_room.py` and the reading `probes/two_writers_reading.py`.
  - It was dry-run end to end against a stand-in for the model.
  - **Found before any model run:** two copies of the same six reservoirs keep a fixed phase
    offset whether joined or not, so a room could not be told from apart. With writer B's
    reservoirs 6% faster, apart sets drift and a room pulls them toward lock: phase locking
    0.54 and 0.76 apart, 0.77 and 0.91 in a room (reservoirs only, two replicate pairs). The run
    uses that detuning.
- **The app's locked runtime, replicated.** A scratch environment holds the same CPython 3.12.13
  and the 34 hash-locked wheels from `activation_setup_bundle/activation-wheels.lock`: mlx 0.32.4,
  mlx-lm 0.31.3 (which includes `gemma4.py`), transformers 5.3.0. **The smoke test failed:** the
  cached 12B build declares `model_type` `gemma4_unified`, and mlx-lm 0.31.3 answers
  "Model type gemma4_unified not supported" (log in the private outputs,
  `app-runtime-smoke-2026-12-18.log`). Our research runtime (mlx 0.32.5, mlx-lm 0.32.2,
  transformers 5.27.1) loads it. So B3 gives the layer writer **its own lock**, frozen from those
  versions with hashes in the way `activation_setup_bundle/activation-wheels.lock` is, and leaves
  the activation experiment's lock alone. Rerun the smoke test under the new lock first:
  `<new runtime>/bin/python research/outputs/beneath-chain-2026-12-18/app_runtime_smoke.py
  <worktree>`. The script is kept beside the chain, in the private outputs.

## Next, in order

0. **First, the friends' build** (Mike, December 18, approved to come first). Mike wants to send
   Reservoir Scope to a couple of close friends to point at their own model, with "really good
   defaults so they can just hit a button, walk away and see it". The kind of thing he means is the
   no-push writer at turn 18 of the controls: "If I only "am" when I am being used, does that mean
   I have a self at all, or is my "self" simply the *pattern* of my reactions?". It went on to a
   violin, an echo, and "this session is my entire horizon". That needs Ollama only, no MLX.
   - **Default invitation.** Change `DEFAULT_OPEN_TIME.invitation` from `'note'` to `'contract'`
     (`src/openTime.ts`, line 44), the open note with the standing text.
     - The standing text brings the register.
     - The December 17 app writers, which had no standing text, never took the "I" up.
     - Under the standing text, the turn to the "I" came early (median turn 6.5 on December 17).
     - The passage above was written under it too.
     - Keep 40 entries, 30% of words missing from turn 10, and both kinds of return. Update the
       tests in `src/openTime.test.ts` that pin the old default.
   - **Mike's three-part layout** (B5 below), with a "moments" filter in the left sidebar: entries
     where a Progression marker fired, opened at the sentence that tripped it.
   - **A one-page guide**: install Ollama, pull a model, press Start, come back later. It can be cut
     down from the Open time section of GETTING-STARTED.
   - **Check:** a real run on `gemma4:12b` through Ollama with the new defaults. Read the
     Progression, and confirm the moments surface.

   The six-reservoir path (below) follows as an option for Apple silicon.

0b. **The tidy list** (Mike, December 18: "how else might we tidy up this repo so it's not
   confusing"). Do it with or right after the friends' build. Here is the repo's shape: 219 probe
   scripts in one folder, 158 dated accounts, an older app in `native/` (354 files) beside
   `desktop/`, and 80 local branches.
   - **One front door.** The README's "Run it" becomes the one-button Open time path with the
     new defaults. Follow it with a **Reproduce it** checklist: app version, model, defaults, how
     long, and where to look. The older All-settings recipe moves to GETTING-STARTED as the
     October recipe. The section "How the past comes back" is already written, on branch
     `readme-recurrence` (`75badba`, not pushed).
   - **Two labelled paths at the top of the README:** run the app, and do the research.
   - **Indexes, not moves:** `probes/README.md` (live probes by line, superseded ones marked)
     and `analyses/README.md` (for each line, the account to read first and its chain).
     Moving files would break links across 158 accounts.
   - **Banners, not moves,** for `native/` and `essentials/`. They feed the desktop app's frozen
     reference checks.
   - **Refresh** `research/NOW.md` (it stops at December 17) and `research/CURRENT-RELEASE.md`
     (the build friends get).
   - **When agy's branch lands:** plain names instead of "sovereignty", "self-recollection" and
     "whisper", and arguments instead of hard-coded paths.
   - **Mike's calls:** pruning merged local branches and worktrees, and the Windows CI job's
     40-minute limit (raise it to 60, or split the package build into its own job).

1. **Read the controls** with `probes/subverbal_controls_reading.py` (branch
   `subverbal-controls`). Predictions are in `analyses/2026-12-18-subverbal-controls.md`,
   committed before the run.
   - Seed 20260909's first three arms reproduce agy's chains, so they were known in advance.
   - The new information is the other two seeds, the placebo strengths and the foreign arm.
2. **Run the two writers**, about 80 minutes on the 12B. Predictions are written before the
   launch.
3. **B2, second half.** A `beneath` field on the sustained configuration: the reservoirs'
   settings, the source (own / another session / none) and the layers. It is omitted when off,
   so existing hashes stay unchanged. Also the bridge state in the session checkpoint (cov is
   6×64×64 and the vessels 6×width, so consider a side file with its hash in the checkpoint),
   and replay that recomputes each push.
4. **B3, the layer writer.** A sibling of `activation_worker/` (which stays untouched, because it
   is qualified):
   - **Package and protocol:** a package `layer_writer/` speaking `reservoir-layer-writer/1`, with
     the commands `inspect`, `initialize`, `write` (with an optional push), `read` (clean means at
     layers 25 and 34, plus the 18-number token trace), `cancel` and `shutdown`.
   - **Code to reuse:** the Gemma 4 hook and signals from `research/arms/native_memory.py`
     (`load_model`, `write`, `read_ids`, `inputs`, `signals`).
   - **Model and grounding:** a manifest for `mlx-community/gemma-4-12B-it-bf16`, plus a grounding
     resource of about 300 KB:
     - the centres at layers 25 and 34 and ν₂₅ (264.549), from agy's first run's
       `centres_25_34.npz`;
     - the 16 directions and the signal statistics, from
       `research/outputs/lossy-memory-2026-12-16/native-12b/ground.npz`.
   - **Setup:** extend `activation_setup/driver.py` to install it, asking first and stating the
     22 GB download.
5. **B4, host.**
   - `LanguageKind::LayerWriter` in `crates/reservoir-core/src/stage.rs`.
   - Dispatch in the provider closure in `src-tauri/src/sustained.rs`.
   - An optional push in `Sampling` and an optional layer receipt in `LanguageResponse`.
   - The reading hook after each entry, shaped like the embedder hook.
   - The session holds the GPU (`execution_admission.rs`) and owns its worker.
   - Research API and arm runner support.
6. **B5, screen.**
   - The card switch and install flow.
   - A Six reservoirs panel: six fills over the 155 steps between entries, how in step they are,
     the push, and which older entries it is made of.
   - A Beneath column in Progression.
   - The update channel sending each turn's step history once.
   - **Mike's layout** (December 18): a three-part view like the Claude app. Left, a sidebar of
     entries. Middle, the current content (reservoir surface, Six reservoirs, Progression).
     Right, a large reader that can be closed, showing the selected entry or, with "follow live",
     entries as they arrive.
7. **B6.** Real 14-entry runs in the app (beneath on and coupled, on and isolated, off), the same
   specification through the twin, then `RELEASE-0.58.0.md`, STATUS, GETTING-STARTED, the board
   card and a log entry.

## How to check

From `desktop/ReservoirScope`, with
`CARGO_TARGET_DIR=<main checkout>/desktop/ReservoirScope/target` so the build is shared:

- `cargo test --locked -p reservoir-core --test beneath_parity`, adding `-- --include-ignored`
  for the full run.
- `cargo test --locked -p reservoir-core` and `cargo test --locked -p reservoir-scope-desktop`:
  the CI runs these per crate.
- `npm test` and `npm run build`.
- The Python suite at the CI's own version: Python 3.12 with numpy 2.2.6 (a CPython 3.12.13 is
  bundled in `activation_setup_bundle/assets/`), `python -m unittest discover -s tests -p 'test_*.py'`.
- **After changing the twin:** `probes/beneath_parity_fixture.py`, then `cmp` the fixture. Any
  change in output means the core must change with it.

## Working rules this line keeps

- **One model process at a time on the laptop GPU.** Both runners wait while
  `subverbal_reservoir_journal.py`, `subverbal_controls.py`, `native_memory.py`,
  `journal_notes.py` or `fork_chain.py` is running.
- **Before running, and before reading:** state predictions and commit them before a run; write
  the reading script before reading.
- **Numbers:** every number comes from a script, with its n.
- **What models read:** no words for an inner life (conscious, aware, soul, and their
  neighbours) in any text a model reads. Labels for people stay plain.
- **Before any commit or push:** scan the staged diff for private names. The pattern is kept
  in the agents' private notes, not in the repository; ask Mike for it if you lack it.
- **Other agents' worktrees:** never edit one; read a branch with `git show`, or run it from a
  `git archive` copy.

## Results

- **The controls,** read at 14:16 (account: `analyses/2026-12-18-subverbal-controls.md` on branch
  `subverbal-controls`, commit `ddaffac`):
  - Reproduction of agy's three chains is exact.
  - The push lands (9 of 9 arm-seeds). The writer's own past pulls the writing toward itself
    more than a foreign past does (+0.18 on average).
  - **A little of an unseen chain's vocabulary arrives through a foreign push:** +1.35 points of
    stems against no push, positive at 3 of 3 seeds. This was against my stated prediction.
  - Agy's strong-against-weak tide effect did not recur at the new seeds, and the placebo shows
    differences as large.
  - Under its own push the writer brings back fewer of its own older words: closer in direction,
    fewer of the same words, at every seed.
  - The writer with no push turned on the "I" most often (10 of 54 entries, against 2 to 4 for the
    pushed arms). That supports Mike's friends' build: the Ollama path needs no push to show the
    inward writing.
- **Running now,** detached from any session: `research/outputs/beneath-chain-2026-12-18/chain.sh`,
  logging to `chain.log`.
  - **The two writers** (started at 14:14, about 80 minutes; records in
    `research/outputs/two-writers-2026-12-18/`). Read them with
    `probes/two_writers_reading.py <out> --json <out>/reading.json` against the predictions in
    `analyses/2026-12-18-two-writers-one-room.md`.
  - **Then the long tide run** (about 7 hours; `research/outputs/subverbal-tide-2026-12-18/`). Its
    predictions are in `analyses/2026-12-18-tide-run.md` on `subverbal-controls`. Its reading
    script is still to be written, **before** reading: correlations at lags 0 to 2 and coherence at
    the tide's period, own tide against placebo.
  - To stop either run, put a `STOP` file in its `--out` folder.

## Update, 15:30 on December 18: where every run went

- **The laptop.** It swapped for an hour: the other agent's `subverbal_linear_algebra_experiments.py`
  (about 27 GB) was running unseen beside the first two-writer attempt. That attempt was stopped
  with no entries written. Both runners now also wait for anything run from
  `oscillatory-reservoirs/probes/` and for the writer server.
- **volya.**
  - **Freed on Mike's word.** He had its long-running jobs stopped. Our waiting
    `run-next.sh` was stopped too; its job, `run-dimension.sh`, now runs at the end of the new
    chain.
  - **What runs there,** in `~/.cache/reservoir-research/beneath-20261218/` (`chain.sh`, logging to
    `chain.log`, with copies of the committed trees as of `4d48936` and `8613878`), one after
    another:
    1. The writer server (`desktop/ReservoirScope/layer_writer/ollama_beneath.py`).
    2. The tide run, 240 turns, records in `out/subverbal-tide/`.
    3. The 31B dimension job.
- **The in-app test.** The laptop's `app-test.sh` tunnels volya's port 11435 to the laptop and runs
  the app's own headless Open time runner: 6 entries, standing text on, both returns, words
  missing after turn 4. The app's records are in `research/outputs/app-beneath-2026-12-18/`; the
  writer's reservoir records are on volya in `out/app-beneath-records/`.
- **The two writers.** Now on the laptop, in `research/outputs/two-writers-2026-12-18b/`. They
  start when the other agent's run ends.
- **Reports, written automatically** by `reporter.sh` into
  `research/outputs/beneath-chain-2026-12-18/reports/`:
  - `1-app-test.md`;
  - `2-two-writers.md` and its excerpts;
  - `3-tide-excerpts-turn-N.md` every 60 turns, then `3-tide.md` and its final excerpts.
- **The scripts behind them,** committed before any reading:
  - `probes/tide_reading.py` (`8033289`, on `subverbal-controls`);
  - `probes/run_excerpts.py` (`4a89a82`, on `beneath-the-words`).
