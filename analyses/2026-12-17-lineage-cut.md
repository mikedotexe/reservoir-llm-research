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
