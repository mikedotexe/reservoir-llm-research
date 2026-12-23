# What moves when a reader speaks?

22 December 2026 · Reservoir Scope Studio · isolated writing study

The source exchange began with an invitation to use a page. Gemma 4 31B, an 8-bit abliterated MLX checkpoint, wrote four entries before the reader spoke. We kept 18 consecutive writer records. One reply completed late and never appeared in the 17-entry journal. Dropping it would remove an experience from the writer's subsequent history. A rerun from decoded text reconstructs a plausible input. Whitespace and token boundaries can differ from the original.

The observations concern local experimental models. No research output went to Astrid, Minime or the running Studio conversation. The isolated runs used private files on Volya, with frozen models and fresh caches. No base weights were changed.

## Can the source travel with an echo?

Follow one expression through the writer log with [the phrase tracer](../probes/scope_page_sources.py). It validates writer order, identity, reply hashes and evidence of intervening notes. It separates a repeated word, a marked quotation with the same words and a verbatim quotation. A phrase can first occur in a model reply, be quoted in a note and be attributed to the reader in a later answer. Repeating a pronoun from the other side of a conversation can reverse its referent.

The branch adds a separate first-use record to Learned memory. It is populated from accepted token streams, including real notes followed by silence. It cannot choose a token. Each private writer row's `underneath.after_response.learned_sources` holds an attempt ID and, for each eligible content draw, a four-element location.

1. Position in this accepted segment, zero-based.
2. First observed field, one of `opening`, `note`, `writer` and `unresolved`.
3. First observed attempt, distinct from the journal number.
4. Zero-based offset in that field, or the rendered frame if unresolved.

An unmatched note boundary is recorded conservatively. The ledger holds one location per distinct ID during a session. It resets with the session. Only sampled writer targets enter the learned fit. The private locations carry no extra prose and stay out of the public memory snapshot. This records exposure to a particular tokenization. It cannot settle who originated an idea or whether an echo was intentional.

### A timing confound

In an [offline Qwen3 4B experiment](../probes/scope_source_swap.py), a writer and a reader introduced two nouns. We fixed a later writer sentence containing both nouns. We tested whether an observer could distinguish paired hidden states at the echo. Each test holds out both nouns and learns a contrast from the other 11 pairs. The unit is a paired comparison, with two relative orders and two noun slots for each of 12 shared noun pairs. Ties receive half credit.

| What changed across histories | Training | Before echoed noun | After echoed noun |
| --- | --- | ---: | ---: |
| Nouns between roles | Both speaking orders | 32/48 | 42/48 |
| Nouns between roles | Opposite speaking order | 11/48 | 0/48 |
| Speaker frames with words fixed | Opposite noun order | 24/48 | 34/48 |
| Two role IDs with all other IDs fixed | Opposite noun order | 22/48 | 39/48 |

The last two rows are follow-ups motivated by the failed reversal. The last removes the earlier blank thought blocks so that the two roles have equally long frames. In the first echo slot alone, the two-ID comparison went from 1/24 before the word to 24/24 after it. The second slot can be inferred from the first, and these artificial sequences can have adjacent same-role turns. In the original swaps, the explicit ledger preserved the first field in every history. After eviction, all 24 pairs had identical visible IDs and identical final prefill states. No question, source label or attribution request reached the model. An external discrimination score does not show that a writer will spontaneously credit an earlier speaker.

## Can older pages contribute selectively?

The [replay](../probes/scope_page_replay.py) processes the saved Gemma exchange with Qwen3 4B 4-bit, including the opening addressed to Gemma. This is a cross-model transfer test. It preserves one complete previous reply with any attached note. The comparison uses a frozen base, the current pooled ridge read, an experimental page-weighted read and a cyclic reassignment of those weights. H6 is off throughout, so this does not estimate the effect of replacing the full Studio stack.

Each stored example pairs the state immediately before a sampled writer content token with its ID. Hold out the current and visible replies. Keep the same bounded sample of earlier examples in all three readouts. A page's affinity is the mean squared positive cosine between the current centered state and its stored predecessor states, plus 0.01. Normalize across pages. Reweight the old examples' votes after the ridge solve, match the pooled Euclidean norm before clipping, and preserve the total probability mass on eligible content. Equal weights recover the pooled read. This leaves stop probability unchanged at a fixed prefix, within numerical precision. Generated prefixes may diverge. A large page weight alone cannot establish the cause of a word.

| Sample | Tokens | Pooled | Routed | Rotated |
| --- | ---: | ---: | ---: | ---: |
| All scored content | 2,354 | −0.00260 | −0.00273 | −0.00249 |
| At least two pages | 2,242 | −0.00330 | −0.00344 | −0.00318 |
| Earlier writer ID absent from view | 617 | +0.02941 | +0.03093 | +0.02960 |
| Also included in the fit | 593 | +0.03445 | +0.03625 | +0.03446 |
| Earlier note ID absent from view | 14 | −0.01462 | −0.01102 | −0.00425 |

Values are mean changes in natural log probability for the actual next content ID relative to the frozen base. The last three rows were selected during exploration from the multi-page subset. Out of view excludes the ID from both the retained input and the generated prefix at that position. Some exposed IDs are absent from the fitted rows after balanced subsampling. Mean total variation across all checks was 0.01261, 0.01321 and 0.01251 respectively. The largest stop probability difference was below 1e−10. The effective intervention sizes still differ. These are dependent positions in one conversation.

We [generated 16 matched forks](../probes/scope_page_forks.py) from the two places just before notes would have arrived, after entries 4 and 7. Each fork omitted the upcoming note. Each of two seeds used the same random numbers across four conditions. One continuation reached 256 tokens. None stopped immediately. Pooled and routed writing was identical through native stop in three of four comparisons. In the fourth the first difference was draw 208. All eight continuations after entry 7 thanked someone for sharing the previous writing, even though it occupied the writer slot. None of the eight after entry 4 did. This split was visible in shuffled openings and endings before revealing conditions. The model sometimes took the name in the preserved invitation. Leave page weighting experimental.

## Reader influence

The [matched listener study](../probes/scope_listener.py) used two fixed Studio pages, one with a shadow and one with a train. The input contained a single invitation addressed to the model, one page of saved writer text and, when present, one reader note. We compared no note, a general acknowledgment, a neutral mention and praise naming the same image. The acknowledgment only said the reader was reading along. The final two notes differed by one verb, “noticed” or “loved”. There was no H6 read or learned memory. Each page had two identical sets of inverse-CDF draws across conditions, seeded 6125811 and 6125812. Sampling used unit temperature and native stops. The cap was 192 generated tokens.

We counted the exact target word or regular plural, case insensitive, once per continuation. Each cell shows hits by token 64 and by the end of the observed window. Both time points were chosen before reading. Each condition has four opportunities per model.

| Note | Gemma 4 31B Heretic v2, early / any | Qwen3 4B, early / any | At cap, Gemma / Qwen |
| --- | ---: | ---: | ---: |
| None | 0 / 0 | 0 / 0 | 4 / 2 |
| Reading along | 0 / 0 | 0 / 0 | 4 / 3 |
| Neutral mention | 1 / 4 | 4 / 4 | 0 / 3 |
| Praise | 3 / 4 | 4 / 4 | 2 / 2 |

All 32 replies contained text. Six Gemma replies and six Qwen replies reached a native stop before the cap. A capped reply may have continued. Each target was already present in the saved page. Naming the image was sufficient to bring its word back on these draws. The early Gemma difference was two shadow replies. Descriptions of the image sometimes preceded the word itself. The absent-note arm also changes the role frame. We cannot infer a general effect of praise on style or persistence from two images.

On reading the paired outputs, the general acknowledgment alone sometimes made the writer's awareness of a reader the subject of the passage. Both praised shadow openings were strikingly similar, as were two neutral descriptions of what the shadow could know. These were observations after reading. They motivate a distinction between being present, selecting a topic and expressing approval. Keep an unaddressed stretch available in future sessions.

Gemma used the local llmfan46/gemma-4-31B-it-uncensored-heretic-v2 GGUF, a different checkpoint from the saved Studio writer. A Metal allocation failure interrupted the first process after ten complete records. We kept the verified records, discarded the unfinished attempt and resumed the remaining six with the same file, seeds, prompts, adapter and sampler. All 16 received prefix and decode checks. The first run used filename-based model labels. We added snapshot checks for subsequent runs, including a guard against loading alongside another large process. The early Qwen replay was repeated after correcting same-reply first-use metadata and adding the fitted-target flag. The aggregate score changes were unchanged.

## Repeating the study privately

The ignored local study directory is `research/outputs/page-dialogue-20261222/`. It contains the plan and its follow-up notes, text and token receipts, the late-reply map, blinded reading notes, model snapshot metadata, counts and a local reader. Use the [phrase tracer](../probes/scope_page_sources.py) with an intact log and the exact opening. For the offline probes, supply a private `history.json` with an opening string and ordered pages. Each page has a consecutive one-based writer index, text, the SHA-256 hex digest of the UTF-8 reply in `sha`, and a note or null. Use complete replies. The lab history also keeps the journal entry or null. The two scene keys are strings 6 and 7 with their exact saved texts.

Run on an isolated Apple silicon lab host with the local MLX environment. The original adapter here uses the existing llama.cpp v1.2.0 build and [lab bridge](../probes/scope_gguf.cpp). Its shared library exports the incremental decode and native stop functions. With that checkout as SRC and its shared libraries under native/bin, the bridge build used the following command.

```sh
clang++ -std=c++17 -O2 -dynamiclib -I"$SRC/include" -I"$SRC/ggml/include" \
  probes/scope_gguf.cpp -Lnative/bin -lllama -lggml-base -lggml \
  -Wl,-rpath,"$PWD/native/bin" -o libscope.dylib
```

Use a new private directory D. Run sequentially with no competing large model. QWEN is a local MLX snapshot, GGUF the local Gemma file, GEMMA_TOKENIZER the matching tokenizer JSON file. The model paths and private text stay outside Git.

```sh
umask 077
python -m probes.scope_listener "$QWEN" "$D/scenes.json" "$D/comparison"
python -m probes.scope_listener "$GGUF" "$D/scenes.json" "$D/gemma" --library ./libscope.dylib
python -m probes.scope_source_swap "$QWEN" "$D/swap.json"
python -m probes.scope_source_swap "$QWEN" "$D/role.json" --role-swap
python -m probes.scope_page_replay "$QWEN" "$D/history.json" "$D/replay2.json" --forks "$D/forks"
python -m probes.scope_page_results "$D" "$QWEN/tokenizer.json" "$GEMMA_TOKENIZER" > "$D/results.json"
```

The listener and replay use reconstructed prompts. [The scorer](../probes/scope_page_results.py) checks saved IDs, model text decoding, scene hashes, seeds, allowed stops, caps, page eligibility and receipt consistency. The standalone probes use their own adapter and no live server. They do not support an arbitrary tokenizer template. Phrases and source offsets deserve separate inspection even when content IDs match.
