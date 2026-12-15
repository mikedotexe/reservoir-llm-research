# One trace changed which entry returned

**December 15, 2026 · Reservoir Scope · Local Qwen2.5-1.5B-Instruct**

The attention channel changed which memory the writer saw. We found no consistent increase in thematic continuity. In these short runs the hybrid writer copied less of the returned text than the meaning-only writer. A simpler direct comparison copied even less.

## The fork worth reading

In seed 941, the meaning and hybrid paths first separated on turn three. They returned the same earlier writing on turn five. The resulting entry 10 was identical because the experiment reuses identical prompts and sampling draws. Both paths now had the exact same latest text, embedding and attention trace. Their older histories differed. On turn six, the meaning path returned entry 9 and the hybrid path returned entry 6.

We then tried a stricter, **post-hoc** test. Take the meaning path’s texts and embeddings. Score them with the hybrid rule in every condition. Hold the query and the six commonly eligible IDs fixed. Replace only the indicated candidate’s trace with its same-number counterpart from the hybrid history.

| Trace assignment | Score of entry 9 | Score of entry 6 | Returned entry |
|---|---:|---:|---:|
| Original | 0.64769 | 0.54555 | 9 |
| Replace 8 | 0.64769 | 0.54555 | 9 |
| Replace 9 | 0.52883 | 0.54555 | 6 |
| Replace 8 and 9 | 0.52883 | 0.54555 | 6 |

Only one of the six matching-query turns across both seeds offered different older traces in the common candidate pool. This is a mechanism check on one example. Substituting a trace derived from different text does not prove that the measurement carries information independent of the words.

## Paired paths

The [plan](PLAN.md) used five shared initial entries for each of two seeds and eight subsequent turns per condition. The writer saw one returned entry with the same standing invitation and no telemetry. All 64 post-fork slots reached the 64-token cap. Reusing matched prompts left 45 distinct post-fork generation calls by prompt and seed, batched across conditions. Every comparison below is descriptive. The two seeds are the replication units.

| Path | Earlier-writing cosine, seed 337 / 941 | Word triples copied, seed 337 / 941 |
|---|---:|---:|
| Meaning | 0.748 / 0.636 | 58.1% / 51.0% |
| Meaning + reservoir | 0.662 / 0.629 | 37.5% / 43.6% |
| Meaning + raw trace | 0.655 / 0.613 | 37.8% / 25.5% |
| Meaning + reassigned trace | 0.820 / 0.631 | 73.3% / 32.1% |

On the hybrid paths’ own candidate banks, adding the reservoir changed the semantic winner on 10 of 16 turns. It agreed with direct scoring on 13 of 16 and with reassigned traces on 6 of 16. Across independently evolving paths, the hybrid prose differed from the meaning-only prose on 12 of 16 turns. The two counts answer different questions.

The strongest next test is to hold early topics and copying comparable, then ask blinded readers whether a relationship recurs in a new setting. Use new seeds and longer entries. Compare the direct trace with the reservoir on the same returns. These runs establish neither a uniquely recurrent advantage nor a persistent change inside the frozen writer.

## Reproduction

Use the [runner and audit](README.md) as shown, with both seeds in the same invocation. The writer safetensors SHA-256 was `dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee`. Nomic’s local Ollama manifest digest was `0a109f422b47e3a30ba2b10eca18548e944e8a23073ee3f3e947efcf3c45e59f`. Small numerical changes can alter sampled text. The audit fields are `same_pick_on_hybrid_history`, `arms` and `exploratory_swaps`. Open the seed 941 HTML export for the interactive swap. Recordings and weights stay outside the source branch.
