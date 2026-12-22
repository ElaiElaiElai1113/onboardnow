# OnboardNow

An agency client onboarding demo with a client portal, an operator approval queue and inspectable automation runs.

[Read the case study](docs/CASE_STUDY.md) · [Review the service boundaries](docs/INTEGRATIONS.md)

[Watch the 68-second walkthrough and read the case study](https://portfolio-inky-eight-48.vercel.app/projects/onboardnow)

## Tenant onboarding with LeadFlow

[Watch the 44-second integration demo](https://portfolio-inky-eight-48.vercel.app/projects/leadflow-onboardnow) · [LeadFlow source](https://github.com/ElaiElaiElai1113/leadflow-rentalops-ai)

[Follow a Won lead through move-in](docs/MOVE_IN.md). The Leasing desk receives conversions from the local LeadFlow app. The existing agency projects can still run independently.

## Try the local preview

Open [the agency dashboard](http://127.0.0.1:8260/). The demo contains sample data only.

1. Choose **Field Notes** and open **Client portal**. Fill the sample, submit the brief, upload a small sample file and mark one permission shared.
2. Return to the dashboard. Review the generated summary and welcome email, then choose **Approve & set up**. To skip intake, start with **Orbit Coffee**.
3. Verify the reported permission, then choose **Send reminder**. Inspect the reminder receipt under **Workflow runs** or open [Mailpit](http://127.0.0.1:8127/). No relay is configured.
4. Report and verify the other items. Complete the checklist. After calendar sync, choose **Complete handoff**.
5. For a recovery exercise open an active client such as **Luna Skin**. Choose **Simulate calendar outage**, wait for three failed attempts, then choose **Retry job**. The practice job fails deliberately. Its retry performs a real CalDAV sync.

Manage template checklists in **Templates**. Switch workspaces at the top left. Both workspaces belong to the same local operator.

## Install in a fresh directory

Windows x64, Chrome, Node 24, npm, Python 3.14 and curl.exe. The native setup needs several GB of free disk. npm installs n8n in a separate local directory. The model download is about 1.1 GB. Use a clean checkout, not a directory with existing dependency junctions.

```powershell
npm.cmd ci
python -m venv .local/venv
$py = ".local/venv/Scripts/python.exe"
& $py -m pip install -r requirements.txt
npm.cmd install --prefix .local/runtime --legacy-peer-deps --no-audit --no-fund n8n@2.50.16
& $py setup_local.py
npm.cmd run build
& $py run_local.py
```

The launcher initializes a private PostgreSQL cluster, starts local services, imports and activates the three n8n workflows and serves the web app. Allow a few minutes on first start. In a second PowerShell window from this directory, run the following once to seed nine example clients.

```powershell
.local/venv/Scripts/python.exe demo.py
```

On later starts, run **`.local/venv/Scripts/python.exe run_local.py`**. If it is already running, open the dashboard. Close the launcher with Ctrl+C. PostgreSQL keeps its data and can stay running. To stop only the demo cluster after closing the app, use `.local/venv/Scripts/python.exe -c "from backend.db import ctl;ctl('stop','-m','fast')"`. The launcher's log files are in `.local`. Do not commit that directory, tokens, inbox data, generated client files or browser traces.

## Check the implementation

With the app running, execute these checks in sequence.

```powershell
.local/venv/Scripts/python.exe -m pytest -q
node tests/audit.mjs
npm.cmd run test:ui
node tests/inspect.mjs
```

pytest isolates each database test in a disposable PostgreSQL schema. Cloud calls use an HTTP test transport. The audit browser check simulates slow service responses and failed optional jobs, then verifies that calendar sync still gates handoff. The Chrome journey creates a sample client in Fieldwork and verifies the saved file, Mailpit reminder, recovery and completed CalDAV entries. Layout captures land in `evidence/`. To record an additional local walkthrough use `$env:DEMO_NAME = 'New Clay Studio'` with a unique name and `node tests/browser.mjs --record`. Recording requires Playwright's FFmpeg binary, installable with `npx.cmd playwright install ffmpeg`. Recording runs the onboarding flow for a sample client in Forma Studio. No test activates cloud provisioning.

## Code map

- `src/main.tsx` and `src/style.css` contain the two browser interfaces.
- `backend/main.py` validates requests, separates portal and operator routes and enforces transitions.
- `backend/db.py` stores project snapshots, job keys, events and provider receipts.
- `backend/jobs.py` dispatches jobs, retries interrupted work and schedules missing-item reminders every 48 hours while the app is running.
- `backend/providers.py` implements local and optional cloud clients.
- `workflows/` holds the three versioned n8n import files. Regenerate with `python workflows.py` after editing their definitions.

This is a loopback-only demonstration for synthetic data. The operator interface assumes a trusted computer. Do not expose these ports or use real customer information.
