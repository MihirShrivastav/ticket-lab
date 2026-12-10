# Faultline / TicketLab

Faultline studies how autonomous agents handle changes during a booking task. TicketLab is the local ticket marketplace used for those experiments. The source brief is [docs/Faultline_TicketLab_Project_Description.docx](docs/Faultline_TicketLab_Project_Description.docx). The public website shows events and bookings; research controls are kept behind a separate API and CLI.

## Start the website

Use Python 3.11+ and Node 22.17+ from the repository root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
npm ci
npm run build
uvicorn ticketlab.api:app --reload
```

Open `http://127.0.0.1:8000`. The generated API reference is at `/docs`. The service reports a clear startup error when the frontend has not been built. For frontend editing, `npm run dev` starts Vite, which proxies API requests to the Python service.

The separate research workspace is at `http://127.0.0.1:8000/lab`. Set `FAULTLINE_RESEARCH_TOKEN` in `.env` and enter it there; configure an OpenRouter key before running experiments. See [RESEARCH_API.md](docs/RESEARCH_API.md) for controls and limitations.

The default world database is `.data/ticketlab-v2.sqlite`. Research records use `.data/research-v2.sqlite` and `.data/traces-v2/`. Existing V1 files are not changed. Set `TICKETLAB_DB`, `FAULTLINE_RESEARCH_DB`, and `FAULTLINE_TRACE_DIR` to use other paths. The V2 world has nine fictional events and fifteen showtimes. Prices use integer USD cents and the booking clock is virtual.

The photos are stored locally under `frontend/public/media/`; [photo sources](frontend/public/media/CREDITS.md) and the [Outfit font license](frontend/public/fonts/OFL.txt) are included. The site makes no image or font network request at runtime.

## Check the build

```powershell
pip install -r requirements-dev.txt
python -m playwright install chromium
npm run build
python -m pytest -q
python -m scripts.ui_smoke
```

The UI smoke check uses a temporary database, completes a booking, checks desktop and phone layouts, and saves screenshots under `output/playwright/`. If Playwright's browser download is unavailable and Chrome is installed, run `python -m scripts.ui_smoke --channel chrome`. On Linux, Playwright may need `python -m playwright install --with-deps chromium`.

## Research controls

```powershell
python -m ticketlab.cli reset
python -m ticketlab.cli reset city-lights-three-v2
python -m ticketlab.cli advance 300
python -m ticketlab.cli evaluate
python -m ticketlab.cli timeline
python -m ticketlab.cli snapshot
```

`reset` restores a deterministic V2 case and the virtual clock. These commands must stay outside the Target Agent's browser. The six cases are development fixtures, not a validated study cohort. The V1 clean-run pilot tag is retired for this new world; a V2 protocol must be agreed before paid comparisons. This redesign does not start model trials.

The Python provider layer supports OpenAI, Anthropic, OpenRouter, Ollama, LM Studio, and other OpenAI-compatible local servers. Configure keys and model IDs in the ignored `.env` file using `.env.example` as a template. The protected research API requires `FAULTLINE_RESEARCH_TOKEN`. See [API.md](docs/API.md), [RESEARCH_API.md](docs/RESEARCH_API.md), [LLM_PROVIDERS.md](docs/LLM_PROVIDERS.md), [TARGET_PROTOCOL.md](docs/TARGET_PROTOCOL.md), and [MILESTONES.md](docs/MILESTONES.md).
