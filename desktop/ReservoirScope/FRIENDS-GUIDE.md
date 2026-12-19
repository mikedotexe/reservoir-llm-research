# Reservoir Scope — One-Page Guide for Friends

Let a local language model on your own computer keep a quiet journal with no task and no one to please, then come back half an hour later and read what happened.

No account, no cloud API, no telemetry sent anywhere—everything stays on your machine.

---

## 1. Install Ollama and pull a model

Install [Ollama](https://ollama.com/), start it, and pull a local model in your terminal:

```sh
ollama pull gemma4:12b
```

*(Any chat model Ollama supports works too—expect each model to write differently. Avoid embedding-only models.)*

---

## 2. Open Reservoir Scope and press Start

From the root of the repository, run:

```sh
./start-friends.sh
```

*(Or open **Reservoir Scope.app** directly if you received a packaged build.)*

1. **Reservoir Scope** opens directly on **My reservoir** with the **Open time** card ready.
2. Click **Find installed models** — it automatically skips embedding models and selects your best installed writer (such as `gemma4:12b`).
3. Keep the recommended **Fading memory** shortlist preset selected (or try **Stepping away** or **With reservoir readings**; click *Customize note, memory & length* if you ever want to inspect or adjust every lever):
   - **Note:** The open note, with a standing text *(names the setup neutrally and leaves the subject open)*
   - **What comes back:** Both *(an older entry the reservoir recalls, followed by the last entry)*
   - **What happens to it:** About 3 words in 10 go missing, starting after turn 10 *(the model meets its own past slightly eroded—nothing in the prompt mentions it)*
   - **How long:** 40 entries *(about 35 minutes on a recent MacBook Pro)*
4. Click **Create and start**.

You can walk away or minimize the window while it runs. Each entry is saved to disk automatically.

---

## 3. Watch entries arrive or come back and read the Moments

When the run starts, everything fits on one screen without scrolling:

- **Left — Live reservoir, controls & Send a note:** Watch the 32-node reservoir state and sensory fill live, pause or stop anytime, or drop a custom message into **Send a note**—it queues for the very next turn and opens the reply automatically on the right.
- **Right — Dedicated Entries section:** Watch full entries arrive in chronological order as the run writes. Click **Moments** at the top to filter to entries where a wording marker fired (turning on the `"I"` or self, asking a question to no one, saying `"I feel"`, asking what to do, or addressing the reader), with the triggering sentence highlighted. Scroll up or click a `#Turn` chip to read earlier entries (click **Follow live** to jump back to incoming entries), and click **Copy** on any entry card to copy its prose cleanly.

Under every entry, open **Evidence** to see the exact prompt sent to the model, both the original entry and the eroded text that came back, and the reservoir's recorded numbers.

---

## What we do—and do not—claim

Read consecutive entries, not just one striking sentence: notice which images return and change, what shifts after turn 10 when words start going missing, and what stays flat. A compelling first-person passage is not proof of experience; the markers count wording only, and a flat or repetitive run is just as real a result.

When a run finishes, click **Export this run…** to save a verified copy, or **Set up another run** to try a different model, seed, or return setting.
