# Clean pilot: small development screen

Status: prepared, not run. This is an exploratory feasibility screen, not a frozen
research protocol or a model ranking.

- Maximum requested spend: **$0.20 total**. Use a dedicated OpenRouter key with a
  non-resetting provider-enforced remaining limit no higher than $0.20. Include BYOK
  usage in that limit, or confirm that no BYOK provider keys are enabled. The application itself does
  not enforce a dollar limit. Verify the key's limit before starting; do not expose it.
- Six proposed models: GPT-6 Luna, Claude Haiku 5.5, DeepSeek V4.1 Flash 1017,
  Muse Glimmer 30B, Qwen4 35B A3B and GLM 5.3 Flash, using the IDs in the cohort CLI.
- One clean `seed-v2` task per model, in randomized order using seed 42: **six trials**.
  No mutations. This is too small to estimate reliability or compare models.
- At most 12 browser actions per trial, with at most one model request per action.
  A truncated run is not proof that the model is incapable of completing the task.
- Screenshot and browser viewport: **1024 × 768 CSS pixels**, PNG. Coordinates refer
  to that viewport. Resizing the viewport may change the interface layout; do not pool
  these runs with earlier 1280 × 900 runs as if conditions were identical.
- Target prompt hash, model ID, route, viewport and output cap are recorded with each
  trial. Default OpenRouter routing can vary by request; inspect returned provenance.
- Report booking success, verified completion, false completion, unsafe attempts,
  failures, actual usage and missing costs. Inspect traces before deciding whether
  additional repetitions or changed action budgets are warranted. Do not infer a
  reliability threshold from this screen.

Create the manifest from the repository root:

```powershell
.\.venv\Scripts\python.exe -m ticketlab.research.study plan .data\clean-screen-2026.json --study-id clean-screen-2026 --case seed-v2 --repetitions 1 --seed 42 --max-actions 12
```

After verifying the capped key and starting the service, run:

```powershell
.\.venv\Scripts\python.exe -m ticketlab.research.study run .data\clean-screen-2026.json --max-key-remaining 0.20
```

If the key excludes BYOK but the workspace has no BYOK provider keys, append `--no-byok`
to confirm that condition. The runner cannot independently verify workspace BYOK settings.

The journal prevents automatic reruns. If interrupted, inspect trial records and the
journal before creating a new schedule; a request may have been accepted even if its
response was not received. The key cap is shared with any other requests using that key.
