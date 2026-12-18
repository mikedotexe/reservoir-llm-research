# 0.55.1 · Fewer folded regions

December 17, 2026. A screen pass over 0.55.0 as merged. It changes which regions of the
My reservoir workspace are folded away, and fixes one defect that the pass turned up. No
prompt text, engine code, store format or host command changed; on the host side only
the version number did. It is laptop apparatus: nothing in it is evidence about Astrid or
Minime, and nothing here reaches them. Where this version stands (branch, merge, push) is
in [STATUS.md](STATUS.md).

Mike, December 17: "i notice we use a lot of expand/collapse regions in the Tauri app. do
you think there's room for improvement. and which ones to autoshow. and which ones might
be so important they don't need a collapse".

## The rule applied

- **Not folded:** what the screen is for, what a reader must see in order to act, and
  anything a line or two long.
- **Opens itself:** a region whose state needs the reader. "Writing and feedback" already
  did this when a request or a save needs attention, and still does.
- **Folded:** reference material that is consulted rarely.

## What changed

On the first screen:

| Region | Before | Now |
|---|---|---|
| Exactly what the model is sent | a fold under the Start button | beside the choices and in view while choosing (under them when the window is narrow), following each choice, with a sentence that says from which turn words are left out; Start comes after it |
| Saved runs | Saved sessions and recovery, then Find saved sessions, then Verify and inspect, then Restore paused | listed at the top whenever any exist: the three latest, each with when it was made, how many entries it holds and how it was left, and **Open**; "Show all" for the rest |
| The folded tools under the card | three rows at uneven spacing | one group at one spacing |
| The three notes | each row showed its note, and its explanation only when chosen, so the second (the same note under a standing text) read exactly like the first | each row shows what is its own: the second shows how the standing text it is sent under begins |

The note rows are Mike's observation the same evening, looking at the screen as it was
being checked: "these two options, when i read them, make it hard to discriminate how
they're different". Hiding each option's explanation until it is chosen was this
afternoon's trim, and it had left two rows with the same quote.

**Open** inspects the run, which verifies its saved history, and restores it paused only
if that succeeded for that run. The host verifies again before restoring, as it always
did. The list is read when the screen opens; reading it opens each saved session's
manifest and starts no work and no model request. Inspecting or exporting a saved session
without restoring it is still under **Saved sessions and recovery**. With nothing saved,
nothing is drawn.

On an open-time session's screen:

| Region | Before | Now |
|---|---|---|
| Progression | a fold, open | a plain section |
| Reservoir state (the live surface) | a fold, open | a plain block under its own heading; "Use exact values for 3D" still swaps it for a table |
| Journal history | a folded list | not drawn for an open-time session: every Progression row opens its entry and gives the reader its place in the run ("Journal 5 of 40"), so the earlier and later arrows work from there |
| Measurement details (under the fill) | a fold | not drawn in this column; the exact fill, its source and its observation are stated inside "Current numerical measurements and exact inputs" |
| Graphics diagnostics (under the surface) | a fold | not drawn in this column; the context-loss test remains under Technical checks and wherever else the surface is drawn |
| Export, and preparing another session | under More | when a run has nothing left to write, a strip under the Progression: **Export this run…** and **Set up another run** |

Until now an entry older than the reader's own page (the newest twenty) opened from the
Progression without a position and with the arrows off; the history list was the way to
establish one. A Progression row now carries the entry's place as the list page gave it.
The reader's own page still wins when it lists the entry, and before the reader moves by a
carried place its history paging checks that place against the entry's saved identity, as
it always checked its own.

**Set up another run** opens the Open time card in place. It begins from the choices of
the run just read when the card could have made that run; this is checked by making the
settings again from those choices and comparing every setting the choices decide. A run
made another way through a local model gives the defaults with its address and model.
**Create and start** then closes the finished run first (it stays among the saved runs)
and starts the new one. A run that can still write is left alone, and the card says to
stop it first.

A run counts as having nothing left to write when it is stopped, when it has settled at a
limit, or when it is held with no step or time left (a finished run opened again).

Folded or foldable rows on screen, counted in the running app:

| Screen | Before | Now |
|---|---|---|
| An open-time session | 13 (11 closed, 2 open) | 8, all closed: Session measurements and limits · Writing and feedback · Current numerical measurements and exact inputs · Recorded measurements · Evidence · What each mark and the reservoir column mean · More · Technical checks and app details |
| The first screen | 5 | 4: All settings · Saved sessions and recovery · Attention memory · Technical checks and app details |

In the app's source, 150 `<details>` in 46 files became 148 in 45. Of those, 55 are in
the files My reservoir is built from; most of them sit inside More, inside an entry's
Evidence, or in panels an open-time session does not draw. The other 93 belong to the
other workspaces (Study, Guided tour and the five under More in the header) and to parts
they share, and were not reviewed in this pass.

## A defect found on the way, older than 0.55.0

When one session replaced another in the same window, the earlier session's journal
stayed on screen above the new one and no longer updated. That happened on creating a
session after stopping one, and on restoring one while a stopped session was shown.

The journal and the scheduled conversations were neighbours on the session screen under
the same React key, since November 15 (commits `8b9b61f` and `ad464d5`); 0.54.0 and
0.55.0 both carry it. When the key changes, React removes only one of two same-keyed
neighbours. From a fresh launch nothing is on screen to be left behind, so a run started
that way does not show it. **Set up another run** makes the other path the ordinary one,
and running it showed the fault: the status card read the new session, the journal
column still read "Run 543aba8b · 3 saved entries", and the new journal stood below it.

The column now carries the session's identity as one key, so a new session replaces all
of it. The same steps after the fix show only the new session's journal.

## A correction to the first answer

The first answer to Mike said the Evidence and Recorded measurements regions of an entry
close again on every entry. They do not. In the running app, Evidence opened on entry 6
was still open on entry 5 after paging. Nothing was changed there.

## Checks

| Check | Result |
|---|---|
| Frontend, `npm test` | 695 passed, 1 skipped, in 84 files (0.55.0: 670 and 1 in 83). The new file `FewerFolds.test.tsx` holds 25. Run under Node 24.22.1; an earlier state of this pass (690 passed) also under Node 20.18.3 |
| `tsc --noEmit`, `npm run build` | clean; built |
| `cargo test --locked --package reservoir-core` | 408 passed in 45 binaries, 0 failed |
| `cargo test --locked --package reservoir-scope-desktop` | 349 passed, 5 ignored, 0 failed |
| The CI's Python steps, under Python 3.12.13 with numpy 2.2.6 | reference verified (43 resources, 180 sources); 128 script tests OK, 5 skipped; resources staged; 5 agent CLI tests OK; 789 toolkit tests OK, 65 skipped |

In the running app, on macOS, December 17 between 18:15 and 19:01. Two debug bundles
built from this source were used: the test app that holds the two saved runs of the
afternoon, and a scratch copy under its own identifier and its own empty store, so that
throwaway sessions did not land among those runs. No model was loaded. The journal run of
the notes build was using the laptop, and swap stood at 35 of 36 GB.

- **Test app, first screen.** Both saved runs were listed without a click ("Dec 17 at
  1:45 PM · 6 entries · paused" and "Dec 17 at 12:57 PM · 6 entries · paused"), and what
  the model is sent stood beside the choices and stayed in view while the page scrolled.
- **Test app, Open.** One press on the first run: "Checking the saved history…", then the
  session screen, restored paused. It was still checking at 3.5 seconds and done by 10,
  for a run of 3.4 MiB.
- **Test app, the session.** The Progression and the live surface were plain, the right
  column ended on one fold, and the strip read "This run has reached its limit". The card
  it opened began from that run: 6 entries, and "From turn 3 on, each bracketed entry
  arrives with about 3 words in 10 left out."
- **Scratch copy, empty store.** No saved-runs section was drawn.
- **Scratch copy, one saved run.** The headless runner wrote a three-entry session with
  scripted text into the store (13 seconds). On relaunch it was listed as "3 entries ·
  stopped", and Open restored it.
- **Scratch copy, another run.** Set up another run brought the card into view; a model
  name that is not installed was typed; Create and start left the old run's manifest at
  `stopped` and a new session `running`. At step 30 the one request it made came back
  HTTP 404, and "Writing and feedback · review needed" opened itself. This is where the
  defect above was seen, and where its fix was confirmed on a second pass.
- **Scratch copy, export.** On the stopped run, Export this run… opened the folder
  dialog ("Choose parent folder for a new sustained session bundle"), which was
  cancelled.
- **Scratch copy, a long run** (19:00). The headless runner wrote a 25-entry session
  with scripted text (105 seconds). With the reader on "Journal 25 of 25", pressing the
  Progression row for turn 3, which the reader's own page of the newest twenty does not
  hold, gave "Journal 3 of 25" with the earlier and later arrows both on. This one was
  pressed and read through the accessibility tree, which moves no pointer and takes no
  focus.

On the first pass in the scratch copy, the first press on Open did not register and a
choice on the card changed instead. The presses are synthetic events posted from a
terminal while other windows were in use; the second attempt, with a longer wait after
bringing the window forward, worked, and every later one did. It is recorded here in case
it is ever seen from a real pointer.

## Limits

- No test renders two sessions in sequence into a DOM; the project has no DOM library.
  The key defect is held by a test that reads the source (every key built from the
  session's identity is listed, and no two are alike) and by the check in the running app.
- Not run on a model after this pass. The path from Create and start to a first entry is
  code that 0.55.0 exercised and this pass did not change, and here it was followed only
  as far as the first request.
- Opened and used by hand on macOS only. Windows and Linux builds of this version exist
  only once the CI has run on a push.
- A saved run's tile shows when it was made, its entry count and how it was left. It does
  not show the model or the note, which the saved-run list does not carry. The time is
  read from the session's id (`sustained-<milliseconds>-<n>`); a run whose id has another
  form shows the id.
- The long form under More ("All settings for another session") still asks for the
  current session to be stopped by hand before it creates one. Only the card closes a
  finished run itself.
- A tag from November, `checkpoint/0.56.0-experiment-evidence`, already carries the
  number 0.56.0 on a line that is not part of `main`. The next minor version on `main`
  should mind it.
