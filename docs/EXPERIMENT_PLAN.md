# Faultline experiment implementation plan

This plan tracks development, not research findings. The six V2 cases are fixtures;
confirmatory study cases, model routes and budgets have not been frozen.

1. **Study design and clean baseline**
   - [x] Support a configurable OpenRouter cohort, randomized development schedules and usage capture.
   - [x] Add dedicated repeated clean-pilot runs and separate reliability reporting.
   - [x] Prepare a six-trial, $0.20 maximum development screen with a smaller viewport and randomized order.
   - [ ] Verify a provider-enforced capped pilot key and execute the screen within the approved budget.
   - [ ] Define eligible cases, model and route versions, budgets, success threshold and analysis plan.
   - [ ] Run repeated clean trials and review failures before disturbance comparisons.
2. **Controlled disturbance search**
   - [x] Implement four bounded, single-mutation families and paired trials.
   - [x] Implement reproducible random and coverage-guided proposal selection over a shared finite candidate space.
   - [x] Integrate selected proposals with paired trial scheduling and persistent strategy attribution.
   - [ ] Add deterministic feedback mismatch and retry ambiguity disturbances.
   - [ ] Verify repeatability of reset and mutation at browser level.
3. **Fair strategy comparison**
   - [ ] Run random, coverage-guided and adaptive strategies with equal Target-run budgets and feedback.
   - [ ] Record strategy, seed, candidate space, all proposals, failures and exclusions.
   - [ ] Reserve held-out cases and allocate confirmation runs separately.
4. **Evidence and analysis**
   - [x] Add action-aligned paired replay with pre-action screenshots and first action difference.
   - [x] Show descriptive matched booking outcomes with explicit eligibility and exclusion counts.
   - [ ] Identify and review the first observable state divergence; action differences are not a substitute.
   - [ ] Confirm and group distinct failure mechanisms, test alternative explanations and record negative results.
   - [ ] Report denominators, uncertainty, cost, reproduction and held-out transfer.
5. **Research console and reporting**
   - [x] Add a development console with experiment setup, trial log, outcome counts and screenshot inspector.
   - [ ] Build state-aligned replay, failure atlas and confirmatory strategy-comparison views.
   - [ ] Produce a research note, including limitations and inconclusive results.

Current strategy development uses one mutation at a time. Pairwise combinations require
an explicit multi-mutation contract and deterministic checkpoints; they must not be
claimed as covered until implemented and tested.
