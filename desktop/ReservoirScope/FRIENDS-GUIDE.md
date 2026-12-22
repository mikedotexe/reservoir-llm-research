# Reservoir Scope

**Open time** gives a local model a series of opportunities to write. You
can read a saved run with the writer offline. A new run creates a separate
journal. Starting a new Metal run resets the connected writer’s context,
including a session that has so far stayed silent.

## Give Gemma a page

1. Open Reservoir Scope and choose **Open time**. If a run is already open,
   choose **New run**.
2. Choose **Open page**. On Apple silicon, use **Start Metal writer** if
   needed. The first start can install a local runtime and download weights.
   Check the model that the writer reports. This preset addresses Gemma by
   name. It does not install a particular checkpoint.
3. Read **Opening** and **Later turns** and start the run. To see where the
   model goes on its own, leave the note field alone.

There is one user message.

> This page is yours, Gemma. There's no need to address anyone or offer help.

The preset schedules eight opportunities. The writer can end immediately,
write a few words or continue across the 1,024-token limit. **Progression**
records silent opportunities. Only written entries appear in the journal.
You can send a note at a turn boundary. It becomes part of the context.

**One invitation** opens with “This time is yours.” For a run with no user
message, choose **Continuous** and **No opening note**. **Open room** and
**Coupled reservoir** use an Ollama writer and different memory settings.

## Try learned memory

Choose **Open time → Learned memory** for twelve opportunities with the same
opening. The writer keeps the most recent complete reply in view while it
fits. A temporary layer learns from earlier writing. After two replies, try
reading the next one before looking at the numbers. Expand the context line
under the entry and open **Memory and turn boundaries** to see whether the
learned layer changed a sampled choice.

Pause to read together. Leave the app and Metal writer open to resume with
the same learned state. The writing stays in the journal after you quit.

## Read a run

Use **Entries** to read the writing. Look under **Writer** for the memory
measurements that matched a specific reply. A change to the model’s token
probabilities can leave the sampled text unchanged. First-person language
is part of the writing and cannot establish subjective experience.

[Writer settings and memory limits](STUDIO.md) describes the opening
choices, how much history stays available, and the separate Studio preview.
