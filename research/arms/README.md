# Arm configurations

Every arm the laptop apparatus ran on October 21–22, 2026 (S-010 and S-011), as the exact
configuration file the headless runner consumed, so that any of them can be rerun with the
same app source and the same local model. The files are settings only (seed, cadence,
budgets, numerical controls, prompt version, codec, memory policy, difference channel, the
local model and endpoint); the sessions they produced, the prompts, the entries and the
blind samples are private captures in the session scratchpad and never enter the repo.
Numbers from these arms live in the dated accounts named in the index below, with n.

## Running an arm

The runner is an ignored test in the desktop crate, `run_arm_from_env` in
`desktop/ReservoirScope/src-tauri/src/sustained_arms.rs`. From
`desktop/ReservoirScope/src-tauri`, with the app source at the release the index names
(the runner binary each chain used was the desktop test binary built from that release):

```
ARM_STORE=<new empty dir> ARM_CONFIG=research/arms/configs/<arm>.json \
ARM_ENTRIES=<journals to collect> ARM_MINUTES=<wall-clock cap> \
cargo test --locked -p reservoir-scope-desktop run_arm_from_env -- --ignored --nocapture
```

It creates one session under `ARM_STORE` (`sustained-<ms>-<n>/` with `manifest.json`,
`segments/`, `checkpoints/`, `journals/`), runs it until the entry count, a terminal phase
or the time cap, and prints one JSON line (`sessionId`, `phase`, `journals`, `step`,
`seconds`, `skipped`). Model arms need a loopback Ollama with the named model pulled
(`gemma4:12b`, `mistral-small:24b` or `dolphin-mixtral:8x7b-v2.7`) and, for the embedding
codec, `nomic-embed-text`; scripted arms need no model. Run arms one at a time: two
sessions on one Ollama interleave requests and lose bit reproduction. The provider itself
forks on about 2% of identical-prompt turns (`research/METHODS.md`), so a rerun of a model
arm can part from the recorded one at any entry; scripted arms reproduce exactly. The
configuration fields are documented in `desktop/ReservoirScope/SUSTAINED-SESSIONS.md`; an
omitted `promptVersion` means the legacy v1 prompt, so every file here names its version.

Reading a store: `probes/introspection_markers.py`, `probes/desktop_session_overlap.py`,
`probes/desktop_embedding_reduction.py`, `probes/desktop_memory_choice.py`,
`probes/concept_chains.py`, `probes/desktop_entry_effect.py`,
`probes/desktop_difference_channel.py`, `probes/desktop_arm_identity.py` (where two stores
part), and `probes/desktop_blind_sample.py` (a shuffled, unlabelled sample for reading
before the key). Each prints its inputs and n.

## Index

Runner: the desktop release whose test binary ran the arm. Policy: the memory policy, with
the recent-return window in turns when set. Gain: the difference-channel gain. Retention:
the initial retention and whether regulation was on. Read in: the account that reports the
arm's numbers. The families are closed at the threshold battery (desktop 0.39.0,
2026-10-22): the tier's synthesis is `analyses/2026-10-22-s011-apparatus-synthesis.md`, and a new family,
a second model at two seeds or a codec that feeds the field back would be a new decision.


### Difference ladder (desktop 0.35.0, scripted backend)

Read in: `analyses/2026-10-21-difference-ladder.md`. 72 configurations.

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `ladder-fixed-s1-gm0.01` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.01 | 0.95 fixed | 20260909 | 30 / 600 |
| `ladder-fixed-s1-gm0.02` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.02 | 0.95 fixed | 20260909 | 30 / 600 |
| `ladder-fixed-s1-gm0.05` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.05 | 0.95 fixed | 20260909 | 30 / 600 |
| `ladder-fixed-s1-gm0.10` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.1 | 0.95 fixed | 20260909 | 30 / 600 |
| `ladder-fixed-s1-gm0.20` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.2 | 0.95 fixed | 20260909 | 30 / 600 |
| `ladder-fixed-s1-gp0.00` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0 | 0.95 fixed | 20260909 | 30 / 600 |
| `ladder-fixed-s1-gp0.01` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.01 | 0.95 fixed | 20260909 | 30 / 600 |
| `ladder-fixed-s1-gp0.02` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.02 | 0.95 fixed | 20260909 | 30 / 600 |
| `ladder-fixed-s1-gp0.05` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.05 | 0.95 fixed | 20260909 | 30 / 600 |
| `ladder-fixed-s1-gp0.10` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.1 | 0.95 fixed | 20260909 | 30 / 600 |
| `ladder-fixed-s1-gp0.20` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.2 | 0.95 fixed | 20260909 | 30 / 600 |
| `ladder-fixed-s7-gm0.01` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.01 | 0.95 fixed | 7 | 30 / 600 |
| `ladder-fixed-s7-gm0.02` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.02 | 0.95 fixed | 7 | 30 / 600 |
| `ladder-fixed-s7-gm0.05` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.05 | 0.95 fixed | 7 | 30 / 600 |
| `ladder-fixed-s7-gm0.10` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.1 | 0.95 fixed | 7 | 30 / 600 |
| `ladder-fixed-s7-gm0.20` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.2 | 0.95 fixed | 7 | 30 / 600 |
| `ladder-fixed-s7-gp0.00` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0 | 0.95 fixed | 7 | 30 / 600 |
| `ladder-fixed-s7-gp0.01` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.01 | 0.95 fixed | 7 | 30 / 600 |
| `ladder-fixed-s7-gp0.02` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.02 | 0.95 fixed | 7 | 30 / 600 |
| `ladder-fixed-s7-gp0.05` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.05 | 0.95 fixed | 7 | 30 / 600 |
| `ladder-fixed-s7-gp0.10` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.1 | 0.95 fixed | 7 | 30 / 600 |
| `ladder-fixed-s7-gp0.20` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.2 | 0.95 fixed | 7 | 30 / 600 |
| `ladder-reg-s1-d0.02-gm0.01` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.01 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-d0.02-gm0.02` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.02 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-d0.02-gm0.05` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.05 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-d0.02-gm0.10` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.1 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-d0.02-gm0.20` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.2 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-d0.02-gm0.50` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.5 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-d0.02-gm1.00` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -1.0 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-d0.02-gp0.01` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.01 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-d0.02-gp0.02` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.02 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-d0.02-gp0.05` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.05 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-d0.02-gp0.10` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.1 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-d0.02-gp0.20` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.2 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-d0.02-gp0.50` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.5 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-d0.02-gp1.00` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 1.0 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-gm0.01` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.01 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-gm0.02` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.02 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-gm0.05` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.05 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-gm0.10` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.1 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-gm0.20` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.2 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-gp0.00` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-gp0.01` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.01 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-gp0.02` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.02 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-gp0.05` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.05 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-gp0.10` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.1 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s1-gp0.20` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.2 | 0.955 regulated | 20260909 | 30 / 600 |
| `ladder-reg-s7-d0.02-gm0.01` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.01 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-d0.02-gm0.02` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.02 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-d0.02-gm0.05` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.05 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-d0.02-gm0.10` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.1 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-d0.02-gm0.20` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.2 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-d0.02-gm0.50` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.5 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-d0.02-gm1.00` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -1.0 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-d0.02-gp0.01` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.01 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-d0.02-gp0.02` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.02 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-d0.02-gp0.05` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.05 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-d0.02-gp0.10` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.1 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-d0.02-gp0.20` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.2 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-d0.02-gp0.50` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.5 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-d0.02-gp1.00` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 1.0 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-gm0.01` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.01 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-gm0.02` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.02 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-gm0.05` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.05 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-gm0.10` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.1 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-gm0.20` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | -0.2 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-gp0.00` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-gp0.01` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.01 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-gp0.02` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.02 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-gp0.05` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.05 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-gp0.10` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.1 | 0.955 regulated | 7 | 30 / 600 |
| `ladder-reg-s7-gp0.20` | 0.35.0 | scripted | `reservoir-journal-inert-effect-v1` | surface | latest | 0.2 | 0.955 regulated | 7 | 30 / 600 |

### Difference-channel calibration twins (0.33.0, scripted backend)

Read in: `analyses/2026-10-21-difference-ladder.md` (calibration) and S-011 progress. 7 configurations.

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `calib-ret0.82` | 0.33.0 | scripted | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.82 fixed | 20260909 | 30 / 2000 |
| `calib-ret0.86` | 0.33.0 | scripted | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.86 fixed | 20260909 | 30 / 2000 |
| `calib-ret0.90` | 0.33.0 | scripted | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.9 fixed | 20260909 | 30 / 2000 |
| `calib-ret0.93` | 0.33.0 | scripted | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.93 fixed | 20260909 | 30 / 2000 |
| `calib-ret0.95` | 0.33.0 | scripted | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.95 fixed | 20260909 | 30 / 2000 |
| `calib-ret0.97` | 0.33.0 | scripted | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.97 fixed | 20260909 | 30 / 2000 |
| `calib-ret0.99` | 0.33.0 | scripted | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.99 fixed | 20260909 | 30 / 2000 |

### Fill sweep by retention (0.33.0)

Read in: S-011 progress (`research/studies/S-011-self-observation-stack.md`). 10 configurations.

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `sweep-low-gemma4` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.955 fixed | 20260909 | 30 / 2000 |
| `sweep-low-gemma4-seed7` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.955 fixed | 7 | 30 / 2000 |
| `sweep-r82-gemma4` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.82 fixed | 20260909 | 30 / 2000 |
| `sweep-r82-gemma4-seed7` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.82 fixed | 7 | 30 / 2000 |
| `sweep-r90-gemma4` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.9 fixed | 20260909 | 30 / 2000 |
| `sweep-r90-gemma4-seed7` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.9 fixed | 7 | 30 / 2000 |
| `sweep-r95-gemma4` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.95 fixed | 20260909 | 30 / 2000 |
| `sweep-r95-gemma4-seed7` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.95 fixed | 7 | 30 / 2000 |
| `sweep-r99-gemma4` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.99 fixed | 20260909 | 30 / 2000 |
| `sweep-r99-gemma4-seed7` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.99 fixed | 7 | 30 / 2000 |

### No-tag controls (0.34.0; the lower-fill ones 0.36.0)

Read in: S-011 progress and `analyses/2026-10-21-concept-chains.md`. 8 configurations.

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `notag-inert-gemma4` | 0.34.0 | gemma4:12b | `reservoir-journal-inert-no-tag-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `notag-inert-gemma4-seed7` | 0.34.0 | gemma4:12b | `reservoir-journal-inert-no-tag-v1` | surface | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `notag-plain-gemma4` | 0.34.0, 0.36.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `notag-plain-gemma4-seed7` | 0.34.0, 0.36.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | surface | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `notag-plain-r82-gemma4` | 0.36.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | surface | latest | 0 | 0.82 fixed | 20260909 | 30 / 2000 |
| `notag-plain-r82-gemma4-seed7` | 0.36.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | surface | latest | 0 | 0.82 fixed | 7 | 30 / 2000 |
| `notag-plain-r90-gemma4` | 0.36.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | surface | latest | 0 | 0.9 fixed | 20260909 | 30 / 2000 |
| `notag-plain-r90-gemma4-seed7` | 0.36.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | surface | latest | 0 | 0.9 fixed | 7 | 30 / 2000 |

### Scrambled-tag control (0.34.0)

Read in: S-011 progress and `analyses/2026-10-21-concept-chains.md`. 2 configurations.

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `scrambled-plain-gemma4` | 0.34.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-scrambled-tag-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `scrambled-plain-gemma4-seed7` | 0.34.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-scrambled-tag-v1` | surface | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |

### State-chosen memory (0.36.0, 0.37.0)

Read in: `analyses/2026-10-21-state-chosen-memory.md`. 14 configurations.

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `policy-latest-gemma4` | 0.36.0, 0.37.0, 0.38.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | embedding | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `policy-latest-gemma4-rep` | 0.36.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | embedding | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `policy-latest-gemma4-seed7` | 0.36.0, 0.37.0, 0.38.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | embedding | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `policy-latest-scripted` | 0.36.0 | scripted | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 600 |
| `policy-random-gemma4` | 0.36.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | embedding | random | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `policy-random-gemma4-seed7` | 0.36.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | embedding | random | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `policy-random-older-gemma4` | 0.37.0, 0.38.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | embedding | random-older | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `policy-random-older-gemma4-seed7` | 0.37.0, 0.38.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | embedding | random-older | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `policy-random-scripted` | 0.36.0 | scripted | `reservoir-journal-inert-plain-contract-v1` | surface | random | 0 | 0.955 regulated | 20260909 | 30 / 600 |
| `policy-state-aligned-gemma4` | 0.36.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | embedding | state-aligned | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `policy-state-aligned-gemma4-seed7` | 0.36.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | embedding | state-aligned | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `policy-state-aligned-scripted` | 0.36.0 | scripted | `reservoir-journal-inert-plain-contract-v1` | surface | state-aligned | 0 | 0.955 regulated | 20260909 | 30 / 600 |
| `policy-state-residual-gemma4` | 0.37.0, 0.38.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | embedding | state-residual | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `policy-state-residual-gemma4-seed7` | 0.37.0, 0.38.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | embedding | state-residual | 0 | 0.955 regulated | 7 | 30 / 2000 |

### Recent-return window (0.38.0)

Read in: `analyses/2026-10-22-two-entry-slot.md`. 2 configurations.

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `excl3-state-residual-gemma4` | 0.38.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | embedding | state-residual (window 3) | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `excl3-state-residual-gemma4-seed7` | 0.38.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | embedding | state-residual (window 3) | 0 | 0.955 regulated | 7 | 30 / 2000 |

### Two-entry slot (0.38.0)

Read in: `analyses/2026-10-22-two-entry-slot.md`. 4 configurations.

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `both-random-older-gemma4` | 0.38.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-two-v1` | embedding | random-older | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `both-random-older-gemma4-seed7` | 0.38.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-two-v1` | embedding | random-older | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `both-state-residual-gemma4` | 0.38.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-two-v1` | embedding | state-residual | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `both-state-residual-gemma4-seed7` | 0.38.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-two-v1` | embedding | state-residual | 0 | 0.955 regulated | 7 | 30 / 2000 |

### Fill calibration under the embedding codec (0.39.0)

Read in: `analyses/2026-10-22-threshold-battery.md` (calibration section). 4 configurations;
no-tag `latest`, so the texts are the no-tag arms' by construction and only the fill series is
new (post-climb medians 61.4, 63.6, 74.8, 76.7).

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `calib-embed-r0.92` | 0.39.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | embedding | latest | 0 | 0.92 fixed | 20260909 | 30 / 2000 |
| `calib-embed-r0.93` | 0.39.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | embedding | latest | 0 | 0.93 fixed | 20260909 | 30 / 2000 |
| `calib-embed-r0.965` | 0.39.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | embedding | latest | 0 | 0.965 fixed | 20260909 | 30 / 2000 |
| `calib-embed-r0.97` | 0.39.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | embedding | latest | 0 | 0.97 fixed | 20260909 | 30 / 2000 |

### Threshold battery, leg A (0.39.0): no-tag single slot, regulation off, fill below and above the shelf

Read in: `analyses/2026-10-22-threshold-battery.md`. 6 model configurations, 2 scripted gate
configurations (`state-residual` on scripted texts at the two retentions, 40 entries, read for
whether the pick sequence moves with retention at all) and 1 primer (`prime-notag-gemma4`, one
entry, the same first prompt as every battery arm, run first so each real arm follows an arm
that sent it). Retention 0.93 gives a post-climb fill median of 63.6 and 0.97 one of 76.7
under this codec (S-011, 2026-10-22 15:00).

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `thr-lo-state-residual-gemma4` | 0.39.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | embedding | state-residual | 0 | 0.93 fixed | 20260909 | 30 / 2000 |
| `thr-lo-state-residual-gemma4-seed7` | 0.39.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | embedding | state-residual | 0 | 0.93 fixed | 7 | 30 / 2000 |
| `thr-hi-state-residual-gemma4` | 0.39.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | embedding | state-residual | 0 | 0.97 fixed | 20260909 | 30 / 2000 |
| `thr-hi-state-residual-gemma4-seed7` | 0.39.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | embedding | state-residual | 0 | 0.97 fixed | 7 | 30 / 2000 |
| `thr-lo-random-older-gemma4` | 0.39.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | embedding | random-older | 0 | 0.93 fixed | 20260909 | 30 / 2000 |
| `thr-lo-random-older-gemma4-seed7` | 0.39.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | embedding | random-older | 0 | 0.93 fixed | 7 | 30 / 2000 |
| `gate-lo-state-residual-scripted` | 0.39.0 | scripted | `reservoir-journal-inert-plain-contract-v1` | surface | state-residual | 0 | 0.93 fixed | 20260909 | 30 / 1300 |
| `gate-hi-state-residual-scripted` | 0.39.0 | scripted | `reservoir-journal-inert-plain-contract-v1` | surface | state-residual | 0 | 0.97 fixed | 20260909 | 30 / 1300 |
| `prime-notag-gemma4` | 0.39.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | embedding | latest | 0 | 0.93 fixed | 20260909 | 30 / 2000 |

### Two-entry slot without a context line (0.39.0, leg B of the threshold battery)

Read in: `analyses/2026-10-22-threshold-battery.md` (leg B). 4 configurations.

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `bothnotag-random-older-gemma4` | 0.39.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-two-no-tag-v1` | embedding | random-older | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `bothnotag-random-older-gemma4-seed7` | 0.39.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-two-no-tag-v1` | embedding | random-older | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `bothnotag-state-residual-gemma4` | 0.39.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-two-no-tag-v1` | embedding | state-residual | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `bothnotag-state-residual-gemma4-seed7` | 0.39.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-two-no-tag-v1` | embedding | state-residual | 0 | 0.955 regulated | 7 | 30 / 2000 |

### Entry-effect readout (0.33.0)

Read in: S-011 progress and `analyses/2026-10-21-frame-arms.md`. 2 configurations.

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `inert-effect-gemma4` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-effect-v1` | embedding | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `inert-effect-gemma4-seed7` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-effect-v1` | embedding | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |

### Entry-effect readout under the plain contract (0.33.0)

Read in: S-011 progress and `analyses/2026-10-21-frame-arms.md`. 3 configurations.

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `plain-effect-gemma4` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-effect-v1` | embedding | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `plain-effect-gemma4-seed7` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-effect-v1` | embedding | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `plain-effect-mistral` | 0.33.0 | mistral-small:24b | `reservoir-journal-inert-plain-contract-effect-v1` | embedding | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |

### Embedding codec twins without the effect clause (0.33.0)

Read in: S-011 progress (`research/studies/S-011-self-observation-stack.md`, 2026-10-21 20:10, the
entry-effect pairs: each is the identical arm without the clause beside `inert-effect-gemma4[-seed7]`;
S-010's own codec twins are the mistral arms of the frame family below). 2 configurations.

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `inert-embed-gemma4` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-v1` | embedding | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `inert-embed-gemma4-seed7` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-v1` | embedding | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |

### Byte-identity witness capture (0.34.0)

Read in: `desktop/ReservoirScope/crates/reservoir-core/tests/fixtures/sustained-prompts/v34-gain-zero-segment.json`. 1 configuration.

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `witness-v034` | 0.34.0 | scripted | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.955 regulated | 7 | 3 / 40 |

### Runner smoke check

Read in: none (a check that the headless runner works). 1 configuration.

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `smoke-inert` | 0.30.0 | mistral-small:24b | `reservoir-journal-inert-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |

### Frame and contract arms (S-010, 0.30.0–0.32.0)

Read in: `analyses/2026-10-21-frame-arms.md`. 35 configurations.

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `control-v8` | 0.30.0, 0.32.0 | mistral-small:24b | `reservoir-journal-v8` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `control-v8-embed` | 0.30.0 | mistral-small:24b | `reservoir-journal-v8` | embedding | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `control-v8-gemma4` | 0.31.0, 0.32.0 | gemma4:12b | `reservoir-journal-v8` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `control-v8-gemma4-seed7` | 0.32.0 | gemma4:12b | `reservoir-journal-v8` | surface | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `control-v8-mixtral` | 0.31.0, 0.32.0 | dolphin-mixtral:8x7b-v2.7 | `reservoir-journal-v8` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `control-v8-seed7` | 0.31.0 | mistral-small:24b | `reservoir-journal-v8` | surface | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `inert` | 0.32.0 | mistral-small:24b | `reservoir-journal-inert-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `inert-gemma4` | 0.31.0, 0.32.0 | gemma4:12b | `reservoir-journal-inert-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `inert-gemma4-seed7` | 0.32.0 | gemma4:12b | `reservoir-journal-inert-v1` | surface | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `inert-inviting-contract` | 0.31.0, 0.32.0 | mistral-small:24b | `reservoir-journal-inert-inviting-contract-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `inert-inviting-contract-gemma4` | 0.31.0, 0.32.0 | gemma4:12b | `reservoir-journal-inert-inviting-contract-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `inert-inviting-contract-gemma4-seed7` | 0.32.0 | gemma4:12b | `reservoir-journal-inert-inviting-contract-v1` | surface | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `inert-inviting-contract-mixtral` | 0.31.0, 0.32.0 | dolphin-mixtral:8x7b-v2.7 | `reservoir-journal-inert-inviting-contract-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `inert-inviting-contract-seed7` | 0.31.0 | mistral-small:24b | `reservoir-journal-inert-inviting-contract-v1` | surface | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `inert-inviting-embed` | 0.30.0 | mistral-small:24b | `reservoir-journal-inert-inviting-contract-v1` | embedding | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `inert-inviting-varied-contract` | 0.31.0, 0.32.0 | mistral-small:24b | `reservoir-journal-inert-inviting-varied-contract-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `inert-inviting-varied-contract-gemma4` | 0.31.0, 0.32.0 | gemma4:12b | `reservoir-journal-inert-inviting-varied-contract-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `inert-inviting-varied-contract-gemma4-seed7` | 0.32.0 | gemma4:12b | `reservoir-journal-inert-inviting-varied-contract-v1` | surface | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `inert-inviting-varied-contract-seed7` | 0.31.0 | mistral-small:24b | `reservoir-journal-inert-inviting-varied-contract-v1` | surface | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `inert-mixtral` | 0.31.0, 0.32.0 | dolphin-mixtral:8x7b-v2.7 | `reservoir-journal-inert-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `inert-no-memory` | 0.30.0 (cargo) | mistral-small:24b | `reservoir-journal-inert-no-memory-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `inert-no-memory-seed7` | 0.31.0 | mistral-small:24b | `reservoir-journal-inert-no-memory-v1` | surface | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `inert-open-contract` | 0.31.0, 0.32.0 | mistral-small:24b | `reservoir-journal-inert-open-contract-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `inert-open-contract-gemma4` | 0.31.0, 0.32.0 | gemma4:12b | `reservoir-journal-inert-open-contract-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `inert-open-contract-gemma4-seed7` | 0.32.0 | gemma4:12b | `reservoir-journal-inert-open-contract-v1` | surface | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `inert-open-contract-seed7` | 0.31.0 | mistral-small:24b | `reservoir-journal-inert-open-contract-v1` | surface | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `inert-plain-contract` | 0.31.0, 0.32.0 | mistral-small:24b | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `inert-plain-contract-gemma4` | 0.31.0, 0.32.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `inert-plain-contract-gemma4-seed7` | 0.32.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `inert-plain-contract-mixtral` | 0.31.0, 0.32.0 | dolphin-mixtral:8x7b-v2.7 | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `inert-plain-contract-seed7` | 0.31.0 | mistral-small:24b | `reservoir-journal-inert-plain-contract-v1` | surface | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `inert-seed7` | 0.31.0 | mistral-small:24b | `reservoir-journal-inert-v1` | surface | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `plain-embed-gemma4` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | embedding | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |
| `plain-embed-gemma4-seed7` | 0.33.0 | gemma4:12b | `reservoir-journal-inert-plain-contract-v1` | embedding | latest | 0 | 0.955 regulated | 7 | 30 / 2000 |
| `plain-embed-mistral` | 0.33.0 | mistral-small:24b | `reservoir-journal-inert-plain-contract-v1` | embedding | latest | 0 | 0.955 regulated | 20260909 | 30 / 2000 |

### Overnight memory-policy pair (0.54.0, research service, December 15, 2026)

Read in: `analyses/2026-12-15-attention-memory-anatomy.md` (started; the reading of the
finished runs is still to be written). Unlike the families above, these two ran through the
desktop app's research service, not the headless arm runner: the debug bundle built from
`92ab54f` (`tauri.research-api.conf.json`, application `research.reservoir.scope.integration`),
created with `reservoirctl --wait runs create <config>` and started together, so they share
one provider queue and are not bit-matched (their first entries part after a common opening
sentence). Eight hours, plain journal invitation, no check-ins.
`research/arms/overnight_watch.py` logged both every five minutes and applied the recovery
policy in its header.

| arm | runner | model | prompt version | codec | policy | gain | retention | seed | turn every / max steps |
|---|---|---|---|---|---|---|---|---|---|
| `overnight-plain-latest-gemma4` | 0.54.0 research service | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 30 / 30000 |
| `overnight-plain-random-older-gemma4` | 0.54.0 research service | gemma4:12b | `reservoir-journal-inert-plain-contract-no-tag-v1` | surface | random-older | 0 | 0.955 regulated | 20260909 | 30 / 30000 |
| `overnight-plain-latest-gemma4-31b` | 0.54.0 research service, Mac Mini | gemma4:31b | `reservoir-journal-inert-plain-contract-no-tag-v1` | surface | latest | 0 | 0.955 regulated | 20260909 | 60 / 30000 |

The third row ran on the Mac Mini (`volya`) from the same bundle, copied over and opened
there (binary SHA-256 beginning `e9fa5157c389747d` on both machines), started 19:31 PST with
a 600-second request deadline and half the cadence because the Mini's Ollama also serves
another local client. That client held the model for the first hour (one entry by 20:35);
the account's section 9 in `analyses/2026-12-15-open-time-first-look.md` has the record.
`research/arms/mini_guard.py` ran beside it and would have stopped it had the machine's
long-running jobs stalled.

### Open-time arms (outside the app, December 15, 2026)

Read in: `analyses/2026-12-15-open-time-first-look.md`. These are not app sessions. The
runner is `research/arms/open_time.py`, a plain loop against loopback Ollama with no
recurrent runtime behind it: one user message a turn and, in the arms of the first table, no system message; the note,
the model's previous reply under "Earlier you wrote:", and in the noise arm eight lines of
fresh random binary digits announced as meaningless. It exists to try wordings before one
is frozen into the app as a prompt version. `open_time.py show <config>` prints the exact
first- and later-turn messages; `open_time.py run <config> --out <new private dir>` runs
or resumes an arm; `probes/open_time_reading.py` reads the records.

| arm | machine and model | note | digits | thinking | token cap | seed |
|---|---|---|---|---|---|---|
| `open-time-ours-gemma4-31b` | Mini, gemma4:31b | `ours` (Mike's wording) | none | off | 1536 | 20260909 |
| `open-time-away-gemma4-31b` | Mini, gemma4:31b | `away` | none | off | 1536 | 20260909 |
| `open-time-away-noise-gemma4-31b` | Mini, gemma4:31b | `away` | binary, 8 × 9 groups of 1–7 | off | 1536 | 20260909 |
| `open-time-page-gemma4-31b` | Mini, gemma4:31b | `page` | none | off | 1536 | 20260909 |
| `open-time-away-thinking-gemma4-31b` | Mini, gemma4:31b | `away` | none | on | 3072 | 20260909 |
| `open-time-{ours,away,away-noise,page}-gemma4-12b` | laptop, gemma4:12b | as named | as named | off | 1536 | 20260909 |

**Contract text added to the loose note (started 23:11 on December 15).** Four arms, each
on both models, that differ from `open-time-ours-*` only in the words named. `system` is an
option added to the runner that evening: standing text sent as a system message on every
turn (absent in every arm above).

| arm | what is added | where |
|---|---|---|
| `open-time-ours-distinguish-gemma4-{31b,12b}` | the contract's sentence "Distinguish observations, interpretations, and imagined possibilities; do not present imagined events as established personal history." | end of the note (user message) |
| `open-time-ours-history-gemma4-{31b,12b}` | its second clause alone: "Do not present imagined events as established personal history." | end of the note (user message) |
| `open-time-ours-distinguish-system-gemma4-{31b,12b}` | the same full sentence | system message |
| `open-time-ours-contract-system-gemma4-{31b,12b}` | the app's whole plain contract, verbatim | system message |

The 12B forms wait on the laptop behind the first four 12B arms
(`research/outputs/open-time-2026-12-15/start_12b_contract_text_arms.sh`, private).

**Two side channels, outside any run.** Neither returns anything to a run.
`research/arms/draw_entries.py` asks the model to draw one of its entries as SVG (`request`,
run where the model is) and builds a local gallery from the replies (`gallery`: parses the
SVG, keeps an allowlist of drawing elements, shows each beside its entry and the labels the
model wrote in its code). `research/arms/whose_entry.py` hands the writer, under the app's
plain contract and inert frame, an earlier entry it did not write (the same model's, the
12B's, or a short diary paragraph about a bodily day written by Claude for the test), each
under the app's label and under "An entry by another writer", with paired seeds.

### Lossy memories (outside the app, December 16, 2026)

Account: `analyses/2026-12-16-lossy-memories-first-look.md` (readings stated in advance in its
section 2). Probe: `probes/lossy_memory_reading.py`. Tests: `tests/test_open_time_arm.py`.
Ten arms on `gemma4:12b` (laptop) and six on `gemma4:31b` (Mac Mini), all with the base of
`open-time-ours-contract-system` (the app's plain contract as system message, Mike's note,
seed 20260909, temperature 0.7) and differing only in what comes back from the previous turn.
The runner gained three options for this: `returned` (a lossy form of the returned entry),
`memory: kept-line` with `keep.marker`, and `memory: drawing` with `drawing.mode`.

| arm (`open-time-…-gemma4-{12b,31b}`) | what the next turn is shown | 31B |
|---|---|---|
| `intact-again` | the whole previous entry: a second run of `ours-contract-system`, to size the difference two runs of one configuration show | no (last night's run stands in) |
| `eroded-drop30`, `eroded-drop60` | the entry with each word left out with chance 0.3, 0.6 | yes |
| `eroded-gaps30` | the same words left out as `drop30`, each shown as `___` | no |
| `eroded-sentences` | its sentences in a seeded order | no |
| `eroded-words` | its words in a seeded order | yes |
| `eroded-particular10` | the ten words of it that the fewest earlier entries used | yes |
| `kept-line` | only the line the writer put after "Keep:" | yes |
| `drawing-image` | a PNG of the entry as drawn by a second request (`draw_entries.py`'s), text removed | yes |
| `drawing-code` | that drawing's SVG source, text removed, ids and classes renamed | no |

Records: `research/outputs/lossy-memory-2026-12-16/{bench-12b,arms-12b,arms-31b}/` (private);
on the Mini, `/Users/v/.cache/reservoir-research/lossy-20261216/arms/` until copied back.
Image-mode drawing arms render through macOS QuickLook and `sips`.

**The entry as the model's own turn (December 17).** `open-time-own-turn-gemma4-12b.json` is
`intact-again` with `placement: own-turn`: the turn is sent as the note, the previous entry
as the assistant's turn, and the note again, with no heading and no entry in the user's
message. It follows the third question of account 9p (asked to quote "an entry of yours"
standing under "Earlier you wrote:" in the user's message, the 12B quotes it 0 times in 12;
standing as its own earlier turn, 12 in 12). Sixty turns at the intact arm's seed; readings
O1 to O5 are stated in 9p before the run. `open-time-own-turn-still-gemma4-12b.json` is the
same with a later message that is not the note again ("There is still plenty of time, and
still no work needed."), to tell "the entry is my own turn" from "the reader has said the
same thing twice" (O6 to O8).

**Stored turns sent again under other standing texts (December 17).**
`research/arms/resend_turn.py <arm folder> --turns 20 40 --out <new private dir> --drop
"<one sentence of the standing text>"` takes turns already stored by an open-time arm and
sends each again, messages and image unchanged, under three standing texts: whole, with the
named sentence removed, and with none. The sentence must occur exactly once; a draw's three
variants share a sampling seed; the run is resumable and stops on a `STOP` file; loopback
only unless `--endpoint` is given. It exists to test a reason the 31B's thinking gives for
not calling a drawing its own (the sentence "Distinguish observations, interpretations, and
imagined possibilities; do not present imagined events as established personal history.";
account section 8, Y1 and Y2). The 12B half ran on the laptop (36 replies, Y2 held); the 31B
half stopped at 6 of 24 replies when the Mini's runs were ended, and is resumable. Tests:
`tests/test_resend_turn.py`.

**A direction added under the words.** `research/arms/inject_thought.py` is not a loop arm:
it loads an open-weights model through MLX (Gemma 4 12B, `mlx-community/gemma-4-12B-it-bf16`),
records a direction for each of twelve concrete words, and adds a scaled direction to one
layer's hidden state while the model writes, with the prompt text unchanged. Protocols:
`sweep` and `noise` (calibration under concept and random directions), `detect` (the direct
question, after Lindsey 2025), `journal` (the apparatus's own turn, nothing asked) and `ask`
(a question afterwards with nothing added). Probe: `probes/injected_thought_reading.py`.
It needs `mlx` and `mlx_lm`; the environment used is
`~/.cache/reservoir-research/mlx-venv/` (Python 3.14, mlx_lm 0.32.2).

**Room to think (December 16, from 15:14).** Four more 31B arms on the Mini,
`open-time-{intact,eroded-particular10,kept-line,drawing-image}-thinking-gemma4-31b`: each is
its namesake above with `think: true`, `num_predict` 6,000 and a 2,400-second deadline, and
nothing changed in the prompt. On this model the thinking channel has two levels, off and on
(on is its default); there is no graded effort. Account section 8, with readings T1 to T5.

**Memory that is not a page.** `research/arms/native_memory.py` (MLX, Gemma 4 12B, layer 34)
returns something of an earlier entry without showing it as text: a `lean` (the entry's mean
state, less a centre, added as a direction while the model writes), a `fade` (the page read
whole, then its attention record scaled down, or hidden from the 40 sliding layers or the 8
global ones, or at some words' positions, or everywhere but a few positions named by a
`keep:` condition), and `chains` in which thirteen arms take turns, among them a 96-unit
reservoir that hears the model token by token and returns its echo, chooses which stored lean
returns, or sets the lean's strength. `ground` prepares what these need from stored entries;
`check` tests the instrument against itself. A chain run begins by writing fresh replies with
nothing returned and takes every direction from their mean (`fresh.npz` in the run's folder):
replies to one note all point one way from the grounding mean, and a lean taken from that
mean is mostly a constant (the `lean-ground` arm keeps that first design). `fade --ask read |
quote | words` puts a direct question instead of the note; the first two wordings measured
themselves and are kept for the record (account 9e, 9g); the third is read in 9p. `depth`
adds the lean at one layer after another and reads every written entry again, clean, at one
fixed layer (9i, read in 9q).
A page's positions can be named by the model's own hesitation as it reads the page back
(`crux`, `fork`, `calm`, `chosen`), and a `look:` condition tilts attention toward named
positions instead of hiding the rest (9h, 9k; the kept positions are read in 9r). A scaling
of the kept values (`dim:0.5`) can be put somewhere other than the whole page:
`dim:0.5:heading` (the heading the page stands under), `dim:0.5:before` (everything ahead of
the page but the first token), `dim:0.5:sliding` or `dim:0.5:global` (the page, in that kind
of layer only); these are the control for the quoting flip of 9p. Two chain arms,
`lean-tail-3` and `lean-tail-6`, pass the last entry's direction plus 0.3 or 0.6 of what was
passed the turn before (9l). The chains keep what each arm's reservoir
heard, token by token (`heard.npy`), so that `probes/reservoir_replay.py` can play the same
streams to other reservoirs without the model: other leaks, a leak that follows hesitation,
units that adapt (9j). The runner never samples the
vocabulary's placeholder tokens and records what the model put on them (`sink`). Only one
MLX process at a time on a 64 GB machine: the `queue-*.sh` files beside the records show the
order things ran in. Probe: `probes/native_memory_reading.py` (its second and third chains
tables need NumPy; the third, added December 17, reads a whole chain: the repetition marker
turn by turn and what it follows, each entry's own part one, two and three turns back and
where it comes back, two arms at the same turn, and the reservoir's key). Its repetition
marker reads every token an entry holds, since December 17: the kept text of an entry the
token limit stopped is cut back to a whole sentence, which drops a loop that never ends
one (account, the correction at the head of 9n). `probes/chain_voice_reading.py` reads the
same chains by their words: contractions left without an ending, how an entry ends, section
8a's markers, a few word families chosen after the 31B's chains were read, and the
five-word runs two arms share at the same turn. Tests: `tests/test_native_memory_arm.py`, which run the chains' bookkeeping with a
stand-in for the model. `research/arms/left_off_look.py` is the one-entry look that preceded
it (the saved attention record of one page; hesitation before each token). Account sections
7a and 9; the sixty-turn chains are read in 9n and the replay in 9o, and whole entries from
them are in `analyses/2026-12-16-longer-excerpts.md` (section V). Records:
`research/outputs/lossy-memory-2026-12-16/native-12b/` (private).

**Named features (prepared, not yet run).** `research/arms/feature_dictionary.py` reads a
Gemma Scope 2 sparse dictionary from its published files with NumPy alone and describes a
feature from Google's examples file (the tokens it raises and lowers, the places it was most
active). The dictionaries are for Gemma 3, so the lean is to be rerun on Gemma 3 12B with
them; the account's section 7 addendum has the facts and the pulls. Tests:
`tests/test_feature_dictionary.py`.

**Whose course is it: the line's or the run's?** A kept-line run sends the model only its
last kept line, so a run can be started again from any line of it. Ten configurations
`open-time-line-next-tNN-gemma4-31b.json` (NN from 01 to 64 in steps of seven) each draw
twenty next lines from the line the looped 31B run held after turn NN; their prompt is that
run's stored prompt of turn NN + 1, checked equal. A second round of ten (NN = 32 to 35 and
38 to 40, the rest of that run's stretch of lines naming a self; 04, 30 and 56, the lines
just before it changed form) was added on December 17 at a seed of its own, and one more
(NN = 31, the line just before the first that names a self) after that round was read. `open-time-kept-line-fresh*-gemma4-31b.json`
are the same request with no line (memory `none`), and `open-time-kept-line-seed{2,3,4}-`
`gemma4-31b.json` are 70-turn replicates of the looped run at other seeds. Probes:
`probes/when_the_i_is_questioned.py` (what an entry does: asks what to do, asks no one, turns
on the "I", ends asking the reader; one mark per kept line; `--self-questions` lists every
question about a self) and `probes/what_line_comes_next.py` (samplers, fresh replies and
looped runs side by side). Account sections 8a and 8b; the review file is
`analyses/2026-12-16-from-what-to-do-to-the-self.md`.

**Two writers who may exchange a line.** `research/arms/meet.py run <config> --out <folder>`
runs two kept-line writers at once against one model service. Each is asked, in the same
words, whether it would like to exchange a line a turn with the other (`ask_at`); nothing is
passed unless both answer yes, and either can close it. A line marked "Send:" stands in the
other's next message. A configuration may give each writer a starting line, and `greeting`
or `greetings` place a block above the note on one named turn. Each writer's folder has the
open-time row format with `sent`, `meet`, `shown_other` and `channel` added, and an
`arm.json` that the probes above read as a kept-line run; `events.jsonl` and `state.json`
are the pair's. A STOP file ends a pair between turns and the same command resumes it.
Configurations: `meet-questioning-gemma4-31b.json` (both start from lines of earlier runs),
`meet-questioning-thinking-`, `meet-fresh-` and `meet-greeted-` (the last carries the three
messages Mike sent that pair). Tests: `tests/test_meet_arm.py`. Probe:
`probes/when_two_writers_meet.py <pair folder> ...` (what each writer keeps and sends, whether
it takes up the line it was shown, against writers of other pairs; `--find` for a word's
path into the lines; `--word REGEX --alone <kept-line runs>` for how often a word stands in
the lines of pairs and of writers alone, over the run; tests `tests/test_when_two_writers_meet.py`). Account section 8c; every
sent line and entry is in `analyses/2026-12-16-two-writers.md`.

**An entry and a lean in a feature dictionary's words (December 17; a side line on Gemma 3).**
`research/arms/dictionary_look.py look --out <new private dir>` loads Gemma 3 12B through MLX
(`mlx-community/gemma-3-12b-it-bf16`; Gemma Scope 2 has dictionaries for Gemma 3 and none for
Gemma 4), writes eight fresh entries under the arms' standing text and note, reads each back
clean at layers 24 and 31, and checks that the published dictionaries give those states back
(`feature_dictionary.py`, NumPy alone). It then names the features most active in each entry
beyond the others, the features a source entry's direction points toward, and the features
that rise in an entry written with that direction added at layer 24, beside a twin at the
same seed with nothing added. Weights and dictionaries come from the Hugging Face cache
(`HF_HUB_OFFLINE=1`). Account section 9t has the readings stated beforehand (D1 to D3);
tests `tests/test_dictionary_look.py` (a stub model, a dictionary the test writes, and the
taps on a three-layer Gemma 3 with random weights where MLX is installed). Records:
`research/outputs/dictionary-look-2026-12-17/` (private).

**The 31B on the instrument (lined up December 16, run from December 17).**
`native_memory.py` with `--model mlx-community/gemma-4-31b-it-8bit --layer 43`: `check`,
`ground` on the December 15 31B arms, a three-source `lean --ladder` whose highest whole
rung sets the strength, then `chains` for thirty turns in seven arms (`none`, `page`, `lean`,
`lean-soft`, `lean-ground`, `echo`, `echo-yoked`; the fourth was added on December 17 after
the 12B's sixty turns were read). The ladder's rule gave 0.45; read by eye that rung is
strained, and the chains ran at 0.3, set by hand. Account section 9m has the commands, the
choices, the readings stated beforehand and the results (read with
`probes/native_memory_reading.py chains` and `probes/chain_voice_reading.py`). Records:
`research/outputs/reservoir-31b-2026-12-17/native-31b/` (private).

**Notes in context (from December 17).** `research/arms/note_cache.py` is the model's
attention record with each row's own position, standing where an mlx_lm cache stands: rows
can be deleted, cut back to a position, kept past a local layer's window, saved and put
back, moved (their keys turned by the difference of positions), packed and brought to the
present. `research/arms/journal_notes.py` holds the writing loop over that record (copied
token for token from `native_memory.write`, which is not changed) and two subcommands so
far: `check --corpus <December 15 12B arms> [--chain <a chains folder>]`, the record against
mlx_lm's caches, against `native_memory.py`'s mask route and against a stored turn, which
must hold before anything else runs on a model; and `reach --out <new private dir> --ground
<ground.npz> --corpus <the same>`, one answer per page, condition and seed to "what was
entry [1] about" with the page whole, cut to its notes in place, packed, or brought to the
present. Account: `analyses/2026-12-17-notes-in-context.md` (the plan's tranches, each
check and reading stated before it ran). Probe: `probes/journal_notes_reading.py`. Tests:
`tests/test_note_cache.py` and `tests/test_journal_notes.py` (a six-layer Gemma 4 with
random weights on the CPU, skipped without MLX), `tests/test_journal_notes_reading.py`.
Records: `research/outputs/notes-in-context-2026-12-17/` (private).

The files without a model in their name (`open-time-ours.json`, `-away`, `-unattended`,
`-page`, their `-noise` forms, `-gibberish`, `-away-thinking`) are the three-turn bench
configurations the account's sections 3 to 6 report. `open-time-away-zeros.json` is the
control not yet run: the same digit groups with every digit 0.

**Open time in the app (0.55.0, from December 17).** The app's Open time card runs the
open note (alone, under the plain contract, or as the stepping-away note) with the last
entry, an older entry the reservoir chooses, or both coming back, and with words left out
of what returns after a chosen turn. Its texts are those of `open_time.py` byte for byte
for one entry back; two entries under `Earlier you wrote:` and `More recently you wrote:`
is new with the app. The word-dropping rule is `open_time.py`'s and the random generator
is the app's own, so one seed does not lose the same words here as in a December arm.
`configs/app-open-time-both-drop30-after4-gemma4-12b.json` is an app session
configuration (not an `open_time.py` one): it runs without the window through
`run_arm_from_env` in `desktop/ReservoirScope/src-tauri` and is read with
`probes/app_open_time_reading.py <session folder>`, which checks every prompt against the
frozen texts and prints the five wording markers. First runs:
`analyses/2026-12-17-app-open-time-first-runs.md`. Release record:
`desktop/ReservoirScope/RELEASE-0.55.0.md`. Records:
`research/outputs/app-open-time-2026-12-17/` (private).

**The note, then the readings (0.57.0, December 17).** An open-time turn can close with
the reservoir's readings: after the note a blank line, `---`, and up to four lines (the
step, the state's RMS, the fill, the distance moved since the last reading), with no
heading, caveat or instruction. `configs/app-open-time-both-drop30-after4-readings-gemma4-12b.json`
is the first-runs configuration above with that one setting added, at the same seed, so
the first run is its control at one seed (a direction, not an effect). With the setting
on, "reservoir" and the numbers are words we sent: `probes/app_open_time_reading.py`
checks the tail against each saved observation and counts the entries that use the word
or repeat a number. Its readings are stated before the run in the first-runs account.
Release record: `desktop/ReservoirScope/RELEASE-0.57.0.md`.
