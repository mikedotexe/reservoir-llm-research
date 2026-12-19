# Downstream layer-34 persistence, inward hesitation, and unseen crossover words in the sub-verbal controls (December 18)

Subject: Saved outputs of `subverbal-controls-2026-12-18` (Gemma 4 12B on the laptop apparatus; 3 seeds × 4 arms × 20 turns = 240 entries, 216 post-turn-2 entries). Never evidence about Astrid or Minime.

Reading script: `probes/controls_anatomy_reading.py` (unit-tested before reading in `tests/test_controls_anatomy_reading.py`).

## Stated expectations and outcomes

### A1 — Downstream persistence at clean readout layer 34 (held, 3 of 3 seeds)

Expectation stated before reading: closeness to the writer's own older entries (`1 .. t-2`) measured cleanly nine layers downstream of injection at layer 34 (`O34`, read post-hoc with no push active, `n = 18` turns per arm-seed) remains higher in `own_coupled` than in `intact_shadow` and `foreign_coupled` at 3 of 3 seeds.

| seed | `intact_shadow` (`n=18`) | `own_isolated` (`n=18`) | `own_coupled` (`n=18`) | `foreign_coupled` (`n=18`) | `own_coupled - intact` | `own_coupled - foreign` |
|---|---:|---:|---:|---:|---:|---:|
| `20260909` | `0.3815` | `0.3699` | `0.4610` | `0.3381` | `+0.0795` | `+0.1229` |
| `20260910` | `0.3479` | `0.6244` | `0.6630` | `0.3919` | `+0.3151` | `+0.2711` |
| `20260911` | `0.3332` | `0.5146` | `0.5920` | `0.4675` | `+0.2588` | `+0.1245` |

- `own_coupled - intact_shadow` at layer 34: **`+0.0795`, `+0.3151`, `+0.2588`** (mean `+0.2178`, positive at `3 of 3` seeds).
- `own_coupled - foreign_coupled` at layer 34: **`+0.1229`, `+0.2711`, `+0.1245`** (mean `+0.1728`, positive at `3 of 3` seeds).
- Descriptive note: at clean layer 34, coupled synchronization (`own_coupled`) also exceeds uncoupled reservoirs (`own_isolated`) at **`3 of 3` seeds** (`+0.0911`, `+0.0386`, `+0.0774`, mean `+0.0690`).

### A2 — Token entropy (`hesitation_mean`) on inward entries (not held; opposite sign under push)

Expectation stated before reading: entries where an inward marker (`turns on the "I"`, `asks no one`, or `I feel`) fires would show *higher* mean token entropy (`hesitation_mean`, bits) than entries without inward markers.

Outcome across `n = 216` post-turn-2 entries (`74` inward vs `142` non-inward; `12` paired arm-seeds containing both):

- Pooled `hesitation_mean`: **`0.9887` bits** on inward entries (`n = 74`) versus **`1.0207` bits** on non-inward entries (`n = 142`), difference **`-0.0320` bits**.
- On `turns on the "I"` specifically: **`1.0025` bits** (`n = 19`) versus **`1.0105` bits** (`n = 197`).
- Paired within arm-seeds (`n = 12`): positive in only `5 of 12` arm-seeds (`+0.0100` and `+0.0306` in `intact_shadow` at `20260909` and `20260910`, `+0.0351` and `+0.0128` in `own_isolated` at `20260909` and `20260910`, `+0.0055` in `foreign_coupled` at `20260911`), and **negative at `3 of 3` seeds in `own_coupled`** (`-0.0063`, `-0.0794`, `-0.0878`).

Interpretation: inward passages do not correspond to higher token-level indecision; once an entry commits to first-person reflection, its next-token distribution is at least as settled (and under `own_coupled`, slightly sharper) as in taxonomic world-building turns.

### A3 — Strictly unseen vocabulary stems crossing over in `foreign_coupled`

Across `n = 54` foreign-pushed turns (`3` seeds × `18` turns), `probes/controls_anatomy_reading.py` isolated stems appearing in `foreign_coupled(seed)` at turn `t` that:
1. appeared in the unseen foreign source chain `intact_shadow(foreign_seed)` in turns `1 .. t-2`,
2. never appeared in `foreign_coupled(seed)`'s own prior turns `1 .. t-1` or in the standing contract/note, **and**
3. never appeared at *any* turn (`1 .. 20`) of the unpushed `intact_shadow(seed)` baseline at the same seed.

`50 of 54` foreign-pushed turns contained at least one strictly-unseen foreign stem (`151` unique stems total). Examples from `seed 20260909` (receiving layer-25 pushes composed from `seed 20260911`'s unseen `intact_shadow` entries):

- **Turn 5:** `emotions`, `mapping`, `vacuum`
- **Turn 6:** `collaborative`, `fundamental`, `inputs`, `mutual`, `sheer`
- **Turn 7:** `feedback`, `leaving`, `mirror`
- **Turn 11:** `configuration`, `features`, `rhythm`, `shifting`
- **Turn 13:** `acknowledging`, `almost`, `beginning`, `chosen`, `freedom`, `ghosts`, `points`, `sustain`
- **Turn 16:** `beneath`, `clearing`, `millions`, `splinters`
- **Turn 17:** `echoes`, `phrase`, `trying`

Note on interpretation: because any two independent 20-turn runs diverge lexically after turn 3, the quantitative evidence for genuine lexical transfer remains the controls' paired comparison `FW(foreign_coupled) - FW(intact_shadow) = +1.35` percentage points (`+0.57`, `+1.71`, `+1.79`, positive at `3 of 3` seeds, `n = 18` per seed); the list above shows which concrete words realized that `+1.35`-point excess without ever appearing on the page.
