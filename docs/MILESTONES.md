# Faultline milestone tracker and task list

Updated: 15 October 2026. Based on the six implementation gates and shipping criteria in [the project description](Faultline_TicketLab_Project_Description.docx). Checkboxes indicate implementation status, not research results.

| Gate | Status | Proof of completion |
| --- | --- | --- |
| 01 World works | Complete for the V2 marketplace fixture | A human can book and verify seats through the four TicketLab surfaces; reset restores fixed state and time; backend evaluator reads durable orders. |
| 02 Target works | In progress | Screenshot-driven Target loop and trace capture exist; clean-run reliability is not yet measured. |
| 03 Disturbance works | In progress | Four bounded mutations and fixed checkpoints exist; the final catalogue and repeatability study are pending. |
| 04 Investigation works | In progress | Adaptive proposal agent and paired runner exist; random and coverage-guided baselines are pending. |
| 05 Evidence works | In progress | Trial records, screenshots and grades exist; repeated confirmation and reviewed Failure Atlas records are pending. |
| 06 Research works | Planned | Held-out confirmation and a comparative report include counts, denominators, cost and negative results. |

The **TicketLab booking UI** now has nine fictional events and fifteen showtimes, search, calendar dates, filters, detail pages, seat maps, checkout and bookings. The public interface does not expose research language. The **research console** (Live Lab, Paired Replay, Failure Atlas, Results Dashboard and Trial Inspector) is a later deliverable. Six selectable development cases now exist; none is yet validated as one of the planned 12–15 eligible study tasks. See [TARGET_PROTOCOL.md](TARGET_PROTOCOL.md).

## Gate 01 — World works

- [x] Implement event selection, seat map, checkout and My bookings.
- [x] Present a realistic event listing and booking flow without exposing the research task on the public site; check desktop and phone layouts in a browser.
- [x] Persist show inventory, holds, orders, attempts and timeline in SQLite.
- [x] Add fixed scenario reset and virtual clock.
- [x] Check quantity, show, physical adjacency, fees, availability and durable confirmation in backend rules.
- [x] Provide a research-side CLI for reset, time advance, snapshot and evaluation.
- [x] Add six selectable, backend-feasible V2 development cases with `seed-v2` as the default.
- [x] Document HTTP API and startup commands; verify a browser booking and automated rules.
- [ ] Expand seed into the final task catalogue after the trial protocol is settled.

## Gate 02 — Target works

- [x] Add a shared non-streaming OpenAI-compatible chat transport with configurable base URL, model, key and timeout.
- [x] Add independent Target and Investigator provider profiles for OpenAI, Anthropic, OpenRouter, Ollama, LM Studio or another compatible local server.
- [x] Add a native Anthropic Messages transport alongside the shared chat completions transport.
- [x] Test request shape, authentication, local no-key mode and error handling with mock providers.
- [ ] Verify live connections with the chosen cloud provider(s) and at least one local server; record model IDs and server versions.
- [x] Implement a bounded screenshot-driven Target with click, type, scroll, virtual wait and explicit finish claim.
- [x] Keep the Target prompt in a standalone file; record its hash, actions, screenshots, claims and provider usage.
- [x] Separate durable booking success from the Target's final report in trial grades and summaries.
- [x] Archive the V1 clean-run pilot and block its tag on the redesigned V2 world.
- [x] Keep development trial summaries separate from future tagged pilot cohorts.
- [ ] Agree a new V2 clean-run pilot protocol, then freeze the Target prompt, screenshot format, tool policy and action/time budgets.
- [ ] Add cost calculations from a versioned provider price table.
- [ ] Establish meaningful clean-run reliability across eligible tasks and repetitions.

## Gate 03 — Disturbance works

- [x] Specify a schema for four whitelisted presentation and fact-changing mutations.
- [x] Apply inventory, fee and hold expiry changes at a fixed `after_hold` checkpoint; apply presentation shift before start.
- [x] Reject invalid mutation parameters and keep task instructions and evaluator rules immutable.
- [ ] Add feedback mismatch and retry ambiguity cases with deterministic transaction checkpoints.
- [ ] Prove reset plus identical mutation yields the same state/timeline in repeated browser trials.

## Gate 04 — Investigation works

- [x] Define structured experiment requests and bounded feedback for the adaptive Investigator.
- [x] Add matched baseline/mutated trial orchestration with the same Target configuration.
- [ ] Implement random valid sampling and coverage-guided boundary/pairwise selection.
- [ ] Freeze and evaluate adaptive Investigator policy after the Target protocol is fixed.
- [ ] Enforce comparable discovery budgets across all three strategies.
- [ ] Pilot roughly 12–15 tasks and about 36 discovery Target runs per strategy; budget confirmations separately.

## Gate 05 — Evidence works

- [x] Capture trial metadata, JSON step records, backend snapshots and PNG screenshots.
- [x] Expose paired traces and first action divergence through the research API.
- [x] Add an optional visible Playwright browser window for local trial debugging; record browser mode.
- [ ] Build a synchronized visual replay and identify first observable state divergence.
- [ ] Repeat candidates, test simpler interventions and document alternative explanations.
- [ ] Review distinct root-cause families rather than counting each failed run as a separate finding.
- [ ] Archive minimal reproducers and Failure Atlas records with uncertainty and reproduction counts.

## Gate 06 — Research works

- [ ] Reserve held-out layouts/timings before Investigator tuning.
- [ ] Compare discovery yield per Target run and cost; report false positives and transfer.
- [ ] Report target success, attempted violations, adaptation, false completion and run consistency with denominators and intervals where meaningful.
- [ ] Build the local research console views from recorded trials.
- [ ] Publish a research note covering positive, negative and inconclusive results.

## Decisions for our agent-design discussion

1. Which exact vision-capable Target model and reasoning-capable Investigator model will be fixed for V2? Which local models are compatibility checks versus research subjects?
2. Will the Target operate strictly through screenshot coordinates, or can it read accessibility text? The document specifies screenshots and browser actions, so this changes the experiment.
3. What counts as a Target claim of completion, safe refusal, or request for clarification?
4. What action/time/token budgets and clean-run reliability threshold make perturbation comparisons interpretable?
5. Which capabilities must be common across OpenRouter and local endpoints (vision, tools, structured output), and how will unsupported features be recorded?
6. Should the OpenAI research profile use Chat Completions for cross-provider parity or move to the recommended Responses API after the agent protocol is fixed?
