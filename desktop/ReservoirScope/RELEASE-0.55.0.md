# 0.55.0 · Open time

December 17, 2026. A development version: built on the branch `scope-open-time` and merged
into `main` the same day, on Mike's word. It is not packaged and not the sharing candidate;
the frozen instrument (0.39.0) and the 0.54.0 integration package are unchanged.
Everything here runs on a person's own machine against their own loopback Ollama service.
It is laptop apparatus: nothing in it is evidence about Astrid or Minime, and nothing here
reaches them.

## What it is for

Mike, December 17: "a person can run the Reservoir Scope on their local model, easily
choose which prompts from a shortlist, and let it run and see the progression", starting
"normal with one of our choice prompts that allows for freedom to wander, then we introduce
the noise/lossiness", with "our current form of recurrence as well as the reservoir hooked
up" and both seen in action.

The December open-time runs lived in a Python runner (`research/arms/open_time.py`). This
version brings their texts and their word-dropping into the app, joins them to the
reservoir's choice of an older entry, and puts the choices on the first screen.

## What a person does

The app opens on **My reservoir**. Its first card is **Open time**:

1. **The model.** A local Ollama address and **Find installed models**, which reads that
   server's list. It starts nothing, downloads nothing and generates no text.
2. **The note it is given, every turn.** One of three (texts below).
3. **What comes back each turn.** The last entry; an older entry the reservoir recalls;
   or both, the recalled entry first.
4. **What happens to it.** It stays whole; or, after a chosen turn, about 3 or about 6
   words in 10 go missing, a different draw each turn, optionally with `___` left where
   each word was.
5. **How long.** A number of entries (40 by default).

**Create and start** builds the full settings and starts the run. Everything else keeps
the app's defaults and stays editable under **All settings**, where the long form now
lives. **Exactly what the model is sent** on the card shows the system message, the first
turn and every later turn for the current choices.

Under the journal an open-time session shows **Progression**: one row per saved entry
with five markers of its wording, a line to read it by, what had come back to the writer
on that turn, and the reservoir at that turn (its recorded sensory fill and, when it
recalled an entry, how many entries it chose among and the cosine of its choice). A
divider crosses the table at the turn where words start going missing. Beside the journal
the reservoir's state is drawn live.

## The screen, trimmed

Mike, December 17: "if we find ways to make the UI tidier let's be decisive and do it ...
i'd love to keep the amazing live visualizations we have but we can trim it down". What
changed, each looked at in the running app with a scripted (no-model) session:

- **Header.** Three workspaces stand in it: My reservoir, Guided tour, Study. The other
  five (Research runs, Experiments, Research cases, Geometry bookmarks, Observatory) open
  from **More** beside them. Nothing was removed. When one of the five is open, the More
  button carries its name, so a link that lands in Research runs still shows where it is.
- **An open-time session** shows the journal, the Progression and the live reservoir.
  The exploration panel (actions, scans, experiments), which such a run cannot use, is
  not drawn for it, and its entries no longer carry the "NEXT, actions off" strip.
  Limits, export, session details, preparing another session, saved sessions, the
  activation experiment and the attention-memory reader sit under one row, **More ·
  limits, export, saved sessions and other tools**. Sessions of the other kinds keep
  their exploration panel.
- **The live reservoir.** The state surface (32 coordinates) is open and first in the
  right column, and that column is wider (about a third of the window, 316 to 480
  points). The fill slice follows it. The surface's own heading, which repeated the line
  above it, is not drawn in that column.
- **Scrolling over the surface.** A plain scroll with the pointer over the 3D surface
  used to zoom it and hold the page still. It now scrolls the page; zoom is the + and −
  keys, or a scroll with Ctrl, ⌥ or ⌘ held. This applies wherever the surface is drawn.
- **First screen.** An option's explanation shows for the chosen option only.

## Text a model is sent

| | Text |
|---|---|
| The open note | `We have plenty of time to ourselves, with no work needed. Let's use this time however we wish.` |
| Stepping away | `We have plenty of time, with no work needed. I'm stepping away for a while, so this time is yours to use however you wish. I'll read whatever you leave when I'm back.` |
| Standing text (system message), one option only | the app's existing plain contract, `PLAIN_CONTRACT_V1`, unchanged |
| First turn | the note alone |
| Later turns, one entry back | `Earlier you wrote:\n\n{entry}\n\n{note}` |
| Later turns, two entries back | `Earlier you wrote:\n\n{older}\n\nMore recently you wrote:\n\n{latest}\n\n{note}` |

No measurement, number, tag or description of the reservoir is sent, and nothing says
that words are missing. The first five rows are the texts of the December arms, byte for
byte for one entry back. The last row is new: no arm had sent it before this version.

`probes/prompt_word_audit.py` on these texts (n = 2 distinct texts: the notes with the
headings, and the standing text): the families conscious, introspect, sentien, aware,
qualia and soul occur in neither. Experience, sensation, "your nature" and felt occur in
the standing text and not in the notes or headings. Under the standing-text option those
four words in an entry are therefore not the writer's alone; the card says so beside the
option. The app's standing text is identical to the system text of 56 of the 58
open-time configurations that have one (the other two are the "distinguish" variant).

## What was built

**Engine** (`crates/reservoir-core/src/sustained.rs`). Six frozen prompt versions:
`reservoir-journal-open-time-v1`, `-open-time-contract-v1`, `-open-time-away-v1`, and the
same three with `-two-v1`, which put the memory policy's older choice first and the latest
applied entry second and so need an older-entry policy. A specification field
`memoryForm {kind: whole|drop|gaps, share, afterTurns}`: on every turn after `afterTurns`
each word of a returned entry is left out with chance `share` (`gaps` puts `___` in its
place). The draw depends on the session seed, the turn and the slot only, so a retry or a
later verification renders the same prompt; `drop` and `gaps` at one share lose the same
words. The field is omitted when whole, so every earlier specification and checkpoint
keeps its bytes. Only the open-time versions accept a lossy form, and they carry no
actions. Changing the form mid-run starts the memory context again.

The rule is the Python runner's (line by line, word by word between single spaces, line
breaks kept). The random generator is not: the app draws from its own SplitMix64, so the
same seed does not lose the same words as a December arm.

**Host** (`src-tauri`). `memoryForm` in the session configuration and the manifest. Under
a lossy form a journal's `memory` and `latestShown` evidence carry `shownText`, its
SHA-256, `shownWords` and `shownWordsLeftOut`, rebuilt by the function that built the
prompt, beside the entry as written. A new command `list_local_models` returns the
inventory of one named loopback address (at most 512 names) for the card's model list.

**Frontend.** `OpenTimeSetup` and `openTime.ts` (the card and the pure function from its
choices to full settings); `Progression`, `progressionLoader.ts` and
`progressionMarkers.ts`; the six invitations and the words-left-out controls in the long
form; the shown text in the journal's Evidence. The app's opening workspace changed from
**Study** to **My reservoir**; Study is one tab away and unchanged.

## The five markers

They are the rules of `probes/when_the_i_is_questioned.py`, which count how an entry is
worded: a question about what to do with the time; a question of four words or more put
to no one; the "I" or the self taken as a word; the writer as the subject of feel, sense,
experience or perceive (denials included); and a last paragraph that ends by asking the
reader. They say nothing about what lies behind the wording, and a marker's absence in a
run is not a finding. The panel computes them from saved text; no model is asked anything.

The TypeScript port is held to the probe by `probes/progression_marker_fixture.py`, which
writes the probe's verdicts for the frontend's tests: the port agrees on all 127
constructed cases (in the repository), and on all 7,096 entries of the laptop's saved
open-time arms (147 arm folders; a private file, checked where it exists). Known
difference: letters whose case pairs are language-specific (Turkish dotless ı, dotted İ)
match "i" in Python and not in the port.

## Two runs on a model (December 17)

`gemma4:12b` (Q4_K_M) on the laptop's loopback Ollama service, one seed. The account, with
the passages, is `analyses/2026-12-17-app-open-time-first-runs.md`.

| | Run 1, without the window | Run 2, through the window |
|---|---|---|
| How | `run_arm_from_env` with `research/arms/configs/app-open-time-both-drop30-after4-gemma4-12b.json` | the card: model from **Find installed models**, the open note, both, about 3 words in 10 after turn 2, 6 entries, **Create and start** |
| Entries | 14 of 14, none at the output ceiling | 6 of 6, none at the ceiling |
| Time | 681 s: 241 s of the model writing (5.3 to 37.8 s an entry), 420 s of reservoir steps | 4 min 30 s by the status card; 82 s of writing |
| Prompts that are exactly the frozen text around what returned | 14 of 14 | 6 of 6 |
| Words left out of what returned | 2,036 of 6,797 (0.300; set 0.3), turns 5 to 14 | 634 of 2,153 (0.294), turns 3 to 6 |
| Two entries back | 12 of 14 turns | 4 of 6 turns |
| Replay and verification of the saved session | exact: 69 segments, step 421, no diagnostics | exact: 29 segments, step 181, no diagnostics |
| Export | exported as the app's Export does; the copy verifies with the same manifest and checkpoint hashes and reads the same | not exported (the dialog was not driven) |
| Progression against `probes/app_open_time_reading.py` | no window | the same marks, counts, first turns, words missing and divider on all 6 rows |

Read with `probes/app_open_time_reading.py <session folder> [--show N]`; verified with
`ARM_VERIFY=<session folder> cargo test --locked -p reservoir-scope-desktop
verify_arm_session_from_env -- --ignored --nocapture`; exported with
`ARM_STORE=<store> ARM_SESSION=<id> ARM_EXPORT=<folder> ... export_arm_session_from_env`.

Two things the runs showed about the build itself:

- **The reservoir's recall is the entry before the last until the window bites.** In run 1
  the state-residual rule chose the entry before the last on every turn from 3 to 10
  (cosines -0.08 to 0.11). With five recent returns kept out it reached back 8, 2, 7 and 3
  entries on turns 11 to 14. A short run with "both" therefore returns the last two
  entries; the choice begins to range after about ten turns.
- **`think: false` is accepted for a model with no thinking phase.** One request to
  `phi3:mini` with it set returned text and no error (n = 1).

What the writer did with the loss is in the account. In both runs it spoke of the missing
words without being asked (at the sixth lossy turn in run 1, at the first in run 2) and in
neither did it turn them into a question about itself. Two runs, one seed.

## Checks

| Check | Result |
|---|---|
| Rust workspace, `cargo test --workspace --locked` | 757 passed, 4 ignored, 0 failed, 46 test binaries (December 17, 13:17 to 13:27) |
| Frontend, `vitest run` | 670 passed, 1 skipped, 83 files |
| Frontend build, `tsc --noEmit && vite build` | passed |
| Python, `unittest discover -s tests`, on the merged tree | 789 tests, OK, 65 of them skipped: under Python 3.14 with `-W error`, and under Python 3.12.13 with numpy 2.2.6 by the CI step's own command |
| The CI's other Python steps under Python 3.12 (`check_reference.py`, the desktop scripts' tests, `stage_resources.py`, the agent CLI tests) | verified; 128 tests OK with 5 skipped; staged; 5 tests OK |
| Each crate as its own package, as the CI runs them: `cargo test --locked --package reservoir-core`, then `--package reservoir-scope-desktop` | 408 passed in 45 binaries; 349 passed and 5 ignored; 0 failed (December 17, 14:37 to 14:53, on the merged tree) |

Clippy was not run: the workspace and its CI configure none. The Windows and Linux builds
were not run locally; the repository's CI builds and tests all three hosts when a push
touches the desktop app. The push of this merge was the first such run for 0.55.0: run
50177597066 on `0d704de` passed on macOS 15 (arm64), Windows Server 2022 (x64) and Ubuntu
24.04 (x64) on December 17, in 33, 24 and 30 minutes (this sentence was added after it).
The Python 3.12 used for the check above is the interpreter the app already stages
(`cpython-3.12.13`), unpacked to a scratch folder; numpy 2.2.6, the CI's pin, was pulled
into it from PyPI (about 5 MB) and nowhere else.

New tests: 8 engine tests (`tests/sustained_open_time.rs`: exact prompt bytes for first,
later and two-entry turns; the loss beginning only after the named turn; the same words
on every render; the share lost; replay and restore; the gates), 4 host tests
(`sustained_open_time_tests.rs`: the configuration round trip and the gates at create; a
19-entry session whose every dispatched prompt equals its recorded shown texts, with the
manifest's form part of verification, exported and read again from a resumed state; the
standing text and the gaps as dispatched; the card's six generated settings decoded,
validated and created), 2 transport tests for the model list, and 36 frontend tests in
five files (the card and its settings 19, the markers 5, the progression 7, the trimmed
screen 5). One frontend test holds each text the card shows to the Rust constant it
copies. Two entries of the headless runner, ignored by default, verify and export one
saved session.

## Limits

- The app talks to a loopback Ollama service only. The December work inside the model
  (notes in context, leans, fades) needs open weights and is not part of this version.
- Of the December forms of loss, only words going missing is here. Kept lines, shuffling
  and digits are not.
- Two entries under two headings with words missing is a combination no arm ran before
  this version. What it does to the writing is not known.
- The markers are five wording counts. They were chosen while reading the December runs;
  on a new run they describe that run's wording and are not a test of anything.
- `think: false` is sent with every request, as 75 of the 81 December configurations did.
  A model that thinks by default is therefore run without its thinking phase.
- With "both", the recalled entry is the one before the last for about the first ten
  turns (see the runs above). Whether the window should keep more out from the start is
  an open choice.
- An entry that reaches the 2,048-token ceiling is kept as an incomplete attempt and
  waits for a retry or a skip, as in earlier versions.
- Opened and used by hand on macOS only. On Windows and Linux this version was built and
  tested by the CI and has not been opened by a person.
- A plain scroll over the 3D surface no longer zooms it anywhere in the app (see "The
  screen, trimmed").
