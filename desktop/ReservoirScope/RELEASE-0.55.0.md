# 0.55.0 · Open time

December 17, 2026. Local development version on the branch `scope-open-time`. It is not
merged, not packaged and not the sharing candidate; the frozen instrument (0.39.0) and the
0.54.0 integration package are unchanged. Everything here runs on a person's own machine
against their own loopback Ollama service. It is laptop apparatus: nothing in it is
evidence about Astrid or Minime, and nothing here reaches them.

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

## Checks

| Check | Result |
|---|---|
| Rust workspace, `cargo test --workspace` | 757 passed, 3 ignored, 0 failed, 46 test binaries (December 17, 12:28 to 12:38) |
| Frontend, `vitest run` | 664 passed, 1 skipped, 82 files |
| Frontend build, `tsc --noEmit && vite build` | passed |
| Python, `tests.test_progression_marker_fixture` | 4 passed |

New tests: 8 engine tests (`tests/sustained_open_time.rs`: exact prompt bytes for first,
later and two-entry turns; the loss beginning only after the named turn; the same words
on every render; the share lost; replay and restore; the gates), 4 host tests
(`sustained_open_time_tests.rs`: the configuration round trip and the gates at create; a
19-entry session whose every dispatched prompt equals its recorded shown texts, with the
manifest's form part of verification, exported and read again from a resumed state; the
standing text and the gaps as dispatched; the card's six generated settings decoded,
validated and created), 2 transport tests for the model list, and 31 frontend tests in
four files. One frontend test holds each text the card shows to the Rust constant it
copies.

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
- An entry that reaches the 2,048-token ceiling is kept as an incomplete attempt and
  waits for a retry or a skip, as in earlier versions.
- macOS only so far; the Windows build has not been run with this version.
