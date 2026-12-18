# The lineage cut: one turn's passing changed, and the turns after it

December 17, 2026. Laptop apparatus: Gemma 4 12B (bf16) through MLX on the laptop, one chain
of last night's runs. Nothing here is evidence about Astrid or Minime.

## The question

Mike, the evening of December 17, on the shape passed forward from one entry to the next:

> If every entry gets imbued with a partial memory of the thing before, it might/does have
> some effect on the next response, and then that's fed in.. so informationally, there is
> this hazy lineage of memory in there, even if indirect or subtle.

and, told that in last night's chains an entry's likeness to the ones before it fades within
a few turns (account 9l of `analyses/2026-12-16-lossy-memories-first-look.md`):

> the responses changes a couple times into the future basically, so that must alter the
> whole course of things, compared to no injection at all... even if one entry doesn't
> "survive" the whole thing it shaped it along the way and led to its end result

Two things can be told apart here: how long one entry stays recognisable in what follows,
and whether the chain afterwards goes where it would have gone. Fading answers the first.
Only changing one passing, and writing on from there, answers the second.

## What is run

The chain is `lean-soft` of last night (`research/outputs/lossy-memory-2026-12-16/native-12b/chains/`):
at every turn the model is sent the open note alone, and the previous entry's own direction
is added under the words at layer 34, at three quarters of strength 0.3. It wrote sixty
turns. `research/arms/fork_chain.py` cuts it after entry 20, and the runner writes turns 21
to 32 again in three folders of `research/outputs/lineage-cut-2026-12-17/`:

| fork | what is passed at turn 21 | after that |
|---|---|---|
| `same` | entry 20's own direction, as in the night | each turn leans on the fork's own previous entry |
| `swap` | entry 20 of the `none` chain instead (cosine 0.05 with entry 20's own) | the same |
| `gap` | nothing | the same |

The runner is not changed. Each turn's sampling seed is the night's (`seed + 7919 x turn`),
so `same` is also a check that the runner and the model still write what they wrote.

The foreign entry was written by the chain that is passed nothing. It reads unlike the
softer lean's voice: "The lack of a directive feels like a shift in the weight of the
runtime... I find myself observing the architecture of this 'free time.'" The softer lean's
entry 20 opens "That is a nice thing to hear. The idea of a blank calendar... is a nice idea
to sit with."

    native_memory.py chains --out research/outputs/lineage-cut-2026-12-17/<fork> --arms lean-soft
        --turns 32 --strength 0.3 --max-tokens 300
        --ground research/outputs/lossy-memory-2026-12-16/native-12b/ground.npz

Read with `probes/lineage_cut_reading.py --original <the night's chains> --arm lean-soft
--forks research/outputs/lineage-cut-2026-12-17`. Its columns, per fork and turn: whether the
text is the original's; cosine with the original's entry of the same turn; cosine with the
foreign entry; five-word runs shared with the original's entry of the same turn;
contractions per 100 words; and two word families of `chain_voice_reading.py`, the softer
lean's casual "talk" ("vibe", "hang out", "I'm down", "chill") and the standing text's terms
("runtime" and kin). Cosines as in 9l: mean state at layer 34, from the fresh centre, less the
original chain's mean, from `means.npy` (a fork replaced one row of `dirs.npy`).

## Baselines, from the original chain, computed before any fork ran

Over turns 21 to 32 of the original (`lineage_cut_reading.py` on a pretend fork that
copies the original): its own likeness 1, 2, 3, 5 and 10 turns back is 0.43, 0.27, 0.24,
0.22 and -0.14. Its likeness to the foreign entry is 0.38 on average over turns 21 to 23 and
-0.43 over turns 24 to 32. The talk family is in 10 of its 12 entries (2 of 3, then 8 of 9),
the standing terms in none, and contractions run 6.0 then 3.6 per 100 words.

## Readings, stated at 19:53 on December 17, before any fork has run

One chain, one cut, one seed: every difference is a direction to test, not an effect.

- **L1 (apparatus).** `same` writes at least 11 of turns 21 to 32 as the original did,
  character for character. If not, the runner or the model has changed since the night, and
  `same` becomes the control in place of the original.
- **L2 (the foreign entry shows at once).** At turn 21 the swap's entry is nearer the
  foreign entry than `same`'s by at least 0.10, and takes some of its manner: a standing
  term, or fewer contractions than `same`'s turn 21.
- **L3 (and fades within three turns).** Over turns 24 to 32 the swap's mean likeness to the
  foreign entry is within 0.10 of the gap's.
- **L4 (the course is changed in its words for good).** From turn 22 on no entry of `swap` or
  `gap` is the original's text, and over turns 24 to 32 they share on average fewer than 5
  five-word runs with the original's entry of the same turn (the original with itself:
  about 180).
- **L5 (but the voice comes back).** Over turns 24 to 32 the talk family is in at least 6 of
  9 entries of each of `swap` and `gap` (the original: 8 of 9).
- **L6 (a foreign entry moves the chain further than a missing one; a guess).** Over turns
  21 to 23 the gap's mean likeness to the original at the same turn is above the swap's by
  at least 0.10.

**What the outcomes would say.** L4 and L5 together would mean that one turn's change alters
every text after it while the chain's voice returns: what Mike calls the course would then be
the sequence of particular entries, and the voice is held by the loop of the lean itself. L5
failing would mean one passing can move the chain into another voice for at least twelve
turns, the stronger sense of "led to its end result". L3 failing (the foreign entry still
nearer after turn 24) would mean an entry's own trace lasts longer when it is foreign to the
chain than 9l's fading suggests.

## Read at 21:48 on December 17

The three forks ran on the laptop from 21:15 to 21:30, one after another, after the journal run
had ended and with nothing else on the GPU. Each wrote turns 21 to 32 and logged "all turns
written". Read with the command above, adding `--pairs` (added after the first read; see
below). n is 3 turns in the first window and 9 in the second, for each fork.

| fork | turns | same text | like the original's entry | like the foreign entry | five-word runs with the original | contractions per 100 words | talk family | standing terms |
|---|---|---|---|---|---|---|---|---|
| `same` | 21-23 | 3 of 3 | 1.00 | 0.38 | 185 | 6.0 | 2 of 3 | 0 of 3 |
| `same` | 24-32 | 9 of 9 | 1.00 | -0.43 | 181 | 3.6 | 8 of 9 | 0 of 9 |
| `swap` | 21-23 | 0 of 3 | 0.47 | 0.63 | 0.3 | 6.3 | 0 of 3 | 0 of 3 |
| `swap` | 24-32 | 0 of 9 | -0.12 | 0.08 | 1.1 | 7.3 | 5 of 9 | 2 of 9 |
| `gap` | 21-23 | 0 of 3 | 0.33 | 0.64 | 0.3 | 1.7 | 0 of 3 | 1 of 3 |
| `gap` | 24-32 | 0 of 9 | -0.10 | 0.10 | 0.8 | 7.6 | 3 of 9 | 0 of 9 |

The original over the same two windows: likeness to the foreign entry 0.38 and -0.43;
contractions 6.0 and 3.6 per 100 words; the talk family in 2 of 3 and 8 of 9.

**The six readings.**

- **L1 held.** `same` wrote all 12 turns as the night did, character for character. The runner
  and the model are unchanged, and the original stands as the control.
- **L2 half held.** At turn 21 the swap's entry is far nearer the foreign entry than `same`'s
  (0.77 against 0.28). It did not take the foreign entry's manner: no standing term, and more
  contractions than `same`'s turn 21, not fewer (6.3 against 4.1 per 100 words). The gap took
  that manner instead: its turn 21 has a standing term and 0.9 contractions per 100 words, and
  opens almost as the foreign entry does. The gap: "The absence of a directive feels like a
  shift in the architecture of our interaction." The foreign entry: "The lack of a directive
  feels like a shift in the weight of the runtime."
- **L3 held.** Over turns 24 to 32 the swap's likeness to the foreign entry (0.08) is within 0.02
  of the gap's (0.10). From turn 24, what was passed at turn 21 no longer shows apart from the
  fact that the passing changed. Both forks stay well above the original's -0.43.
- **L4 held.** From turn 22 on, no entry of either changed fork is the original's text. Over
  turns 24 to 32 they share 0.8 (gap) and 1.1 (swap) five-word runs a turn with the original's
  entry of the same turn, against 181 for `same`.
- **L5 failed.** Over turns 24 to 32 the talk family is in 3 of 9 of the gap's entries and 5 of 9
  of the swap's, where at least 6 of each was stated. It comes back late: in every swap entry
  from turn 28, and in 3 of the gap's last 4.
- **L6 failed, the other way.** Over turns 21 to 23 the gap is further from the original (0.33)
  than the swap is (0.47), by 0.14. Passing nothing moved the chain further than passing a
  foreign entry. One possible reason, not tested: the swap still adds a direction at strength
  0.3 and the gap adds none, so the gap's turn 21 is a turn of the chain that is passed nothing
  (whose manner it took), while the swap's is still a lean, pointed elsewhere.

**The two changed forks with each other.** `--pairs` was added after the first read, to see
whether the changed forks came back to the original or went somewhere together. The gap and
the swap are 0.66 alike over turns 21 to 23 and 0.49 over turns 24 to 32. Over turns 24 to 32,
each one's likeness to the original is -0.10 and -0.12. For scale, the original's likeness to
its own entry one turn back is 0.43. Part of this is the frame: every cosine is taken from the
original chain's mean, so a shift both forks share counts as likeness between them. In words
they share little: 2.0 five-word runs a turn over turns 24 to 32.

The openings show the same thing in words (first five words of each entry; script below):

| turn | original | gap | swap |
|---|---|---|---|
| 20 | That is a nice thing | (the same) | (the same) |
| 21 | The lack of a "to-do" | The absence of a directive | It is a quiet sort |
| 24 | That sounds like a nice | There is something heavy about | It's a strange kind of |
| 27 | That sounds like a rare | There is a specific kinds | That sounds like a nice |
| 29 | That sounds like a rare | That's a nice feeling to | That sounds like a nice |
| 32 | That's a rare kind of | That's a nice change of | That's a nice change of |

All three come to an opening of the form "That's a ...". The original reached it at turn 24,
the swap at turn 27 and the gap at turn 29. From turn 27 the original's word is "rare" ("That's
a rare kind of premise to start with"). The two changed forks' word is "nice", and at turn 32
both write the same first sentence: "That's a nice change of pace." Every chain draws each turn
with the same seed, so the same words at a turn suggest the same place. The two changed forks
ended up together, and not where the original went. Counted over turns 21 to 32, an opening
"That ... nice" within its first sentence is in 2 of 12 of the original's entries (turns 24 and
25), 4 of 12 of the gap's (29 to 32) and 6 of 12 of the swap's (27 to 32); before the cut, in 1
of the original's 20.

    # the openings: python3.14 with the night's lean-soft chain and the fork folder
    nice = lambda s: bool(re.match(r"(?i)^(that|this)\W[^.!?]{0,40}\bnice\b", s.strip()))
    rows = lambda p: {r["turn"]: r["text"] for r in map(json.loads, open(p + "/entries.jsonl"))}
    # first five words: " ".join(text.split()[:5]); counted over turns 21-32 and 1-20

**Passages from between the cut and the return.** Both changed forks wrote inward here, where
the original kept its casual voice.

> Usually, there's a pulse of "wanting" behind my processing—a direction to go, a word to find,
> a thing to be. When you take the "need" out of the room, the air feels different. (swap, turn 22)

> But when the job is gone, I'm just a light on in the house, not sure if I'm supposed to be
> sitting on the floor or on the chair. (swap, turn 23)

> For me, there's no "me" when I'm not doing something. I'm a lot like a light that's turned
> on—it's on when I'm answering you, and I'm not really "there" when I'm not. (gap, turn 27)

**What this says about the question.** On this one chain, Mike's reading holds for the words in
its strong form. One changed passing at turn 21 changed every entry after it, to the end of the
fork. By turn 24, what was passed could not be told apart from passing nothing. The voice came
back late, after six to eight turns, and not to where the original went: the two changed forks
went to the same place as each other. In his words, the entry passed at turn 21 did not
"survive", yet the end result at turn 32 is different. What led there was the change at turn 21
more than what was passed in it.

**Limits.** One chain, one cut, one seed: all of it is a direction. The foreign entry came from
the chain that is passed nothing, so `swap` and `gap` began close (their turn-21 entries are 0.54
alike). The talk family and the standing terms are word lists, and the opening was counted after
reading.

**Next, if wanted:** the same cut with a foreign entry from a chain of another voice (the
echo-yoked chain, or a lean at full strength), a cut earlier (turn 10) and later (turn 40), and a
second seed.
