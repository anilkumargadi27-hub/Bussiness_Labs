# Deploy and verify Atlas

## Local deployment

Run `docker compose up --build` at the repository root. The multi-stage Dockerfile builds the React client with Node 24, installs Python 3.12 dependencies and Tesseract, then runs as an unprivileged user. `bash scripts/start.sh` starts the Node inbox on loopback port 8101 and Uvicorn on `0.0.0.0:$PORT`. Port 8000 is the default. Keep a single Python worker because the search index and scheduler live in memory.

Local Compose stores both SQLite databases on a named volume. Keep that volume for subsequent runs. A private PostgreSQL `DATABASE_URL` moves the Python records only. The inbox always needs a durable writable data directory to preserve its state. The free public container has temporary storage. Use fictional data and save important exports elsewhere.

## Encrypted recovery on the SQLite demo

Set `RECOVERY_KEY` once in the service environment using a cryptographically random secret of at least 32 characters. Keep it stable across releases. The existing service has a key configured independently from Git. A new installation requires its own key. Losing the key makes existing copies unreadable. The Docker volume still works when browser recovery is disabled.

After successful browser writes, the gateway reads both SQLite files in one transaction and encrypts one workspace using AES-GCM. The browser stores the result on the current device. On reload a verified copy can restore an empty workspace only. Existing server records always win. Automatic delivery simulation stays off after recovery. The previous server instance ID blocks stale writes from tabs left open during deployment. Reload those tabs before continuing.

Backups have limits of 8 MB of uncompressed records and 580,000 encoded characters. Clearing browser data, private browsing, disabled storage, different devices or an interrupted save can prevent recovery. The copy excludes global ingestion, the automation switch and recordings. For important work, use the individual exports. The readable archive contains recent data only. Keep exported files private. This recovery path is disabled when Python uses PostgreSQL.

## Render

The public [web service](https://business-labs-ai-consultant.onrender.com/) uses the GitHub integration for `anilkumargadi27-hub/Bussiness_Labs` on `main` with automatic deployment on commit. The build uses the root Dockerfile and its default command. [render.yaml](../render.yaml) is the equivalent blueprint for a new service. Editing that file alone does not reconfigure an existing manually connected service.

1. Reuse the existing service. Check its repository, branch and Docker runtime. Keep credentials in private environment settings. Leave model access disabled for a free public demonstration.
2. Monitor [CI](https://github.com/anilkumargadi27-hub/Bussiness_Labs/actions) and the deploy log independently. A push can trigger both at the same time.
3. Match the deployed revision to GitHub, then exercise the UI. Health verifies the Python database and the Node service. Allow extra startup time after inactivity.

```bash
url=https://business-labs-ai-consultant.onrender.com
git fetch origin main
curl -fsS --retry 3 "$url/api/health" | jq -e --arg sha "$(git rev-parse origin/main)" '.status == "ok" and .version == $sha'
curl -fsS "$url/api/knowledge/ingestion/status"
BASE_URL="$url" python tests/browser.py
```

The browser test requires Playwright with Chromium. Run `pip install playwright` and `python -m playwright install chromium` in the test environment. Use `CHROME` for an existing compatible browser binary. For a failing release, check build logs and both processes, then correct or revert the specific change in Git and verify the new SHA.

## Source maintenance

The public setup uses `DAILY_LIMIT=40`, `IMAGE_LIMIT=-1`, `ROTATE_DAILY=1` and `USE_CATALOG=1`. On a new disk the starting offset rotates by UTC day. With an existing manifest, older outstanding work goes first. OCR runs one image at a time. The service checks for a due run on startup and every 30 minutes. A GitHub workflow requests health and checks progress daily. Sleep, upstream downtime and replacement of the filesystem can interrupt continuity. A finished run means the batch ended. Inspect `failed`, `checked`, `ocr` and `remaining` before interpreting the result.

For an initial durable local load, run the command below with the main service stopped. Start the service again after it finishes so it loads the index. The same volume retains completed work. Use `LIMIT=10` for a short trial. An uncapped read can take hours. Respect the upstream site's robots rules and avoid running multiple crawlers.

```bash
docker compose run --rm -e PYTHONPATH=. -e LIMIT=0 -e IMAGE_LIMIT=-1 consultant python task1-knowledge-brain/crawl.py
```

`IMAGE_LIMIT=-1` attempts all eligible images, zero disables image processing and a positive number limits images per article. Use the same policy for subsequent refreshes. Changing the image policy makes older records eligible for processing again. The operator-only [API](API.md) can trigger a refresh without restarting. `DAILY_LIMIT=0` disables the timer. A zero limit on the manual endpoint means all due articles.

## Optional paid Claude trials

Use a secure private environment only after the owner has authorized spending and data transfer. Keep secrets out of Git and chat. See [.env.example](../.env.example) for variable names. Store a random `ADMIN_TOKEN` and `ANTHROPIC_API_KEY` server-side. Set `ANTHROPIC_MODEL` to an accessible model. Operator requests need the token in `X-Admin` plus `X-Live: true` and the usual workspace header. Verify `live` in health before interpreting any result as a provider response. Use the operator token in Settings only on a trusted deployment. Never enter the Anthropic key in the UI. `ENABLE_VISION=true` separately enables paid calls during supported image processing. Keep it off until explicitly budgeted.

For the two-model benchmark, use a private native Python environment with the requirements installed. Export the key, two distinct accessible IDs in `ANTHROPIC_MODEL` and `ANTHROPIC_EVAL_MODEL`, and `MODEL_RATES_USD_PER_MILLION` as a JSON object keyed by the exact IDs. Each value is a pair of verified input and output rates. Run `ALLOW_MODEL_EVAL=yes python evaluations/live.py` only with a budget for 136 trials plus possible retries. Inspect the private `data/comparison-*.jsonl` records for errors, support, draft quality and extraction accuracy. Report token-based estimates separately from provider billing. The runner exercises component prompts. Vision and proposal generation require additional task-specific comparisons. Publish only reviewed, sanitized metrics.
