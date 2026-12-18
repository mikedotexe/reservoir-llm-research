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
