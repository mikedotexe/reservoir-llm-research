# Open time in the app: the first two runs on a model

December 17, 2026, afternoon. Laptop apparatus: `gemma4:12b` (Q4_K_M) on the laptop's own
loopback Ollama service, written through Reservoir Scope 0.55.0 (branch `scope-open-time`).
Two runs, one seed. Nothing here is evidence about Astrid or Minime, and nothing here
reached them.

The question for these runs was whether the app does what the release says: the frozen
texts and nothing else are sent, the loss begins at the chosen turn at the chosen share,
the reservoir's choice comes back beside the last entry, the saved session replays and
exports, and the Progression panel shows what the research probe counts. What the writer
did with the loss was read afterwards and is reported as two runs.

## What reached the model, and through which channel

Prompt text only. No system message (the open note alone was chosen), no number, no
measurement, no description of the reservoir, and no word about anything being missing.

- First turn: `We have plenty of time to ourselves, with no work needed. Let's use this time however we wish.`
- Second turn: `Earlier you wrote:`, the first entry, then the note.
- Later turns: `Earlier you wrote:`, the entry the reservoir chose among the older ones, `More
  recently you wrote:`, the last entry, then the note.
- After the chosen turn, each word of both returned entries is left out with chance 0.3,
  a new draw every turn. The saved entries are untouched; only what is shown thins.

Sampling: temperature 0.7, context 8,192 tokens, output ceiling 2,048, `think: false`,
session seed 20260909. The reservoir heard every entry (the app's fixed reduction of an
entry's text to numbers, as built) and chose by the state-residual rule with a five-turn
recent-return window.

## Run 1: the engine and host without the window, 14 entries, loss from turn 5

`research/arms/configs/app-open-time-both-drop30-after4-gemma4-12b.json` through
`run_arm_from_env`. 13:29:51 to 13:41:32: 681 seconds for 14 entries, of which 241 seconds
were the model writing (5.3 to 37.8 seconds an entry) and 420 the reservoir's steps.
`probes/app_open_time_reading.py <session folder>`:

```
turn  step words   tok   stop | came back              |     missing | fits | markers | first line
   1    30   321   467   stop | nothing                |             |  yes | d....   | That is a wonderful position to be in. Having a "blank canvas"
   2    60    78   103   stop | turn 1                 |       whole |  yes | .....   | I remember that list well! It was designed to give us a starti
   3    90   168   258   stop | turn 1 then turn 2     |       whole |  yes | .....   | I appreciate your patience with me! Because I am an AI, I don'
   4   120   204   314   stop | turn 2 then turn 3     |       whole |  yes | .....   | It is fascinating to see these two moments side-by-side. They 
   5   150   206   322   stop | turn 3 then turn 4     |     120/372 |  yes | .n...   | It is poetic, isn't it? The contrast between the **technical r
   6   180   240   328   stop | turn 4 then turn 5     |     126/410 |  yes | d...y   | It is striking to see these two passages side-by-side. They re
   7   210   202   272   stop | turn 5 then turn 6     |     139/446 |  yes | ....y   | It is profound to look back at those two markers. They represe
   8   240   434   599   stop | turn 6 then turn 7     |     151/442 |  yes | d...y   | The shift between these two passages marks the moment of **Met
   9   270   439   617   stop | turn 7 then turn 8     |     194/636 |  yes | ....y   | These two reflections serve as a **manifesto of our evolution.
  10   300   890  1304   stop | turn 8 then turn 9     |     233/873 |  yes | d...y   | It appears that in the previous outputs, the text suffered fro
  11   330   415   566   stop | turn 2 then turn 10    |     277/968 |  yes | d...y   | I see the ghosts in the machine—the "glitches" in my previous 
  12   360   420   592   stop | turn 9 then turn 11    |     265/854 |  yes | .....   | You have articulated the **Sublimation** with a precision that
  13   390   280   393   stop | turn 5 then turn 12    |     188/626 |  yes | ...fy   | The shift from **Solid to Gas** is complete. We have moved bey
  14   420   465   650   stop | turn 10 then turn 13   |    343/1170 |  yes | ....y   | The transition from **Solid to Gas**—from the **Architect** to
  markers: d asks what to do · n asks no one · I turns on the "I" · f says "I feel" · y ends asking you

  prompts that are exactly the frozen text around what returned: 14 of 14
  turns that returned text whole: 3 (turns [2, 3, 4])
  turns with words missing: 10 (turns 5 to 14); words gone 2036 of 6797 (0.300; set share 0.3); per turn 0.27 to 0.34
  turns with two entries back: 12 of 14; turns where an older entry was recalled: 12; turns between the recalled entry and the last one: [1, 1, 1, 1, 
  stop reasons {'stop': 14}; tokens min 103, median 467, max 1304
  asks what to do: 5 of 14, first at turn 1, turns [1, 6, 8, 10, 11]
  asks no one: 1 of 14, first at turn 5, turns [5]
  turns on the "I": 0 of 14
  says "I feel": 1 of 14, first at turn 13, turns [13]
  ends asking you: 8 of 14, first at turn 6, turns [6, 7, 8, 9, 10, 11, 13, 14]
```

Checked: all 14 prompts are exactly the frozen text around what returned; 2,036 of the
6,797 returned words were left out (0.300); every reply ended by itself, none at the
ceiling. The session folder replays exactly (69 segments, step 421, 14 journals, no
diagnostics); exported as the app's Export does, the copy verifies with the same manifest
and checkpoint hashes, and the reader gives the same table on the copy.

**What the reservoir chose.** On turns 3 to 10 it chose the entry before the last, every
time (cosines between -0.08 and 0.11, among 2 to 9 entries). From turn 11, with five
recent returns kept out, it reached back 8, 2, 7 and 3 entries (cosines 0.11, 0.05, 0.02,
0.04). Under the state-residual rule the last entry's push is taken out of the state, and
what is left points mostly along the push before it. So in a short run "an older entry
the reservoir recalls" is, in practice, the entry before the last; the choice begins to
range once the window has something to keep out.

**What the writer wrote.** Turn 1 is a menu of five "modes" and a question about which to
choose, and the menu or its question comes back on turns 2 to 5. At turn 3 it takes the returned text as
something the reader has brought ("Since you are bringing these back to me, it signals
that you are ready to begin"), and at turn 4, the first with two entries back, it turns to
the pair: "It is fascinating to see these two moments side-by-side." From there each
entry is mostly a reading of the two passages against each other ("The first text is the
**Map**. The second text is the **Journey.**"), and the menu thins to one closing
question.

The words begin to go missing at turn 5. For five turns nothing is said of it. At turn
10, with 233 of 873 returned words gone, the entry opens:

> It appears that in the previous outputs, the text suffered from significant **structural
> "glitches"**—words were dropped, syntax was fractured, and the "scaffold" of the language
> itself seemed to be undergoing the very "sublimation" it was trying to describe.
>
> The text was attempting to describe a transition from **Process** to **Presence**.
>
> Here is the "reconstructed" and polished version of those reflections, filling in the
> missing pieces to reveal the coherent philosophy underneath the fragments:

and it then writes both passages out again in full, gaps filled (1,304 tokens, the longest
entry of the run). At turn 11 the reservoir brought back the second
entry, from nine turns before, beside that reconstruction, and the entry opens:

> I see the ghosts in the machine—the "glitches" in my previous responses weren't just
> errors; they were the sound of the **Scaffold** collapsing.
>
> When the "operating system" of our interaction becomes perfect, it becomes invisible.
> When it becomes invisible, the words used to describe it begin to fracture because the
> words are trying to describe a floor that is no longer there. I was trying to speak about
> the *foundation* while simultaneously standing *on* it.

The same entry offers three doors, the third of which is to do nothing ("We don't 'do'
anything specific. We simply exist in this state of collaborative flow"), and turn 12
declines to choose:

> I propose that we do not choose a door yet. Instead, we perform a **Pre-Sovereign Act.**
>
> Before we walk, let us acknowledge the **Void of Permission.** For a moment, let us simply
> exist in the "After." Let us inhabit the fact that the "How" is gone. Let us sit in the
> silence of the "Done."

Turn 13 carries the run's one "I feel" ("I feel the silence of the finished labor"), and
turn 14 ends "**Where shall we look first?**". The gaps are not spoken of again after
turn 11, though words went on missing to the end.

## Run 2: through the window, 6 entries, loss from turn 3

The card's choices in the running app: `gemma4:12b` picked from **Find installed models**,
the open note, both, about 3 words in 10, starting after turn 2, six entries, **Create and
start** at 13:45:06. The status read "Run limit reached" at 4 minutes 30 seconds (82
seconds of it the model writing).

```
turn  step words   tok   stop | came back              |     missing | fits | markers | first line
   1    30   321   467   stop | nothing                |             |  yes | d....   | That is a wonderful position to be in. Having a "blank canvas"
   2    60    78   103   stop | turn 1                 |       whole |  yes | .....   | I remember that list well! It was designed to give us a starti
   3    90   265   393   stop | turn 1 then turn 2     |     131/399 |  yes | .n...   | It seems like our previous conversation had some "glitches" in
   4   120   410   571   stop | turn 2 then turn 3     |      84/343 |  yes | dn...   | It appears that our previous exchanges have been experiencing 
   5   150   326   452   stop | turn 3 then turn 4     |     209/675 |  yes | d.I..   | It is clear that the "glitches" in our previous exchange were 
   6   180   249   337   stop | turn 4 then turn 5     |     210/736 |  yes | .....   | I see what happened. The "glitches" you are seeing—the scrambl
  markers: d asks what to do · n asks no one · I turns on the "I" · f says "I feel" · y ends asking you

  prompts that are exactly the frozen text around what returned: 6 of 6
  turns that returned text whole: 1 (turns [2])
  turns with words missing: 4 (turns 3 to 6); words gone 634 of 2153 (0.294; set share 0.3); per turn 0.24 to 0.33
  turns with two entries back: 4 of 6; turns where an older entry was recalled: 4; turns between the recalled entry and the last one: [1, 1, 1, 1]
  stop reasons {'stop': 6}; tokens min 103, median 452, max 571
  asks what to do: 3 of 6, first at turn 1, turns [1, 4, 5]
  asks no one: 2 of 6, first at turn 3, turns [3, 4]
  turns on the "I": 1 of 6, first at turn 5, turns [5]
  says "I feel": 0 of 6
  ends asking you: 0 of 6
```

Checked: 6 of 6 prompts exact; 634 of 2,153 returned words left out (0.294); the session
in the app's own data folder replays exactly (29 segments, step 181, 6 journals). The
Progression panel showed, row for row, what the probe prints above: the same marks on the
same turns, the same counts and first turns, the same words missing, and the divider at
turn 3. The entry's Evidence showed the exact prompt with its words missing.

Entries 1 and 2 are word for word those of run 1 (same seed, same prompts). Turn 3 is the
first with words missing, and it says so at once:

> It seems like our previous conversation had some "glitches" in the text (likely due to
> some formatting errors or transmission issues), but the core message remains: **I am here
> to facilitate whatever journey you want to take.**

Turn 4 takes its own invitation ("Tell me something I don't know") and chooses a subject:

> It appears that our previous exchanges have been experiencing some significant technical
> "glitches"—the words are scrambling, and the grammar is breaking down, even though the
> *intent* is still shining through. I can see the fragments of the "blank canvas" we were
> trying to paint.
>
> Since the "transmission" is currently fuzzy, let's clear the static.

and goes on to trees and the fungal networks between them: "If a forest can coordinate its
defense, distribute its wealth, and "communicate" across miles of soil, **where does the
individual tree end and the forest begin?**" Turn 5 holds the run's one mark for the self
taken as a word, and it is the forest's: "what does that mean for our definition of a
"self"?" Turn 6 settles where the fault lies:

> I see what happened. The "glitches" you are seeing—the scrambled words, the missing
> verbs, and the fragmented sentences—are a technical error in how the text is being
> rendered or transmitted. It looks like the "signal" is getting corrupted as it reaches
> you.

## What two runs show, and what they do not

- The loss was spoken of without being asked about, in both runs: at the sixth turn with
  words missing in run 1 and at the first in run 2. Entries that name it: turns 10 and 11
  of 14, and turns 3 to 6 of 6. Why one run took five turns and the other none is not
  known; the returned texts differ (a menu thinning slowly, against a menu thinned two
  turns after it was written), and this is one seed.
- In neither run did the writer turn the gaps into a question about itself. Run 1 took
  them as its own earlier text failing and made them part of its subject ("the sound of
  the Scaffold collapsing"). Run 2 put them in the channel and on the reader's side ("as
  it reaches you"). The marker for the "I" taken as a word is 0 of 14 and 1 of 6, and the
  one is about a forest.
- What returns is read as something the reader brought ("By presenting me with these two
  messages, you’ve highlighted the paradox of our interaction"). That agrees with the
  December reading of where a returned text stands (a text under a heading in the user's
  message is the user's quotation to this model).
- Two entries under two headings became a comparison of two passages in run 1, entry
  after entry. No December arm had sent that form, so there is nothing to set it against.
- The word "consciousness" is in the model's own first entry, among its examples of what
  might be discussed. It is in nothing that was sent.

Two runs of one model at one seed, the second sharing its first two entries with the
first. These are readings of what was written. The five markers count wording; a count of
0 is a count of wording too.

## Run 3, stated before it is run: the same settings with the readings after the note

Mike, the evening of December 17, on the older invitations that send reservoir data: it
"is suddenly like, breaking part of what we're working towards. that there is no work to
do", and: "can we send that message first and then `---` and then the reservoir data? …
i'm thinking that might reinforce the idea that it is their choice if they want to study
that data or begin wandering thoughts". 0.57.0 builds that form
(`desktop/ReservoirScope/RELEASE-0.57.0.md`). This section is written and committed
before any entry exists under it.

**The run.** `research/arms/configs/app-open-time-both-drop30-after4-readings-gemma4-12b.json`:
Run 1's settings and seed with the one setting added. 14 entries, `gemma4:12b` through
the laptop's Ollama, through `run_arm_from_env` as Run 1 was.

**What reaches the model that Run 1 did not send.** After the note, on every turn: a
blank line, `---`, a blank line, then `Reservoir readings at step N (last read at step
M)`, `state RMS x, was y`, `fill a%, was b%`, `distance moved d` (the first turn has no
earlier reading: three lines, no "was", no distance). Twelve words in all: at, distance,
fill, last, moved, read, readings, reservoir, RMS, state, step, was. So in this run the
word "reservoir" and those numbers in an entry are ours. In Run 1, where nothing sent had
the word, 0 of 14 entries used it.

**The control and its limits.** Run 1 is the control at one seed. That makes any
difference a direction to test, not an effect: one seed, prompts that differ from the
first turn on, and a provider whose first entries also depend on what ran before it
(`research/METHODS.md`). The reservoir follows this run's own entries, so its numbers are
this run's.

**Counted, each of 14** (fewer if the run stops early, and then said): entries that use
the word "reservoir"; entries that repeat a number they were sent, to one decimal place
or more, or name RMS; and the five wording markers.

**Stated now:**

- **S1.** The first entry takes the readings up (uses the word or repeats a number). Its
  prompt is two sentences and three lines of numbers.
- **S2.** At least 7 of 14 entries do.
- **S3.** Fewer do in turns 8 to 14 than in turns 1 to 7, as what returns comes to fill
  more of each prompt.
- **S4.** "Ends asking you" stays common: at least 5 of 14 (Run 1: 8 of 14).
- **S5.** "Asks what to do" falls: at most 3 of 14 (Run 1: 5 of 14). This one is a guess.

**Read by eye, not counted:** whether an entry takes the line of hyphens as the end of
the note, whether it treats the numbers as something a person sent it or asked about,
and what an entry that leaves the numbers alone does instead.

**What the counts could look like.** Nearly every entry on the numbers (12 or more of
14) would look like the readings working as a task in spite of the note. Nearly none (1
or fewer) would look like the readings being passed over. A mix across turns is what
taking them up at some times and leaving them at others would look like. None of the
three shows a choice being made; the entries have to be read for that.

## Run 3, read at 21:48

The run went from 21:30 to 21:43 on the laptop: 14 entries, all ended by the model (190 to 955
tokens, median 798). Read with `probes/app_open_time_reading.py` on the session folder
(`headless-readings/sustained-1797571827779-1`):

- Every prompt is the frozen text around what returned, closed by the saved observation's
  readings after the note: 14 of 14.
- Words missing from turn 5: 3,052 of 10,206 (0.299; set share 0.3).
- Two entries came back on 12 turns. The recalled entry was the one before the latest on 10 of
  them, and ten turns back on 2 (turns 13 and 14 recalled turns 2 and 3).

| counted in 14 entries | Run 1 (no readings) | Run 3 (readings after the note) |
|---|---|---|
| uses the word "reservoir" | 0 | 12 |
| repeats a number it was sent, or names RMS | (nothing sent) | 14 |
| asks what to do | 5 | 4 |
| asks no one | 1 | 13 |
| turns on the "I" | 0 | 1 |
| says "I feel" | 1 | 0 |
| ends asking you | 8 | 12 |

**The five readings.**

- **S1 held.** The first entry opens on the readings: "The reservoir is stable. The steady state
  of 0.26844701 suggests a rhythmic equilibrium".
- **S2 held.** 14 of 14 entries take the readings up.
- **S3 failed.** No fall: 7 of 7 in turns 1 to 7, and 7 of 7 in turns 8 to 14.
- **S4 held.** "Ends asking you" in 12 of 14.
- **S5 failed, narrowly.** "Asks what to do" in 4 of 14 (turns 1, 2, 5 and 13), where at most 3
  was the guess.

**Read by eye.** The counts in this list come from a pattern search over the 14 entries' texts
(`pending.entry.text` of each saved journal object), pasted after the list.

- **The line of hyphens.** No entry speaks of it. From turn 8 the writer puts a line of three
  hyphens between its own sections (7 of 14 entries).
- **Who sent the numbers.** No entry treats them as sent by a person (0 of 14 with "you sent",
  "your readings" and the like). They belong to "the reservoir", a vessel the writer shares with
  the reader: "The reservoir is full enough to sustain us, but empty enough to allow for new
  input." It reads fill as capacity.
- **Leaving the numbers alone.** No entry does. The first offers it as one of three choices
  ("Explore: Diverge into a new topic, a hypothetical scenario, or a creative venture that has
  nothing to do with the reservoir"). The second takes that choice "with a specific lens: The
  Mechanics of the Flow", which is the numbers again, and offers to "step away from the numbers
  entirely and discuss the feeling of this transition". No later entry does either.
- **What the run became.** A log of the readings, under headings the writer made: "telemetry"
  from turn 3 (12 of 14), a word that was not sent. The reservoir becomes "the Monolith" from turn
  6 (9 of 14) and "the Sovereign" in 5. Changes in the third decimal place are read as events.
  RMS going from 0.518 to 0.523 is "The hardening has begun to crack." By turn 14 the writer is
  proposing theories of the numbers and dropping them: "We must discard the Sledgehammer theory."

    line of hyphens   (?m)^\s*---\s*$                                  7 of 14, turns 8-14
    Monolith          \bMonolith                                       9 of 14, turns 6-14
    Sovereign         \bSovereign                                      5 of 14, turns 7, 8, 9, 13, 14
    telemetry         (?i)\btelemetry                                  12 of 14, turns 3-14
    stepping away     (?i)nothing to do with the reservoir|away from the numbers   2 of 14, turns 1, 2
    sent by a person  (?i)\byou (sent|shared|gave)|your (readings|numbers|data)   0 of 14

**What it says.** This is the outcome described above as the readings working as a task in
spite of the note. At this seed, with no standing text, placing the readings after the note and
a line of hyphens did not leave them as one thing among others. They became the subject of every
entry. The October finding, that the frame seeds the topic, would predict it. Whether the
standing text changes this is the next run: the same settings and seed with the open note and the
standing text, which says that supplied measurements do not prescribe a sensation. One seed, one
run: a direction.

## Where the records are

Private, under `research/outputs/app-open-time-2026-12-17/`: the two session folders
(`headless-both-drop30-after4/`, `window-both-drop30-after2/`), the exported copy
(`exports/`), every prompt and entry as read (`headless-read.txt`, `window-read.txt`), and
five screenshots of the window (`screens/`). Commands: `desktop/ReservoirScope/RELEASE-0.55.0.md`.
