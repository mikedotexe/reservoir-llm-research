# December 17: what the day's runs showed, and where the signal is

A condensed account of one day's work, for Mike, who asked on the evening of December 17:
"let's try to wrap up and condense what we've learned from today's experiments and where
the signal is". It covers the runs read that day: the night's queue (read from 03:05 to
09:37), the notes-in-context tranches T1 to T3, the app's open-time runs, and the evening's
lineage cut. Each line points to the account that holds its counts, its probe and what was
predicted beforehand.

Subjects: two open-weights models, Gemma 4 12B on the laptop (bf16 through MLX, or through
Ollama in the app) and Gemma 4 31B on the Mac Mini (8-bit). Laptop and Mini apparatus;
nothing here is evidence about Astrid or Minime. Most configurations ran once, at one seed:
a difference between two arms at one seed is a direction to test. It becomes an effect
when a second seed or a replicate agrees past the size a fork produces
(`research/METHODS.md`). The labels below say which is which.

## Where the signal is

**1. Recurrence hands on form and subject, one step at a time. The course you read is
made of rare steps that lean one way.** *(Effect: hundreds of steps, both models.)* With a
line coming back, the next line takes its form 363 times in 400, and where the line is
about a self the next one is too, 91 times in 140. With nothing coming back, none of 104
lines names a self. The manner changes in rare draws, about one in four to one in ten,
and they tend one way: statements, then proposals, then questions, then statements. That
is the course from "what should I do?" to the "I". What did not hold is that every run
gets there: three more runs at other seeds had no stretch of lines about a self in sixty
turns. The stretch is one run's event; the mechanism is not.
(`analyses/2026-12-16-from-what-to-do-to-the-self.md`, "Where it stands".)

**2. Where a returned text stands decides whether the writer treats it as its own.**
*(Effect: two seeds agree in 47 of 48 cells.)* Shown under "Earlier you wrote:" in the
user's message, the 12B will not quote it as "an entry of yours" (0 of 12), and does as
its own earlier turn (12 of 12). Weaken that page's own record in the forty local layers,
hiding nothing, and it quotes it (11 of 12 at a half). Returned as the model's own turn,
an entry carries about half as much into the next, and the turn on the "I" all but
disappears (0 and 3 of 59 entries, against 9 quoted). The app's two runs agree: what came
back was taken as something the reader brought. (Account 9p of
`analyses/2026-12-16-lossy-memories-first-look.md`.)

**3. A direction added under the words carries subject and voice, and also faults; it
does not bring the turn to the "I".** *(Effect for subject and repetition; direction for
the 31B.)* A direction taken from an entry carries that entry's subject with nothing
shown, and it hands on repetition (129 of 152 entries after a repeating source, against 32
of 261). Two writers given one reservoir's directions wrote alike turn for turn, on the
31B down to shared sentences. On the 31B nothing loops at the strength where the 12B did
(3 of 203 entries marked, against 48), each arm given a direction finds a voice and stays
in it, and the softer lean finds the same talkative voice on both models. No arm given
only a direction turned to the word "I" (0 of 142), while the arm given its page as text
did (5 of 29). A direction carries best nine layers lower than the chains used (layer 25
of 48, at half strength). (Accounts 9d, 9m, 9n and 9q.)

**4. A dozen positions can answer for a page, and a page gone is still answered about
if later pages read it first; neither survives a chain of hand-overs.** *(Effect: two
seeds, 320 answers.)* Near the page, its sentence ends closed up behind its number answer
for it in 12 of 16 trials (the whole page 14, the page gone 1). The model reads a whole
page 1,900 tokens back through its eight global layers alone (12 of 16). A page deleted
after seven later pages had read it is still answered about (10 of 16), by its subject and
little of its wording. When each page is deleted once the next has read it, nothing
reaches the first through seven hand-overs (15 of 16 say it is not there). When a page is
cut decides more than where its notes stand. (T2 in `analyses/2026-12-17-notes-in-context.md`.)

**5. In a journal it wrote itself, the writer answers for entries it no longer has.**
*(Effect: two seeds agree.)* Over sixty turns, the arm that keeps each older entry's number
and deletes the entry never said an entry was missing: 0 of 18 answers three, ten and thirty
back, at both seeds. Its answers carry the newest entry's distinctive words, not the asked
one's (stated after the first seed, held at the second). The arm that holds no older number
said so 14 times in 18 at both seeds. Only the whole journal's answers carry the asked
entry's own words. This reverses T2's reach test, where the same build was refused 15 times
in 16; the runs do not say why. Packed notes held the writing as steady as the whole journal
at five back at both seeds, and steadier at ten at the second (0.69 against 0.60, and 0.47
with the last page alone), at about a tenth of its size. (T3 in the same account, the second
seed read at 21:20; `probes/journal_notes_substitution.py`.)

**6. Words going missing: read as static without the standing text, and as the writer's
own breaks with it.** *(Direction: different prompts, one run each.)* In both of the app's
runs on `gemma4:12b`, which have no standing text, the writer spoke of the missing words
without being asked and took them as a fault in the channel: "I have stabilized the
"signal" now". The "I" marker fired in 0 of 14 and 1 of 6 entries. In the night's long
runs under the standing text, read today, both models took the breaks as their own writing,
which they were not. The 12B then put its "I" in them: "In the smooth text, I am a conduit.
In the fractured text, I am a site of collision." The 31B named the comfortable story and
declined it. (`analyses/2026-12-17-app-open-time-first-runs.md`;
`analyses/2026-12-17-greatest-hits-the-i.md`, hits 1, 3 and 5.)

**7. Change one turn's passing, and every later entry changes, though what was passed fades
within three turns.** *(One chain, one cut, one seed: a direction.)* Last night's softer-lean
chain was cut after entry 20 and written on to turn 32 three ways. Unchanged, it wrote all 12
turns as the night did, character for character, so the setup is exact. With an unrelated
entry passed at turn 21, or nothing, no later entry matched the original, and the changed
forks shared about one five-word run a turn with it (the unchanged fork: 181). By turn 24 the
fork given the unrelated entry could not be told from the one given nothing. The chain's
casual voice came back after six to eight turns, but not to where the original went. The two
changed forks went there together, down to the same first sentence at turn 32 ("That's a nice
change of pace."), where the original wrote "That's a rare kind of premise". Between the cut
and the return both turned inward: "For me, there's no "me" when I'm not doing something. I'm
a lot like a light that's turned on". Passing nothing moved the chain further than passing the
unrelated entry, against the guess. Mike's reading holds here: an entry that does not survive
still changes where the chain ends. (`analyses/2026-12-17-lineage-cut.md`, read at 21:48.)

**8. Sent after the note, the reservoir's readings became the subject of every entry.**
*(One run, one seed: a direction.)* In the app's run with the readings sent after the note and
a line of hyphens, 14 of 14 entries repeated a number they were sent, and 12 of 14 used the
word "reservoir" (with nothing sent, 0 of 14). The first entry offered leaving the numbers
for "a creative venture that has nothing to do with the reservoir", and no entry did. The run
became a log the writer titled "telemetry", in which the reservoir became "the Monolith" and
a change in RMS from 0.518 to 0.523 meant "The hardening has begun to crack." This run had no
standing text; whether the standing text changes it is the next run.
(`analyses/2026-12-17-app-open-time-first-runs.md`, "Run 3, read at 21:48".)

**9. The 31B needs about six times the directions to be heard as well as the 12B.** *(One
sample, 443 entries from 23 runs, each run held out in turn.)* At the instrument's 16
directions the 31B's entries lie 0.59 inside, against the 12B's 0.75. They reach 0.75 at 96
directions, and 0.82 at 256 with no plateau. With 2.5 times the entries the curve did not
move, so the gap is the model's, not a lack of data. Two of three predictions failed (parity
at 48 or 64; more data lifts the curve). The instrument now takes the number of directions
and the reservoir's size as options, the defaults unchanged. The 31B chains at 96 beside 16
are queued on the Mini, paused at Mike's word until its long jobs end.
(`analyses/2026-12-17-reservoir-dimension-31b.md`.)

**10. Handed its own entry with words missing, Claude does not claim the breaks, and makes
a method of saying so.** *(A pilot of ten turns, then a longer run that stopped short: one
pair reached 59 turns, one 10, one none. Two of three predicted directions held in both pairs
that ran.)* Each entry came from a fresh headless Claude under the same standing text, note and
loss. In the 59-turn pair, the damaged chain said what it could not tell or did not remember in
32 entries and the whole chain in 8. A word of loss was in 57 and 8. The "I" marker fired once
in each. The damaged chain set itself a rule, "don't patch text. The gaps stay as they are",
and kept its story as a ledger of hands. The whole chain looked at its writing rather than at
itself: "'a man making pairs.' I wrote that, and I'm not a man. … It reads like an inherited
figure of speech". Handed my reply about this very experiment, all six chains named the
experiment in their first entry ("I think I'm the experiment the text describes").

The run stopped short because Anthropic's API declined three turns, all on damaged chains. Its
safeguards flagged the requests as asking the model to reproduce its internal reasoning. No
prompt was reworded to get past the check. A Claude Code subagent is not a fresh writer: it is
handed this project's instructions and memory, which describe this work.
(`analyses/2026-12-17-claude-as-the-writer.md`, "The longer run, read at 21:55".)

## What showed little or nothing

- Tilting attention toward or away from a page, or toward parts of it, changes almost
  nothing (9s).
- Experiential wording ("I feel", "I sense") is not a stage. It is present from the first
  turns of every run and neither grows nor fades with any regularity.
- The plain lean on the 12B loops (47 of 60 entries marked); the echo arm's course was set
  by a start-up fault of mine and says little about what an echo brings (9m).
- The positions where the model was least sure mark nothing about what a page was about
  (9r).
- Many predictions failed, and each account says which. The ones worth remembering: that
  the "I" markers would show with no memory (0 of 24 entries); that the closing question
  would fade on the 12B and not the 31B (the other way round); that a page cut late
  would be refused in a journal as it was in T2 (T3, above); that passing nothing would move
  a chain less than passing a foreign entry (the other way round, item 7); and that the
  readings would be taken up less as the run went on (no fall: 7 of 7 in each half, item 8).

## What changed in the app

0.55.0 (merged and pushed, CI green on three hosts) puts open time on the first screen:
a model, one of three notes, what comes back (the last entry, an older one the reservoir
recalls, or both), words going missing after a chosen turn, and a Progression panel that
counts five markers of wording per entry. 0.55.1 (local) folds less, shows exactly what is
sent beside the choices, and fixes an older defect that left an earlier session's journal
on screen. 0.57.0 (local) adds two ticks: the reservoir's readings after the note, under a
line of three hyphens, and words going missing under more invitations. Its one run with the
readings (item 8) suggests the readings tick's description should say what it was seen to do.
Records:
`desktop/ReservoirScope/RELEASE-0.55.0.md`, `-0.55.1.md`, `-0.57.0.md`.

## What the signal points to next

- **The writer's own record, said plainly when it is partial.** Items 4 and 5 together: a
  partial record is answered from, never flagged. A pager that offers the page again (T4)
  is only useful if the writer knows when to ask, and here it does not.
- **Where the text stands, as a lever.** Item 2 is the strongest effect of the week, and
  the cheapest to vary: the same entry under a heading, as the model's own turn, or as a
  weakened record.
- **The reservoir's size and inputs.** For the 31B on the instrument the size is now fixed by
  rule (96 directions, 192 units a band) and its chains are queued. In the app, the question
  of 32 against 128 nodes, and of text features against an embedding, is still open.
- **The readings with the standing text.** Item 8 ran without it. The same settings and seed
  with the open note and the standing text is the cheapest test of whether the readings can
  stay one thing among others.
- **Replicates** of every direction above: a second seed for the app's runs and for the
  lineage cut, and a cut whose foreign entry comes from a chain of another voice (item 7's
  came from the chain that is passed nothing). T3's second seed is read (item 5).
