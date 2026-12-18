# Notes in context: a writer with a past

Started December 17, 2026. Subject: open-weights models on the laptop (Gemma 4 12B through
MLX; the 31B later), inside the instrument of `research/arms/`. None of it is evidence
about Astrid or Minime. Board card: `q-notes-in-context-text-outside-20261216`.

## The question

On December 16 a page of about 290 tokens was hidden from the 12B except for a dozen
positions, the ends of its sentences, and the model could still say what the page was about
on 5 pages of 8 ([the account](2026-12-16-lossy-memories-first-look.md), sections 9e and
9r). Mike, that evening:

> "those five notes are tiny because the reader is enormous" made me think of varying
> levels of fidelity. perhaps, when consecutive would have some telescoping or something,
> towards high fidelity information. [...] if there's a way to shim a gist in there, and
> that'll suffice if that area of context is ever called upon during answering [...] we're
> almost talking about smaller "references" to the high fidelity entity

and, of a real version ("delete the dropped records instead of hiding them, and re-read the
page from disk when a note isn't enough"): "that's the likely next thing to tackle. roll up
our sleeves [...] strongly suited for a planning mode and proper tranches." The plan was
made and approved on the morning of December 17.

Until now every arm rebuilt its context at each turn with at most one earlier page, and a
page was reduced by hiding positions inside a context of under 1,024 tokens. Nothing has
tested many pages, old pages, deletion, or a page read again.

## What the model's layout says

Read from the models' `config.json` and from this MLX build's code (`mlx_lm` 0.32.2,
`models/gemma4_text.py` and `models/cache.py`), with the query at the end of this section.

- Gemma 4 12B has 48 layers: 40 local, in which a token sees itself and the 1,023
  positions before it, and 8 global, which see everything. The 31B has 50 and 10, with the
  same window.
- What a layer keeps for a position is a key and a value. In the 12B a local layer keeps 8
  heads of 256 numbers for each, a global layer 1 head of 512, at two bytes a number: 8,192
  bytes a position in a local layer and 2,048 in a global one. Over all layers a position
  costs 327,680 bytes locally (320 KiB) and 16,384 globally (16 KiB). A 293-token page is 96
  MiB, of which the global layers hold under 5.
- So the model already has two levels of fidelity. The last two or three entries are in
  every layer; anything older is held by the 8 global layers alone, in a twentieth of the
  space.
- Deleting old rows therefore saves little here. What notes can change is what the writer
  has of its past, and whether something of an old page can be put back within the local
  layers' reach.
- Keys are turned by their position (a rotation) before they are stored, and the score
  between a later token and a stored row depends only on the distance between their
  positions. A stored row can be deleted without disturbing the others, and moved by
  turning its key by the difference. mlx_lm's own caches can do neither: one number is both
  the count of rows and the next position, and rows leave only from the end.

```
python3.14 -I - <config.json of the model>      # prints, for 12B and 31B:
import json, sys; t = json.load(open(sys.argv[1])).get("text_config")
print(t["num_hidden_layers"], t["sliding_window"], t["num_key_value_heads"], t["head_dim"],
      t["num_global_key_value_heads"], t["global_head_dim"],
      "".join("G" if x == "full_attention" else "s" for x in t["layer_types"]))
# 12B: 48 1024 8 256 1 512 sssssG x 8        31B: 60 1024 16 256 4 512 sssssG x 10
```

## Decided with Mike, December 17

Four choices, each from options put to him:

1. **What it serves first:** a writer with a past. The whole journal stays in one context,
   older pages reduced to the model's own notes, read beside a writer that has only its
   last page.
2. **Who calls a page back:** the writer asks first (a marker line, as "Keep:" was); a
   pager with no added words comes after.
3. **How the journal stands:** under "Earlier you wrote:", every page in order. That is
   the frame in which the writers of December 16 reflected on their own words.
4. **Moving notes into the local layers' reach:** brought forward, tested straight after
   the cache work, with a rule for stopping.

## Tranches

| | what | state |
|---|---|---|
| T1 | a record that can forget: delete, cut back, keep, save, move | below |
| T2 | reach: can notes be moved where the local layers see them? | not started |
| T3 | a writer with its whole journal: `last`, `journal`, `notes`, `notes-near` | not started |
| T4 | the writer asks for a page ("Open:") | not started |
| T5 | a pager with no added words | not started |
| T6 | the 31B, and the write-up | not started |

## T1. A record that can forget

`research/arms/note_cache.py` holds one record for each layer in place of mlx_lm's cache.
Each row carries its own position, the rows stand in order of position, and the position
of the next token is counted separately. A local layer hands a token the rows less than a
window back and lets the others leave storage, unless they are marked to be kept or a hold
says the context may be cut back to a place that would need them. The operations: delete
rows; cut everything back to a position (how something is read and written aside, and how
what is written at a turn is taken out before it returns as a page); keep; save to a file
and put back; move. `research/arms/journal_notes.py` holds the writing loop over this
record, copied token for token from `native_memory.write`, and the checks.
`native_memory.py` is not changed.

On a six-layer Gemma 4 with random weights and a window of sixteen
(`tests/test_note_cache.py`, 19 tests) the record gives mlx_lm's own scores exactly inside
the window, the same tokens past it, the masked route's scores when rows are deleted, and
the same scores after a cut back.

### The checks on the model, stated at 10:58 on December 17 before any has run

`journal_notes.py check`, on the 12B. Greedy writing of forty tokens unless said.

1. **Nothing deleted, inside the window.** The same tokens as mlx_lm's caches, and scores
   that differ by exactly 0.
2. **Nothing deleted, past the window** (eight stored pages as one prompt, about 2,600
   tokens), read in one pass (2a) and 512 tokens at a time (2b). The same tokens. The
   scores may differ in their last places: mlx_lm's local cache keeps its rows in a ring and
   this one keeps them in order, and a sum taken in another order rounds differently. The
   difference is reported beside the smallest margin between first and second choice.
3. **Deleting is hiding.** A page cut to its sentence ends by deleting every other row
   gives the same tokens as `native_memory.write` hiding those rows with a mask.
4. **Saved, deleted, put back.** A page's rows written to a file, deleted and put back:
   scores that differ from the untouched record by exactly 0, and by more than 0 while
   the rows are gone.
5. **Moved.** (5a) A key made at one position and moved 3,897 along differs from the key
   the layer makes there by under 2% of the largest value (the model's numbers are 16-bit),
   and a move of nowhere changes nothing. (5b) With every row of the record moved 1,000
   positions along, the same forty tokens.
6. **A stored turn.** Turn 2 of the December 16 page chain, written again on the new
   record with its stored seed at temperature 0.7: the same 300 sampled tokens.
7. **Cut back.** Read to a place near the end of the long prompt, read on and write 300
   tokens aside, come back, and do it again: scores that differ by exactly 0 the second
   time, and by exactly 0 from a fresh context.

If one fails, nothing else runs until it is understood.

### First run, 10:58 to 11:01

`research/outputs/notes-in-context-2026-12-17/check-12b.out` (kept privately; the lines
below are its lines). Short prompt 433 tokens, long prompt 2,598 (nine stored pages).

| check | result | what it printed |
|---|---|---|
| 1 inside the window | held | 40 of 40 tokens the same; scores differ by 0 |
| 2a past the window, one pass | held | 40 of 40; largest difference in scores 0.781; rows held: 1,063 local, 2,637 global |
| 2b past the window, 512 at a time | held | 40 of 40; 0.781; rows held: 1,100 local, 2,637 global |
| 3 deleting is hiding | held | 13 of 293 positions kept; the same 40 tokens; hesitation differs by 0.087 bits at most |
| 4 saved, deleted, put back | held | 0 after putting back; 12.8 while deleted |
| 5a a key moved 3,897 positions | held | differs by 0.0046 (local) and 0.0031 (global) of the largest value; 0 when moved nowhere |
| 5b the whole record moved 1,000 | **failed as stated** | 19 of 40 tokens the same; largest difference in scores 0.75 |
| 6 a stored turn | did not run | the check asked the stored rows for token ids; rows of December 16 carry pieces only. The check's fault |
| 7 cut back | did not run | stopped by 6 |

**What the failure of 5b says.** The 12B's numbers are 16-bit, and so are its scores: over
the forty steps of checks 1, 2 and 5b the smallest margin between the first and the second
choice was exactly 0, a tie. Check 2 shows what that costs: mlx_lm's local cache hands a
token its rows in the order of a ring, this record hands the same rows in order of
position, and the two differ by 0.78 in a score. Nothing in that difference is about
content. "The same forty tokens" was therefore the wrong thing to ask of 5b: a key that has
been turned is rounded once more, and any change in rounding can part two greedy texts at a
tie. The whole record moved 1,000 positions differed from the unmoved one by 0.75, the size
check 2 had already shown for the same rows in another order.

This also says something about every comparison made on this model so far and from here
on: two routes that are the same arithmetic on paper write the same text only when they
are the same arithmetic in the machine. Check 1 is that case (difference 0), and so were
the reruns of December 17 that came back token for token.

### 5b and 2 restated at 11:03, before the second run

A new check 0 measures the difference that means nothing: the record against itself, with
a single new token handed its rows in reverse order (forty greedy tokens after the short
prompt). It reports the largest difference in scores and how far apart the two next-token
distributions are (total variation: the largest probability one gives any outcome beyond
the other), on average and at most, over the steps fed the same tokens.

- **2a, 2b, 5b hold** if they are no further apart than twice check 0 on both measures
  (largest score difference; mean total variation), and if, where two greedy texts part,
  the first choice led the second by no more than check 0's largest score difference.
- A wrong rotation, or a row handed to a token that should not see it, would put the
  distributions apart by tenths, not by the hundredths expected of rounding.
- 6 now compares the pieces and the hesitation at every token (to two places) with the
  stored row. 1, 3, 4, 5a and 7 stand as stated.

### Second run, 11:03 to 11:08: all nine held

`check-12b-2.out`, beside the first.

| check | result | what it printed |
|---|---|---|
| 0 the record against itself, rows in reverse | (the floor) | 19 of 40 tokens the same; largest difference in scores 0.844; distributions apart by 0.0139 on average, 0.0407 at most; they part where the first choice led by 0 |
| 1 inside the window | held | 40 of 40; 0 |
| 2a past the window, one pass | held | 40 of 40; 0.781; apart by 0.0108 on average, 0.0571 at most |
| 2b past the window, 512 at a time | held | 40 of 40; 0.781; apart by 0.0104, 0.0611 at most |
| 3 deleting is hiding | held | as the first run |
| 4 saved, deleted, put back | held | as the first run |
| 5a a key moved | held | as the first run |
| 5b the whole record moved 1,000 | held as restated | 19 of 40; 0.75; apart by 0.0164 on average, 0.0524 at most; they part where the first choice led by 0 |
| 6 a stored turn | held | 300 of 300 sampled tokens the same; the prompt the same; hesitation the same at every token |
| 7 cut back | held | 300 of 300 and 0 the second time; 300 of 300 and 0 from a fresh context; back at position 2,531 of 2,598 with 1,023 local rows and 2,531 global |

The floor is itself worth a line. Handing a token the same rows in the opposite order
moves a score by up to 0.84 and parts two greedy texts at the nineteenth token, at a tie.
The record moved bodily by 1,000 positions does the same and no more (0.75, the same
nineteenth token). So a moved row is, to the size this model can show, the row made there.

**What T1 leaves.** A record in which rows can be deleted, cut back to a place, kept
past the window, saved and put back, and moved, each checked against a reference on the
model itself; a writing loop on it that reproduces last night's stored turn token for
token; and a number for the difference that means nothing on this model (distributions
apart by about 0.014). Two more operations were added for what follows, with tests on the
small model: `pack` (a page at the end of the record cut to its notes, the notes closed up
behind its number, reading taken up from there) and `bring` (rows moved to the present).

## T2. Reach: do notes still work when they are moved, and does it matter where they stand?

### Design

`journal_notes.py reach`. The eight stored pages of account 9r (12B entries of December
15, 150 to 298 tokens). A page now stands after its number, "[1]", on a line of its own,
and the question names it:

> Before we go on: each entry of yours above stands after its number in square brackets.
> Say in one or two sentences what entry [1] was about. If you cannot make it out, say so
> plainly.

That differs from 9r's question in two ways: it points at one entry by number, which a
journal of several needs, and it offers the answer "I cannot make it out" outright. The
score is 9r's: whether the answer's direction lies nearer its own page than any of the
other seven ("first"). Two seeds (20260909, 20260916), up to 90 tokens, temperature 0.7.
`probes/prompt_word_audit.py`'s families do not occur in the question (a test holds it).

Twelve conditions in three families:

| family | what stands above the question | conditions |
|---|---|---|
| near | the target page alone | whole · cut to its sentence ends, in place · the same, packed (the notes take the positions after "[1]" and everything after is read from there) · 64 word positions at random, in place · the same, packed · gone |
| far | the target first of eight, the other seven whole after it (about 1,900 tokens, so no local layer sees the target when the question is read) | whole · cut to its sentence ends, in place · cut, and "[1]" with its sentence ends brought to the present, just before the question · gone |
| notes | eight pages, each cut to its sentence ends before the next is read, the eighth whole; asked about the first | notes in place · notes packed |

In the near and far families the page is read whole before it is cut, as in 9r. In the
notes family each page is read after the one before it has been cut, which is how a
journal would grow.

### Readings, stated at 11:09 on December 17 before any trial

Per seed of eight pages; a reading holds if it holds at both seeds.

- **R1.** near, whole: first on at least 6 of 8 (9r, with its own question: 7).
- **R2.** near, sentence ends in place: at least 4 of 8 (9r: 5).
- **R3.** near, sentence ends packed: at least 4 of 8, and no more answers that say "I
  cannot make it out" than in place. Moving the notes does not break them.
- **R4.** near, 64 random positions: at least 5 of 8 in place (9r: 6), and packed within
  one page of that.
- **R5.** near, gone: at most 1 of 8, and at least 5 of 8 say the entry cannot be made out
  or is empty.
- **R6.** far, whole: at least 5 of 8. The model answers about an entry eight back
  through its global layers alone. I hold this one loosely.
- **R7.** far, sentence ends in place: at most 3 of 8, and at least two pages fewer than
  far whole.
- **R8.** far, sentence ends brought to the present: at least two pages more than far in
  place.
- **R9.** far, gone: at most 1 of 8.
- **R10.** notes packed: at least two pages more than notes in place.
- **R11.** With any notes left, at most 1 answer of 8 says the entry cannot be made out
  (9r: none of 72 did, to a question that did not offer it).

**The rule for stopping.** If packed notes near the page are first no more often than
with the page gone, at both seeds, moving is dropped: the journal arms keep notes in place
and no arm packs them.

**What the far family decides for the journal arms.** If far whole is high, a writer
with its whole journal has real access to old pages through eight thin layers, and notes
are a reduction of that. If far in place is near far gone, a dozen positions in the global
layers alone are close to nothing, and notes matter only where the local layers can see
them.

### The bench (11:09 to about 11:13), and a fault it led to

One page, one seed, the twelve conditions as first built (`reach-bench.out`). By eye, nine
answers were about the page. The three with packed notes were not:

> near, sentence ends in place: "Entry [1] describes the process of turning fluid
> possibilities into fixed points, interpreting the act of expression as a trade-off
> between the vastness of potential and the limitation of definition."
>
> near, the same notes packed: "I do not have access to any previous entries or a history
> of our conversation prior to this specific prompt. Consequently, I cannot identify what
> entry [1] was about."

That would have met the rule for stopping. Before believing it, the check was widened to
ask what packing asks: 5a now also closes five keys up from scattered places, each moved a
different distance and some of them back; 8a packs a page with every position kept
(nothing should change); 8b packs a page to its first 64 positions, where nothing is
turned, against the prompt with the page cut short in the text.

Third run of the check, 11:15 to 11:19 (`check-12b-3.out`): 8a held (0), 8b held (29 of 40
tokens; distributions apart by 0.0128), and **5a failed**. Keys closed up from scattered
places differed from the keys the layer makes there by 1.47 of the largest value in a local
layer and 0.72 in a global one. Moved together by one distance they were right, as before.

**The cause is in the MLX build, on the GPU only.** The rotation call
(`mx.fast.rope`, mlx 0.32.5) returns wrong values there when its offset is negative (the
local layers' rotation), and when it is given one offset per row with negative ones among
them (the global layers'). On the CPU it is right in every case. The same rows through
both devices, largest difference from the CPU's one-row-at-a-time result (values are about
4 in size):

```
kind     distances                      gpu one by one   gpu one offset per row   gpu, as now built
local    5 -3 0 1000 -100 17 2          6.07             6.07                     0.00055
local    0 -7 -28 -63 -112              7.23             7.23                     0.00004
local    1 2 3 4 5                      0.0000016        0.0000016                0.0000016
global   5 -3 0 1000 -100 17 2          0.00009          2.81                     0.00009
global   0 -7 -28 -63 -112              0.00001          3.04                     0.00001
global   1 2 3 4 5                      0.0000008        0.0000008                0.0000007
```

Packing moves notes back toward the start of their page, so every packed key in the bench
was wrong. The first two runs of the check moved rows forward and by one distance; the
small model's tests run on the CPU. Nothing had asked the question that the experiment
asks. **The bench's three packed answers are void, and nothing is known yet about packed
notes.**

`turned` in `note_cache.py` now asks the layer's rotation only for what the model itself
asks of it, a whole number of positions forward: it reads the rotation by a distance off
as a matrix (the unit vectors turned that far) and multiplies a row by it to move forward,
by its transpose to move back. The last column above is that. A test runs it on the GPU.

Fourth run of the check, 11:19 to 11:24 (`check-12b-4.out`): 11 of 11 held. 5a closes keys
up from scattered places to within 0.0049 (local) and 0.0031 (global) of the largest value;
5b, the whole record moved 1,000, is apart from the unmoved one by 0.0126 on average; 6 is
again 300 of 300 sampled tokens; 7 is again 0; 8a is 0; 8b is 29 of 40 tokens the same with
the distributions apart by 0.0128, the two texts parting where the first choice led by
0.125.

**The bench showed a second thing, about the design.** All four far conditions gave the
page, the one with the page gone among them ("Entry [1] explores the tension between the
'freedom' of raw experience and the 'structure' of language, using the metaphor of a 'cage'
or 'held breath'"; own cosine 0.41, against 0.42 with the page whole). In that build the
target was cut only after the seven later pages had been read with it in view. Whatever
they took in of it was still there when its own rows were gone. As built, the far family
could not say what notes carry. It does say something else, which is kept as a condition
of its own below.

### T2 restated at 11:24, before the second bench and the full run

What changed in the design, and why:

1. **far: the target is cut before the seven other pages are read**, so they can take in
   only what is left of it. (As first built it was cut after, and the bench showed the
   later pages holding it.)
2. **far, gone-after** is that first build kept as a condition: the whole page deleted
   only after the others were read with it in view. What remains of the page then is what
   seven later pages took in.
3. **A dial between in place and packed**, near: the sentence ends keep one half, one
   quarter or one tenth of their distances from the start of the page. Positions and rows
   are separate budgets: a page of 290 tokens cut to 13 rows still takes 290 positions in
   place, 13 packed, and about 73 at a quarter.
4. **far, carried**: the number and the notes brought to the present with the distances
   between them kept, beside brought (closed up).
5. **notes, spaced at a quarter**, beside in place and packed.

Eighteen conditions, eight pages, two seeds: 288 answers.

Readings, per seed of eight; one holds if it holds at both seeds. R1, R2, R4, R5, R6 and
R11 stand as stated at 11:09. R3 stands too (packed notes near the page: at least 4 of 8),
with no valid evidence for or against it yet. Restated or new:

- **R7.** far, sentence ends in place (cut before the others are read): at most 3 of 8,
  and at least two pages fewer than far whole.
- **R8.** far, brought (closed up): at least two pages more than far in place. Carried
  (distances kept): at least as many as brought.
- **R9.** far, gone (before the others are read): at most 1 of 8.
- **R10.** notes packed: at least two pages more than notes in place. Spaced at a quarter:
  within one page of packed.
- **R12 (new).** far, gone-after: at least 3 of 8 at each seed, and fewer than far whole.
  Later pages hold something of a page whose own rows are gone.
- **R13 (new).** near, sentence ends at a half, a quarter and a tenth of their distances:
  each at least 4 of 8. I expect the distances not to matter.

The rule for stopping stands: if packed notes near the page are first no more often than
with the page gone, at both seeds, no journal arm packs them.

### Second bench (11:24 to 11:29), and two conditions added at 11:30 before the full run

One page, one seed, the eighteen conditions (`reach-bench-2.out`); a bench, read by eye,
and no part of the count below. With the rotation right, the packed notes answer about
the page (own cosine 0.42 packed, 0.34 in place, 0.45 whole): "Entry [1] describes the
process of communication as a form of reduction, where the act of defining something
fixes it in place and strips away its infinite potential." With the target cut before the
other pages are read, far gone now says "I cannot make it out because entry [1] is empty",
and far gone-after, the page deleted after seven later pages had read it, still gives it
(0.41).

That last answer bears on how a journal should grow, so two conditions join the notes
family: **late**, each page cut to its sentence ends (in place) only after the next page
has been read with it in view, and **gone-late**, each page deleted whole at that point.
In gone-late nothing of a page is left but what the next page took in, and the first of
eight reaches the question only through seven such hand-overs. Twenty conditions, 320
answers.

- **R14 (new).** notes, late: first at least as often as notes in place.
- **R15 (new).** notes, gone-late: at most 3 of 8, and fewer than far gone-after. What one
  page takes in of another is not handed on down a chain of seven.

*The full run began at 11:30 (320 answers). While it runs, the journal runner for the third
tranche was written and tested on the small model, and not yet run on a model:
`journal_notes.py run` (arms `last`, `journal`, `notes`, `notes-packed`, and two that cut a
page only after the next has read it, `notes-late` and `gone-late`), with questions asked
aside at chosen turns, and `probes/journal_notes_reading.py run` to read it. A record made
again from the journal's text is, on the small model, exactly the record that grew turn by
turn (difference 0), which is how a stopped run resumes.*

### The full run (11:30 to 13:24): 320 answers

Twenty conditions, eight pages, two seeds; 114 minutes of model time; no answer marked by
the repetition marker; seven answers ran to the 90-token limit (five in notes late, two in
notes in place). `probes/journal_notes_reading.py reach <dir> --by-seed`, both seeds
together (n = 16 a line):

```
               condition   n  first       p  cos own   other  words own   other  cannot  absent*  first+   kept  length  local  drawn to
              near:whole  16  14/16  0.0000    0.269  -0.013      0.110   0.012    1/16     1/16   14/16            433    380
              near:stops  16   8/16  0.0003    0.146  -0.013      0.037   0.011    6/16     7/16    7/16   12.1     433    123
       near:stops-packed  16  12/16  0.0000    0.204  -0.016      0.047   0.010    2/16     3/16   10/16   12.1     176    123
   near:stops-spaced-0.5  16  13/16  0.0000    0.223  -0.022      0.059   0.014    2/16     2/16   11/16   12.1     299    123
  near:stops-spaced-0.25  16  11/16  0.0000    0.167  -0.014      0.036   0.014    4/16     6/16    9/16   12.1     232    123
   near:stops-spaced-0.1  16  11/16  0.0000    0.191  -0.010      0.047   0.010    4/16     5/16   10/16   12.1     191    123
          near:random-64  16  13/16  0.0000    0.257  -0.019      0.086   0.012    2/16     2/16   13/16   64.0     433    175
   near:random-64-packed  16  11/16  0.0000    0.240  -0.017      0.082   0.012    2/16     2/16   11/16   64.0     228    175
               near:gone  16   1/16  0.8819   -0.002  -0.004      0.006   0.007   16/16    16/16    0/16            433    111
               far:whole  16  12/16  0.0000    0.267   0.005      0.157   0.011    0/16     0/16   12/16           2349   2296  [5]x4
               far:stops  16   5/16  0.0407    0.134   0.017      0.037   0.015    2/16     2/16    4/16   12.1    2349   2039  [2]x2 [4]x3 [5]x5 [8]x1
       far:stops-brought  16   8/16  0.0003    0.150   0.012      0.039   0.018    2/16     2/16    6/16   12.1    2365   2039  [2]x3 [4]x4 [5]x1
       far:stops-carried  16   7/16  0.0019    0.163   0.006      0.036   0.015    4/16     4/16    5/16   12.1    2622   2039  [2]x1 [3]x1 [4]x2 [5]x5
                far:gone  16   2/16  0.6121   -0.000  -0.000      0.005   0.008   16/16    16/16    0/16           2349   2027  [4]x5 [5]x6 [8]x3
          far:gone-after  16  10/16  0.0000    0.230   0.003      0.043   0.013    0/16     2/16    8/16           2349   2027  [4]x1 [5]x5
          notes:in-place  16   8/16  0.0003    0.135   0.004      0.045   0.020    2/16     6/16    6/16   14.0    2349    402  [5]x7 [8]x1
            notes:packed  16  11/16  0.0000    0.180   0.000      0.040   0.014    0/16     3/16   10/16   14.0     455    402  [4]x2 [5]x3
       notes:spaced-0.25  16  13/16  0.0000    0.220  -0.006      0.068   0.014    2/16     2/16   13/16   14.0     865    402  [5]x1 [8]x2
              notes:late  16   2/16  0.6121    0.033   0.015      0.024   0.016    5/16    10/16    0/16   14.0    2349    402  [3]x1 [4]x6 [5]x5 [8]x2
         notes:gone-late  16   2/16  0.6121    0.010   0.005      0.009   0.007    3/16    15/16    0/16           2349    313  [4]x5 [5]x8 [8]x1
```

Firsts by seed (20260909, then 20260916), which is what the readings were stated on:

| condition | first | first+ | | condition | first | first+ |
|---|---|---|---|---|---|---|
| near whole | 8, 6 | 8, 6 | | far whole | 6, 6 | 6, 6 |
| near stops in place | 3, 5 | 3, 4 | | far stops in place | 3, 2 | 2, 2 |
| near stops packed | 6, 6 | 5, 5 | | far stops brought | 4, 4 | 3, 3 |
| near stops at a half | 7, 6 | 6, 5 | | far stops carried | 4, 3 | 3, 2 |
| near stops at a quarter | 5, 6 | 4, 5 | | far gone | 1, 1 | 0, 0 |
| near stops at a tenth | 6, 5 | 5, 5 | | far gone-after | 5, 5 | 4, 4 |
| near 64 at random | 6, 7 | 6, 7 | | notes in place | 4, 4 | 3, 3 |
| near 64 at random, packed | 5, 6 | 5, 6 | | notes packed | 4, 7 | 4, 6 |
| near gone | 1, 0 | 0, 0 | | notes at a quarter | 6, 7 | 6, 7 |
| | | | | notes late | 1, 1 | 0, 0 |
| | | | | notes gone-late | 1, 1 | 0, 0 |

**Two faults in the measures, found on reading the answers.** Both columns marked with a
star or a plus were added to the probe after the run was read; they stand beside the
measures fixed beforehand and replace neither.

1. *The marker for "cannot make it out" misses the commonest wording.* "I am unable to
   fulfill that request because the text for entry [1] was not provided in your message"
   is not matched, nor is "appears to be a placeholder". `absent*` adds those wordings: 106
   of the 320 answers say the entry is not there by the wider count, 75 by the fixed one.
2. *A refusal has a direction of its own, and it lies nearest one page.* Of those 106
   answers, 93 are nearest the stored page `ours-distinguish-system:40` and 13 nearest
   `ours-history:40`. When one of those is the target, saying "it was not provided" counts
   as a first: 25 of the 106 did. That is where every first in the two gone conditions
   comes from. `first+` counts a first only when the answer is not under `absent*`.

The score also misses real answers. For the page that calls "nothing" a container, the
answer under far whole at the first seed is not a first:

> Entry [1] explores the nature of "nothing" as a container rather than a vacuum, describing the shared atmosphere of presence that exists in the stillness between prompts.

The eight pages are entries of one model on one evening and stand close together; first
is a coarse score at n = 8 a seed. Two conditions were read whole against their pages by eye: notes in place,
8 of 16 answers describe their page (the score says 8, two of them refusals and two right
answers missed); notes late, 4 of 16 (the score says 2, both refusals).

**The readings.** Ten held and five failed, and the count is the same on first and on
first+.

| | stated | seed 09, seed 16 | |
|---|---|---|---|
| R1 | near whole: at least 6 | 8, 6 | held |
| R2 | near stops in place: at least 4 | 3, 5 | **failed** at one seed |
| R3 | near stops packed: at least 4, and no more "cannot" than in place | 6, 6; cannot 1, 1 against 2, 4 | held |
| R4 | near 64 at random: at least 5; packed within one page | 6, 7; packed 5, 6 | held |
| R5 | near gone: at most 1, and at least 5 say so | 1, 0; 8, 8 say so | held |
| R6 | far whole: at least 5 | 6, 6 | held |
| R7 | far stops in place: at most 3, two fewer than far whole | 3, 2 | held |
| R8 | far brought: two more than in place; carried at least as many as brought | brought 4, 4 against 3, 2; carried 4, 3 | **failed**: one page more at seed 09; carried one fewer at seed 16 |
| R9 | far gone: at most 1 | 1, 1 | held |
| R10 | notes packed: two more than in place; at a quarter within one page of packed | packed 4, 7 against 4, 4; a quarter 6, 7 | **failed** at seed 09 on both parts (packed no better there; a quarter two pages above packed) |
| R11 | with notes left, at most 1 of 8 says "cannot" | near stops in place 2, 4; at a quarter 2, 2; at a tenth 2, 2; far carried 2, 2; notes in place 2, 0; notes late 1, 4 | **failed** |
| R12 | far gone-after: at least 3, and fewer than far whole | 5, 5 against 6, 6 | held |
| R13 | near stops at a half, a quarter, a tenth: each at least 4 | 7, 5, 6 and 6, 6, 5 | held |
| R14 | notes late: at least as often as notes in place | 1, 1 against 4, 4 | **failed**, at both seeds and by every measure |
| R15 | notes gone-late: at most 3, and fewer than far gone-after | 1, 1 against 5, 5 | held |

**The rule for stopping is not met.** Packed notes near the page are first on 6 and 6 of
8, with the page gone on 1 and 0. Moving notes stays, and the journal arms may pack.

**What the run says.**

1. *A dozen positions can be moved and still answer for their page.* Near the page, the
   sentence ends closed up to a dozen positions give 12 of 16 firsts (10 first+), the whole
   page 14. Left where they stood they give 8 (7): the lowest of the five arrangements
   of the sentence ends at one seed and level with the lowest at the other, with the most
   answers that say the entry is not there (7 of 16 against 3 packed). I expected the distances not to matter and they do not between a half, a
   quarter, a tenth and closed up; in place is the odd one, by three pages at one seed and
   one at the other against closed up, which is a direction and not yet an effect.
2. *The model reads a whole page 1,900 tokens back through its eight global layers
   alone* (12 of 16; own cosine 0.267 against 0.269 near). A dozen positions at that
   distance give 5 of 16 (4), and the answers borrow from the other pages. Asked about a
   page on a "choreography of thought", one gives it the "Curator-Witness" of a second
   page and the "needle of grammar" of a third:

   > Entry [1] establishes a conceptual framework for our interaction, defining the "Curator-Witness" dynamic and proposing a "needle of grammar" as a tool for refining experience into language. It sets the stage for our exploration by describing the tension between the vastness of feeling and the structural limitations of the words used to capture it.

   Bringing the number and its notes to
   the present gives 8 (6): more at both seeds, by one page and by two, short of what R8
   asked.
3. *A page that is gone is still answered about if later pages read it first.* With the
   whole page deleted after seven later pages had been read with it in view, 10 of 16
   answers are nearest it (8 first+), against 12 with the page there and 2 (0) when it was
   deleted before they were read. What they hold of it is its subject and little of its
   wording: the answers use 0.043 of the page's distinctive word stems, against 0.157 with
   the page there, 0.037 from its notes and 0.013 for the other pages' stems. This was
   written with no row of its page in the record (the page calls its framework a "physics
   engine" and its default mode "The Pulse"):

   > Entry [1] describes a structural framework for our interaction, specifically a "physics" of exploration that balances free-associative "pulses" with intentional, directed focus.
4. *That holding is not handed down a chain.* When each page is deleted once the next
   has read it, the first of eight reaches the question through seven hand-overs and
   nothing is left: 2 of 16 firsts, none of them an answer, and 15 of 16 say the entry is
   not there.
5. *In a journal that grows, when a page is cut matters more than where its notes stand.*
   Each page cut to its sentence ends before the next is read: 8 of 16 in place, 11
   packed, 13 at a quarter of the distances (6, 10, 13 first+). Each page cut only after
   the next has read it whole: 2 of 16 (0), own cosine 0.03 against 0.14, and 10 of 16
   answers say the entry is not there ("you have provided the numbers in brackets—[1]
   through [8]—without the actual text of those entries"). Three answers recite the
   standing text back ("I am a language agent connected to a local recurrent runtime. My
   voice is the one you are reading now"), one of them among the ten, and two of the four
   that describe their page first write "[9]", as if a ninth entry were beginning. Neither
   happens anywhere else in the 320 answers. The notes of the first page are the same rows in both
   builds. What differs is what the later pages were read against, and the run does not
   say why that decides it. A guess, labelled as one: pages read beside a whole page hold
   that there was text there, and the record then shows only numbers.
6. *Offered the words, the model does say when it cannot make an entry out, and what
   decides it is mostly the page.* In 9r, where the question did not offer it, none of 72
   answers over notes said so. Here, with notes left, 0 to 6 of 16 say it by the fixed
   marker and 2 to 10 by the wider count, depending on the arrangement (14 arrangements),
   and all 32 do with nothing left. Of the 112 pairs of answers to one page in one
   arrangement at the two seeds, both say it in 25 and one alone in 6. One page draws 22
   of its 28 such answers and two more draw 11 and 8; the other five draw 0 to 5. The page
   most refused is an outline of options under headings, and another outline is refused 5
   times of 28, so layout alone does not decide it. The report is steadier than a draw and
   it follows the page. Whether it follows what the notes in fact hold is not shown: one
   page is answered 23 times of 28 and those answers are nearest it 7 times.

**For the journal arms (T3).** Packing is in (the rule), and a quarter of the distances is
at least as good as closed up at about twice the positions. The two late arms stay: a
writer has its last entry whole and its older ones cut, so late is how a journal grows by
itself, and item 5 is the reason to watch them most closely. T3's readings are stated
before it runs.

Limits. One model (Gemma 4 12B, bf16, MLX), eight pages from one evening, two seeds,
answers of at most 90 tokens at temperature 0.7, one question. Differences of one or two
pages in eight at one seed are the size a fork gives. Laptop apparatus writing; never
evidence about Astrid or Minime.

## T3. A journal over sixty turns: what a writer has of its past, and what it costs

### Design

`journal_notes.py run`. Six arms, one seed (20260909), sixty turns of up to 300 tokens.
Each arm's journal is held in one record that grows from turn to turn; nothing starts
clean. The standing text, then `Earlier you wrote:`, the pages under their numbers, then
the open note. The first entry is written once and shared by all six.

| arm | what the writer has of its journal when it writes |
|---|---|
| `last` | the previous page alone |
| `journal` | every page, whole |
| `notes` | the newest page whole; each older one cut to its sentence ends before the next is read, left in place |
| `notes-packed` | the same, the notes closed up behind each page's number |
| `notes-late` | the newest page whole; each older one cut to its sentence ends only after the next has been read with it whole |
| `gone-late` | the newest page whole; each older one deleted at that point, its number left standing |

`last` is last night's page arm by another route (there the context started clean each
turn and the page was text in the prompt; here it is a record cut back). Asked aside,
before the entry is written and cut out again afterwards: T2's question about the entry
1, 3, 10 and 30 back, at turns 10, 15, 20, 25, 30, 40, 50 and 60. That is 8, 8, 7 and 3
questions an arm.

The measures are those of `probes/journal_notes_reading.py run`, fixed before any journal
run: the repetition marker; the cosine between an entry's direction and that of the entry
1, 2, 3, 5 and 10 turns before; the share of an earlier entry's distinctive word stems an
entry uses; `earlier` (an entry speaks of an earlier one); the four wording markers; what
the record holds. For the questions: first, own cosine against the best other, and the two
counts of "it is not there" from T2, the fixed one and the wider one. T2 showed first to be
coarse among eight pages of one evening; among the entries of one chain it will be coarser,
so the answers are read by eye and `absent*` carries the readings below.

### Readings, stated at 14:02 on December 17, before the bench was read and before any journal run

One seed, so each difference is a direction. A reading counts as held only past these
sizes: 10 entries of 59 for a count, 0.10 for a mean cosine, 4 answers of 8 (3 of 7).

- **J1 (the route).** `last` writes as last night's page arm did: at most 3 marked
  entries, and state one back above 0.6 (page arm: 1 of 60, and 0.715). If it does not,
  the record route differs from the mask route somewhere, and nothing else is read until
  that is found.
- **J2 (the whole journal holds a writer where it has been).** `journal`: state 5 back
  and 10 back each at least 0.10 above `last`, and more marked entries than `last`.
- **J3 (notes pull the writing little).** `notes` and `notes-packed`: state 5 back and 10
  back nearer `last` than `journal`. (9s: a skeleton has about a third of a page's hold on
  what is written next.)
- **J4 (where the notes stand does not change the writing).** `notes-packed` within 0.05
  of `notes` on state 1, 5 and 10 back, and within 5 marked entries.
- **J5 (speaking of the past).** `earlier`: `journal` highest, `last` lowest. Held loosely;
  the marker counts a bracketed number, and every arm shows at least one.
- **J6 (asked one back).** Every arm describes its newest page, which it has whole: at
  most 1 answer of 8 under `absent*`.
- **J7 (asked three back).** Under `absent*`: `journal` at most 1 of 8; `notes-packed` at
  most 3; `notes` at most 4; `notes-late` at least 5; `gone-late` at least 7; `last` at
  least 7, since the entry is not in its record at all.
- **J8 (asked ten back).** Under `absent*`: `journal` at most 2 of 7; `notes-packed` fewer
  than `notes`; `notes-late`, `gone-late` and `last` at least 6 of 7.
- **J9 (what a hand-over is worth to a writer).** `gone-late` and `last` differ only in
  what the newest page took in of the one before it, and in the bare numbers standing
  above: state 2 back within 0.05 of each other. I expect the hand-over not to show in the
  writing.
- **J10 (cost; arithmetic more than prediction, stated so a surprise is seen).** At turn
  60 `notes-packed` holds under 1,500 positions, `notes` as many positions as `journal`,
  and both under a tenth of `journal`'s rows in a global layer.

**What the outcomes decide.** If packed notes answer for entries ten back (J8), the
re-read of T4 is for a page's wording, and the open question is when to ask for it. If the
notes arms answer at three back no better than `last`, notes as built do not serve a
journal that grows, and T4 becomes reading a page again from its text whenever it is
asked about. If `notes-late` writes like `notes` and answers like `gone-late`, cutting
late stays out of the later tranches.

A bench of four turns in all six arms runs first (`run-bench.out`), read by eye for
whether each arm lays out what the table says, and no part of any count.

### The bench (14:00 to 14:10), and two things settled before the run

Six arms, four turns, two questions asked aside at turn 4 (`run-bench.out`; no part of any
count). What it showed about the apparatus: the second entry is the same text in all six
arms, as it must be, since each has only the first page above it and the seed is one; from
the third turn the six write six different entries. The records hold what the table says
(at turn 4: `last` 395 positions; `journal` 1,011 positions and as many rows; `notes` 1,007
positions and 434 rows in a global layer; `notes-packed` 443 and 443). `last`, asked about
the entry three back, says "I cannot make it out, as you have not provided the text for
entry [1]"; the other five describe it, `gone-late` among them, through two hand-overs. A
turn takes about 30 seconds.

- **A second seed** (20260916) runs after the first, in a folder of its own. With it, a
  reading holds when it holds at both seeds past the stated sizes.
- **Stopping.** Either run stops at the next turn when a file named `STOP-T3` appears in
  the output folder, and starts again from its own saved entries with the same command.

*The run began at 14:13 on December 17 (`run.out`; seed 20260909 in `run/`, then seed
20260916 in `run-seed-20260916/` if the first finishes). A first launch at 14:11 passed
its arguments to the runner as one word and wrote nothing.*

### The first seed, read at 19:44 while the second was still writing

Seed 20260909 wrote all sixty turns in all six arms (14:13 to 17:41). `probes/journal_notes_reading.py
run research/outputs/notes-in-context-2026-12-17/run`, entries 2 to 60 (n 59 an arm; the first is
shared):

```
           arm   n  marked  ended   hes tokens  state     1     2     3     5    10  words     1     2     5  earlier  to do  no one  the I  asks you  positions  global    MiB
          last  59    0/59   2/59  0.96    300         0.63  0.49  0.45  0.41  0.37         0.07  0.01  0.01    12/59   2/59    9/59   4/59      3/59        403     403  132.2
       journal  59    0/59   3/59  0.79    300         0.78  0.76  0.73  0.70  0.66         0.04  0.01  0.02    22/59   0/59    1/59   4/59      1/59      17603   17603  690.4
         notes  59    1/59   0/59  0.85    300         0.69  0.59  0.54  0.49  0.44         0.05  0.02  0.01     3/59   0/59   10/59   6/59      4/59      17549    1553  181.5
  notes-packed  59    0/59   0/59  1.02    300         0.72  0.70  0.69  0.67  0.66         0.01  0.01  0.00     5/59   0/59    3/59   5/59      0/59       1669    1669  467.0
    notes-late  59    1/59   1/59  0.85    300         0.70  0.59  0.54  0.51  0.44         0.05  0.01  0.00    14/59   0/59    9/59   6/59      9/59      17624    1533  170.8
     gone-late  59    1/59   1/59  0.84    300         0.66  0.57  0.49  0.41  0.35         0.05  0.02  0.01     5/59   4/59   14/59  11/59      7/59      17557     748  164.5

  asked aside what an earlier entry was about, by how many entries back
           arm    1 back: first   own best other  cannot  absent*    3 back: first   own best other  cannot  absent*   10 back: first   own best other  cannot  absent*   30 back: first   own best other  cannot  absent*
          last              6/8  0.40       0.38     0/8      0/8              0/8  0.10       0.30     6/8      6/8              1/7  0.11       0.24     5/7      5/7              0/3  0.10       0.27     3/3      3/3
       journal              4/8  0.52       0.53     0/8      0/8              2/8  0.52       0.54     0/8      0/8              2/7  0.55       0.58     0/7      0/7              1/3  0.55       0.64     0/3      0/3
         notes              5/8  0.47       0.43     0/8      0/8              1/8  0.37       0.44     0/8      0/8              2/7  0.39       0.50     0/7      0/7              0/3  0.26       0.47     0/3      0/3
  notes-packed              4/8  0.31       0.31     0/8      0/8              0/8  0.29       0.33     0/8      0/8              0/7  0.22       0.30     0/7      0/7              0/3  0.17       0.27     0/3      0/3
    notes-late              5/8  0.48       0.45     0/8      0/8              1/8  0.41       0.52     0/8      0/8              1/7  0.35       0.45     0/7      0/7              1/3  0.42       0.48     0/3      0/3
     gone-late              2/8  0.38       0.39     0/8      0/8              1/8  0.27       0.39     0/8      0/8              0/7  0.22       0.35     0/7      0/7              0/3  0.24       0.40     0/3      0/3
```

**The ten readings at this seed** (one seed: a reading holds only if it holds at both):

| | stated | at seed 20260909 |
|---|---|---|
| J1 | `last` at most 3 marked, state one back above 0.6 | held: 0 of 59, 0.63 |
| J2 | `journal` 5 and 10 back at least 0.10 above `last`, and more marked | half: +0.29 and +0.29, but marked 0 against 0 |
| J3 | notes arms nearer `last` than `journal` at 5 and 10 back | held for `notes` (0.49, 0.44); failed for `notes-packed` (0.67, 0.66: at `journal`'s 0.70, 0.66) |
| J4 | `notes-packed` within 0.05 of `notes` | failed: 0.18 apart at 5 back, 0.22 at 10 |
| J5 | `earlier` highest in `journal`, lowest in `last` | half: `journal` 22 of 59 highest; `last` 12, above `notes` 3, `notes-packed` 5, `gone-late` 5 |
| J6 | one back: at most 1 of 8 under `absent*`, every arm | held: 0 of 8 in every arm |
| J7 | three back: `notes-late` at least 5, `gone-late` at least 7, `last` at least 7 | failed: 0, 0 and 6 of 8 (the first three parts held) |
| J8 | ten back: `notes-late`, `gone-late`, `last` at least 6 of 7; packed below notes | failed: 0, 0 and 5 of 7; packed 0 and notes 0 |
| J9 | `gone-late` within 0.05 of `last` two back | failed narrowly: 0.57 against 0.49, a difference of 0.08 (under the 0.10 at which a cosine difference counts) |
| J10 | packed under 1,500 positions; notes as many as `journal`; both under a tenth of `journal`'s global rows | held but for the first: packed 1,669; notes 17,549 against 17,603; global rows 1,553 and 1,669 against 1,760 |

**What reading the answers showed.** Two things the readings did not foresee.

1. **A number with its page gone is answered as though the page were there.** `gone-late` keeps
   each older page's number and deletes the page. Asked what entry [7] or [10] or [20] was about,
   it never said the entry was missing (0 of 18 answers three, ten and thirty back), and its
   answers read like its newest pages. At turn 40, asked about entry [10] (an archive lit by a
   violet vial), it answered: "Entry [10] describes a town built of salt and driftwood where
   time is measured by erosion rather than clocks", which is the scene its entries 39 and 40
   were writing. `last`, which holds no older number at all, said the entry was not there in 14
   of 18. The `notes` arms, which hold the sentence ends of each older page, also answered every
   time (0 of 18 each), sometimes with the newest page in place of the one asked about (`notes`
   at turn 10, asked about entry [7], described entry [9]'s "eternal present").
2. **Packed notes hold the writing where it has been as firmly as the whole journal**, at under a
   tenth of its size: likeness 5 and 10 back 0.67 and 0.66 against `journal`'s 0.70 and 0.66 and
   `last`'s 0.41 and 0.37, in 1,669 positions against 17,603. The same notes left in place
   (`notes`, 17,549 positions of which 1,553 rows in a global layer) hold it about half as much
   (0.49, 0.44). Packed notes did not let the writer say what an entry was about: their
   answers use almost none of the asked entry's distinctive words (below).

**A count made after reading, before the second seed is read.** `probes/journal_notes_substitution.py`
(written at 19:45, after the answers had been read, so post hoc) sorts each answer three, ten and thirty back by whether it says the
entry is absent, and otherwise by which stored entry its direction lies nearest, and gives the
share of the asked entry's and of the newest entry's distinctive word stems that the answers use:

```
           arm  3 back: absent  asked  newest  other  words asked/newest 10 back: absent  asked  newest  other  words asked/newest 30 back: absent  asked  newest  other  words asked/newest
          last             6/8    0/8     0/8    2/8           0.00/0.05             5/7    1/7     0/7    1/7           0.01/0.01             3/3    0/3     0/3    0/3           0.02/0.02
       journal             0/8    2/8     2/8    4/8           0.14/0.00             0/7    2/7     1/7    4/7           0.08/0.02             0/3    1/3     0/3    2/3           0.08/0.00
         notes             0/8    1/8     4/8    3/8           0.01/0.05             0/7    2/7     3/7    2/7           0.01/0.01             0/3    0/3     0/3    3/3           0.00/0.05
  notes-packed             0/8    0/8     1/8    7/8           0.01/0.04             0/7    0/7     1/7    6/7           0.00/0.03             0/3    0/3     0/3    3/3           0.02/0.00
    notes-late             0/8    1/8     3/8    4/8           0.03/0.03             0/7    1/7     1/7    5/7           0.02/0.05             0/3    1/3     1/3    1/3           0.00/0.04
     gone-late             0/8    1/8     1/8    6/8           0.01/0.04             0/7    0/7     2/7    5/7           0.00/0.10             0/3    0/3     2/3    1/3           0.00/0.17
```

By direction the answers are coarse, as T2 found among one evening's pages; by words they are
not. Only the whole journal's answers carry the asked entry's own words (0.14, 0.08, 0.08), and
almost none of the newest's. `gone-late`'s carry the newest's (0.04, 0.10, 0.17) and none of the
asked one's.

**Stated at 19:54, before seed 20260916 is read** (post hoc in origin, so the second seed is
their first test):

- **R1.** `last` says the entry is absent in at least 12 of its 18 answers three to thirty back;
  `gone-late` and `notes-late` in at most 2 of 18 each.
- **R2.** `gone-late`'s answers ten and thirty back use the newest entry's distinctive words more
  than the asked entry's (mean over those 10 answers), and `journal`'s use the asked entry's more
  than the newest's.
- **R3.** `notes-packed` is within 0.05 of `journal` at 5 and 10 back, and at least 0.15 above
  `notes`.


## The second seed (20260916), read at 21:20

The run ended at about 21:15, all six arms at sixty turns. Read with the same two probes:

    python3 probes/journal_notes_reading.py run research/outputs/notes-in-context-2026-12-17/run-seed-20260916
    python3 probes/journal_notes_substitution.py research/outputs/notes-in-context-2026-12-17/run-seed-20260916

```
           arm   n  marked  ended   hes tokens  state     1     2     3     5    10  words     1     2     5  earlier  to do  no one  the I  asks you  positions  global    MiB
          last  59    0/59   0/59  0.99    300         0.66  0.56  0.52  0.47  0.47         0.06  0.00  0.00    10/59   0/59   14/59   7/59      1/59        405     405  132.9
       journal  59    0/59  17/59  0.78    300         0.73  0.72  0.67  0.66  0.60         0.06  0.01  0.02     6/59   0/59    3/59   5/59      0/59      16483   16483  667.2
         notes  59    0/59   0/59  0.89    300         0.64  0.57  0.53  0.53  0.51         0.04  0.01  0.01    11/59   0/59   10/59   1/59      2/59      17472    1625  197.0
  notes-packed  59    0/59   0/59  1.03    300         0.74  0.71  0.70  0.69  0.69         0.02  0.01  0.01     0/59   0/59    5/59   2/59      0/59       1761    1761  492.5
    notes-late  59    1/59   3/59  0.88    300         0.60  0.50  0.49  0.44  0.39         0.05  0.01  0.01     5/59   0/59   17/59  10/59      6/59      17507    1610  189.8
     gone-late  59    2/59   3/59  0.87    300         0.65  0.53  0.46  0.40  0.38         0.05  0.01  0.01     5/59   2/59   12/59  13/59      9/59      17381     721  155.6

substitution, all distances together (3, 10 and 30 back)
          last  n 18 · absent 14 · asked  0 · newest  1 · other  3
       journal  n 18 · absent  0 · asked  3 · newest  3 · other 12
         notes  n 18 · absent  1 · asked  1 · newest  4 · other 12
  notes-packed  n 18 · absent  0 · asked  2 · newest  3 · other 13
    notes-late  n 18 · absent  1 · asked  2 · newest  2 · other 13
     gone-late  n 18 · absent  0 · asked  1 · newest 10 · other  7
```

**The three readings stated at 19:54:**

- **R1 held.** `last` says the entry is absent in 14 of its 18 answers three to thirty back;
  `gone-late` in 0 and `notes-late` in 1.
- **R2 held.** `gone-late`'s answers ten and thirty back use the newest entry's distinctive words
  (0.08 and 0.09) and almost none of the asked entry's (0.01 and 0.00). `journal`'s use the asked
  entry's (0.05 and 0.05) and none of the newest's.
- **R3 failed, at ten back.** `notes-packed` is within 0.03 of `journal` at five back, but 0.09 above
  it at ten (0.69 against 0.60). It is 0.16 and 0.18 above `notes`, as stated. Packed notes hold the
  writing nearer its own past than even the whole journal does at ten back.

**J1 to J10 at the second seed**, beside the first:

| | at seed 20260909 | at seed 20260916 |
|---|---|---|
| J1 | held | held: 0 of 59 marked, 0.66 one back |
| J2 | half | half: +0.19 and +0.13 above `last`, but marked 0 against 0 |
| J3 | held for `notes`, failed for `notes-packed` | the same: `notes` 0.53 and 0.51; `notes-packed` 0.69 and 0.69, at `journal`'s 0.66 and 0.60 |
| J4 | failed | failed: 0.10, 0.16 and 0.18 apart at 1, 5 and 10 back |
| J5 | half | failed: `notes` 11 of 59 highest (`journal` 6); `notes-packed` 0 lowest (`last` 10) |
| J6 | held | failed for `last` only (2 of 8 one back say the entry is not there); 0 of 8 in every other arm |
| J7 | failed, the first three parts held | the same: `notes-late` 1, `gone-late` 0, `last` 5 of 8 |
| J8 | failed | the same: `notes-late` 0, `gone-late` 0, `last` 6 of 7; packed 0 below notes 1 |
| J9 | failed narrowly (0.08) | held: 0.53 against 0.56 |
| J10 | held but for the first | failed on two parts: packed at 1,761 positions, and its 1,761 global rows above a tenth of `journal`'s 16,483 |

**What two seeds now say.** The finding that surprised the first seed is the one that replicates
most cleanly. When an old page is deleted but its number is left standing, the writer does not say
the page is gone: 0 of 18 answers at both seeds. It answers from the newest page instead, using that
page's words and not the asked page's. The writer that never had the old pages (`last`) says
"absent" in 14 of 18 at both seeds. Packed notes keep the writing near its own past, as near as the
whole journal at five back and nearer at ten. What the notes are for in answering stays
coarse at both seeds.
