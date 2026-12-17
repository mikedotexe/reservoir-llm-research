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
