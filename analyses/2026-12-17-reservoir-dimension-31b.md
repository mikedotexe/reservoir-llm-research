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

## The instrument with the larger dimension (Mike: "yeah this is great")

`native_memory.py ground` takes two options, December 17: `--directions` (how many
directions between entries the reservoir hears; 16 as built) and `--units` (units in each of
its three bands; 32 as built). Every later step reads both from the ground file, since the
readout was fitted on that reservoir, and a ground file made before them reads as 16 and 32.
A default ground file is written as before (the band size is stored only when it is not 32).
`--per-arm` grounds on up to that many entries of each arm, spread over its turns, because a
fit cannot have more directions than entries less one, and `--also DIRECTIONS:UNITS:OUT`
fits the same reading again at other dimensions into another folder, so both sizes are
grounded on the very same entries. Tests in `tests/test_native_memory_arm.py` (a stub in
place of the model).

**The size, fixed now by rule, from the sample.** K is the smallest k of 16, 24, 32, 48, 64,
96 and 128 at which the 31B's held-out `own: inside` on the Mini's sample reaches 0.75 (the
12B's at 16, fitted on its 708 entries), or 128 if none does. Each band gets 2K units, the
ratio the instrument was built with (32 units a band for 16 directions).

**The run on the Mini.** One grounding reading of the sample's arms at `--per-arm 16`,
fitted at 16 directions and 32 units, and again at K and 2K. Then the 31B's chains at each
size, 30 turns at strength 0.3 (the morning's), in five arms whose return goes through the
reservoir or controls for it: `none`, `echo` (the reservoir's echo is what comes back),
`echo-yoked` (given the echo arm's directions), `choose-near` and `choose-far` (the
reservoir's slow bands choose which older entry's direction comes back). The 4-bit build,
under the guard, one MLX process at a time.

**Stated before the grounding runs:**

- **E1 (the readout keeps up).** The held-out R² of the readout's coordinates at K is no more
  than 0.10 below the one at 16.
- **E2 (the fresh replies lie more inside).** The share of a fresh reply's own part inside the
  K directions is at least 0.15 above the share inside 16.
- **E3 (the echo carries more of the entry).** In the `echo` arm, the cosine of what comes
  back with the previous entry's own direction is at least 0.05 higher at K than at 16.
- **E4 (no new looping).** The repetition marker fires in no more than 5 more entries of
  `echo` at K than at 16.
- **E5 (recall, a direction to read, no threshold).** How far back `choose-near` and
  `choose-far` reach at each size.

## The sample, read (20:38), and the run paused (20:37)

The sample read 23 arms, not 27: the reader's skip list (noise, zeros, digits, drawing,
line-next, resend) left out four more than planned. That gave 443 entries, 20 or fewer an
arm, in 1,826 seconds (20:06 to 20:37 on the Mini). The readings were copied to the laptop
(`research/outputs/reservoir-31b-2026-12-17/dimension-sample-4bit`, 9.3 MB) and read there:

    python3 probes/reservoir_dimension_reading.py research/outputs/reservoir-31b-2026-12-17/dimension-sample-4bit --ks 16 24 32 48 64 96 128 192 256 --pick 0.75

| k | own: inside | share | apart: inside | share |
|---|---|---|---|---|
| 16 | 0.59 | 0.40 | 0.74 | 0.56 |
| 24 | 0.64 | 0.45 | 0.77 | 0.60 |
| 32 | 0.66 | 0.49 | 0.79 | 0.63 |
| 48 | 0.70 | 0.53 | 0.81 | 0.66 |
| 64 | 0.72 | 0.56 | 0.82 | 0.69 |
| 96 | 0.75 | 0.60 | 0.84 | 0.72 |
| 128 | 0.77 | 0.63 | 0.86 | 0.74 |
| 192 | 0.80 | 0.67 | 0.87 | 0.77 |
| 256 | 0.82 | 0.69 | 0.88 | 0.78 |

Held-out by arm: each arm's entries read against directions fitted on the other 22 arms
(423 to 434 entries). Model `mlx-community/gemma-4-31b-it-4bit`, layer 43, state width 5,376.

- **D1 failed.** At 16 directions the sample gives 0.59, the same as the laptop's chains. With
  2.5 times the entries, the curve is where it was: within 0.02 of the morning's at every k
  both read (0.59, 0.66, 0.72, 0.77 against 0.59, 0.66, 0.71, 0.75 at 16, 32, 64 and 128),
  on another build of the model. The 31B's lower share inside 16 is not a matter of too few
  entries to fit on.
- **D2 failed.** Parity with the 12B's 0.75 comes at 96 directions, not 48 or 64 (64 gives
  0.72).
- **D3 held.** Going from 128 to 256 still adds 0.05.

**By the rule stated before, K is 96, with 192 units in each band** (576 units in all, for 98
inputs: 96 directions, hesitation, surprise).

**Paused at 20:37 on Mike's word** ("can we pause at least one of Volya's runs, i think we're
eating up too much this time. and maybe queue it up to go next"). While the 31B was loaded for
the sample, the Mini's swap use rose from 38.6 GB (20:07) to 70.5 GB (20:17) and stood at
73.2 GB of 74.8 at 20:36. The machine's two long jobs (its neighbours) hold about 42 GB each,
so anything we load sends their pages to swap. The guard did not stop the reading: the
neighbours stayed near a full core each, and swap-in stayed near 1 MB/s. The sample finished
its last arm at 20:37:08. The dimension step, waiting behind it to ground and run the chains,
was stopped at 20:37:02, before it loaded anything. In its place, `run-next.sh` in the same
folder on the Mini now waits. It starts the dimension step unchanged only once both long jobs
have ended and swap use is under 30 GB, on three checks in a row ten minutes apart, and it
waits while a `HOLD` file is in the folder. E1 to E5 stand as stated, for whenever it runs.
