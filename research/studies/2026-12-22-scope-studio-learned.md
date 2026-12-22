# When a word comes back on an open page

This is an exploratory reading of the first four entries in one local
Reservoir Scope Studio run. The software test is complete. Whether a writer
independently develops an earlier question remains open.

## What was available

I used the [Learned memory preset](../../desktop/ReservoirScope/STUDIO.md#read-a-learned-memory-run-together)
in the desktop preview. The bundled Chronotope writer served
`cs2764/gemma-4-31b-it-8bit-abliterated-mlx` at snapshot
`3047b60b9356345925bcd4ffde97138bd7031aa8`. The run used seed 20261222,
temperature 1, 30 steps per turn, a 1,024-token segment limit and 8,192
tokens of context. Four saved entries was the planned reading break within
a 12-turn schedule. All four stopped on their first attempt. No notes
were sent. No system instruction, stop mask or repetition penalty appeared
in this run.

The app sent the standard Open page invitation once.

> This page is yours, Gemma. There's no need to address anyone or offer help.

This gives the writer a page of its own and mentions helping. Both ideas
are present in the prose that follows. The invitation never asks about
memory, inner experience or consciousness. Each later automatic
request had an empty prompt. The writer held on to the opening and the most
recent complete answer, then used its own pre-token states and sampled
content tokens from older pages to fit a temporary readout. The H6
reservoir remained active. The last two columns separate H6 plus the
learned read from the effect of the learned term alone.

| Entry | Body tokens | Opening tokens | Older pages | Eligible examples | Full read vs muted | Learned vs H6 alone |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 260 | 32 | 0 | 0 | — | — |
| 2 | 316 | 301 | 0 | 0 | 1/317 | — |
| 3 | 323 | 357 | 1 | 91 | 6/324 | 7/324 |
| 4 | 393 | 364 | 2 | 193 | 4/394 | 4/394 |

Counts include the sampled closing stop. Dashes indicate no comparison.
The two columns are separate counterfactuals and cannot be added. Each
comparison uses the exact observed prefix, the same sampling noise and a
verified replay of the observed token. Later draws follow the actual
writing. The journal text, seeds and reply digests matched all four
writer records. All 11 changed positions had matching sampled IDs and up
to 14 actual preceding IDs when the saved text was encoded again.

## Reading before attributing

The first entry already used first-person language about what it means to
have time of one's own. The second proposed testing how far a metaphor
could stretch. By the fourth a mirror had become a way of distinguishing
responding from originating. The mirror itself was outside the 11 changed
draws. The image might follow naturally from the invitation or the visible
text. No evidence yet that the writer carried out its proposed experiment.

Two choices stood out after reading. With H6 alone the third entry would
have drawn *observe* at position 133. With the fitted term it drew *dwell*,
a word in the first entry. In the fourth, *dissolves* became *settles* at
position 50. The second entry used *settles* when describing data. The
fourth used it for the static of processing. Other changes included
*composed* to *constructed* and *nature* to *internal*.

The window check reconstructed each prefix with the model tokenizer,
the original invitation, the assistant bridge and the production
`TokenWindow.keep_latest_reply()` and `begin()` methods. Counts matched
the writer's live prefix lengths and rebuild counts. Of the 11 changes,
only these two selected IDs appeared in an older page and were absent
from the reconstructed opening of the current entry. The live writer
did not archive complete prefix IDs. A reconstruction cannot rule out
alternative tokenizations or restatements of an idea. A cue can also
survive in the last answer, the opening or H6. The 11/718 figure measures
local sensitivity to the learned layer in two segments. It is neither a
recall rate nor an estimate of how often this will happen in new runs.

## Next comparison

Before reading a fresh sequence, set aside the earliest complete passage
that contains a specific unresolved question. Retain its original IDs and
record the actual next-turn prefix IDs locally. Wait for the question and
its restatements to leave the window. Compare intact, muted and permuted
learned associations on that same prefix with H6 and the draw stream held
fixed. Read the continuations blind for a new consequence of the question,
including a rejection of the original premise. Keep generic imagery, mere
word reuse, silence and no eligible question as distinct outcomes.
No cue about the question should reach the writer.

The full session, local reading copy and model weights remain private.
