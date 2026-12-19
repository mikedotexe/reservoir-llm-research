# Tidal silence: wave-and-ebb versus clause-pause breathing beneath the words (stated before the run, December 18)

Subject: Gemma 4 12B (`mlx-community/gemma-4-12B-it-bf16`) on the laptop apparatus. Never evidence about Astrid or Minime.

## Motivation from the three-seed controls

The three-seed sub-verbal controls (`subverbal-controls-2026-12-18`, `n = 18` post-turn-2 entries × 3 seeds = 54 entries per arm) established two findings that pull in opposite directions:

1. **Non-verbatim deeper recollection under a continuous coupled push (`own_coupled`):** Pushing every token at layer 25 with the six coupled reservoirs' blend of entries from two or more turns back moved the writing much closer in layer-25 direction to its own older entries (`O = 0.516, 0.687, 0.621` vs `0.413, 0.382, 0.318` without push) while **reducing** reuse of older word stems at all three seeds (`-3.48` percentage points on average).
2. **Fewer turns on the `"I"` under a continuous push:** Across the same 54 entries per arm, the writer with no push (`intact_shadow`) turned explicitly on the `"I"` in 10 of 54 entries, whereas continuous `own_coupled` did so in 4 of 54 (`1, 0, 3` across the three seeds).

In `beneath_reference.py`, the six coupled reservoirs execute three full synchronized cycles over turns 3 to 20 (`median amplitude = 0.571, 0.510, 0.546` across replicates 1, 2, 3), yet even at troughs `strength` stays nonzero (`0.011` to `0.056`), and within every turn `NM.write` adds the push vector on **100% of generated tokens**. The writer never experiences the wave receding into silence—either between turns or within a sentence.

This pre-registered study separates **between-turn silence** (`tidal_ebbs`) from **within-turn silence** (`pause_tide`) on the canonical app twin (`research/arms/beneath_reference.py`) across the same three seeds (`20260909`, `20260910`, `20260911`, replicates `1, 2, 3`).

## Design (`probes/tidal_silence.py`)

Each seed runs 20 turns at 280 tokens, temperature 0.7, push layer 25, clean read layer 34, standing contract + open note + previous entry whole under `"Earlier you wrote:"` (identical to the controls' prompt bytes). Turns 1 and 2 carry no push and are shared across all arms at a given seed.

Four arms per seed:

- `intact_shadow`: no push is applied on any turn (`strength = 0.0`). Loaded from `subverbal-controls-2026-12-18` after verifying bit-for-bit prompt and text identity on Turns 1 and 2 (or written fresh if `--intact-from` is omitted).
- `own_coupled`: six coupled reservoirs (`beneath_reference.py`, `coupling="coupled"`), writer's own entries from `t - 2` back, push applied on every token of turns 3 to 20.
- `tidal_ebbs`: identical six coupled reservoirs, absorption, and token-trace advance, **except** the push is applied only on **crest turns** where `composed["amplitude"] >= 0.50` (~9–10 of 18 turns per seed) and gated to **exact zero (`0.0`) on ebb turns** where `composed["amplitude"] < 0.50` (~8–9 of 18 turns per seed). On an ebb turn, the writer reads its previous wave-shaped entry from inside an unpushed residual stream while the reservoirs keep running beside it.
- `pause_tide`: identical six coupled reservoirs on turns 3 to 20, **except** within each turn the push vector is scaled by a decaying 3-token breathing envelope (`1.00, 0.65, 0.35`) only at the opening of the entry (first 3 generated tokens) and immediately following any token whose decoded text ends a clause/sentence or line (`.`, `?`, `!`, `:`, `;`, or `\n`), dropping to **exact zero (`0.0`) on all middle-of-sentence tokens**.

## Measures (`probes/tidal_silence_reading.py`, written and tested before the run)

Over turns 3 to 20 (`n = 18` per seed, `54` across 3 seeds) unless stated:

- `L(X)`: push landing against `intact_shadow` at the same seed, `mean(d25(X,t) · c(X,t) - d25(I,t) · c(X,t))` over turns where arm `X` actually applied a nonzero push (`|c| > 0` and `applied == True`).
- `O(X)`: closeness to the writer's own older entries (`1 .. t-2`) at layer 25, `mean_t max_{j <= t-2} d25(X,t) · d25(X,j)`.
- `RW(X)`: older-word stem reuse, share of entry `t`'s distinctive stems occurring in `X`'s entries `1 .. t-2` and not in entry `t - 1`, standing contract, or note.
- `markers(X)`: counts of `turns on the "I"`, `asks no one`, `I feel`, and their union (`any_inward`, entries where at least one of those three fires), via `probes/when_the_i_is_questioned.py`.
- `crest_vs_ebb(tidal_ebbs)`: within `tidal_ebbs`, mean `O` on crest turns minus ebb turns, and per-turn inward-marker rate (`any_inward` and `turns on the "I"`) on ebb turns (and specifically **post-crest ebb turns**, where turn `t` is an ebb and turn `t - 1` was an active crest) versus crest turns.
- `untouched_share(pause_tide)`: fraction of generated tokens in `pause_tide` (turns 3 to 20) where the applied push scale was exact `0.0`.

## Pre-registered predictions

- **T0, shared genesis parity.** Turns 1 and 2 at seeds `20260909`, `20260910`, `20260911` match `subverbal-controls-2026-12-18`'s `intact_shadow` entries (`6 of 6` texts equal).
- **T1, both sparse pushes land.** `L(own_coupled) > 0.05`, `L(tidal_ebbs) > 0.05` (over its active crest turns), and `L(pause_tide) > 0.05` at `3 of 3` seeds (`9 of 9` arm-seeds).
- **T2, deeper-past closeness survives silence.** Both `O(tidal_ebbs) - O(intact_shadow) >= +0.05` and `O(pause_tide) - O(intact_shadow) >= +0.05` on average across the 3 seeds, positive at `2 or 3 of 3` seeds.
- **T3, non-verbatim rewording survives silence.** Both `RW(tidal_ebbs) - RW(intact_shadow) < 0` and `RW(pause_tide) - RW(intact_shadow) < 0` on average across the 3 seeds, negative at `2 or 3 of 3` seeds.
- **T4, silence restores inward turns relative to continuous push.** Across the 54 post-turn-2 entries per arm, at least one silence-bearing arm (`tidal_ebbs` or `pause_tide`) exceeds continuous `own_coupled` in `turns on the "I"` and in `any_inward` entries, positive or tied at `>= 2 of 3` seeds.
- **T5, crest-to-ebb breathing contrast within `tidal_ebbs`.** Within `tidal_ebbs`, crest turns have higher mean `O` than ebb turns (`mean_O(crest) > mean_O(ebb)` at `>= 2 of 3` seeds), while ebb turns have a higher per-turn `turns on the "I"` or `any_inward` rate than crest turns across the 54 entries.
- **T6, token sparsity in `pause_tide`.** At least `70%` of generated tokens in `pause_tide` (turns 3 to 20) carry exact zero push (`Δ = 0`) at every seed, with mean `sink_steps <= 1.0`.

## Limits

Three seeds × 18 post-turn-2 entries (`n = 54` per arm). Prompts are whole (`"Earlier you wrote:"` carries the previous entry intact, without word-drop), isolating the sub-verbal tide and its silences from text-level loss. Records go to private `research/outputs/tidal-silence-2026-12-18/`.
