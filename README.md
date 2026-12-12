# Atlas · AI Tech Consultant

[Open the public demo](https://business-labs-ai-consultant.onrender.com/) · [Health](https://business-labs-ai-consultant.onrender.com/api/health) · [Interactive API](https://business-labs-ai-consultant.onrender.com/docs)

Gadi Anilkumar · Business Labs capstone

A support team can check a setting once, cite it in an email and use the same evidence to avoid quoting unnecessary development.

1. **Knowledge Brain** — Ask “How do I change the default search radius?” Open the screenshot. Ask an unsupported question and teach the workspace a reviewed answer.
2. **Inbox Agent** — Draft a reply, edit it and simulate approval. Inspect the review history and category streak. Use *Import JSON* for original examples.
3. **Scope Builder** — Build and approve A, then run C. Inspect what changed and download the proposal. Try B as a separate project.

## Run from a clean clone

Install Git and Docker with Compose v2. From the cloned repository run:

```sh
docker compose up --build
```

Open [localhost:8000](http://localhost:8000). The starter works without secrets. The public demo uses local retrieval, templates and rules. Live Claude requires server credentials and operator access. Public records can reset on redeploy. Use fictional data only. No real email or proposal is sent.

For native tests use Python 3.12 and Node 24. Install with `pip install -r requirements.txt pytest` and `npm ci`. Run `npm run build && npm test && bash scripts/check.sh`. [CI](https://github.com/anilkumargadi27-hub/Bussiness_Labs/actions) also checks Chromium and Docker Compose.

[Design](DESIGN.md) · [Measurements](EVALS.md) · [AI log](AI_LOG.md) · [API](docs/API.md) · [Deployment](docs/DEPLOYMENT.md) · [Coverage](docs/REQUIREMENTS_MATRIX.md) · [Screens](docs/screenshots)

The 50 sample emails and three meetings are synthetic development examples. The candidate's own emails, recorded role-plays and on-camera introduction are separate requirements.
