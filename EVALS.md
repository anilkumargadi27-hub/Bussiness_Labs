# Atlas · Evaluation report

## 1. Which checks passed?

The test set contains 68 distinct cases. The knowledge cases run with three retrieval configurations. The main path uses hybrid retrieval. We observed 67 matches across 68 main-path cases. These are narrow, developer-written regression checks. They do not estimate performance on unseen client data.

| Local HTTP run | Matched | Median ms | P95 ms |
|---|---:|---:|---:|
| Keyword | 23/24 | 1.54 | 1.98 |
| Concept and latent vectors | 24/24 | 1.46 | 1.68 |
| Hybrid | 24/24 | 1.64 | 1.80 |
| Email intent | 22/22 | 13.51 | 16.98 |
| Scope topics and changes | 21/22 | 11.37 | 26.08 |

**Knowledge.** The expected result is the first article ID, or an abstention. The set includes settings, screenshots, geography, billing, search, unsupported questions and an instruction override. An ID match does not guarantee factual completeness. A separate integration test checks that a visible screenshot label appears in the answer.

**Inbox.** The evaluator submits unfamiliar phrasing to the draft endpoint and compares the primary intent. Separate tests cover edits, rejected drafts, high-risk review, twenty distinct approvals, duplicate requests and parallel review attempts. The category score cannot measure empathy or whether a real agent would send a reply unchanged.

**Scope.** Each case checks the exact topic and change flags over a short transcript. Follow-ups create and approve a baseline before analysis. A separate long-input test verifies that requests survive at the start, middle and end. The estimator is checked for ordering and arithmetic. No reviewed project-hour references were available to measure estimate accuracy.

### Can a simple classifier handle these decisions?

We compared two local models on the same 68 inputs. Multinomial naive Bayes matched 18/24 article IDs, 18/22 intents and 21/22 first meeting topics. Character trigram nearest neighbour matched 21/24, 17/22 and 20/22. Both selected a source for the unsupported satellite question. This supports keeping explicit abstention checks.

Training used the starter articles, 50 synthetic emails and the topic vocabulary. The scope comparison measures one topic per input, including removals. Each timing averages 25 predictions without network or training. Provider fees were zero. Compute costs were not measured. These trials cannot evaluate generated text. [Per-case results and latency](evaluations/results/local_models.json) · [Reproduce locally](evaluations/local_models.py)

[Inputs](evaluations/cases.json) · [All 116 observations](evaluations/results/details.json) · [Summary](evaluations/results/summary.json) · [Runner](evaluations/run.py)

<div style="break-after:page"></div>

## 2. Failures, feedback and cost

**A retrieval failure.** KN-09 asked how to modify a template. The original hybrid retrieval chose the guide for creating a new one. Separating creation terms from editing terms changed the same 24-case hybrid result from 23 to 24 matches. The keyword baseline still misses KN-09. Because this improvement used the test case, a new blind set is needed.

**A scope disagreement.** SC-08 asked for an improved mobile interface. The system captured mobile work and asked for a measurable target. The reference expected only the mobile flag. We kept the failure visible. Asking the question may be useful even though the strict check fails.

**Feedback experiment.** After two human-edit simulations in the same category, we compared v1 and v2 on 24 fixed inputs. The mean reply length fell from 41.5 to 34.5 words. Twenty-one replies became shorter and all 24 kept the same source list. Length measures brevity, not correctness. The interface can switch back to v1. [Observations](evaluations/results/feedback.json)

**Source reliability.** The local text pass processed 1,559 of 1,560 URLs across 12 categories and 143 folders. It produced 9,727 chunks and identified 6,352 image references. Article 12000030833 returned HTTP 404. This pass did not run OCR across all images. Eight separately inspected starter screenshots supply searchable evidence. [Crawl data](evaluations/results/crawl.json)

**Live model comparison remains pending.** No Anthropic credential was available. The offline runs above used no Claude calls. Claude cost, response quality and latency are unmeasured. The two-model runner compares 24 knowledge, 22 drafting and 22 extraction inputs per model. It records tokens, cost and elapsed time. Reviewers must still check factual support, draft quality and extraction results. Vision and proposal-writing choices also need separate trials before claiming a validated routing decision.

**Reproduction.** Start a clean native stack without daily sync or live models. Run `python evaluations/run.py` and `python evaluations/feedback.py`. Both write measured data to the results folder. Run `npm test` and `BROWSER=1 bash scripts/check.sh` with Chromium installed for workflow tests. [Live setup](docs/DEPLOYMENT.md)
