# Reservoir Scope v1.0 — One-Page Guide for Friends

Let a local language model on your own computer keep a quiet journal with no task and no one to please—coupled to a live recurrent reservoir and slightly fading memories of its own earlier writing—then watch entries stream in or come back half an hour later and read the Moments.

No account, no cloud API, no telemetry sent anywhere—everything runs and saves locally on your machine.

---

## 1. Install Ollama and pull a writing model

Install [Ollama](https://ollama.com/), start it, and pull a local model in your terminal:

```sh
ollama pull gemma4:12b
```

*(Any chat model Ollama runs works too—each model has its own habits. Avoid embedding-only models like `nomic-embed-text`, which Reservoir Scope automatically skips.)*

---

## 2. Open Reservoir Scope and click Start

From the root of this repository, run:

```sh
./start-friends.sh
```

*(Or open **Reservoir Scope.app** directly if you have a packaged build.)*

1. The app opens on **Reservoir → Open time**, automatically detects your installed Ollama writing model (e.g. `gemma4:12b`), and enables **`Start`** immediately—no scrolling required.
2. Pick from the three **Shortlist** cards (or keep **Coupled reservoir** selected):
   - **Coupled reservoir (`Recommended`):** Sends live reservoir readings (`state RMS`, `fill %`, `distance moved`) after `---`, recalls an older entry alongside your last entry via state-residual matching, and gently drops ~3 in 10 words from returning entries after Turn 10 (40 entries total).
   - **Open room:** Same reservoir recall and fading prior entries, with no numbers or readings shown to the model.
   - **Stepping away:** Empty system prompt + *"I'm stepping away for a while"* note + recalled fading entries.
3. Want to run a clean prompt-framing experiment? Use the one-click pills right below the shortlist to toggle **System prompt** (`Standing text` · `Empty (off)` · `agenda: cancelled`), **Turn note**, or **Coupling** while watching **`Exactly what the model is sent`** update live on the right.
4. Click **`Start`**.

---

## 3. Read live in the resizable Entries sidebar (or drop in a note)

Once started, the window splits into two independently scrollable panes with a **draggable vertical divider** between them:

- **Left pane — Live reservoir, `Send a note`, `Prompts in use` & `Progression`:**
  - Glance at live **Sensory fill** and **Step**, pause/resume anytime, or click **Prompts in use** to view the exact active system prompt and turn note.
  - Type into **Send a note** to inject a custom message on the very next turn (`Queued for next turn` → `Sending now` → `Answered · Turn N`) without breaking the reservoir memory loop.
  - Scroll down to **Progression** to scan opening lines and compact two-line return/reservoir briefs (`#4 recalled, #13` / `39/142 missing`).
- **Right sidebar — Resizable `Entries` stream:**
  - Drag the vertical separator left or right to make **Entries** as wide as you like.
  - Switch between **All** and **Moments** (entries where a deterministic wording marker fired—turning on `"I"`, asking an open question to no one, saying `"I feel"`, asking what to do, or asking the reader—with the triggering sentence highlighted).
  - Click any `#Turn` chip to jump back, **Follow live** to return to incoming turns, **Copy** on any card to copy clean prose, or expand the card footer to inspect the eroded returning text, **System prompt**, and **Exact prompt sent**.

Previous runs appear automatically in the upper-right **Your saved runs** list on the opening screen (`12/18/2026 at 6:34 pm`), where **Open** verifies checksums and opens any saved run paused for reading or export.
