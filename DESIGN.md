# Atlas · Design decisions

## 1. Keep one answer across three conversations

A support lead receives a question about which members appear in a directory search. An account manager gets the same question by email. Later, a client asks a developer to build “better local search.” Without a shared source, one person may quote custom code for a setting another person already uses.

Atlas gives all three people the same place to check. A reviewer can open the documentation, inspect the screenshot and decide what to promise. A missing answer creates work for an expert. A confirmed answer stays inside the workspace where it was supplied.

The public workspace opens on Knowledge Brain because an operator can verify the most important dependency before drafting a reply or quoting hours. The other two screens accept new inputs. Each has a useful example so the reviewer can try the work without learning a data format first.

### How the services connect

```mermaid
flowchart TD
    UI["React workspace"] --> GW["FastAPI gateway"]
    GW --> KB["Python Knowledge Brain"]
    GW --> IN["TypeScript Inbox Agent"]
    GW --> SC["Python Scope Builder"]
    IN -->|HTTP query| KB
    SC -->|HTTP query| KB
    KB --> IDX["Article index and reviewed answers"]
    IN --> MAIL["SQLite drafts and approvals"]
    SC --> DB["Versioned project records"]
    KB --> DB
```

The Docker image starts two processes. FastAPI serves the production UI, knowledge routes and scope routes. Node listens on loopback. Both downstream clients cross a real HTTP boundary for knowledge, even though the Python routers share a process. A request ID links a feasibility result or draft back to its query. If either server exits, the supervisor exits so the host can restart it.

<div style="break-after:page"></div>

## 2. Decide what counts as evidence

### Read once and refresh safely

The crawler reads the Brilliant Directories sitemap and retains the source hierarchy. It limits concurrency, delays requests, respects robots instructions and retries temporary failures. Each completed article updates a durable manifest on the configured database. An interruption leaves the completed entries intact.

A daily pass compares URLs and modification dates. A periodic recheck covers old entries even when timestamps are unchanged. The text and associated image metadata enter the content hash. A missing URL is tombstoned. A large unexpected sitemap reduction aborts the refresh for investigation. A failed page cannot erase the entire index.

### What the public service holds

The local bulk pass processed 1,559 pages. The public repository contains derived search terms and article references instead of a mirror of the help center. The service starts with 30 paraphrased guides and eight screenshot notes. For a miss it can look up a catalog entry and fetch the source on demand. It also ingests a bounded batch in the background. The catalog count and current indexed-page count therefore describe different things.

Section boundaries keep related instructions together. Long sections overlap. Each image retains an article, position and nearby text. Tesseract reads permitted images and results are cached by content hash. A separately enabled Claude vision call can interpret controls. Unsupported hosts and unreadable images remain uncertain.

### When to answer

The index combines term matches and a synonym-aware sparse representation. On collections of 4 to 800 chunks it also projects weighted term vectors into a latent space using singular value decomposition. Larger collections skip the dense step to bound memory. The service rebuilds in-memory vectors from stored documents on refresh. The ranking score is never shown as a probability.

The operator-enabled Claude path sees retrieved excerpts and must return a structured answer with source IDs. The API checks membership of those IDs. A valid ID alone cannot prove every claim, so reviewers still inspect the cited article. The offline path returns the best matching passage. A miss becomes an expert task. Reviewed answers match normalized questions within one workspace, which limits unintended reuse but misses paraphrases.

<div style="break-after:page"></div>

## 3. Decide what the system can do by itself

### Email

A billing question can look like a simple how-to. The classifier therefore checks sensitive intents first and retains other matches. A typed client sends the selected question to the Knowledge Brain. A draft carries its evidence, risk, tone, version and request ID. The demo uses templates. The operator path asks Claude for a structured reply using the available facts.

The reviewer can approve, replace, reject or escalate. Approval writes the final text, reason and decision in one transaction. A distinct delivery key prevents duplicate sends. Superseded drafts cannot be approved. “Same kind” means the primary category. “Unchanged” means an exact match after the review form trims exterior whitespace.

Only a grounded low-risk draft can count. Twenty consecutive qualifying reviews unlock optional simulated automation. An edit, rejection or an unsafe draft resets the category. Automation starts disabled. It never contacts an external mailbox. The team can pause it at any time.

Two approved corrections marked “Too long” in one category cause prompt v2 to shorten later replies of that kind. Returning to v1 disables the adaptation. This intentionally small rule can be inspected and tested. It cannot learn every stylistic preference.

### Meetings

The analyst segments long transcripts with overlap and preserves line numbers. The consultant identifies questions and constraints. The feasibility stage checks the API before the estimator assigns hours. Each stage has a narrow output. Deterministic functions handle arithmetic and comparisons. Claude handles structured extraction and proposal wording when enabled.

A follow-up starts from the latest approved baseline. Omitted items stay in scope. Explicit removals leave a change record. Added and modified requirements are flagged for a quotation review. A stale proposal cannot replace a newer approval. The estimate includes confirmation, implementation and handover. For each task the expected effort is (low + 4 × likely + high) / 6. The starting hours are heuristics. The client needs an engineer's review before treating them as a commercial commitment.

<div style="break-after:page"></div>

## 4. What we chose to leave out

### Cost and model choices

The most important model decision is whether the additional accuracy of a more capable Claude model justifies its extra cost and time for each task. The code makes the model configurable. The defaults are provisional. No live Claude benchmark was authorized in this run. The comparison runner keeps provider measurements separate from the offline regression suite.

A second database service and a large local embedding model would add resource needs to a free demonstration. The application can use a dedicated PostgreSQL connection for Python records. Inbox state uses SQLite. The Compose volume keeps local data across restarts. The free public instance can lose state, including approvals and the crawl manifest, during replacement. A browser copy can recover one workspace on an empty container. The server authenticates it against the workspace before restoring both SQLite files in a transaction. Article caches still reset. Important estimates can be exported as JSON or PDF.

### Limits and next work

- A catalog match may point to an unavailable page. The application must abstain when it cannot fetch evidence. The source returned 404 for one sitemap entry.
- Similar wording can be misleading. A strong term match can return irrelevant settings. The offline path works best for a single question at a time.
- A topic ID is useful for a radius change. It is less reliable when several unrelated requirements share the same topic. Duplicate topics are flagged for review. A person should confirm the comparison.
- The public review controls are isolated demonstrations. They do not confer authority to publish company policy or authorize financial actions.
- The scheduler can catch up at startup. Daily continuity still depends on a running service and durable checkpoints. A bounded batch does not refresh the entire source every day.

I would prioritize durable storage for every service, authenticated business roles and a reviewed evaluation set based on real conversations. Then I would use observed estimate errors and source-quality failures to decide whether richer retrieval or more agent calls justify their cost. I left out real outbound mail and proposal delivery because an assessment should not contact customers.
