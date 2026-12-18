# A larger dimension for the 31B's reservoir: how many directions does it need?

December 17, 2026, evening. Laptop and Mac Mini apparatus: Gemma 4 31B and 12B read through
MLX. Nothing here is evidence about Astrid or Minime.

## The question

On the instrument (`research/arms/native_memory.py`) a reservoir hears each token's state
at one layer through 16 directions fitted on a grounding set of about fifty entries. Asked
whether 32 suits every model, I answered that on the 12B those directions hold about half of
what tells one reply from another. Mike: "i'd really like to see us find a solid, larger
dimension for gemma4:31b, we can do this on volya".

That answer said the 31B had not been run that way yet. It had: the 31B's chains ran on the
instrument that morning (account 9m of `analyses/2026-12-16-lossy-memories-first-look.md`,
8-bit build, layer 43 of 60). There, of a fresh reply's own part, 0.41 lay inside the 16
directions, as a cosine; on the 12B, 0.55 (each model's `chains/fresh.json`).

## A first look from entries already written (laptop, no model run)

`probes/reservoir_dimension_reading.py` fits directions on every arm of a chains folder but
one and tests them on the one left out: on each entry less its arm's mean (`own`, what tells
one entry of an arm from another) and on each entry less the fitted entries' mean (`apart`).
`inside` is the mean length of a unit vector's part in the first k directions (fresh.json's
measure); `share` is the share of the summed squared lengths.

The two models on fits of the same size: the seven arms both ran (none, page, lean, lean-soft,
lean-ground, echo, echo-yoked) and turns 2 to 30, so 203 entries, each fit on 174.

```
          12B (layer 34 of 48, width 3,840)       31B (layer 43 of 60, width 5,376)
   k   own: inside  share   apart: inside  share     own: inside  share   apart: inside  share
   8          0.65   0.53            0.82   0.73            0.51   0.32            0.75   0.57
  16          0.71   0.60            0.86   0.78            0.59   0.42            0.79   0.64
  32          0.76   0.65            0.88   0.81            0.66   0.49            0.82   0.70
  64          0.79   0.70            0.90   0.84            0.71   0.55            0.85   0.74
 128          0.82   0.73            0.91   0.86            0.75   0.60            0.87   0.77
```

On fits of equal size the 31B needs about four times the directions to hold what the 12B
holds: 64 of the 31B's (0.71) against 16 of the 12B's (0.71), and 128 (0.75) against 32
(0.76). The fit's size matters as well. Fitted on all thirteen of its night's arms (708
entries) the 12B holds 0.75 at 16 and 0.87 at 128. The 31B has no such set on the laptop:
its night ran seven arms for thirty turns.

## On the Mini: many more 31B entries, read again

The Mini holds the 31B's runs of December 15 and 16. `research/arms/state_sample.py` reads
up to 20 entries of at least 90 words from each arm, spread over its turns, exactly as the
instrument's grounding reads one: the first 300 tokens after the no-page prompt, the mean
state at layer 43 kept. Twenty-seven arms: the eight open-time arms of December 15 and
nineteen of December 16 (the pairs, the eroded pages, the kept lines, the intact page with
thinking). Left out: the digit-fed arm, the drawings (their replies are SVG), and the 25
`line-next` samplers, which are one setting at 25 turns and would stand in for each other
when one is left out. About 540 entries.

The build there is the 4-bit MLX build (`mlx-community/gemma-4-31b-it-4bit`, revision
696d436c, 18.4 GB, pulled to the Mini on December 17 at 20:03). The morning's grounding
used the 8-bit build on the laptop; the Mini's own writers run a 4-bit build. The two are
the same model in different arithmetic, so this sample is compared with the 8-bit chains
only in shape. It runs in a Python environment of its own, with the laptop's library versions,
under `research/arms/mini_guard.py`. The guard stops it if the machine's other jobs stall
while memory pages in; it is pointed at no model service, so it unloads nothing.

**Stated at 20:05, before the sample is read:**

- **D1 (more entries lift the curve).** With about 540 entries from 27 arms, the 31B's held-out
  `own: inside` at 16 directions is above the chains' 0.59.
- **D2 (parity at about 64).** The smallest k at which the 31B's `own: inside` reaches the
  12B's 0.75 (16 directions, fitted on its 708 entries) is 48 or 64.
- **D3 (no plateau by 256).** Doubling k from 128 to 256 still adds at least 0.02.

**What is meant by a solid dimension.** The k at which the 31B holds what the 12B holds at the
instrument's 16 (D2's parity), with the curve read for how much a further doubling buys. A
larger reservoir to hear those directions is the next step: today it has 96 units in three
bands of 32 for 18 inputs. The instrument would then need the number of directions and the
reservoir's size as options, with the default left as it is so that every earlier run
reads the same. That is not built yet.
