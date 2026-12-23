# When does a page open another one?

22 December 2026 · [Continuity that develops](../research/QUESTIONS.md#rq-03) · Reservoir Scope Studio

**A completed reply can set up a later call without a second invitation.** In an isolated experiment with Gemma 4 31B, four more replies followed the opening. Page weights changed none of the 1,319 eligible draws compared with ordinary Learned memory. The evidence for this design is much stronger for timing than for writing.

This is a feasibility study. The timing experiment uses records from one prior conversation. The generation experiment has two Qwen seeds and one Gemma seed. Reading was exploratory with labels visible. No prose was graded, no claims about subjective experience follow, and no live conversation was used as a test endpoint.

## What reaches the writer

[Reservoir-led](../desktop/ReservoirScope/STUDIO.md#try-reservoir-led) sits alongside **Learned memory**. Both start with the Open page invitation. The framing gives the writer a page and explicitly removes the expectation to address anyone or offer help. That choice can itself elicit writing about the interaction. The model receives no description of the experiment, threshold, elapsed time, retrieval choice, new question or automatically inserted excerpt.

On a fresh reply the invitation and latest reply remain in the ordinary token window. Studio handles notes, continuations and the hard limit as described in the guide. Accepted writer tokens alone can enter the learned targets. A human note can still influence later writing indirectly. Both modes use the same temporary learned readout. Neither updates the base model. The new preset changes two things.

1. **When to call.** The opening, an explicit note and a continuation after a token cap reach the model directly. Otherwise the host allows up to 32 controller ticks per opportunity, with state carried across windows. A crossing starts one call. A quiet window consumes an opportunity with zero prefill and zero generation. A first-draw stop is a separate outcome. Neither adds a journal entry. There is no timer that forces the next call. The dynamics run only during requests.
2. **How much each older page contributes.** At a crossing we average the sustained activity, compare it with each eligible older pattern by cosine similarity, and weight the learned targets. Multiple scores are centered before applying the bounded factor `1 + 0.75 tanh(4 score)`. A single eligible page can change strength, with no choice among pages. Token-level queries still use the current pre-draw state. Studio compares the same sample with ordinary unweighted targets while holding its existing H6 pathway fixed. A missing or inconsistent replay stays unreported.

## Where the dynamics come from

The collaborator’s ejection study at `5b40fbd0` motivated a [smaller controller](../desktop/ReservoirScope/layer_writer/prime_mover.py). It does not reproduce the earlier oscillator rings. We kept the distinction between an association, a fading drive and a slower adaptation. There is no external stimulation sequence in the preset.

Each complete page supplies a pattern to 96 units with six sectors each. The controller projects up to 256 sampled content IDs with a fixed per-token random basis, weights counts by their square roots and centers within each unit. The controller loses order within a page. It inherits the writer's content mask, which favors English alphabetic pieces of four or more letters. It cannot directly identify an unfinished question. This is a separate mechanism from the predecessor states used for the learned read.

For each unit, the feedback matrix keeps 65% of the previous matrix and adds the new pattern’s outer product. The fading trace receives 0.052 times the pattern and retains 98% per tick. The state tracks a saturating projection minus adaptation. The time constants are 20 and 100 ticks. A crossing requires 24 of 96 units above an RMS threshold of 0.010 for 12 ticks. After an event the state and trace are attenuated. The gate must see fewer than 12 active units to rearm. We chose these values with synthetic fields before generation. They set a strong prior on timing.

## Does a surviving association matter?

The [controller replay](../probes/scope_prime_replay.py) uses the 18 consecutive 8-bit Gemma writer replies from the [reader dialogue](2026-12-22-page-dialogue.md), including the reply missing from the 17-entry journal. It checks writer order and text hashes and re-tokenizes decoded text. These are reconstructed content IDs. It does no inference. Each row starts fresh on each page, seed 6125811. The counts are nested observations on the same 18 pages.

| Condition | By tick 32 | By tick 192 |
| --- | ---: | ---: |
| Original matrix and trace | 18 | 18 |
| No writing, no matrix or no initial trace, tested separately | 0 each | 0 each |
| Remove the trace after tick 12 | 9 | 18 |
| Remove both trace and matrix after tick 12 | 0 | 0 |
| Reverse trace sign | 18 | 18 |
| Rotate the trace one sector in each unit | 0 | 17 |
| Use the next page's direction at the same energy per unit | 9 | 18 |

All original patterns crossed at tick 22 or 23. Removing the trace after 12 updates left nine events at tick 22 and nine at ticks 96–101. Clearing the matrix at that same point left the accumulated state, adaptation and partial streak intact. No event followed. The cut arms have six full windows after the cut. The table uses absolute ticks from the start.

The direction tests and the paired removal at tick 12 were exploratory additions. Reversing sign preserves the magnitude of this odd recurrence exactly. Substituting the next archived page, wrapping to the first, delayed every event. The result is sensitive to alignment, yet the borrowed trace eventually passed in every case. It does not demonstrate semantic selection.

In a continuous replay we admitted the next archived page only after an actual event. In recorded order the delays were 23, 27, 27, 32, 33, 35, 31, 34 and 33 ticks, followed by 384 quiet ticks after page 10. One shuffled order produced seven crossings before a quiet interval of the same length. Later pages were never supplied. A permanently quiet run remains possible. One permutation cannot establish that the original ordering has any special property.

## Standalone writing pilots

The [pilot](../probes/scope_prime_lab.py) records exact prefixes, outputs, stop IDs, controller events and same-uniform alternatives. It preserves the invitation and latest reply. We checked the saved prefixes against the token window and decoded every saved reply. No notes, forced continuations, rollovers due to the hard limit, retries, first-token stops or capped replies occurred. Native stops ended every call. Both backends ran without H6. Common settings were temperature 1, 8,192 context tokens, 768 generated tokens at most, 12 opportunities at most and one random stream per seed and actual call number.

**Qwen3 4B, MLX 4-bit, hidden states.** Seeds 6125811 and 6125812 each had six calls in each arm. The reservoir runs used ten windows apiece. Together they had two openings, ten triggered calls and eight quiet windows. Scheduled Learned memory used twelve calls. At seed 6125811 the six replies were identical across arms. At seed 6125812 the fifth call diverged at draw 19, from an offer to help to an offer to assist. This was the sole changed sample among 419 eligible same-prefix comparisons, including stops. The sixth call then had a different prefix. Both trajectories were repetitive.

**Gemma 4 31B Heretic v2, Q6_K GGUF on Volya.** Seed 6125811 reached the five-call boundary in five windows. The GGUF adapter represents each pre-draw state with the same 1,024 native logit channels, centered at each step. Studio uses hidden states and H6. This pilot tests the same gate with a different readout representation. There was no separate scheduled Gemma trajectory.

| Call | Start | Prefix IDs | Generated IDs | Older pages | Changed draws vs ordinary weights |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | Invitation | 32 | 259 | 0 | Ineligible |
| 2 | Tick 22 | 300 | 399 | 0 | Ineligible |
| 3 | Tick 26 | 440 | 387 | 1 | 0 / 388 |
| 4 | Tick 29 | 428 | 426 | 2 | 0 / 427 |
| 5 | Tick 29 | 467 | 503 | 3 | 0 / 504 |

The map image appeared on page 2, disappeared on page 3, resurfaced on page 4 and developed on page 5. The prefix for page 4 lacked the word. The prefix for page 5 already contained it. The three-letter word itself is outside the direct target mask. The writing is a lead for close reading, with ordinary association, prompt framing and recent context still available explanations.

### A second question about the third entry

After reading the five entries we reran the same seed and compared the sampled choice against the native distribution with the whole learned read removed. A memory guard yielded to a concurrent process during call 4. The saved part exactly matched calls 1–3, including framing, token IDs and stops. Only call 3 had an eligible page. There are no whole-read measurements from calls 4 or 5. This is a diagnostic repeat of one trajectory.

| Draw in call 3, one-based | Native ID | Ordinary Learned ID | Reservoir-led ID |
| ---: | ---: | ---: | ---: |
| 353 | 2849 | 5181 | 5181 |
| 366 | 1695 | 4322 | 4322 |

Removing the learned read changed two of 388 samples on this page. The intervention moved a mean 0.25627% of probability mass per step versus native, measured by total variation. The incremental effect of reservoir weighting versus ordinary Learned was 0.02383% and zero sample changes. The largest absolute difference in a native stop probability was below 1e-15.

Both selected IDs occurred once on the only eligible older page, entry 1. Neither occurred in the 440-token prefix at the start of entry 3. ID 5181 had already appeared once earlier in entry 3. ID 4322 was absent from the entire active prefix up to draw 366. This is a specific local effect of the read when the earlier page was outside attention. The actual prefix, including draw 353, was used at draw 366. We cannot concatenate the alternatives into a counterfactual sentence. An inverse-CDF sample can also change when other tokens move probability mass. No claim about direct strengthening of either individual target follows from these IDs alone.

## First run in Reservoir Scope Studio

We then ran the [Studio preset](../desktop/ReservoirScope/STUDIO.md#try-reservoir-led) at `145069c2` with the 8-bit abliterated Gemma 4 31B MLX checkpoint, hidden states and H6. The initial three-minute readiness check expired during calibration. The same process finished loading before the first request. This was a fresh session with seed 2026122215, temperature 1, 8,192 context tokens, a 1,024-token segment limit and one invitation. We sent no later notes. We verified the six saved replies against the writer by model, response hash, sampling seed and request interval.

| Opportunity | Controller ticks in this window | Outcome | Generated tokens | Older pages eligible for weighting |
| --- | ---: | --- | ---: | ---: |
| 1 | 0 | Opening | 407 | 0 |
| 2 | 24 | Trigger | 387 | 0 |
| 3 | 26 | Trigger | 472 | 1 |
| 4 | 28 | Trigger | 510 | 2 |
| 5 | 32 | Quiet | 0 | — |
| 6 | 1 | Trigger | 584 | 3 |
| 7 | 30 | Trigger | 644 | 4 |
| 8–12 | 32 each | Quiet | 0 | — |

All six replies ended with a sampled stop. No call stopped before its first token. The other six windows did no inference. Activity carried from opportunity 5 into 6. The run reached its scheduled limit at step 361. The private records and journal prose stay outside Git.

| Same-prefix comparison | Changed samples | Verified draws |
| --- | ---: | ---: |
| Combined read versus native scores | 31 | 2,602 |
| Learned component including page weighting versus H6 alone | 27 | 2,214 |
| Reservoir weighting versus ordinary Learned with H6 | 7 | 2,214 |

The comparisons overlap and include the sampled stops. In the fifth reply, page weighting changed draw 82 to a word that became the subject of the following paragraphs. The selected ID had never occurred in the session. A different change in the fourth reply left an article that no longer agreed with the following word. This one run establishes that weighting can affect sampled language. It cannot establish an improvement in writing or a causal link between a quiet interval and the theme of the next reply.

We also replayed the controller using re-tokenized replies at the eligible positions recorded by the writer. Token counts, event times and peak counts agreed with the six receipts. After the last reply, the first two simulated windows peaked at 23 and 22 active units. The gate requires 24 for twelve ticks. The reconstruction stayed quiet for 4,096 ticks. Clearing only slow adaptation at that boundary produced a crossing at tick 26. This exploratory comparison involved no further model calls. The absence of another entry here reflects the controller's behavior.

## Reproduction

Keep model files, the earlier private history and raw outputs outside Git. Use new output paths for each run. The GGUF bridge must expose the native stops. The two models have different representations. Running the pilot again includes a later diagnostic comparison against the untouched native distribution.

```sh
python -B -m probes.scope_prime_replay "$HISTORY" "$TOKENIZER" "$OUT/after.json"
python -B -m probes.scope_prime_lab "$QWEN" "$OUT/qwen-a.json" --seed 6125811
python -B -m probes.scope_prime_lab "$QWEN" "$OUT/qwen-b.json" --seed 6125812
python -B -m probes.scope_prime_lab "$GGUF" "$OUT/gemma.json" --library "$BRIDGE" --seed 6125811 --calls 5 --prime-only
python -B -m unittest discover -s tests -p 'test_scope_prime*.py'
```

The private receipts in `research/outputs/prime-20261222` include the initial plan, `after.json`, each Qwen seed by number, `gemma.json`, the incomplete `gemma-recheck.json`, a prefix audit and the local reader. The standalone pilot halts on a cap. The Studio preset continues the same reply at the next opportunity. Sampler coupling also differs between the pilot and Studio. Compare within each implementation.

## What would change our interpretation?

A gate can produce impressively timed calls while leaving the next word untouched. For a stronger test, match the number of calls, prefixes, seeds and time since the last reply, then exchange which older page contributes at an event. Include an unweighted read and a gate that follows another run’s timestamps. Evaluate held-out continuations blind after the original idea and its restatements leave the actual prefix. Count opportunities without writing. Preserve the single invitation throughout.
