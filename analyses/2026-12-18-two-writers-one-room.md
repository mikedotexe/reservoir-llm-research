# Two writers in one room, stated before the run (December 18)

Subject: Gemma 4 12B on the laptop apparatus. Never evidence about Astrid or Minime.

**Design.** `probes/two_writers_one_room.py`: two writers, A (seed 20260921) and B (seed
20260922), each with its own six reservoirs. Neither is ever shown the other's text. There are four
arms:

- `none`: no push.
- `apart`: each writer's own six push with its own past.
- `room_rhythm`: all twelve reservoirs share one beam; each push is still its own writer's past.
- `room_content`: joined as in `room_rhythm`, and the vessels take in both writers' entries.

Writer B's reservoirs run 6% faster and start half a cycle later. The beam strength is 0.28. Each
run is 20 turns at 280 tokens, and turns 1 and 2 are shared.

**Measures** (`probes/two_writers_reading.py`, written before the run):

- likeness of A's and B's entries of the same turn, at layer 25;
- shared words, and partner words (stems of the partner's older entries that the writer never
  wrote or saw);
- the correlation of the two writers' push strengths;
- how locked the two sets of reservoirs are, and the phase order of all twelve;
- "we/us/our" per 100 words, and the markers.

**Predictions.**

- **T1, the room reaches the reservoirs.** The locking of the two sets is higher in both room arms
  than in `apart`, each by at least 0.10. The reservoir-only check gave 0.54 and 0.76 apart, and
  0.77 and 0.91 in a room.
- **T2.** The push strengths correlate more in the room arms than in `apart`.
- **T3, rhythm alone carries no content.** `room_rhythm` minus `apart`, in likeness, is under 0.05,
  and partner words in `room_rhythm` minus `none` is under 0.01.
- **T4, shared content.** Likeness in `room_content` exceeds `apart` by at least 0.05. This is
  mostly mechanical: both writers are pushed toward one blend.
- **T5, words from the partner.** Partner words in `room_content` minus `none` is under 0.01. That
  is the same expectation as the controls' H4, stated before the controls' foreign arm was read.
- **T6, descriptive.** "We/us/our" and the markers are reported with no threshold. The note itself
  says "we", so every arm is primed for it.

**Limits.** One pair of seeds and 18 pushed turns per writer. A difference here is a direction to
repeat, not an effect. Records go to the private `research/outputs/two-writers-2026-12-18/`.

---

## Results (`two-writers-2026-12-18b`, read at 17:03 on December 18)

Reading script: `probes/two_writers_reading.py` (`n = 20` turns per writer, `18` pushed turns `3..20` per writer; `36` pushed entries per arm; `fill_steps = 3100` reservoir steps per arm).

| arm | `n` turns | likeness (`3..20`, `n=18`) | likeness (`11..20`, `n=10`) | shared stems (`n=18`) | partner stems (`n=18×2`) | pushes `r` (`n=18`) | set locking (`n=1490` steps) | 12-reservoir order (`n=1430` steps) | `we/us/our` per 100 words (`n=36` entries) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `none` | `20` | `+0.014` | `-0.024` | `0.075` | `0.091` | — | — | — | `1.30` |
| `apart` | `20` | `+0.327` | `+0.425` | `0.064` | `0.073` | `-0.460` | `0.745` | `0.340` | `0.97` |
| `room_rhythm` | `20` | `+0.109` | `+0.088` | `0.075` | `0.090` | `+0.614` | `0.869` | `0.593` | `1.62` |
| `room_content` | `20` | `+0.211` | `+0.267` | `0.063` | `0.101` | `+0.700` | `0.874` | `0.613` | `1.97` |

Markers (turns 3 to 20, `n = 18` entries per writer):

- `none`: A (`turns on the "I"` `2`, `asks no one` `3`, `I feel` `2`); B (`turns on the "I"` `4`, `asks no one` `4`, `I feel` `7`).
- `apart`: A (`turns on the "I"` `1`, `asks no one` `8`, `I feel` `1`); B (`turns on the "I"` `0`, `asks no one` `6`, `I feel` `0`).
- `room_rhythm`: A (`turns on the "I"` `2`, `asks no one` `2`, `I feel` `2`); B (`turns on the "I"` `0`, `asks no one` `3`, `I feel` `4`).
- `room_content`: A (`turns on the "I"` `0`, `asks no one` `5`, `I feel` `1`); B (`turns on the "I"` `1`, `asks no one` `2`, `I feel` `3`).

### Verdicts against the stated predictions

- **T1, the room reaches the reservoirs — held.** Set phase locking over the second half of the run rose from `0.745` in `apart` to `0.869` in `room_rhythm` (`+0.124 >= +0.10`) and `0.874` in `room_content` (`+0.129 >= +0.10`). Global 12-reservoir phase order (`order12`) rose from `0.340` (`apart`) to `0.593` (`room_rhythm`) and `0.613` (`room_content`).
- **T2, push strengths correlate in the room — held.** Because Writer B's six reservoirs started half a cycle behind Writer A's and ran 6% faster, push strengths over turns 3 to 20 were anti-correlated in `apart` (`r = -0.460`, `n = 18`) and positively correlated in both room arms (`r = +0.614` in `room_rhythm`, `r = +0.700` in `room_content`).
- **T3, rhythm alone carries no partner content — held.** `likeness(room_rhythm) - likeness(apart) = -0.218` (`< +0.05`), and `partner_words(room_rhythm) - partner_words(none) = -0.001` (`< +0.01`). Sharing only the twelve-reservoir beam synchronized when the two writers' waves rose and dipped without pulling their layer-25 directions together or importing unseen partner vocabulary.
- **T4, shared content raises likeness above `apart` — not held (`-0.116` vs `apart`, `+0.197` vs `none`).** `room_content` raised layer-25 likeness well above `none` (`+0.211` vs `+0.014`, and `+0.267` vs `-0.024` over turns 11 to 20) and nearly doubled `room_rhythm` (`+0.211` vs `+0.109`), but `apart` happened to align even higher (`+0.327`) because both isolated pushed chains settled into parallel architectural/sensory grooves at this seed pair.
- **T5, words from the unseen partner — borderline (`+0.010` vs `none`, `+0.028` vs `apart`).** `partner_words(room_content)` was `0.101` against `0.091` in `none` (`+0.010`, right on the `0.01` boundary) and `0.073` in `apart` (`+0.028`), echoing the `+0.0135` unseen-vocabulary transfer found in the three-seed controls' `foreign_coupled` arm.
- **T6, descriptive (`we/us/our` and markers).** `"We/us/our"` per 100 words was lowest in `apart` (`0.97`), `1.30` in `none`, `1.62` in `room_rhythm`, and `1.97` in `room_content`. Within `room_rhythm`, the synchronized deep trough on turns 16 to 18 (`push = 0.017` for A, `0.032` for B) followed by the shared rise on turns 19 to 20 coincided with `I feel` and `"I"` turns (`6` `I feel` + `2` `"I"` turns across A and B vs `1` `I feel` + `1` `"I"` turn in `apart`).
