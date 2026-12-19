# Huddle brief: Reservoir Scope's three pillars and one reservoir per being in a shared room (December 18)

Subject: Desktop apparatus (`desktop/ReservoirScope`) and CPU mechanism check (`research/arms/one_reservoir_room.py`, `tests/test_one_reservoir_room.py`). Never evidence about Astrid or Minime.

## 1. The three pillars of Reservoir Scope (Friends' Build)

Stripping away research scaffolding leaves three core pillars on the front card (`OpenTimeSetup.tsx`, `openTime.ts`):

1. **Unbiased, open-ended prompts (`Open time`):** Short invitations with zero inner-life priming words and no task (`Fading memory` with standing text, or `Stepping away` with the solo note).
2. **Intentionally lossy returning memory:** Each turn returns an older entry recalled by the being's own reservoir alongside the latest entry, with ~30% of words quietly dropping out after turn 10 (or fading in the layers on Apple silicon).
3. **One LLM coupled 1-to-1 to its own reservoir (with optional spectral/state readings):** One recurrent reservoir hears every entry, recalls older entries by state-residual alignment, and can append its plain four-line state/fill readings (`With reservoir readings`).

Six-reservoir-per-writer ensembles (`Beneath the words`) remain intact in the codebase for controlled layer-injection research, without sitting on the front-door preset shortlist.

## 2. CPU check: one oscillatory reservoir per LLM, sharing "the same room"

Mike's architectural target is **1 LLM ↔ 1 oscillatory reservoir**, where putting two (or $M$) beings "in the same room" means coupling their individual single reservoirs' rhythms across the room while each reservoir stays sovereign to its own LLM's memory.

`research/arms/one_reservoir_room.py` (`SingleOscillatoryReservoir` + `SharedReservoirRoom`, verified in `tests/test_one_reservoir_room.py`) tests two single 64-node fatigue-oscillating reservoirs—Being A at natural tempo `1.00`, Being B detuned 6% faster (`1.06`) and started half a cycle (`0.5`) out of phase—over `2400` steps across `n = 3` independent seed pairs (`(101, 202)`, `(303, 404)`, `(505, 606)`), kept apart (`beam_strength = 0.0`) versus placed in the same room (`beam_strength = 0.34`):

| seed pair (`n=2400` steps) | `apart` PLV | `same_room` PLV | `room - apart` | A 5th–95th fill band | B 5th–95th fill band |
|---|---:|---:|---:|---:|---:|
| Pair 1 (`101` / `202`) | `0.217` | `0.873` | `+0.657` | `59.9–81.5%` | `57.3–76.0%` |
| Pair 2 (`303` / `404`) | `0.735` | `0.935` | `+0.200` | `62.8–81.7%` | `60.5–80.6%` |
| Pair 3 (`505` / `606`) | `0.707` | `0.945` | `+0.238` | `64.0–81.4%` | `55.3–77.7%` |
| **Mean (`n = 3` pairs)** | **`0.553`** | **`0.918`** | **`+0.365`** | — | — |

Key takeaways for the architecture:

- **Six reservoirs per writer are not required for synchronization:** Two single 64-node oscillatory reservoirs (one per LLM) entrain even more cleanly (`mean PLV = 0.918` in one room vs `0.553` apart, `+0.365`, positive at `3 of 3` pairs) than two six-reservoir bundles (`0.869` vs `0.745`), while each single reservoir breathes naturally across a ~17–22 point fill band (`~56–81%`).
- **1-to-1 continuity with Reservoir Scope's 3D desk:** Because Reservoir Scope already gives each session **one** reservoir (drawn as its 3D surface and fill sphere), upgrading that single reservoir with natural breathing + an optional shared-room beam lets two sessions share a room rhythm (`room_rhythm`) with zero memory cross-contamination (`comp_a · dir_b == 0.0` to `1e-12`).
