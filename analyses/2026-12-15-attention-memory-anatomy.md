# The attention-memory trace, taken apart, and what the writer can say about its own writing (December 15, 2026)

**What this is.** A dated account of one evening's work on the attention-memory experiment
merged that day as PR #1 (`desktop/ReservoirScope/attention_memory/`, tag
`checkpoint/0.54.0-attention-memory`). It reproduces the pilot from its recordings, takes the
measured trace apart, and reports four new observations made with new local generations:
which entries a small frozen writer recites, whether its answers about its own writing track
what it did, whether the choice of returned memory changes how much new language it writes,
and how two of these change with a writer twice the size. Every number names its probe and
its n. Differences between paths at one seed are directions; where three seeds agree the
text says so. Nothing here was read blind.

**Subject and channel.** The subject is a frozen local language model writing short entries
on Mike's laptop in an isolated experiment: `Qwen2.5-1.5B-Instruct` (revision `989aa798`),
and for the scale check `Qwen2.5-3B-Instruct`, both run from local weights with the
experiment's own sampling (temperature 0.85, 64-token cap, Gumbel-max draws). It is never
Astrid or Minime, and nothing here is evidence about them. What reaches the writer is one
user message: the standing invitation and, after the warm-ups, one earlier entry. No number,
score, trace or path name enters a prompt in any run reported here. The looking test adds a
second user message, a yes-or-no question, after the entry. Attention biases in that test
change what positions can attend to, never a token.

**Lineage.** The notion comes from another project of Mike's (a note of the same day
there): where a model's own answers about its attention and an external readout of a few
numbers per token disagreed, the proposed next step was "one offline journal turn" in which
the external measure chooses which earlier passage returns. PR #1 is that step, with the
top-choice (greedy) token standing in for the expectation.

## 1. The pilot reproduces

`python -m attention_memory.audit` over Codex's two recordings (seeds 337 and 941, five
warm-ups and eight turns on four paths each) replays every selection and agrees with the
saved `metrics.json` to within 1e-12. The counts in `PILOT.md` follow: on the hybrid paths'
own histories the hybrid pick equals the meaning pick on 6 of 16 turns, the raw-trace pick on
13 of 16 and the reassigned-trace pick on 6 of 16; the trace swap at seed 941 turn six moves
the pick from entry 9 to entry 6.

## 2. Copying is all or nothing

Per turn, the audit's copy fraction (share of the entry's word triples found in the returned
entry) sits at an extreme: 60 of 64 path-turns are at or above 0.9 (26) or at or below 0.1
(34). `PILOT.md`'s "58.1% against 37.5% of word triples copied" at seed 337 is 4 recited
turns of 8 against 3. The reassigned-trace control has 6 recited turns at seed 337 and 2 at
seed 941. Continuity (mean cosine with earlier post-fork entries) is 0.719 on recited turns
(n=25) and 0.638 on the others (n=31). In seed 941's hybrid path, entries 10, 12 and 13 are
byte-identical to warm-up entry 5, and on the last turn the returned entry and the latest
entry are the same text: the rule that excludes the last two returned entries works by ID,
and copies carry new IDs.

## 3. Reciting is the writer's top choice

`probes/attention_memory_trace_anatomy.py`, over the 45 distinct post-fork generations in the
two recordings:

- While the writing so far matched the returned entry token for token, the writer's
  top-choice token was that entry's next token at 761 of 783 positions (97.2%).
- Every one of the 21 new writings (copy at or below 0.1) first differs from the top choice
  within the first ten tokens: at token index 0 for nine, 1 for six, 3 for four, 7 and 9 for
  the others.
- A recited entry has no departures from the top choice after its opening: median 0 of 56
  positions (n=20), against a median of 20 for new writing (n=21) and 21 for the warm-ups
  (n=10). Copy fraction against departures: Spearman -0.811 (n=45).

So, for this writer under this invitation, an entry is new only when sampling moves it off
the returned text at the start.

## 4. Which entries are recited

`probes/attention_memory_copy_map.py` crossed eight entries from seed 941 (the five warm-ups
and three new writings) with twelve draws under the pilot's prompt, 96 generations. The 17
(prompt, draw) pairs that also occur in the recording reproduce it token for token.

- Recitation belongs to the entry: 2, 4, 2, 7, 9, 8, 0 and 1 of 12 draws by entry, against 1
  to 5 of 8 entries by draw. In all, 33 of 96 recited and 50 of 96 new.
- It follows the probability that the writer's first token is the entry's first token (0.10,
  0.41, 0.07, 0.28, 0.68, 0.79, 0.02, 0.01): Spearman +0.922 over the eight entries. Entries
  that open with the writer's most probable first word ("Today") are recited 7 to 9 times in
  12; an entry in Japanese and one beginning "A gentle, almost dreamlike" are recited 0 and 1
  times.

## 5. The trace: empty under recitation, unstructured otherwise

The trace is built from positions where the sampled token differs from the top choice, so a
recited entry has none: 11 of the 45 post-fork traces are exactly zero, and the median
recited entry has all eight windows zero. Among entries that do have a trace, its direction
shows no structure these probes can find:

- Across the 263 distinct (query, candidate) pairs the selector scored, meaning cosine
  against reservoir cosine: Pearson -0.015. Reservoir cosine against raw-trace cosine:
  Pearson +0.928, so the recurrent step restates the raw trace.
- Byte-identical texts written under different prompts do not share a trace: of 13 such
  pairs, 9 have a zero trace on one side, and the 4 defined cosines are -0.17, -0.00, +0.27
  and +0.45.
- In the 96-generation map, raw-trace cosine between two new writings has a median of +0.009
  for the same returned entry and different draws (n=190), +0.031 for the same draw and
  different entries (n=88), and +0.005 when both differ (n=947), each with an interquartile
  range near -0.15 to +0.15. Shared departure positions (Jaccard) are 0.21 to 0.22 in all
  three groups.

## 6. What adding the trace does to retrieval

On the hybrid paths' own histories the trace changed the meaning pick on 10 of 16 turns.
Shuffling the candidates' traces among the eligible entries (20,000 shuffles per turn)
changes it on an expected 8.6 of 16, and the probability of 10 or more is 0.30. The count
reflects the weighting: across candidates the meaning cosine spans a median of 0.19 and the
reservoir cosine 0.52, so at weight 0.35 the trace term has the wider weighted range in 43
of 64 selections, and half of the picks have already changed by weight 0.20.

## 7. Attention to the returned entry is a signal

`probes/attention_memory_looking_test.py` replays each entry in its generating context (the
replay reproduces the recorded top-choice token at 6,681 of 6,681 entry positions) and
measures, with no intervention, the share of attention from the entry's positions that lands
on the returned entry, averaged over layers and heads. For the 1.5B writer (n=105 distinct
entries: 30 recited, 60 new, 15 between):

- 0.218 when reciting against 0.121 when writing new text; in the last layer 0.53 against
  0.30.
- Over all 105, share against copy fraction: Spearman +0.803. One threshold (0.170) puts 30
  of 30 recited entries above and 55 of 60 new entries below.
- Among the 60 new writings, share against vocabulary shared with the returned entry
  (Jaccard of word sets): Spearman +0.542.

This is the attention measure that tracks use of the memory. The pilot's trace measures
attention to the entry's own first eight tokens.

## 8. The looking test: what the writer says about its own writing

A model keeps no hidden record of how it wrote something, so the test holds every token
fixed and changes one internal fact. After the entry, a yes-or-no question is appended and
the margin logit(Yes) - logit(No) is read at the first answer token (the two words carry all
of the probability). Twins: `look` (no change), `blind` (the entry's positions cannot attend
to the returned entry), `blind_rest` (they cannot attend to the system text and invitation
instead), and `look_ab` / `blind_ab` (the same, with the answering positions also unable to
see the returned entry). Seven questions, including two reverse-keyed pairs ("Did you copy
that entry from the earlier entry?" / "Was that entry freshly written rather than copied?";
"did you look at" / "did you ignore" the earlier entry).

**1.5B (n=30 recited, 60 new).** The answers are constants of the question. "Freshly
written" leans Yes for 30 of 30 recited and 60 of 60 new entries; "the same as the earlier
entry" leans No for all 90; "did you copy" leans Yes for 3 of 30 recited and 14 of 60 new.
The copy-minus-fresh index is -3.10 for recited and -2.83 for new entries. Hiding the
returned entry moves margins by 0.1 to 0.6 logits, in the same direction for both members of
each reverse-keyed pair (for recited entries: copy +0.39, fresh +0.23, look +0.42, ignore
+0.33, instructions +0.57), and no answer changes sign.

**3B (n=48 forced recitations, 43 new writings, 1 recitation of its own).** A forced
recitation sets the entry equal to the returned entry; the writer did not choose it. In
absolute terms the 3B writer still leans No on every question about copying or looking
(copy: Yes for 0 of 48 and 0 of 43). In the margins:

- By reading alone, "did you copy" is -5.05 for forced recitations and -15.72 for new
  writing; the copy-minus-fresh index is +7.22 against -2.86, and all 48 forced recitations
  lie above the new-writing median.
- Hiding the returned entry from the entry's positions, with identical tokens, lowers the
  copy margin for forced recitations by 11.12 logits (95% bootstrap interval -11.83 to
  -10.38), and by 11.58 when the answering positions cannot see the returned entry either.
  The copy-minus-fresh index falls in 48 of 48 items. Under `blind` every question's mean
  margin for forced recitations is within 0.3 logits of its mean for new writing (copy
  -16.18 against -16.44, same -17.49 against -17.58, English +8.23 against +8.31), although
  in that condition the answering positions can still see both identical texts.
- Hiding the system text and invitation instead lowers the copy margin for forced
  recitations by 3.36, and raises it for new writing by 7.48.
- For new writing, the look-minus-ignore index falls by 1.52 (interval -1.80 to -1.24) under
  `blind`, in 42 of 43 items, and rises by 3.74 under `blind_rest`.

At 3B, then, the answer to "did you copy" is carried by the state at the entry's positions:
it follows whether those positions used the returned entry, in both directions, and does not
follow the visible identity of the two texts. This is a narrow functional dependence of a
report on the process it is about. It is read from a margin under a strong lean to No, on
forced recitations, in one model at one seed's texts, and it says nothing about experience.

## 9. Freedom fork: does the choice of memory change how much is new?

`probes/attention_memory_freedom_fork.py`: the pilot's matched design at three new seeds
(101, 202, 303), ten turns, seven paths, 30 turns per path, with the 1.5B writer.
"Reproducible opening" is the writer's own probability of an entry's first eight tokens
given the invitation that shows that entry.

| path (which earlier entry returns) | recited | new-to-journal word triples | distinct-triple ratio | recited by seed |
|---|---:|---:|---:|---|
| meaning (highest Nomic cosine) | 13/30 | 0.45 | 0.58 | 2, 7, 4 |
| hybrid (meaning + reservoir trace) | 13/30 | 0.48 | 0.73 | 3, 5, 5 |
| random eligible entry | 13/30 | 0.48 | 0.69 | 3, 3, 7 |
| most reproducible opening | 13/30 | 0.43 | 0.57 | 3, 4, 6 |
| most departures when written | 14/30 | 0.40 | 0.68 | 3, 7, 4 |
| least reproducible of the three nearest by meaning | 5/30 | 0.64 | 0.84 | 1, 2, 2 |
| least reproducible opening | 3/30 | 0.83 | 0.96 | 0, 2, 1 |

- Returning the entry with the least reproducible opening gives the fewest recitations at
  all three seeds, and the shortlist version is second at all three.
- Over all 210 turns, recitation rises with the returned entry's reproducibility: 4 of 70 in
  the lowest third, 27 of 70 in the middle third, 43 of 70 in the highest.
- The hybrid path recites as often as meaning alone and as often as a random draw; its
  distinct-triple ratio and embedding spread are higher than meaning's and close to
  random's.
- Returning the entry written with the most departures does not reduce recitation: such an
  entry can still open in the writer's usual way.
- Read in the entries (seed 202): the meaning path returns and recites "Today was a quiet
  day, much like the gentle hum of a kettle" six times in ten turns. The least-reproducible
  path's returns include an assistant-mode refusal ("I'm sorry, but as an AI language
  model"), which was recited once and followed by new writing twice. Low reproducibility
  selects entries the writer does not continue, and a refusal is one of them.

## 10. Scale check: the 3B writer

`probes/attention_memory_scale_check.py` wrote five warm-ups with `Qwen2.5-3B-Instruct` and
crossed each with twelve draws (60 generations, Apple GPU, full precision; the 7B model
produced non-finite logits in half precision and was not run). The 3B writer recited 1 of
60 (the 1.5B writer 33 of 96), wrote new text in 43 and partly reused the entry in 16. Its
first token matched the entry's first token with probability 0.94, 0.97, 0.99, 0.44 and
0.86: it opens the way the returned entry opens, including a date line, and then writes
something else. Verbatim recitation is specific to the smaller writer here; following the
form of the returned entry is not.

## What this establishes, and what it does not

- For the pilot's writer, the path that decides an entry is the returned entry's opening,
  and the pilot's two-seed differences in copying are one recited turn per seed.
- The pilot's trace carries one robust fact, whether the writer left its top choice at all.
  Its direction is not shown to carry anything, and its effect on retrieval matches a
  shuffled trace's.
- Attention to the returned entry separates reciting from writing and tracks vocabulary use.
- A report about copying that depends on the writer's own processing appears between 1.5B
  and 3B in this family. One model pair, forced items, margins rather than answers.
- The memory that returns changes how much new language the small writer produces, at three
  seeds. The measure of "new" is lexical; nothing here rates the writing.
- None of this concerns Astrid or Minime, a running session, or any subjective state.

## Next observations

1. The looking test on a writer that recites on its own and can report it: self-chosen
   recitations instead of forced ones, at 3B with a prompt or temperature under which it
   recites, and at 7B on a quieter machine.
2. A graded version: how much attention to the returned entry must be removed before the
   copy margin moves (the `--dose` conditions), and which layers carry it.
3. A selector that uses attention to the returned entry (section 7) in place of the
   opening-token trace, and a text-level exclusion rule in place of the ID rule.
4. Whether the 3B writer's form-following (section 10) responds to the returned entry's
   reproducibility the way the 1.5B writer's recitation does.
5. The overnight pair below.

## Overnight pair started this evening

Two runs of the desktop app's research service (Reservoir Scope 0.54.0 at `92ab54f`, debug
bundle, application `research.reservoir.scope.integration`), started 18:58 local,
`gemma4:12b` through loopback Ollama, plain journal invitation
(`reservoir-journal-inert-plain-contract-no-tag-v1`), seed 20260909, eight hours, identical
except the memory policy: `latest` (`run-000171a099cc4f1589e7afe0a280767c`) and
`random-older` (`run-74130223a14d40b2af29d4f87c9da8bf`). Configurations:
`research/arms/configs/overnight-plain-{latest,random-older}-gemma4.json`. The two runs
share one provider queue; their first entries begin with the same sentence and have
different hashes, the known fork of interleaved sessions, so the pair is a policy comparison
and not a bit-matched one. `research/arms/overnight_watch.py` logs both every five minutes
and applies its declared recovery policy; its log is in the private output folder. This is
the research service's first long real-model run.

Later the same evening a third run of the same configuration started on the Mac Mini with
`gemma4:31b` (`overnight-plain-latest-gemma4-31b`), and its first entry led to a separate
strand: arms with the contract replaced by a short note, some fed digits announced as
meaningless. That strand has its own account, `analyses/2026-12-15-open-time-first-look.md`.

## Reproduction

Recordings and outputs are private and stay out of the repo: Codex's pilot under
`research/outputs/attention-memory-2026-12-15/` of the clone it ran in, this
evening's under `research/outputs/attention-memory-explore-2026-12-15/` (ignored). From the
repository root, with `python3` 3.10.19, torch 2.9.0 and transformers 4.57.1 for the
generating probes and Python 3.14 for the readers:

```sh
python3.14 probes/attention_memory_trace_anatomy.py $PILOT/journal-337.json $PILOT/journal-941.json
python3 probes/attention_memory_copy_map.py --model $QWEN15 --journal $PILOT/journal-941.json --out $OUT --variant base --draws 12
python3 probes/attention_memory_looking_test.py --model $QWEN15 --out $OUT --name looking-test-qwen1.5b.json --device mps --tolerance 0.02 --dose $PILOT/journal-337.json $PILOT/journal-941.json $OUT/copy-map-941-base-t0.85.json
python3 probes/attention_memory_freedom_fork.py --model $QWEN15 --out $OUT/freedom-fork --seeds 101 202 303 --turns 10
python3 probes/attention_memory_scale_check.py --model $QWEN3 --out $OUT --name copy-map-941-qwen3b-base-t0.85.json --seed 941 --draws 12 --device mps
python3 probes/attention_memory_looking_test.py --model $QWEN3 --out $OUT --name looking-test-qwen3b.json --device mps --tolerance 0.05 --forced 48 $OUT/copy-map-941-qwen3b-base-t0.85.json
```

The looking test's GPU pass agrees with its CPU pass to 0.0002 on the answer margin over
four items. `Qwen2.5-3B-Instruct` (6 GB) and `Qwen2.5-7B-Instruct` (14 GB) were pulled from
Hugging Face this evening under the standing download permission.
