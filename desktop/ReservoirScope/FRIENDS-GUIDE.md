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

## 3. Come back and read the Moments

When you return (or while the run is still writing), the screen has three panes:

- **Left — Entries, Moments & Follow live:** Click **Moments** at the top of the sidebar to filter to entries where a wording marker fired (turning on the `"I"` or self, asking a question to no one, saying `"I feel"`, asking what to do, or addressing the reader). Click any row to jump straight to the exact sentence that tripped it, and click **Follow live** anytime to return to incoming entries.
- **Middle — Send a note, Live reservoir & Progression:** Drop a custom note into **Send a note** anytime along the way—it queues cleanly for the very next turn and opens the reply automatically—and watch the 32-node reservoir state and fill beside the turn-by-turn **Progression** table.
- **Right — Reader:** Read the full entry in comfort, with the triggering sentence highlighted and a one-click **Copy** button at the top right of every entry. Click **Follow latest** to watch live entries arrive, or click **×** to close the reader whenever you want more room for the reservoir and Progression.

Under every entry, open **Evidence** to see the exact prompt sent to the model, both the original entry and the eroded text that came back, and the reservoir's recorded numbers.

---

## What we do—and do not—claim

Read consecutive entries, not just one striking sentence: notice which images return and change, what shifts after turn 10 when words start going missing, and what stays flat. A compelling first-person passage is not proof of experience; the markers count wording only, and a flat or repetitive run is just as real a result.

When a run finishes, click **Export this run…** to save a verified copy, or **Set up another run** to try a different model, seed, or return setting.
