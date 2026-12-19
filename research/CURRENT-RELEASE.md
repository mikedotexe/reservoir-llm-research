# Reservoir Scope · current candidates

**December 18 · Reservoir Scope 1.0.0 (`v1.0.0`, merged to `main`):**
Promotes the Open-Time desktop apparatus to **1.0.0** ([RELEASE-1.0.0.md](../desktop/ReservoirScope/RELEASE-1.0.0.md),
[FRIENDS-GUIDE.md](../desktop/ReservoirScope/FRIENDS-GUIDE.md)): auto-detected local Ollama
writing model and centered **`Start`** button on launch; **Coupled reservoir** (`Recommended`),
**Open room**, and **Stepping away** shortlist cards; orthogonal point-and-click toggles for
**System prompt** (`Standing text`, `Empty (off)`, `automated_message:\n  agenda: cancelled`),
**Turn note**, and **Coupling**; upper-right **Your saved runs** ledger; live mid-run
**Send a note** injection; **Prompts in use** live disclosure; and a resizable split-pane
**Reservoir** workspace with a large right **Entries** sidebar (`All` / `Moments`, `#Turn`
chips, one-click **Copy**, and full system/turn prompt evidence). Validated end-to-end on
Apple-silicon macOS with a 41-entry `gemma4:12b` Ollama run (`1201` steps, `39` Moments).
Historical frozen/sharing packages (0.39.0 S-011 instrument, 0.27.0 candidate 04, 0.54.0)
remain documented below.

**December 17 open time:** 0.55.0, merged into `main` on December 17, puts the
December open-time notes, words going missing and the reservoir's recall of an older
entry on the app's first screen, with a Progression panel. It is a development version:
not packaged, not a candidate. The frozen instrument (0.39.0), the sharing
candidate (0.27.0 candidate 04) and the 0.54.0 integration package below are unchanged.
[Release record](../desktop/ReservoirScope/RELEASE-0.55.0.md).
A screen pass over it, 0.55.1 (fewer folded regions, and a fix for an earlier session's
journal staying on screen), is on the local branch `scope-fewer-collapses`, not merged.
[Its record](../desktop/ReservoirScope/RELEASE-0.55.1.md).
On top of it, 0.57.0 adds two settings on the local branch `scope-note-then-readings`,
not merged: the reservoir's readings after an open-time note, under a line of three
hyphens, and words going missing as a tick under more invitations. Not yet run on a
model. [Its record](../desktop/ReservoirScope/RELEASE-0.57.0.md).

**November 16 API finalization:** macOS cold/warm deep-link dispatch passed for
the extracted 0.54.0 integration app; Mike authorized publishing merged `main`.
Notarization still needs a Developer ID identity and Apple credentials. Ongoing
experiments and the frozen/sharing candidates below remain unchanged.
[Finalization record](../desktop/ReservoirScope/RELEASE-0.54.0.md#november-16-finalization).

**November 15 API integration:** local 0.54.0 joins the agent API/CLI with the
completed 0.53.1 journal theme. Its isolated qualification includes scripted
multi-run workflows and three real-model responses with pause/resume, scheduled
growth and an exact prompt, CLI reads and verified export. The ad-hoc-signed macOS
package includes a standalone Python CLI. OS URL handoff remains unqualified;
this does not replace the sharing candidate or frozen instrument below.
[Package qualification](../desktop/ReservoirScope/RELEASE-0.54.0.md).

**November 15 UI preview:** local 0.53.1 adds a blue, line-based theme to the 0.53.0
model/run identity and entry-linked action strip in the journal-first layout.
Its separate native preview uses
copied history. The three active 0.51.0 model sessions retain their binaries and
settings. [Theme qualification](../desktop/ReservoirScope/RELEASE-0.53.1.md)
· [Action qualification](../desktop/ReservoirScope/RELEASE-0.53.0.md)
· [Layout qualification](../desktop/ReservoirScope/RELEASE-0.52.0.md).
This does not replace the sharing candidate or frozen instrument below.

**November 15 development note:** local 0.51.0 adds opt-in parameterized copied
experiments and immutable follow-up references. Its distinct native qualification
app is preserved and closed; the then-current 0.50.0 cohort was unchanged during
qualification and was subsequently stopped for fresh 0.51.0 sessions.
[Qualification and limits](../desktop/ReservoirScope/RELEASE-0.51.0.md).
The sharing candidate and frozen instrument below remain unchanged.

**November 15 development note:** the local 0.48.0 preview adds optional explicit
peer journal reading on top of 0.47.0's control feedback and Unicode admission.
It preserves earlier session contracts and independent study exports. See
[peer reading](../desktop/ReservoirScope/PEER-READING.md) and the
[release record](../desktop/ReservoirScope/RELEASE-0.48.0.md). The sharing candidate
and frozen instrument below remain unchanged.

**November 14 development note:** the local 0.46.0 preview adds continuing
inquiries, bounded journal/dynamics evidence and model-designed one-step input
probes. It follows the completed three-hour local model comparison and preserves
earlier session contracts. Native recovery/export and legacy replay are qualified
within the [release record's scope](../desktop/ReservoirScope/RELEASE-0.46.0.md).
See [returning to a question](../desktop/ReservoirScope/CONTINUITY-INQUIRY.md).
This is a local development checkpoint; the sharing candidate and frozen
instrument below remain unchanged.

**October 25 development note:** 0.41.0 adds explicit same-session limit extensions
to the 0.40.1 [first-session guidance](../desktop/ReservoirScope/GETTING-STARTED.md)
and a Plain journal invitation choice, retaining the 0.40.0 local [S-021 walkthrough](../desktop/ReservoirScope/S021-WALKTHROUGH.md)
with saved-result recalculation. It is a development preview, not a newly
qualified sharing candidate. The sharing and frozen-instrument identities below
remain unchanged.

## Tauri 0.27.0 · candidate 04, ready for a first invited tester

The current sharing tranche is **Reservoir Scope 0.27.0 candidate 04** (the Tauri app, shipped under its earlier installed name, Reservoir Scope Tauri Preview),
built from `c4a3ba17f1e8ade9f9cf2c1edcf6cd944356c7a0`. The identified archive and
private handoff have scoped source, runtime and actual-app evidence. Fresh in-app
setup completed without a source checkout or developer PATH. The bounded writing
attempt retained one saved/read-back journal applied at step 21, then stopped at
40 with four quiet observations. The repaired package completed native export,
import, normal quit and paused review; all 104 original payload files across two
cases were preserved, including the complete synthetic unfinished response.

The exact quarantined transfer opened through the authorized macOS exception and
local authentication, completed standalone Prepare and Check, and reopened normally
with the runtime ready. Measured 900×700 and 720×600 content viewports passed for
the named activation setup, reading and recovery screens, with scoped keyboard and
zoom checks. The technical gates are complete; actual uncoached newcomer
acceptance remains pending. No recipient delivery or human acceptance is claimed.
An optional new synthetic arrival-navigation attempt was refused before initialization
by the unchanged memory guard; its packaged behavior remains unobserved, with source
tests retained. Minimum-OS, second-Mac, broad accessibility and endurance checks
remain outside the completed scope.

Begin with the [install-first guide](../desktop/ReservoirScope/PREVIEW-START.md).
The [0.27 release record](../desktop/ReservoirScope/RELEASE-0.27.0.md) owns the exact
Tauri package identity and qualification scope; [desktop status](../desktop/ReservoirScope/STATUS.md)
separates current work from earlier qualification. New activation writing requires
Apple Silicon and macOS 26 or later. Offline reading needs no runtime download.
The example sequences are separate historical attempts with incomplete controls,
not a positive intervention result or journals from the live Beings.

The Tauri app uses `research.reservoir.scope.tauri` and separate storage. It does
not replace the native app, its version history or its unfinished human review.

## Tauri 0.39.0 · the research instrument, frozen (October 22, 2026)

Desktop **0.39.0** is the laptop apparatus that ran the S-010 and S-011 arms of October 21–22
(every configuration in [`research/arms/`](arms/README.md); the tier's
[synthesis](../analyses/2026-10-22-s011-apparatus-synthesis.md)). It is frozen as of
October 22, 2026: no further version is planned for S-011, and a new arm family, a second
model at two seeds or a codec that feeds the field back would be a new decision. It is a
research instrument, run headless through an ignored test and in the dev build, and it has
never been a sharing candidate: none of the qualification gates above were run on 0.28.0
through 0.39.0, and the sharing candidate remains 0.27.0 candidate 04. Each release record
(`desktop/ReservoirScope/RELEASE-0.28.0.md` through `RELEASE-0.39.0.md`) states what its
version added and that every earlier mechanism is byte for byte unchanged when the new
setting is off.

## Native macOS 0.15.0 build 21 · preserved candidate

**0.15.0, build 21 — qualified unreleased local candidate with direct lab navigation.**
Human acceptance remains pending. Build 20 and Mike’s unfinished review copy,
along with the frozen 0.14.0 delivery and tag, remain preserved separately.
This section retains the native candidate's installation, verification and
acceptance status. Its evidence does not qualify the Tauri candidate above.
Earlier accounts describe their own releases, not this native build.

## Try the native offline lab

On an Apple silicon Mac running macOS 14 or later, follow the
[source build instructions](../native/ReservoirScope/README.md#build-from-source)
to make a local app from this checkout, or open a trusted copy already provided
to you. The app archive is not published in this repository; the qualified local
candidate’s identity and location are [recorded below](#qualified-candidate-identity).
Building now creates a new package with its own source identity.

Open **Guided tour** and begin at **A · Minimal reservoir**.
Use **Continue** to visit useful recorded moments, then follow
[the guided journey](../native/ReservoirScope/docs/GUIDED-TOUR.md) from state into
writing, return, memory and choice. These examples work offline without model
downloads, private research captures or a Mac Mini connection.

For retained evidence walkthroughs, open **Research cases** and choose a question.
For hands-on changes, open **Experiments**. For an invented packet demonstrating
the geometry viewer, open **Geometry bookmarks → Load synthetic example**.
**Observatory** is the fifth direct destination. To exercise the numerical core
without the app, try the [scripted runner walkthrough](../essentials/runner/README.md#scripted-quickstart).
The [synthetic research CLI walkthrough](QUICKSTART.md) is a separate route for
indexing and reading journal evidence.

Normal sessions save experiments and journals under
`~/Library/Application Support/Reservoir Scope/`. Viewing bundled examples creates
no saved-run copy. Opened cases and geometry packets remain in the current window,
including selection and geometry reading position; reopen files in a later window.
**Runs & examples → Import experiment…** verifies and saves a Library copy;
**Open recording…** inspects a file without adding one.
Fresh model generation and live Beings feeds are explicit choices.
**Check local model** makes one bounded loopback inventory request; it does not
promise a successful generation. Replay makes no model request.

## Human review

Mike’s [October 7 steward review](../analyses/2026-10-07-local-backup-and-steward-review.md)
has begun in an isolated copy of corrected **0.15.0 build 20**, with its own
preferences and empty pre-launch library. The first worksheet answer is awaited.
Continue that preserved copy for this session. Build 21 is a separate candidate;
its agent UI checks do not complete or replace the human review.
The [preparation account](../analyses/2026-10-06-followup-handoff.md) records the kit
and its sandbox. Its saved runs use the kit’s private `Library/` directory.

Use the [participant worksheet](../native/ReservoirScope/docs/NEWCOMER-WORKSHEET.md)
and separate [geometry supplement](../native/ReservoirScope/docs/GEOMETRY-ACCEPTANCE-WORKSHEET.md)
to retain actual answers, evidence and assistance. Steward feedback is useful;
first-time newcomer acceptance remains a distinct scope. No completed human
acceptance result is claimed.

## What changed

- Five direct destinations expose the guide, experiments, reviewed cases, geometry
  and recorded observations. Selecting a destination starts no new experiment;
  leaving ongoing experiments pauses them.
- **Continue** is separate from expandable saved-record playback controls. Continue
  jumps to a recorded checkpoint and pauses; collapsing playback also pauses it.
- **Research cases** leads from an existing question to its reviewed account and
  embedded evidence. Background verification preserves the prior valid case and
  selection when a replacement is cancelled or rejected.
- [Geometry bookmarks](../native/ReservoirScope/docs/GEOMETRY-BOOKMARKS.md) adds an
  explicitly synthetic example using the unchanged fixture. Authored accounts,
  all 128 capture coordinates, scrubbing, clocks, gaps and recomputed RMS remain
  inspectable. Invalid replacements preserve the packet, reading position and origin.
- Case and geometry state survive workspace navigation within the window. Opening
  them is read-only and creates no saved experiment; experiment import saves a copy.

The two reviewed cases and their interpretations are unchanged. Explicit-input
daily analysis and private archive tools remain separate. This pass did not execute
sibling producers, read live source systems or make fresh model requests. Producer
interoperability and paired Being rollout are separate claims.

## Evidence and limits

The [October 7 navigation account](../analyses/2026-10-07-lab-navigation-and-evidence.md)
records build 21’s exact qualification and actual-app walkthrough. The Python suite
passed **405 tests**. Focused qualification passed:

| Check | Result |
|---|---|
| Geometry | 96 import, 13 synthetic-origin and 14 mounted lifecycle assertions; 12 rendered views |
| Research cases | 26 workspace assertions |
| Guided playback | 16 mounted/model checks |
| Existing lesson, readiness/case and action behavior | 37 guided-lesson, 47 readiness/case and 67 action-lifecycle checks |
| Source staging and package identity | 16 staging and 13 synthetic package-identity checks |
| Candidate package | Package verification group passed against the QA copy |

Actual-app checks passed direct navigation through all five workspaces, guided
Continue and playback (including collapse-to-pause and the step 30→31 return),
prepared experiment settings, case evidence and replacement handling, all five
geometry records and reading-state retention, saved experiment import and Open
recording. Screenshots retain 1100×820 and 1380×820 content sizes; the dated account
owns the per-width coverage. These are the listed checks, not a new all-native or
`all-offline` aggregate. Agent UI checks do not establish human acceptance.

The [October 6 integration account](../analyses/2026-10-06-research-closeout-and-geometry-integration.md)
preserves build 20’s separate results, including its original native aggregate
watermark failure and bounded successful rerun. Those historical outcomes are unchanged.
The later [readiness and recovery account](../analyses/2026-10-07-final-readiness-and-recovery.md)
records verified same-volume repository and build 21 archives/restores at source
commit `a73b6dc`, plus successful historical replay with day11 still blocked.
A restored Python run exposed a host-dependent test. Its narrow repair passes all
406 tests in the new restored checkout; the synthetic CLI, exact packaged app and
scripted runner examples also pass with networking and original paths denied.
Named-ref Git bundles and standalone receipts cover later committed changes. The
candidate’s original 405-test qualification above retains its own scope.
The [earlier October 7 snapshot](../analyses/2026-10-07-local-backup-and-steward-review.md)
and [October 6 snapshot](../analyses/2026-10-06-recovery-snapshot.md) remain preserved.
These are local recovery copies; independent-device backup remains unverified.

The [0.14 verification account](../analyses/2026-09-17-reservoir-scope-014.md) retains
that delivery's original evidence and limits. The packaged identity
binds exact compiled inputs, resources, toolchain and source commit; the external
receipt records final executable, archive and signature hashes. The release tag is
`reservoir-scope-v0.14.0`. The delivery included no remote publication; `main` and the
tag were first pushed to `github.com/mikedotexe/reservoir-llm-research` on October 6
([account](../analyses/2026-10-06-git-tidy-and-record-status.md)). The app archive is
not published there.

Research outcomes and unresolved evidence belong in [Now](NOW.md) and their dated
accounts. Software qualification, human acceptance and Being-side rollout remain
separate.

## Qualified candidate identity

The qualified October 7 candidate is at this private, machine-specific path:

```text
/Users/v/.cache/reservoir-research/product-navigation-20261007/current/Reservoir Scope.app
```

It binds **180 source inputs and 44 resource entries** (43 declared resources plus
their manifest), with **22 examples and two reviewed cases**. Its base source commit is
`8e8474217f2ab9328f5a12c242af5b9893732ed6`; the packaged identity binds exact staged
inputs in addition to that commit.
Its executable SHA-256 is
`5900a5b9cf11cc613e0511adda63d6d3d9897920ce786c831dc275e81a1ee259`.
The [navigation account](../analyses/2026-10-07-lab-navigation-and-evidence.md)
binds the candidate and qualification receipts.

The corrected build 20 executable remains
`81afda76328b983ce4cd2b4731a6ebc5a82727f46d0d779c33f56423644c04f0`.
Its [integration account](../analyses/2026-10-06-research-closeout-and-geometry-integration.md)
retains the exact app path and package evidence, separately from the earlier build
20 candidate. Preserve both and the isolated human-review copy.

The earlier trusted-Mac delivery is `Reservoir-Scope-0.14.0-arm64.zip`, containing
the app, matching runner, guide, worksheet and verification account. Its separate
delivery receipt binds the final archive hash. The local candidates are ad-hoc
signed; notarization and public app distribution remain outside this pass.

## Build and research tools

Use the [native build and verification guide](../native/ReservoirScope/README.md),
[CLI quickstart](QUICKSTART.md), and [research tools](TOOLS.md) for reproducible
commands. Private daily replay additionally requires a sealed input manifest,
matching report and all retained inputs; `all-offline` is incomplete without them.
Capture, evidence annotation and ledger advancement are separate explicit operations.
Unknown release identity or contradictory evidence cannot receive a successful
final verification.

Historical documentation: [project status](NOW-history-through-20260917.md),
[native release history](../native/ReservoirScope/README-history-through-0.13.1.md),
[earlier handoff](../native/ReservoirScope/HANDOFF-history-through-0.13.1.md).
