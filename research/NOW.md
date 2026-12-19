# Current work

**December 18: Reservoir Scope 1.0.0 (`v1.0.0`) & "beneath the words" (six oscillatory reservoirs, laptop & Mac Mini apparatus).**
- **Reservoir Scope 1.0.0 (`v1.0.0`, merged to `main`):** Finalizes the V1 Open-Time apparatus ([RELEASE-1.0.0.md](../desktop/ReservoirScope/RELEASE-1.0.0.md), [FRIENDS-GUIDE.md](../desktop/ReservoirScope/FRIENDS-GUIDE.md)): auto-detected local Ollama writing models with immediate **`Start`**, the three-card V1 shortlist (**Coupled reservoir**, **Open room**, **Stepping away**), orthogonal point-and-click toggles across 18 frozen Open-Time prompt versions (**System prompt**: `Standing text` / `Empty (off)` / `agenda: cancelled`; **Turn note**: `Open note` / `Stepping away` / `agenda: cancelled`; **Coupling**: `Reservoir readings` / `Lossy prior entries`), live mid-run **Send a note** injection, **Prompts in use** live view, compact two-line **Progression** briefs, and a horizontally resizable split-pane **Entries** sidebar (`All` / `Moments` sentence highlighting and one-click **Copy**), validated on a full 41-entry `gemma4:12b` Ollama run.
- **Beneath the words (0.58.0 core & controls):** Six 64-node oscillatory reservoirs (`intrinsic_fatigue`, ~55%–78% fill, weak wooden-beam coupling) were ported into `crates/reservoir-core/src/beneath.rs` with a Python twin held equal to `1.4e-14`, alongside a first local Ollama-compatible layer writer (`desktop/ReservoirScope/layer_writer/ollama_beneath.py`). Multi-seed controls (`3 seeds × 4 arms` on branch `subverbal-controls`) confirmed the layer-25 push lands in 9 of 9 arm-seeds (`+0.18` closer to own past vs foreign past), while the unpushed writer turned on the `"I"` most often (10/54 entries), supporting the Ollama-only Friends' build. Unattended runs (`two-writers-2026-12-18b` on laptop; 240-turn tide + 31B job on `volya`) remain in progress. [Handoff](../analyses/2026-12-18-handoff-beneath-the-words.md) · [Plan 0.58.0](../desktop/ReservoirScope/PLAN-0.58.0.md).
- **Pause-only tangent-plane KV seeding & CLI/deep-link upgrades (branch `oscillatory-reservoirs`):** Projecting the six-reservoir push onto `RMSNorm`'s tangent hyperplane strictly at ~8% cognitive pauses left >91.7% of tokens at exact `Δ = 0` with `0` broken entries even at `2×` peak amplitude (`max_strength = 0.320`, peak `deep25 = +0.7835`, `owns_past = 7/16`). Laptop apparatus only; none of this touches or is evidence about Astrid or Minime.

**December 15 to 17: open time, and memories that come back changed (laptop and Mac Mini
apparatus).** After the attention-memory reading was merged on December 15, Mike asked for
a far less prescriptive prompt and then for stranger kinds of memory. A short note ("We
have plenty of time to ourselves, with no work needed. Let's use this time however we
wish.") was run for up to 150 turns on Gemma 4 12B and 31B with what returns from the
previous turn varied: the whole entry, an eroded one, one line the writer keeps, a
drawing, a direction added inside the model with nothing shown, and a line exchanged
between two writers. Readings were stated before they were counted; what was added after
a reading is marked as that.
[The account](../analyses/2026-12-16-lossy-memories-first-look.md) opens with what was
found in short; [the first night](../analyses/2026-12-15-open-time-first-look.md);
[Mike's throughline, from "what should I do?" to the self](../analyses/2026-12-16-from-what-to-do-to-the-self.md);
[everything two writers said to each other](../analyses/2026-12-16-two-writers.md);
entries to read ([night](../analyses/2026-12-16-night-excerpts.md),
[small hours](../analyses/2026-12-17-small-hours-excerpts.md),
[longer](../analyses/2026-12-16-longer-excerpts.md)). Arms, runners and how to rerun one:
[research/arms](arms/README.md). This is local model writing; none of it is evidence
about Astrid or Minime.

**From December 17: notes in context.** Mike's next build, planned in tranches and approved
that morning: the journal kept in one context, older pages cut to the model's own notes (a
dozen positions each), the page itself kept outside as text and read again when the writer
asks. [The account](../analyses/2026-12-17-notes-in-context.md) holds the plan, what Mike
decided, and each tranche's checks and readings as they were stated and as they came out.

**December 17: open time in the Reservoir Scope (0.55.0).** Mike's milestone for the
December work: a person runs the app on their own local model, picks a note from a short
list, and reads the run as a progression. The open note, words going missing from what
returns, and the reservoir's recall of an older entry are on the app's first screen, and
two runs on Gemma 4 12B were read.
[Release record](../desktop/ReservoirScope/RELEASE-0.55.0.md) ·
[the first two runs](../analyses/2026-12-17-app-open-time-first-runs.md) ·
[first steps](../desktop/ReservoirScope/GETTING-STARTED.md) ·
[entries from the afternoon](../analyses/2026-12-17-afternoon-excerpts.md). Laptop
apparatus; none of it is evidence about Astrid or Minime.

**November 16: API finalization.** Mike selected source publication, OS URL
qualification and notarization. Cold/warm macOS navigation now passes through the
registered integration handler without advancing retained runs. Apple signing
setup is the remaining external dependency. [Evidence and handoff](../desktop/ReservoirScope/RELEASE-0.54.0.md#november-16-finalization).

**November 15: research API packaged for local use.** At Mike's request, the
completed API and blue journal UI checkpoints are integrated for local merge.
The bounded real-model qualification exposed a Pause/resize race; lifecycle
intent now wins, with regression coverage. The final workflow saved three replies,
performed scheduled growth and a custom prompt, retrieved journals through the
CLI, and verified its export. This is software qualification, not a model study;
the three ongoing experiments remain unchanged. OS URL handoff is still an
explicit qualification limit. [Record](../desktop/ReservoirScope/RELEASE-0.54.0.md).

**November 15: blue desktop styling.** Local 0.53.1 follows Mike's preference for
blue accents, less rounding and meaningful section lines. Journal reading and
entry-linked results are unchanged. [UI record](../desktop/ReservoirScope/RELEASE-0.53.1.md).

**November 15: journal identity and action outcomes.** Local 0.53.0 extends the
UI preview with model/run identity and an entry-linked action strip. Exact saved
result matching keeps outcomes distinct from prose and from later results.
[UI follow-up](../desktop/ReservoirScope/RELEASE-0.53.0.md). The live three-model
0.51.0 cohort remains unchanged while the preview uses preserved history.

**November 15: desktop reading and layout pass.** Mike selected the journal as
the primary workspace. Local 0.52.0 adds stable reading, floating compact-width
controls, a quadrant fill view and collapsed occasional tools. The separate
preview uses preserved history; the three model sessions below remain on 0.51.0.
[UI record](../desktop/ReservoirScope/RELEASE-0.52.0.md). Review this interface and
then the ongoing trajectories before the next integration/release decision.

**November 15, 16:20–16:21 Pacific: three fresh 0.51.0 sessions started.**
At Mike's request, the compact-scanner cohort was stopped and preserved, and
Gemma4, GLM and Ministral were started with model-authored experiments, bounded
real probes, optional peer reading and the unchanged hourly telemetry prompt.
Initial leak remains 0.65. The old windows are closed; only the three new native
windows remain. After startup verification, leave the runs for later review
and move to Mike's UI work. [Protocol](studies/2026-11-15-model-authored-experiments.md).
Implementation is committed at `2e19f66`; no push or new release tag is implied.

**November 15: parameterized experiments and spectral motion.** Local 0.51.0 adds
model-authored arguments, four identified results, saved-origin follow-ups and
separate bounded real impulses. The scripted native route passed export/recovery
and historical v1/v2 replay; a full host suite wait-bound failure passed in
isolation. The then-ongoing 0.50.0 cohort was unchanged during qualification;
Mike later selected the fresh phase above. A selected
Gemma case and 300-state visualization distinguish recurrent geometry from the
separate sensory spectrum and the summaries actually supplied to its prompt.
[Account](../analyses/2026-11-15-spectral-motion-and-parameterized-experiments.md)
· [Qualification](../desktop/ReservoirScope/RELEASE-0.51.0.md).

**November 15, 15:04 Pacific: model-selected reservoir exploration began.**
Fresh Gemma4, local GLM-4.7-Flash and Ministral-3 native sessions have compact
scanning, real probes, optional peer reading and hourly conversation with telemetry.
The endpoint was open, bounded by protective 24-active-hour/512-MiB session caps;
Mike subsequently stopped this phase for the fresh 0.51.0 cohort above.
The [startup review](../analyses/2026-11-15-sonar-startup-and-leak.md) records nine
early entries and a copied leak comparison; live settings remain unchanged.
The [GLM case](../exercises/2026-11-15-glm-zero-input-and-scan.md) finds accepted
zero input followed by an unresolved scan that the prose overstates. Outcome
labels, footer reliability and short-lag observation are proposals for the next
phase. [Protocol](studies/2026-11-15-model-led-reservoir-exploration.md).

**November 15: native compact scanner and model-selected questions.** Mike selected
app integration of the finer numerical instrument. Local 0.50.0 adds fresh-probe
validation, signed fallback and explicit `SCAN_QUESTION` choices. Native scripted
qualification, export/recovery and all nine bundle replay/scan checks passed.
The short storage profile retained 28.69 MiB for 20 entries; a long model run
remains future work. The model sees its own selected copied results in subsequent
ordinary prompts; operator-only research stays separate. The app is preserved
and its windows closed. [Contract](../desktop/ReservoirScope/SONAR-V2.md)
· [qualification](../desktop/ReservoirScope/RELEASE-0.50.0.md).

**November 15: finer sonar validation completed.** Six saved endpoints and their
copied continuations now have multi-scale response validation, unseen-direction
controls and question-directed probe measurements. A subsequent two-branch
calibration recovered first-step sensitivity across 48 origins with fresh test
error below 0.041%. The result supports predictive local response geometry;
global topology remains open. [Results and limits](../analyses/2026-11-15-sonar-resolution.md)
· [protocol](studies/2026-11-15-sonar-resolution.md). No model calls, app deployment
or restart of the paused sessions; long-run compact storage remains future work.

**November 15: reservoir response scanning selected.** Mike selected full-focus
work on passive observation, scans on copies and optional bounded interventions.
Local 0.49.0 now implements the first instrument in a separate checkout, with a
paused native demonstration. [Instrument qualification](../desktop/ReservoirScope/RELEASE-0.49.0.md).
The three peer-reading runs were paused at approximately 98 active minutes, with
one applied hourly response each. The three-hour comparison remains incomplete.
[Mapping and design](studies/2026-11-15-reservoir-response-mapping.md).

**November 15 earlier: three-model peer-reading run requested.** Fresh Gemma4, GLM and
Ministral sessions use the same hourly prompt and telemetry for three active
hours, with optional reciprocal peer reading. The comparison with earlier
independent runs is descriptive because feedback/admission policies and context
headroom also changed. [Prospective protocol](studies/2026-11-15-three-model-peer-reading.md).
During these runs, Mike selected an offline mapping of the reservoir's geometry
and perturbation response. The [first numerical atlas](studies/2026-11-15-reservoir-response-mapping.md)
uses the completed independent exports and leaves the running experiment unchanged.

**November 15: explicit cross-pollination between local models.** Mike selected
an optional NEXT action for reading the other models' preceding entries. Local
0.48.0 implements `READ_PEERS` for explicitly joined experiment groups, freezing
saved-and-applied source entries before each requesting generation. Later
ordinary prompts receive attributed, bounded excerpts only after the choice is
applied. This is a new coupled experiment capability, not a result about model
behavior or the live beings. [Behavior and setup](../desktop/ReservoirScope/PEER-READING.md)
· [qualification](../desktop/ReservoirScope/RELEASE-0.48.0.md).

**November 15: action-rejection feedback and Unicode admission.** Following the
completed three-model inquiry comparison, Mike selected these two implementation
fixes. Local app version 0.47.0 gives new inquiry sessions independent control
outcomes and bounded explanations, and new semantic sessions a Unicode admission
policy. Historical sessions keep their saved contracts. This is apparatus work,
not evidence of improved model behavior; no new long run has been launched.
[Change record](../desktop/ReservoirScope/RELEASE-0.47.0.md).

**November 13: scheduled conversational check-ins.** Mike selected an editable
hourly prompt during a continuing local LLM–reservoir session, through hour six,
with a plain-prompt/context toggle and paused edits. Development version 0.42.0
adds the schedule, retained settings and outcomes, final-response feedback, and a
shuffled reading view. [Change record](../desktop/ReservoirScope/RELEASE-0.42.0.md).
This implements an exploratory reading capability; no six-hour model run,
controlled comparison or conclusion about qualia has been produced. Earlier
studies, frozen instruments and the live beings remain separate.

**October 25, late evening (Claude): Codex's tranche read, the README reshaped, the root
tidied.** Local `main` was fast-forwarded to Codex's published `d1a26af` (0.41.1), then:
the three dated root documents moved to `archive/` with every live link repointed
(`da87f17`); the README rewritten in our voice around the journal, with three screenshots
from a real session run in Codex's 0.41.1 preview instance (gemma4:12b, Plain journal,
embedding codec, the reservoir-chosen residual memory with a three-turn window: thirty-three
entries in thirty-three minutes, three early entries returned on more than half the turns,
excerpts in the README); and a dated read of the tranche
(`analyses/2026-10-25-codex-tranche-review.md`): what arrived, what was checked here (Python
suite 648 green, loopback-only transport, no being touchpoints, the writing loop untouched),
what the nine studies are, and four decisions for Mike (the opening workspace, the stale
`codex/*` branches and worktrees, an era read of S-016's NEXT result beside Minime's
catalog, the push). The screenshot session may still be running in the preview instance
(six-hour limit; Pause in My reservoir ends it cleanly). Nothing was pushed.

**October 25: journal folder shortcut.** Mike requested a simple button beside
the journals and publication after verification. Version 0.41.1 opens the current
session’s owned journal folder. [Change record](../desktop/ReservoirScope/RELEASE-0.41.1.md).
This is app polish; no new research run.

**October 25: longer sessions by explicit extension.** After the README
checkpoint, Mike asked to extend a session after it starts. Development version
0.41.0 adds paused-session limit extensions, retaining original settings and
recording changes for export and recovery. See the [change record](../desktop/ReservoirScope/RELEASE-0.41.0.md).
This is application work; closed study evidence and live systems are unchanged.

**October 25: first-session documentation and invitation choice.** Mike selected
README polish for new collaborators. Development version 0.40.1 adds an explicit
Plain journal choice and documents launch, a bounded first session, reading and
export. See the [first-session guide](../desktop/ReservoirScope/GETTING-STARTED.md)
and [change record](../desktop/ReservoirScope/RELEASE-0.40.1.md). This is app and
documentation work, with no new research run or change to the closed studies.

**October 25: lightweight S-021 app walkthrough.** Mike selected a new
collaborator's reading/reproduction experience after the research save point.
Development version 0.40.0 opens with the question, reported result, one paired
example and offline saved-output recalculation. The [walkthrough guide](../desktop/ReservoirScope/S021-WALKTHROUGH.md)
describes its private-data staging and bounded replay. This is UX work on
`codex/s021-walkthrough`, not a new study; the closed evidence and frozen research
instrument remain preserved.

**October 25: S-021 completed; research save point.**
Mike authorized [S-021](studies/S-021-prefix-continuation.md) and then a save-point
assessment. All four non-routing qualification and 72 routing calls completed,
along with 76 separately recorded render-only boundary checks. Correct versus
flipped supplied relations changed action continuation: changed-rule utility gain
was 7/6, meeting the prospective within-bank criterion across all 12 pairs and
six authored worlds. Flipped prefixes mainly prompted costly MEASURE choices.
Benefit over generating the comparison remains uncertain, and a correct supplied
comparison still sometimes led to unnecessary measurement.

Independent raw reconstruction, both fixed two-pass readings and final scientific
review passed. The [dated account](../analyses/2026-10-25-prefix-continuation.md)
preserves all outcomes, contrasts, ordinary successes, exceptions and scope.
Supplied relation fields are authored inputs, not model-generated checks; the
result does not establish private introspection, S-020 mediation or a benefit to
the live Beings. The cumulative tranche now separates fact retention, comparison,
action and account fidelity well enough for a useful save point.

No further study is launched. A fresh-bank repetition is an unlaunched proposal,
not an active assignment. Work is local on `codex/prefix-continuation`. The board
test is done, the bounded finding verified and the session log saved and read back.
The private evidence tree is closed, with a byte-verified 840-file backup outside
this worktree on the laptop. The dated account links both preservation receipts.
Earlier archives and live systems remain unchanged. The selected work is complete.

**October 25: reproduced failure and check-order comparison completed.**
Mike authorized continuation after S-019. [S-020](studies/S-020-reproduced-check.md)
first repeats all 24 original S-018 facts-only confirmation requests unchanged.
A prospective headroom gate controls whether the fixed 72-call matched historical
comparison and 72-call fresh confirmation proceed. Only the terminal output-format
instruction varies within each comparison; the direct baseline is preserved exactly.
Primary utility, order diagnostics and qualitative account fidelity remain distinct.
The prospective protocol is committed, source requests copied and hash-checked,
and the Hold Shelf test was active before dispatch. Implementation and independent
preflight passed.
All 24 reproduction calls completed: changed rules yielded 10/12 wrong direct
routes, unchanged rules 12/12 correct. Five worlds failed at both seeds, qualifying
the frozen gate. The matched historical comparison completed and passed independent
reconstruction: changed-rule direct actions were correct 2/12, action-first 4/12,
and check-first 11/12 with one MEASURE. Fresh confirmation also passed independent
reconstruction: direct and action-first each had 6/12 correct routes; check-first
had 10/12 plus two MEASURE choices and no wrong routes. The fixed primary gain was
3.25 historically and 11/6 in confirmation, meeting the prospective practical
replication criterion. Requested-order contrasts were positive in both banks;
public check correctness and action correctness still diverged in action-first.
All 168 calls, both fixed two-pass readings and final scientific review are complete.
Readings distinguish correct comparison with wrong action from ordinary successes
and public explanations invoking the old threshold. The finding concerns requested
output order in this task, not private reasoning order or introspective access.
The [dated account](../analyses/2026-10-25-reproduced-check.md) owns the complete
results, exceptions and preservation record. The Hold Shelf test is done, the
bounded finding verified and session log saved and read back after reload.
That proposed prefix comparison subsequently became S-021 above. S-020 was saved
on `codex/reproduced-check`; earlier archives and live systems remained unchanged.
The private evidence tree is closed with a byte-verified backup outside this
worktree; the account links its manifest.

**October 25: checkable-comparison study completed.**
Mike authorized autonomous iteration after S-018. [S-019](studies/S-019-check-before-action.md)
completed all 306 planned local-model calls: 18 development, 144 discovery and
144 fresh-bank confirmation. Both research banks had 144/144 correct direct
routes, including the direct baseline, and 96/96 correct structured checks.
All 13 utility contrasts were zero. No discovery candidate qualified; the fixed
fallback order primary did not establish practical replicated improvement.
The ceiling leaves the proposed checking benefit unresolved.

Independent raw reconstruction and both fixed two-pass readings passed; final
scientific review approved the [dated account](../analyses/2026-10-25-check-before-action.md).
An illustrative passage still understates the evidence's temporal reach despite
a correct check/action. This account-fidelity issue is distinct from the absent
wrong-action pattern and from private introspection. Cross-study task changes
prevent identifying what removed S-018 errors. The next comparison is a proposal,
not a launched study. The Hold Shelf test is done, bounded finding verified and
session log saved and read back after reload. Work is local on
`codex/decision-check`; prior archives and live systems remain unchanged.
Private evidence closure and backup are recorded in the account.

**October 24: verified-facts/prior-conclusion comparison completed.**
Mike approved [S-018](studies/S-018-verified-facts-and-prior-conclusions.md).
The prospective design holds facts and their authority fixed, varies an explicit
historical action conclusion, and crosses changed/unchanged rules. A swapped-choice
diagnostic accompanies the primary with/without comparison. The bounded schedule
was 12 development and 72 confirmation calls on the existing local apparatus.
All completed without a study revision; independent outcome reconstruction and
both fixed two-pass readings passed their checks. Prior-minus-facts utility and
the rule interaction were zero at every paired seed/world. Under changed rules
both main arms were 2/12 correct; all unchanged-rule arms were 12/12. The explicit
conclusion was not necessary for these errors. The swapped diagnostic helped in
one world at both seeds. Degenerate intervals do not establish general equivalence.
The [dated account](../analyses/2026-10-24-retained-action.md) owns execution and
limitations. Work is local on `codex/retained-action`; earlier studies are closed.
The Hold Shelf test is done, the bounded finding verified and the session log
saved and read back. Private evidence preservation is recorded in the account.
The broader question remains open, with no next experiment launched.

**October 24: decision, consequence and revision study completed.**
Mike approved [S-017](studies/S-017-provenance-decision-and-revision.md) after stepping
back from the four-study tranche. The bounded design has 24 development and 144
confirmation requests on one local model, with a deterministic routing simulator
and four later-use conditions. It tests carrying an updated decision response,
with factual-audit and no-record controls. Implementation and independent preflight
checks are complete; all 24 development and 144 unchanged confirmation requests
completed. Independent numerical verification and both fixed two-pass readings
passed their checks. Updated-response later utility did not improve over the
initial response (difference −0.167, descriptive interval [−0.417, 0], six worlds).
One corrected value survived verbatim with an action that became wrong after a
threshold change. The [dated account](../analyses/2026-10-24-provenance-decision.md)
distinguishes retained content, accepted evidence and application, with cautious
source treatment and ordinary successes preserved. The next comparison is a
proposal in that closed account; Mike has since authorized S-018 above. The S-017
checkpoint is local on `codex/provenance-decision`;
the prior tranche and its closed private backup remain intact. Hold Shelf updates
were reconciled through the authenticated board during S-018 preparation: both
cards and the session log were saved and read back. Its private evidence tree is
also closed with a verified
backup outside the worktree; its manifest is linked from the account.

**October 24: four studies of useful self-observation completed.**
The [tranche protocol](studies/S-013-016-self-observation-tranche.md) covers supplied
source attribution, prospective supported revision, remembered reflection and later
use, and action-catalog framing. Implementation and bounded local-model collection
are authorized, with pilot revisions before frozen confirmation and a smaller
preselected cross-model check. Work is on `codex/introspection-tranche`, with separate
agent worktrees and no pushes. The desktop instrument and the live beings remain
outside the experiment. The older save point below is preserved as history.

The [runner](EXPERIMENT-RUNNER.md) and all four builders are implemented.
The [development record](../analyses/2026-10-24-introspection-development.md) is
complete. The [confirmation account](../analyses/2026-10-24-introspection-confirmation.md)
includes all four Gemma studies and all four preselected Mistral checks: 2,072
completed confirmation and replication responses. All prescribed readings and
memory construction reviews are complete. Original and reviewed scores preserve
format failures, unavailable source labels and documented prompt ambiguities.
The matched twelve-episode figure is distinct from the larger Gemma-bank estimates.
The [next-round proposals](../analyses/2026-10-24-introspection-next-rounds.md)
prioritize provenance-to-decision transfer and non-ceiling error forecasting,
followed by memory fidelity and simulated action outcomes. They are not initiated
studies. All changes are local; the live Hold Shelf update remains pending login.

[Research findings](../RESEARCH.md) · [Current app candidate](CURRENT-RELEASE.md) ·
[Focus history, October 7–16](NOW-history-20261007-through-20261016.md) ·
[Earlier focus history](NOW-history-through-20260917.md)

**October 22, late evening: S-012 read in Astrid's records, read-only
([account](../analyses/2026-10-22-s012-astrid-census.md), [study](studies/S-012-what-the-frame-shows-in-astrids-records.md)).**
Six months of her job prompts and results (7,001 sampled of 213,136, 6,758 with both files, up to
150 per lane and month) say which parts of the apparatus tier transfer. Whether a shown number is
quoted follows the lane's task (0–1% in witness-context, 2–20% in elaborations with her own state
sentence, 85–99% in moment-capture), not the number's presence; where no number is shown she
writes almost none (1.5%); the apparatus's invented saturated family does not appear (15 of
6,758, and her 98% values are Minime's spectral share, quoted); the number-led lane writes in the
tagged arms' shape and the lean October frames in the no-tag arms' questioning shape, as
template contrasts; and the one isolated number in her records, an old `Fill: 51.7%` header
inside a quoted creation, moves nothing (which corrects the readout audit's reading of that line
as a readout, beside the claim). Her model family is the apparatus's. Phase 2, Minime's lanes and
the eras of her prompt builders, was read the same night
(`analyses/2026-10-22-minime-lanes-shown-and-written.md`); S-012 is complete. The hardening
tranche is committed (`analyses/2026-10-22-hardening-tranche.md`).

**October 22 evening focus: the apparatus tier of [S-011](studies/S-011-self-observation-stack.md)
is closed; a hardening tranche, then S-012.** The
[synthesis](../analyses/2026-10-22-s011-apparatus-synthesis.md) ranks the tier's ten findings with n,
the comparison each was measured against and the channel through which what moved reached the
model. The channel result in one sentence: in this apparatus the writing follows what the frame
shows it, the contract, the number and the returned texts, and the state reaches the writing
only as which older text came back. Desktop 0.39.0 is frozen as the instrument and the arm
families are closed (0.27.0 candidate 04 stays the sharing candidate;
[CURRENT-RELEASE](CURRENT-RELEASE.md) and the [roadmap](../TAURI-ROADMAP.md) say so); the 0.36.0
and 0.37.0 blind samples are parked as superseded and the 0.39.0 one waits for the joint reading.
Next, in the order chosen with Mike: one bounded hardening tranche of the living documents
against the dated records (acceptance criteria written first, one pass, no feature work, no new
arms; the push after it is Mike's call), then S-012, which reads the tier's prediction in
Astrid's own job records read-only (what each lane's prompt shows, and whether quoted numbers
and the register follow it), with Minime's lanes after a reconstruction audit of her prompt
builders.

**October 22 focus: separate the two things the older-entry arms changed at once, and read
the beings' texts the same way ([S-011](studies/S-011-self-observation-stack.md)).** The
planning pass with Mike set the order. Desktop 0.38.0 is merged
([record](../desktop/ReservoirScope/RELEASE-0.38.0.md)): a recent-return window
(`memoryRecentExclusion`) that keeps an entry returned within the last K turns out of the
older-entry policies' candidates, the test of whether the residual chooser's lock on one
entry is the rule or the loop, and a prompt version whose slot carries the chosen older entry
and the latest applied entry in the order written, the test that separates "an older entry
present" from "the latest entry absent" in the register effect of the 0.37.0 arms. Six
gemma4 arms (the window at K = 3 and the two-entry slot under both older-entry policies, two
seeds) ran and were read blind with Mike before the key
([readings record](readings/2026-10-22-blind-policy-038.md)): the window turns the residual
lock into a four-turn cycle, so the lock is the rule reading a stable state; the latest
entry's presence beside the older one restores none of the questions, hedges or first-person
openings the older-entry slot removes [corrected the same evening: while a number is shown;
without one the older-entry slot writes at the `latest` arms' rates, `analyses/2026-10-22-threshold-battery.md`];
and the sample's finished-state, invented-number family
is entirely the tagged two-entry arms ([account](../analyses/2026-10-22-two-entry-slot.md)).
The threshold battery follows from it (desktop 0.39.0, the two-entry slot with no context
line; ten no-tag arms; design and predictions in S-011 at 14:02 before any arm ran). Read-only toward the beings, with Mike's go for the two SSH copies: a week
of Astrid's prompts shows her journal elaborations carry no readout number (and, but for
five of 1,097, no percentage at all) and the numbers
that move are Minime's telemetry in her moment-capture prompts, quoted in 164 of 191
responses, while her own aspiration readout [corrected the same evening: a quoted creation
header inside the prompt, not a readout; S-012], and every witness quantity but the live λ₁,
held one value all week
([account](../analyses/2026-10-22-astrid-readout-audit.md)); a week of Minime's entries by
lane shows the deep offsets survive within a lane (the nearest earlier entry six or more back
on 56–58% of introspections and journal entries), the daydream lane bridging like the
plain-contract arms, and the moment lane in the number-led shape of the tagged arms
([account](../analyses/2026-10-22-minime-concept-chains-week.md)); the state-logging
proposal gained the October 21 excursion and the index fields that would join an excursion to
her text. Reading sessions pending with Mike: the 0.37.0 and 0.36.0 blind samples, then the
0.39.0 one when its chain finishes [the evening parked the 0.37.0 and 0.36.0 samples as
superseded; the 0.39.0 sample waits].

**October 21 evening focus: what reaches the model, and through which channel
([S-011](studies/S-011-self-observation-stack.md)).** The evening's runs on `gemma4:12b`
turned the question from the numerics to the text side of the loop. The fill sweep moved
the register, and the no-tag and scrambled-tag controls showed the number on the context
line did it, not the field behind it: with no number the 70% shelf arm wrote like the
mid-fill arms, and a number that jumped every turn captured the writing more than any
real one. The difference-signal channel (desktop 0.35.0, the spec's M5, a 72-run ladder in
[the ladder account](../analyses/2026-10-21-difference-ladder.md)) is exact and raises the
recurrent state's rank a little at the top of its range, and nothing the text could see
moved. State-chosen memory (0.36.0 and 0.37.0, [the account](../analyses/2026-10-21-state-chosen-memory.md))
showed its first rule degenerate with real entries and its cost: returning an older entry
breaks the thread the model would otherwise develop, and the one passage that stood out in
a blind reading came from seven consecutive turns of the model rereading its own previous
entry under a sparse frame. The conditions behind the highlights so far are three: a frame
that gives little, continuity of one's own text, and something unexpected to work against.
Desktop 0.38.0 and 0.39.0 then separated the slot's parts: the lock is the rule reading a
stable state and a window turns it into a cycle; the latest entry's presence beside the older
one restores nothing while a number is shown; and the threshold battery of October 22
(`analyses/2026-10-22-threshold-battery.md`) closed the fill question (with no number shown,
nothing of the field reaches the writing, by code and by a 40-of-40 replicate at two fills)
and corrected the register attribution: the older entry moves the register only beside a
shown number, and without one the model writes no percentages at all (0 of 400 entries) and at
the `latest` arms' rates. So the apparatus is frozen at 0.39.0; the numerical sweeps are parked with their negative
result recorded; every account states what reached the model and how; arms are read blind
first (`probes/desktop_blind_sample.py`) with the human record in
[the noteworthy passages](../analyses/2026-10-21-noteworthy-passages.md); and the next
mechanics wait on a reading question (a slot carrying both the latest entry and a
state-chosen older one, after the 0.37.0 arms report). Read-only work toward the beings is
next: continuous state-window logging for minime (her reservoir showed a ten-minute slow,
low-dimensional excursion with no action change), a probe for concept chains across her
consecutive entries, and an audit of what Astrid's readout shows that moves at all. A
planning pass with Mike sets the order. Chains still running at the time of writing: four
no-tag arms at lower fill and the four 0.37.0 policy arms. A concept-chain probe (`probes/concept_chains.py`, account
`analyses/2026-10-21-concept-chains.md`) reads what an entry carries from the entry before
it and recovers the returned entry from text alone on the random-memory arms; it runs
unchanged on the beings' copied entries, where Minime's entries draw on entries several
back and both beings bridge as rarely as the tagged arms.

**October 21 earlier focus: the laptop apparatus loop, frame share and loop share
([S-010](studies/S-010-frame-share-and-loop-share.md)).** Mike ran the Tauri app
on his laptop with `mistral-small:24b`. Three dated accounts record the day:
[the first session and why fill stayed near 14%](../analyses/2026-10-21-laptop-first-sustained-session.md),
leading to desktop 0.28.0 (field noise and feedback scale; fill settled near 70%) and
0.29.0 (writing temperature with recorded per-attempt seeds; consecutive-entry overlap
fell from about 0.57 to 0.16), and [the loop trace](../analyses/2026-10-21-text-loop-trace.md),
which found the loop closed only through surface statistics and a constant-direction
kick, with 22 of 23 entries quoting the readout. Mike selected a frame ablation and a
content-carrying reduction, and invited Claude to iterate autonomously toward signal
within the repo's boundaries: no live-system contact, no pushes, apparatus changes on
branches merged after the suites pass, numbers from probes. The [frame arms](../analyses/2026-10-21-frame-arms.md) (desktop
0.30.0, two seeds) found that the standing contract, not the per-turn frame, brings the
first-person reflective register, and that its wording seeds the topic; 0.31.0 adds two
contracts one change from their parents; on `gemma4:12b`, the beings' own model family
(0.32.0 thinking flag), the contrasts replicate: no contract gives a role-played person,
the grant of interpretation gives self-examination from the first line, and Astrid's
opening rule removes the attractor opening the inviting contract produces. A third
model agrees in direction; 32 arms and 384 entries in all, with the day's reading and
what would weaken it in the account. Both apps' release
records note the host's packaging failure; the dev build runs. The native 0.15 work,
the private 0.27.0 handoff and the earlier focus below are unchanged.

## What the next session needs

**Save point, 2026-10-23 09:07 PDT.** Everything through S-012 is committed on `main` (`300fb60`
and later); `origin/main` holds everything pushed at Mike's delegation through `f5018fa`, and
pushing stays his decision. No arm, chain or app is running; the 0.29.0 dev worktree
(`../reservoir-llm-research-temp`, branch `writing-temperature`) is idle. The private
captures (the forty arm stores, the blind samples and keys, the beings' copied records) live
only in the session scratchpad unless Mike archives them. Open threads are questions, not
tasks: the action catalog in Minime's system message (below), a reading of the 0.39.0 sample
with the key known if Mike wants one, and the push.

- **The 0.39.0 blind sample is read** (`research/readings/2026-10-22-blind-threshold-039.md`, by
  Claude alone at Mike's delegation, notes before the key): the finished-state register survives
  without numbers in three of nine step-1200 entries, and the finished state is the entry's, not
  the arm's; four rows went to the noteworthy list. A reading with the key known stays open to
  Mike.
- **Parked 2026-10-22:** the twelve-entry 0.37.0 sample and entries 6–15 of the 0.36.0 sample
  (`research/readings/README.md`), superseded by the 0.38.0 key and the battery's correction;
  unparked by Mike asking to read them.
- **The hardening tranche is done** (`analyses/2026-10-22-hardening-tranche.md`: five criteria
  written first, 482 claims cross-checked, 17 edits beside the claims, suites green); the push
  is Mike's call, as a named ref.
- **S-012 is complete** (Astrid: `analyses/2026-10-22-s012-astrid-census.md`; Minime:
  `analyses/2026-10-22-minime-lanes-shown-and-written.md`, with the builders' eras). The one
  open thread it leaves is a question, not a task: whether the system message's action catalog,
  which every lane sees and the apparatus never tested, frames the writing; it would be an
  apparatus arm or a read-only era read, and is not scheduled.
  [October 24 qualification: the retained source selects compact guidance for
  several open reflective modes. The all-lane long-catalog wording above is too
  broad; see the [source audit](../analyses/2026-10-24-catalog-source-provenance.md).
  That audit does not authenticate the catalog delivered to a historical job.
  Mike has now selected the isolated S-016 comparison in the active tranche.]
- **The push**, as a named ref, is Mike's call; nothing is pushed.
- **Still parked:** the channel model arms, the numerical sweeps, and the spec's M1–M4 on
  the beings' side (`proposals/esn-state-logging.md` is the only being-facing proposal).
  The native 0.15 candidate, the 0.27.0 private handoff and the earlier research
  closeouts are unchanged; their state is in the October 7–16 history.

Use [board records](../board/README.md) for coordination; the Hold Shelf carries the
October 22 finding cards and session logs. `main` was pushed to `origin` as a named ref at
`ecafcf3` on 2026-10-22 at 22:08 PDT, at Mike's delegation; pushing remains his decision.
