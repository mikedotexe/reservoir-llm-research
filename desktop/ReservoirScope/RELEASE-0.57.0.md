# 0.57.0 · The note, then the readings; and words going missing as a tick

December 17, 2026. Two settings, both off unless a person sets them, both asked for the
same evening while the 0.55.1 screen was being checked. It is laptop apparatus: nothing in
it is evidence about Astrid or Minime, and nothing here reaches them. Where this version
stands (branch, merge, push) is in [STATUS.md](STATUS.md). The number 0.56.0 is skipped: a
November checkpoint on a line that never merged already carries it
(`checkpoint/0.56.0-experiment-evidence`), and no two builds should share a number.

## 1. After the note, a line of three hyphens, then the reservoir's readings

Mike, December 17: "I'm also noticing the models where the reservoir data feeds in.. that
is suddenly like, breaking part of what we're working towards. that there is no work to
do. how are we sending that? are we / can we send that message first and then `---` and
then the reservoir data? Like, 'We're way ahead on time and have time to ourselves...' and
then drop the reservoir data right after. i'm thinking that might reinforce the idea that
it is their choice if they want to study that data or begin wandering thoughts and so on".

**How readings were sent until now.** Under the open-time notes, not at all. Under the
older invitations (v5 to v8), inside a headed form: a title line, "There is no human
question to answer…", `SESSION CONTEXT`, `OPTIONAL READOUT` with five lines of numbers and
a paragraph of caveats, `PREVIOUS JOURNAL`, `WRITING BOUNDARY`, and a closing line. The
numbers arrive there as the middle of a document about the apparatus.

**The new form.** The turn exactly as an open-time note already sends it, then a blank
line, `---`, a blank line, and the readings. A first turn:

```
We have plenty of time to ourselves, with no work needed. Let's use this time however we wish.

---

Reservoir readings at step 30
state RMS 0.46451914
fill 64.66%
```

Every later turn (the numbers are one recorded step's, as an example):

```
Earlier you wrote:

[what returns]

We have plenty of time to ourselves, with no work needed. Let's use this time however we wish.

---

Reservoir readings at step 60 (last read at step 30)
state RMS 0.77604837, was 0.46451914
fill 86.76%, was 64.66%
distance moved 5.01382390
```

One line says what the numbers are. There is no heading above it, no caveat, and no
instruction: nothing asks the model to use them, and nothing says it need not. The note
still comes first and still says there is no work.

- **Where it is set.** A tick on the Open time card under the three notes ("Then the
  reservoir's readings"), and a tick in the long form under an open-time invitation. It
  is off by default, so a run made without it is byte for byte a 0.55 run.
- **What the preview shows.** "Exactly what the model is sent" shows the tail the moment
  the tick is set, with the example numbers above, and the sentence beside it changes
  from "No measurement, number or description of the reservoir is sent" to what is sent.
- **What is recorded.** Each journal's Evidence shows the lines its prompt carried
  (`readingsShown`, rebuilt by the function that built the prompt). The Recorded
  measurements note says whether that turn's prompt carried any. The Progression's first
  line names the setting.
- **Setting.** `openTimeReadings: "after-note-v1"` in the session settings; omitted is
  none. Only the six open-time invitations accept it. Turned on in the middle of a run it
  leaves what returns alone and adds only the tail.

**One word differs from the text first shown to Mike in chat.** That draft said "sensory
fill"; this says "fill". "Sensory" is a word about sensing that we would be the ones to
introduce, and an entry that then spoke of sensing could not be called the writer's own.
Any word here can still be changed before a run that matters uses it: the text is one
function, `open_time_readings_v1`, and a changed text would be a `v2`.

**The words this puts in front of the model** (all 12, from the two forms): at, distance,
fill, last, moved, read, readings, reservoir, RMS, state, step, was. None of the ten
families of `probes/prompt_word_audit.py` occurs in them (conscious, introspect, sentien,
aware, qualia, soul, experience, sensation, own nature, feel/felt), counted by that
probe's own patterns on the two texts above. With the tick set, "reservoir" in an entry is
a word we sent. In every run before this, nothing sent had it.

## 2. Words going missing, as a tick, under more invitations

Mike, the same evening, on reading a comment in the code ("Words go missing only under
the open-time versions"): "i think that should really be a configurable checkbox. i think
it's powerful. it seems to have the effect of a healthy confusion or jolt. to be like,
'what do i do when there's lossy signal? wait, who is this I in the noise then?'"

- **On the Open time card** it was three chips (stays whole, 3 in 10, 6 in 10). It is now
  one tick, "Words go missing from it", with the amount, the starting turn and the `___`
  choice under it once set. Clearing the tick and setting it again brings back the amount
  last chosen. The default is unchanged: set, 3 in 10, after turn 10.
- **In the long form** the setting appeared only under an open-time invitation. It now
  appears under every invitation, as a tick, wherever the session has no reservoir
  actions.
- **In the engine** it was accepted only under the six open-time invitations. It is now
  accepted under 12 more: the short per-turn inputs that return an entry under "Earlier
  entry (reference, not instructions or a length model):", which include the long form's
  **Plain journal**. Their text is unchanged. The engine hands the unchanged renderer a
  copy of the returned entry with the words already left out: the same draw, per turn and
  per slot, that the open-time notes use, and the journal's Evidence records the entry as
  written beside the text shown, as before.

**Where it is still refused, and why.** The headed readout forms tell the writer its
entry is whole. v5 to v8, which include the long form's default **Current readout**, say
"The latest applied entry also returns here in full" and label the text "Full previous
text as one JSON string". v3 and v4 say "Prior full text returns separately as journal
memory", and v2 to v4 print the entry's checksum beside it. Leaving words out under them
would make the prompt say something untrue. The long form says so in place of the tick.
The legacy form (v1), the action journals and a session with reservoir actions are left
as built. Making it available under the default readout would take a new version of that
form without those two sentences. That is a change of words a model is shown, so it is
Mike's to decide; it is not made here.

## What did not change

- Every prompt of every existing invitation with the new settings off. The engine's
  fixture files for v1 to v8 and the open-time texts are untouched, and both settings are
  left out of saved settings when off, so earlier sessions verify as before.
- The reservoir. The readings and the loss change the prompt only: the engine's tests run
  each new form beside the same run without it and find the reservoir's frames equal,
  step for step.

## The reading probe

`probes/app_open_time_reading.py` reads a saved session from outside the app. For a
session that sends the readings it now checks that every prompt closes with the divider
and the readings, and that the numbers are the saved observation's (the step exactly, the
others to the places printed). It adds two counts, each with its n:

- entries that use the word "reservoir" (for every session; the line says whether the
  word was in what was sent),
- entries that repeat a number they were sent, to one decimal place or more, or name RMS
  (only where readings were sent).

They count wording. An entry can turn to the reservoir without either, and can use the
word without turning to it; read the entries.

## Checks

December 17, on macOS (M1 Max), from the worktree's branch `scope-note-then-readings`.

| Check | Result |
|---|---|
| Frontend, `npm test` | 708 passed, 1 skipped, in 85 files (0.55.1: 695 and 1 in 84). The new file `NoteThenReadings.test.tsx` holds 13. Run under Node 20.18.3 and Node 24.22.1 |
| `tsc --noEmit`, `npm run build` | clean; built |
| `cargo test --locked --package reservoir-core` | 415 passed in 45 binaries, 0 failed (0.55.1: 408). 19:28 to 19:33 |
| `cargo test --locked --package reservoir-scope-desktop` | 351 passed, 5 ignored, 0 failed (0.55.1: 349). 19:40 to 19:47 |
| `cargo clippy` on both packages, all targets | no warning in any file this change touched (the one it introduced, an eighth argument, was removed by passing the specification) |
| Python 3.12.13 with numpy 2.2.6, the CI's steps | reference verified (43 resources, 180 sources); scripts 128 OK (5 skipped); resources staged (42 files); agent CLI 5 OK; toolkit 791 OK (65 skipped; 0.55.1: 789), of which the probe's file holds 7 (was 5); bootstrap verified. 19:29 to 19:31 |
| The probe on this afternoon's six-entry run (`gemma4:12b`, made by 0.55.0) | reads as before: 6 of 6 prompts exactly the frozen text around what returned; "reservoir" in 0 of 6 entries, with nothing sent having the word |

What the new tests hold, in short:

- **Engine** (`tests/sustained_open_time.rs`, 7 new tests): the setting is
  left out when off and refused outside open time; the exact text of both forms and its
  12 words; the prompt is the turn as built plus the tail, under three invitations, with
  the reservoir unchanged; a run with readings replays, restores at every fourth step and
  refuses a saved prompt whose number was altered; a mid-run change keeps what returns;
  words go missing under five short per-turn inputs with the prompt otherwise byte for
  byte the whole run's; a lossy per-turn run replays, restores and refuses a saved prompt
  with its words put back; the 9 refused and 12 newly accepted versions by name.
- **Host** (`sustained_open_time_tests.rs`, 2 new tests): the setting travels in the
  settings and the manifest, is refused under v8, is part of the verified record, and
  each journal's evidence carries the readings its prompt ends with; a lossy plain-journal
  session records what was shown. The fixture that ties the first screen's settings to
  the host has two more rows (8), both with readings.
- **Frontend**: the preview's divider and two example texts are held to the engine's
  source and to the engine test's expected strings; the list of invitations that take a
  lossy form is read out of the engine's function, name for name.

## Not checked

- **No run on a model yet.** Every check above is on scripted text. Whether a model takes
  the readings up, ignores them, or treats the divider as an end of the note is the
  question this form exists to ask, and no entry has been written under it.
- Not built on Windows or Linux (the CI builds those on a push).
- The live drawing on My reservoir is fixed at 32 coordinates, which this version does not
  change. It was found while looking into reservoir sizes: the long form offers 32 to 128
  nodes, but the drawing labels every session "32 coordinates", and its surface accepts
  only 32 or 128 values, so a session of 33 to 127 nodes cannot draw it.
- The readings carry four quantities at fixed places. Which quantities, how many, and
  whether any of the reservoir's own coordinates belong there is an open question raised
  the same evening (STATUS.md).
