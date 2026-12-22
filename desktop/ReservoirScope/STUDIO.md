# Reservoir Scope Studio

Start with a saved Open time run. Choose **Memory replay**, pick a precision and open an entry on either side of the comparison. The panel reads saved observations and committed feedback. It works with the model offline.

For a new run, **Reservoir-led**, **Learned memory**, **Open page**, **One invitation** and **Continuous** target the bundled Metal writer. **Open room**, **Fragments** and **Coupled reservoir** target Ollama. Selecting a starting point loads its settings and length. For a one-setting comparison, start from the previous run and edit a single control. Check the model, opening, seed, earlier text and readings before starting. The setup covers the Open time settings. A run made under All settings can have additional parameters that the short form cannot reproduce.

## Open page and One invitation

In **Open time**, choose **Open page** for Gemma or **One invitation** for a shorter opening. Use **Start Metal writer** if
it is offline. Check the served model and the **Opening** and **Later turns**
previews, then start. Each preset gives the writer eight scheduled turns at
temperature 1. The first turn contains a single user message.

**Open page** gives Gemma the following message.

> This page is yours, Gemma. There's no need to address anyone or offer help.

**One invitation** uses a shorter message.

> This time is yours.

The longer wording explicitly removes the expectation of helping someone.
It can influence what the model writes. Neither preset asks for an account of
inner experience. Use **Continuous** with **No opening note** to leave out
the user message entirely.

There is no standing prompt. Scope supplies no follow-up question, readings,
commands or excerpts. Later automatic requests add no user tokens. A sampled
stop ends the reply. A stop before any token counts as a silent turn, even at
the opening. Repeated text stays in the journal. At 1,024 tokens the app marks
the limit and saves the text so far. The next automatic request continues the
same reply. The schedule can end with a reply still unfinished.

A note you send adds a user message at a turn boundary. A note queued before
the opening waits until that first opportunity has passed. The note can change
the rest of the run. For an uninterrupted sample, simply let the schedule run.

The writer keeps the opening and original token IDs in an 8,192-token window.
On overflow it keeps the opening plus a recent portion of the history as
described below. The reservoir can also affect token probabilities. The
writer checks the run ID outside the text and refuses a continuation if it
has lost the session or another run owns the context. Saved entries remain
readable after the writer exits. A new run starts fresh.

The invitation can elicit anything from offers of help to descriptions of
the interaction. To study that language, read the sequence alongside the
actual messages. The wording alone cannot establish subjective experience
or show that a memory intervention caused it.

## Try Reservoir-led

In **Open time**, select **Reservoir-led**. Use the bundled Chronotope Metal
writer. An older writer can still serve Learned memory but cannot start this
experiment. Finish or save the current session before switching writers.

The preset gives Gemma the Open page invitation once. The run has twelve
opportunities including the opening. After a complete reply, each automatic
opportunity advances a small reservoir by up to 32 simulation ticks. It only
calls the model if enough activity persists. The state carries across windows.
The controller does no work between requests or while paused. There is no
fallback call when a window ends. A run can finish with many blank windows.

- **Quiet window** means no model evaluation. The state advanced without new
  text. The journal, attention cache and previous feedback stay intact.
- **Silent stop** means the writer received an opportunity and sampled a stop
  before any text. No replacement text or retry is requested.
- **Your note** and **continuation after token limit** go directly to the
  writer. An unfinished reply enters the controller once, when it closes.

Open **Progression** for the two kinds of silence. A matched writer receipt
shows the trigger, ticks within this window and peak active units. An event
can complete a streak from an earlier window. Eligible older pages can
influence tokens through the existing learned layer. Their contribution
varies with the reservoir state at the event. No phrase, instruction or
ranked list is added. When verified, **Samples changed by page weighting**
compares the same draw with ordinary page weights while keeping the rest of
the learned layer intact. It describes a local choice on the observed prefix.

Choose **Learned memory** for the scheduled comparison. The two modes have
the same opening and both preserve native stopping. Equal opportunity counts
can produce different numbers of calls. For a matched study, compare actual
calls and inspect which pages remained in the token window.

## Read a Learned memory run together

Choose **Open time → Learned memory** for a 12-turn experiment with the
Chronotope Metal writer. It uses the exact Open page invitation above. No
later automatic message names a topic, requests introspection or asks for
recall. The first two completed replies normally supply the starting material.
The most recent reply stays in attention while it fits. Older pages can
influence the next word through a temporary learned layer. A single answer
can span multiple segments. Automatic silence adds no page.

Pause at a turn boundary to read. Leave Studio and its writer running to
resume with the same memory. Quitting, resetting or changing the writer
ends the in-memory history. The journal remains available. Repeating the
same request with the same attempt ID returns its last receipt. Conflicting
retries fail, and a failed partial commit requires a fresh writer session.

Read a whole entry first. Expand its context line, then **Memory and turn
boundaries**. For a matched entry the app reports how many older pages
supplied eligible examples, how often the learned layer changed scores, and
how many draws changed with the reservoir held fixed. Positions count from
one inside that segment. A token can be part of a word or the closing stop.
The app shows up to eight changed positions. Missing replay evidence means
the comparison was unavailable. The counts cover recorded segments only.

For a private reading copy, run the following from the repository root with
the local model and its original tokenizer available. Choose a new file in
the ignored outputs directory. The copy includes the writing and short
lead-ins from the actual draws. Keep it private along with the trace.

```sh
python -B -m probes.scope_studio_reader "$TRACE_JSONL" research/outputs/reading.html
```

### What is learned

The readout pairs a normalized hidden state immediately before a token
with the content token that the writer sampled. The existing vocabulary
mask excludes stops and limits direct targets to selected English words.
User notes themselves supply no targets. Their influence can still appear
in the writer's states and replies. Up to 16 earlier pages contribute at
most 256 examples each, evenly spaced with a shared limit of 1,536.
At least two examples are needed. A capped continuation stays open until
a stop or intervening note. A complete page becomes eligible once its
tokens leave the actual attention window.

The temporary ridge fit uses centered, unit-length states to predict the
next content token. Each current state supplies a cue.
The writer combines the resulting signed scores (gain 3, clipped to ±1.5)
with its ordinary H6 reservoir scores. At positive temperature, the mass
correction keeps total content probability fixed, leaving stop probability
unchanged at that prefix. No base weights are saved or overwritten.

The full read comparison removes both contributions. The learned comparison
removes just the fitted term, keeping the same prefix, H6 scores and random
draw. Neither comparison simulates a different continuation. A measured
word change alone cannot establish that Gemma recognized a particular
experience. Comparing whole runs against ordinary Open page also changes
the amount of visible text. Use a matched retained prefix and shuffled
associations for a stronger test.

## Continuous with no opening note

For a fresh Metal run, choose **Continuous**. The default is **No opening
note**. The model starts from the assistant header alone. The app sends
an empty user field over HTTP. The bundled writer removes that field
before tokenization. With the locally cached Gemma 4 31B tokenizer the
initial IDs were `2 105 4368 107 100 45518 107 101`. They include the
model role and an empty, closed thought channel. Studio can observe
sampled output and writer state. It cannot report a private train of thought.

A new run requires an idle, compatible writer and a confirmed reset.
This check does not reserve the writer against a different app. The
writer is a shared service, and a later request can still change it.
Use one client at a time. An older writer will leave this option unavailable.

Automatic turns start without a system message, invitation, readings or
pasted journal entries. A first-token stop advances the schedule and leaves
prior feedback intact. It adds no entry. **Progression** lists the confirmed
turn numbers even after reopening. Missing entries, failed requests and
manual skips do not count. An explicit human note changes the condition.
It supplies text on its own turn and may persist in the writer's memory.
The blank setting applies to the opening, not to later cached context.

**Continuous solo** is available in the opening note menu for comparison.
It supplies the earlier invitation. The two settings also differ in the
writer rules below.

## What reaches the writer

- Discovery reads the local inventory. It never launches Metal on mount. An already available Metal writer opens with a continuous setup for 20 scheduled turns. The Continuous preset offers 180 turns. With no Metal inventory the initial configuration is Coupled reservoir on Ollama.
- **Start Metal writer** can load or download weights. The bundled launcher inherits its model, calibration and writer options from the launching process. The negotiated tag is the name the writer serves. A tag by itself cannot verify which weights were loaded.
- The optional Studio preview has its own profile. The regular build uses the regular Scope profile. Both applications can reach the same Metal writer on port 11435. Creating a run requests a writer reset. Quit the other instance before starting a new Metal session. Reading a saved run requires no generation.
- The journal distinguishes the entry selected by the policy from text present in Scope’s actual request. A continuous writer uses its own cached context and can ignore repeated material. The request alone cannot establish token consumption.
- Writer numbers are local to the writer process. A match requires a unique reply digest and reduced seed, matching model tag and a timestamp inside the corresponding request interval. A greedy request explicitly recorded at temperature zero uses the writer’s default seed of zero. Missing or ambiguous data stays unattributed. The live writer retains a rolling window of 512 receipts. The journal alone cannot reconstruct that window.
- The Writer view distinguishes a change to token scores from a measured layer adjustment. Neither establishes a change in sampled prose. The fills and geometry are current writer measurements and only appear after the latest reply matches.

## What survives rounding?

The question from the model-new-math experiments was whether a visibly different representation could still lead to the same choice. Here the representation is a stored effect of a journal entry on the reservoir. The experiment never changes weights, prompts, saved state or the writer.

1. Read each committed effect, the difference between the application step with feedback and the same step without it. At a decision, use only entries already applied at that point.
2. Reconstruct the state-residual policy, including recent-return exclusions, the fallback when every older candidate is excluded, and the latest entry’s projection out of the query. Check the candidate and exclusion counts, winning ID and score against the recorded result. The absolute score tolerance is 10⁻¹⁰.
3. Count verified decisions with two or more eligible older entries. For each tested bit width, independently round each effect vector on a signed grid. With b bits the positive endpoint is 2^(b−1)−1. Scale by each vector’s own maximum absolute coordinate, keep zero exact and round midpoint ties away from zero. Recompute the projection and the winner. Equal scores favor the newest eligible entry. A directionless rounded comparison uses that same fallback.
4. Reset to actual history for the next comparison. The bars show how many winners survived out of all verified contests. Select a row to inspect changed choices. Holding a choice does not establish that the entry was sent to a model, that the generated text was stable, or that a rolling replay would follow the same trajectory.

Reopened runs have at most 256 effects in their checkpoint. Missing effects and failed reproductions are excluded and counted. Runs using another memory policy have no replay panel. A short run can end before any older entries compete.

## Build the separate macOS preview

Use the normal Reservoir Scope prerequisites and local resource bundle. From this directory run

```sh
npm run tauri build -- --config src-tauri/tauri.studio.conf.json --bundles app
```

The resulting app is in `target/release/bundle/macos/Reservoir Scope Studio.app`. The profile identifier is `research.reservoir.scope.studio`. The app uses the ordinary sustained journal format. The optional applied effect is added only to the desktop’s verified journal response.

## Checks

From this directory run

```sh
npm run test
npm run build
cargo test -p reservoir-core --test sustained_memory_choice --test sustained_open_time
cargo test -p reservoir-scope-desktop -- model_transport sustained_commands open_time
```

From the repository root run

```sh
python3 -m unittest tests.test_beneath_status tests.test_layer_writer tests.test_torus_supercurrent_3d tests.test_wave_chronotope_3d tests.test_scope_memory_flow tests.test_scope_brief_turns
```

## How much does Scope decide?

**No opening note**, **Open page** and **One invitation** use the same memory read
(`model_only_flow = 1`). For **No opening note** the initial request has no task or
user turn in the token stream. The assistant header still affects the
opening.

- **Time.** A new run defaults to one opportunity every 30 reservoir steps.
  Choose from 1 to 1,800. The first request is due after that many steps.
  One additional step lets the host apply the last feedback. The time
  estimate excludes writing and saving. The room in the writer has a
  separate clock. It continues to change between requests. Its running
  daemon gets the sensory trace without an extra eight simulated ticks
  per segment. An ending no longer schedules a wait for a wave crest.
- **Sampling.** The default temperature is 1. Set 0 for greedy or a positive
  value up to 2 to sample. Both use the host’s seed modulo
  2³¹ with no second offset by turn number and no top-k or top-p cutoff.
  Live room timing can vary even at the same seed. Stop and role formatting,
  forbidden token IDs, invisible characters and the app’s text codec
  still constrain output.
- **Endings.** A first-token stop on an automatic turn consumes the
  opportunity. No entry, spatial episode or transition is added. A later
  opportunity can still arrive. A real note or leading whitespace still
  requires visible content. Brackets, short replies, sign-offs and loops
  stand. Punctuation and rising stop probability cannot end a segment.
  Malformed output can trigger up to two retries. The rejected tokens
  never enter the accepted window or the transition bank. During a failed
  attempt, the room clock and sensory impulses can still change.
- **Context.** Studio requests 8,192 tokens, including space reserved for
  the next segment. The bundled launcher defaults to 190 generated tokens
  per segment for **No opening note**. Both invitation presets allow up to 1,024.
  When another segment would exceed the budget, the writer
  rebuilds from the header and up to half a window of recent history.
  After fitting whole segments, if the oldest retained response began
  in an earlier segment, the writer fills spare space with the preceding
  tokens of that same response. A sampled ending or human note blocks
  this extension. The writer never splits a note and its reply segment.
  It uses the actual token IDs, including the pending last token.
  A leading redundant model
  boundary is removed. No ranking, retokenized prose, selected landmarks,
  age penalties or automatic attention boosts enter this path. The rebuild
  recomputes attention, so it cannot guarantee identical hidden states.
  The original token window and transition bank exist only in the process.

### What can memory change?

With the standard Chronotope writer, each accepted segment can leave
associations in the existing H6 episodic bank. For eligible sampled tokens
the key is a weighted history of the last three model states available
before the draw. The value is the centered output embedding of the token
that followed. No command or bold text is needed. The current vocabulary
mask favors English alphabetic pieces of at least four letters and omits a
stopword list. The write threshold is 0.9 bits of surprise under the original
scores. These are research choices that can exclude meaningful material.

Later segments query those associations at each step. The room contributes
a direction in proportion to the retrieved signal. Neither the room nor
the bank forces a specific token. The writer redistributes probability
among eligible tokens while preserving their combined mass at positive
temperature. This leaves the conditional stop probability unchanged at
that step, up to arithmetic precision. Greedy selection can switch winners.
The writer uses no habit penalty or identifier boost on this path. Without
the output crystal, including on the older torus engine, all three settings
use native attention only.

For a matched entry, open **Writer → Memory and turn boundaries**.
The panel separates writes, read steps, top-token changes and the largest
single-step shift in probability (total variation). Each comparison fixes
the current context. It cannot say how an entire alternative run would
unfold. Room ticks measure the writer’s simulation since the previous
segment, not seconds or host steps. A silent opportunity has no entry
receipt. Missing readings stay absent.

Other prompted runs retain their sampling filters, habit and identifier behavior,
and prose rules. A missing attention span now stays missing. In that path
the panel separates requests, missing spans and actual changes. The
`HIPPOCAMPUS_ALLOW_BRIEF_TURNS=on` and `HIPPOCAMPUS_GESTURES=on` startup
options apply to prompted writing. Older logs retain their original
counter labels. Studio checks the connected writer’s protocol at startup.
Repeating a saved setup preserves its settings, not an older implementation
or the original writer’s memory.

Run `python3 -B -m probes.scope_flow_audit PATH_TO_WRITER_JSONL` from the
repository root for counts without prose.
