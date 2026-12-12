# Atlas HTTP API

Start the stack with `docker compose up --build`. The [interactive schema](https://business-labs-ai-consultant.onrender.com/docs) covers the Python services. This guide also covers the Node service behind the same gateway. Use JSON and UTF-8. Each private request needs an `X-Workspace` header with a random 64-character lowercase hex token. Possession grants access to that demo workspace. Use fictional examples, keep the token private and reuse it during a flow.

## Ask and review

This example uses Bash, curl, OpenSSL and jq. Use a new token for each independent trial.

```bash
api=http://localhost:8000/api
space=$(openssl rand -hex 32)
atlas_get() { curl -fsS -H "X-Workspace: $space" "$api/$1"; }
atlas_post() { curl -fsS -H "X-Workspace: $space" -H "Content-Type: application/json" -d "$2" "$api/$1"; }
atlas_post knowledge/query '{"question":"How do I change the default search radius?","origin":"chat","mode":"hybrid"}' | jq
q='{"question":"Can we book a bicycle on Neptune?"}'
key=$(atlas_post knowledge/query "$q" | jq -r .escalation_id)
atlas_get knowledge/escalations
atlas_post "knowledge/escalations/$key/resolve" '{"answer":"Our demo store does not offer bicycle rentals."}'
atlas_post knowledge/query "$q" | jq
```

`POST /api/knowledge/query` accepts a question of 2–3,000 characters, optional `context` up to 500 characters, `origin` (chat, inbox or scope) and `mode` (hybrid, keyword or semantic). The default is hybrid chat. The response includes `id`, `answer`, `status`, `needs_human`, `sources`, `escalation_id`, `model` and `latency_ms`. Each article source includes its ID, title, URL and passage. Check for optional image and caption. A workspace expert source has an empty URL. Respect `needs_human` even on HTTP 200.

An unanswered chat creates a review. Other callers may explicitly POST a question to `/api/knowledge/escalations`. Resolve with 3–2,400 characters. Repeating a resolution creates a new answer version. GET `/api/knowledge/history` and `/api/activity` show recent records.

## Draft and review

```bash
mail='{"id":"a1","name":"Ravi","subject":"Search area","body":"How do I change the default search radius?"}'
atlas_post inbox/import "[$mail]"
atlas_get inbox/list | jq '.samples[0]'
draft=$(atlas_post inbox/draft "$(jq -n --argjson m "$mail" '{mail:$m,tone:"Professional",version:"v2"}')")
echo "$draft" | jq '{id,kind,risk,request,text,sources}'
atlas_post inbox/review "$(jq -c '{id,text,decision:"Approve",reason:"Checked the cited guide"}' <<<"$draft")"
```

Import accepts 1–100 messages. Imported IDs are replaced on storage. To work with an imported copy, use its assigned ID from `list`. Direct drafting also accepts any fresh message. Use a unique alphanumeric ID including optional underscores and hyphens (1–64), a name (1–80), subject (1–250), body (3–6,000) and optional thread (up to 80). Tones are Professional, Friendly, Concise or Empathetic. Versions are v1 and v2. The draft's `request` references its knowledge result.

Review the latest draft using its returned `id`. Send the final `text` (1–9,000 characters), optional `reason` (up to 500) and one decision from Approve, Replace, Reject or Escalate. Inspect counts and review history with `GET /api/inbox/list`. POST `{"enabled":true}` to `/api/inbox/toggle` to allow simulated automatic delivery of qualifying messages. Send false to pause. No external email is sent.

## Approve and revise a scope

```bash
first=$(atlas_post scope '{"project":"Neighborhood","transcript":"Client: We need a search radius of 10 miles."}')
id=$(jq -r .id <<<"$first")
atlas_post "scope/$id/approve" '{}' | jq .approved
next=$(atlas_post scope "$(jq -n --arg b "$id" '{project:"Neighborhood",baseline:$b,transcript:"Client: Change the search radius to 25 miles."}')")
echo "$next" | jq '{version,total,delta,requirements,questions,removed}'
atlas_get "scope/$(jq -r .id <<<"$next")/pdf" > proposal.pdf
```

Use a project name of 1–100 characters and a transcript of 12–120,000. A follow-up needs the latest approved ID for that exact project. Each requirement carries its evidence, task hours, source reference and change flags. GET `/api/scope` lists the latest 40 versions. Unapproved PDFs are marked as drafts. Nothing is sent externally.

## Operations and failures

Public GET endpoints include `/api/health`, `/api/readiness`, `/api/evaluations`, `/api/scope/samples`, `/api/knowledge/stats`, `/api/knowledge/ingestion/status` and `/api/knowledge/articles?offset=0&limit=40`. Articles support exact category and folder filters and a page size of 1–100. An operator can POST `/api/knowledge/ingestion/run?limit=10` with `X-Admin`. A false `started` means another job is running. See [operator setup](DEPLOYMENT.md).

Check `detail` on errors. 401/403 indicate missing permission, 404 a missing record, 409 stale state or repeat delivery, 413 excessive size, 422 invalid input, 429 rate limiting and 502/503 dependency failure. Keep requests below 600,000 bytes. Re-read state before repeating a write. Use the response's `X-Request-Id` when investigating a specific HTTP call.

## Search and recovery

Use `GET /api/knowledge/articles?include_catalog=true&q=radius&limit=20&offset=0` to search titles, categories and folders. Catalog-only entries link to their source. Their title alone does not supply an answer.

When [recovery](DEPLOYMENT.md) is configured, `GET /api/workspace/snapshot` returns an authenticated, encrypted `capsule` for the active workspace. If no records exist the response indicates an empty workspace. POST the capsule as `{"capsule":"..."}` to `/api/workspace/recover` with the same private workspace header. A different workspace or altered capsule returns 422. Restoration never replaces existing work. For browser clients, echo the first `X-Instance` response header on subsequent writes and reload on an instance conflict.

Inbox import also returns assigned `ids` in batch order. The Evaluations endpoint includes a `baselines` array for the local classifier trials.
