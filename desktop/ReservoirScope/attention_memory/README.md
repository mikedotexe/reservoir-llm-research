# What if attention helps choose the next memory?

This opt-in research loop gives a frozen writer a standing invitation and **one earlier entry**. Only the returned text can carry history into the next prompt. The selector can use Nomic embeddings, a measured change in attention, or both. Every path begins with the same five pieces of writing.

The regular desktop Ollama writer supplies no attention weights through its generation interface. This experiment runs a separate instrumented writer and uses the existing Rust reservoir engine. It has no connection to running sessions, action ledgers or private journals. The recurrence resets for each entry. The history of texts, measurements and recent choices persists within a path.

## Read a recording

In **My reservoir → Attention memory · compare a saved experiment**, open one journal JSON. Compare the earlier passage and the new writing on the same turn, and expand the evidence to see the user prompt. The panel reads locally and checks structure. It never starts the writer. Its file limit is 32 MiB.

For a deeper comparison, run the offline reader with Node 24. It shows each returned text, the chat template, every candidate, the eight-window heat map and a trace-swap control when two histories reach an identical query. Use a new filename for the export. All these commands start in `desktop/ReservoirScope`.

```sh
node attention_memory/reader.mjs "$DIR/journal-941.json" "$DIR/reading.html"
```

## Run new paths

Build the Rust selector with the repository toolchain. The pilot used Python 3.10.19, PyTorch 2.9.0 CPU, Transformers 4.57.1, tokenizers 0.22.1 and safetensors 0.6.2 in a separate environment. Supply a local directory containing a complete Qwen2.5-1.5B-Instruct snapshot including the tokenizer, chat template and safetensors. The tested revision was `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`. The runner loads local weights only and disables custom model code. Larger Qwen2-compatible models need separate memory and parity checks.

A local Ollama instance must already have `nomic-embed-text:latest`. Only generated entry texts go to the embedding endpoint on 127.0.0.1 port 11434. The runner checks the local model digest before and after each batch and requests no truncation. The Qwen writer runs in the Python process.

```sh
set -e
cargo build --locked -p reservoir-core --example attention_memory
DIR="$(mktemp -d)/journals"
python -m attention_memory.run --model "$MODEL" --out "$DIR" \
  --seeds 337 941 --turns 8 --weight 0.35 --limit 64 --temperature 0.85
python -m attention_memory.audit "$DIR"/journal-*.json > "$DIR/metrics.json"
node attention_memory/reader.mjs "$DIR/journal-941.json" "$DIR/reading.html"
```

Use a fresh output directory. Each seed gets a snapshot after the warm-up and each complete matched turn. An interrupted recording can be read as partial data. Numerical audit requires complete paths. Output includes journal text, exact prompts, tokens, sample seeds, model hashes, attention masses, embeddings and all ranks. Keep these files private unless you intend to share them.

## How a turn works

1. **Write.** Five shared starting prompts introduce different everyday details. Afterward each writer sees the constant invitation and one earlier piece. The latest piece is the query and cannot select itself. Exclude the two most recently returned IDs unless that would leave no candidate. Each arm has its own history. The same ID may refer to different writing on different arms.
2. **Measure.** Divide the first eight generated tokens into four consecutive pairs. At each subsequent position compare the sampled token with the greedy admissible token under the same realized prefix. A masked replay gives every alternative its original position and no access to the actual token at that position, later text or other alternatives. Mean direct attention over all layers and heads is summed within each pair and normalized within the opening eight tokens. Subtract the greedy shares from the actual shares. Average signed differences into eight consecutive windows. The raw unnormalized masses are retained.
3. **Remember.** Feed each window to feedback slots 18–21 of the 32-node Scope engine at gain 10, leak 0.65 and zero noise. Concatenate the eight post-step states after subtracting the corresponding zero-input trajectory. Each entry begins from zero. Use the same reservoir seed throughout each run.
4. **Choose.** Meaning alone maximizes cosine similarity of full Nomic vectors. The hybrid score adds two weighted cosines, 65% meaning and 35% reservoir by default. Direct replaces the reservoir with flattened signed differences. Sham cyclically reassigns candidate reservoir vectors in eligible ID order. A zero trace contributes zero. Ties favor newer entries. Setting weight to zero makes all four paths coincide.
5. **Repeat.** Use a shared Gumbel draw for each vocabulary token and generation position at a given seed and turn. Identical prompts and draws reuse one generation. EOS is masked for the first 16 tokens so every window has data. The cap is explicit. No branch name, measurement, score or generated alternative enters the invitation.

This definition of departure measures **how taking another token changes attention to the entry's opening**. The greedy alternative is a reference, not the average over all possible next tokens. This is distinct from verbally forecasting a noun. A trace can encode lexical choices, syntax or chance. It does not measure subjective surprise.

## Verify and interpret

```sh
cargo test --locked -p reservoir-core --test attention_memory
python -m unittest -v attention_memory.test_memory
```

The tests cover eligibility, signs and scale, ties, null traces, shuffled assignments, replay after tampering, shared draws, zero-weight collapse and independent single-prefix checks of the batched attention calculation. An optional `--check` on the reader uses jsdom. The offline audit requires the compiled selector and Python standard library. It recomputes traces, prompt bindings and all scores. Receipts detect accidental changes and cannot authenticate a measurement or guarantee that supplied weights produced it.

[The pilot plan](PLAN.md) separates within-history ranking from writing across already divergent paths. The audit measures copying as the fraction of generated word triples also present in the returned text. Word segmentation uses Unicode word characters and is coarse across writing systems. Token-triple overlap is included as a secondary check. Continuity averages the new text's embedding cosine with past post-fork entries excluding the text directly shown. Empty comparisons are omitted. A common topic, copied phrase or preferred register can raise similarity.

The exploratory swap holds the semantic path's writing and embeddings fixed. For matching latest entries with equal query vectors and traces, restrict the pool to IDs eligible in both paths. Compare hybrid scores before and after importing candidate attention similarities from the other path. Only candidate traces change. This deliberately breaks their original text associations for a diagnostic. It never alters saved data or generates new prose. See the [pilot findings](PILOT.md).
