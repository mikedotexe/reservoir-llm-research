# Reservoir Scope

A desktop app for reading model writing, running a personal reservoir journal,
and exploring reproducible research examples. Opening it starts no model request.
You choose when a new session begins.

**[Attention memory experiment](attention_memory/README.md)** · Compare journals
whose earlier entries are chosen by meaning alone or by meaning plus measured
changes in attention. Run the separate local writer from the command line, then
open its JSON in **My reservoir → Attention memory**. No existing session is
needed or changed.

**Current source: 1.0.0 (`v1.0.0`).** Checked locally on Apple-silicon macOS with live 40-turn `gemma4:12b` Ollama validation; Windows, Linux, and macOS bundles build and pass automated suites in CI.

## Start your journal

Follow [Your first journal session](GETTING-STARTED.md) to open the app, choose a
local model, let it write for a short bounded session, then read and export.
The short first-session limits are optional; you can keep the six-hour defaults
or set your own duration, step and attempt limits before creating a session.
You can also pause, open **Extend session limits**, add time and resume the same journal.
It includes a **Plain journal** invitation that returns prior writing without a
numerical readout. The existing **Current readout** invitation remains the default.

Already have the [build prerequisites](BUILDING.md#prerequisites)? From the
repository root:

```sh
cd desktop/ReservoirScope
npm ci
python3 scripts/stage_activation_bootstrap.py
npm run tauri -- dev
```

Use Python 3.12+ for both staging and the build's resource checks. Staging downloads
the pinned runtime assets required by the app bundle, but no model. The first
compile may take a while. Keep the terminal running during development.

The app opens on **Reservoir**, whose first card is **Open time** (1.0.0): it automatically
detects your local Ollama writing model, pre-selects the **Coupled reservoir** shortlist
preset, and enables **Start** above the fold with zero scrolling. Point-and-click pills let
you toggle **System prompt** (`Standing text`, `Empty (off)`, or `agenda: cancelled`),
**Turn note** (`Open note`, `Stepping away`, or `agenda: cancelled`), and **Coupling**
(`Reservoir readings`, `Lossy prior entries`) while **Exactly what the model is sent**
updates live on the right and **Your saved runs** sits in the upper right. During a run,
a resizable split-pane layout places live reservoir controls, **Send a note**, **Prompts in
use**, and **Progression** on the left and a large **Entries** sidebar (`All` / `Moments`,
`#Turn` chips, one-click **Copy**, and full prompt evidence) on the right. Every other
research option remains under **All settings**, and **Study** and **Guided tour** stay one
tab away without needing a model.

## What is in the app?

The header carries three workspaces; the others open from **More** beside them.

| Workspace | Start here when you want to… |
|---|---|
| **Reservoir** | Start an open-time run on a local model, inject notes, and read its live Entries stream and Progression; export or restore saved runs; optionally explore activation. |
| **Guided tour** | Get oriented with included examples. |
| **Study** | Understand S-021 through its question, result, a paired example and saved-result recalculation. |
| More → **Research runs** | Follow runs made through the local research API. |
| More → **Experiments** | Open recordings and compare or prepare experiments. |
| More → **Research cases** | Follow reviewed cases into their evidence. |
| More → **Geometry bookmarks** | Inspect saved views of the numerical state. |
| More → **Observatory** | Explore recordings and preparation history. |

The S-021 exact example and recalculation require a separate private data packet;
a fresh source checkout still shows the report and explains what is unavailable.
[Walkthrough and reproduction](S021-WALKTHROUGH.md). The other included examples
need no private captures.

## What to expect

Journal responses arrive as complete, saved entries. You can read Earlier/Later,
return to Follow latest, or pause and export. Model speed varies; the duration and
attempt settings are ceilings, not a promise of a certain number of journals.

The invitation matters. **Current readout** supplies numerical observations;
**Plain journal** supplies a standing writing contract and, when available, a
selected earlier entry. In plain mode the reservoir still runs, but its readout
is not sent to the model. Both are useful conditions to examine. Neither turns
the model's descriptions into a verified account of an inner experience.

The app uses its own local storage and supports a local Ollama service for ordinary
journals. No API key is needed for that path. The separate
[Activation experiment](ACTIVATION-EXPERIMENT.md) has its own runtime and setup;
you do not need it for a first Ollama journal.

## Build prerequisites

See [Building and checking the app](BUILDING.md) for Node, Python, Rust and platform
requirements, including how to select a newer Python.

## Run and build

Use the four commands above for development. [Building and checking](BUILDING.md#build-a-local-package)
also explains standalone app bundles and contributor checks. `npm run dev` alone
opens only the browser frontend; use the Tauri command for the full app.

## Research and release records

- [Research overview](../../RESEARCH.md) and [current work](../../research/NOW.md).
- [Current app status](STATUS.md) and [1.0.0 release record](RELEASE-1.0.0.md).
- [Current candidates](../../research/CURRENT-RELEASE.md): the older **0.27.0 candidate 04**
  is the private sharing candidate; **0.39.0** remains the frozen S-011 instrument.
- [Install guide for 0.27.0 candidate 04](PREVIEW-START.md), if you received that package.
- [Sustained sessions](SUSTAINED-SESSIONS.md) for exact save and recovery behavior.
- [Platform acceptance](../../shared/reservoir-scope/PARITY.md#platform-acceptance)
  and [roadmap](../../TAURI-ROADMAP.md) for the remaining qualification work.

The [previous README](README-HISTORY-2026-10-25.md) preserves the full release
history and earlier validation accounts. This preview does not replace those
packages or the separate [native macOS app](../../native/ReservoirScope/README.md).
