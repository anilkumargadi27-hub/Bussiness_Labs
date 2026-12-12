"""Opt-in two-model comparison. Use only with a provider budget. Output stays outside version control."""

import asyncio, os, json, time, sys
from pathlib import Path
from pydantic import BaseModel

sys.path[:0] = [".", "task1-knowledge-brain", "task3-meeting-to-scope"]
from storage import initialize, transaction, rows, ROOT, uid
import models, search
from brain import Answer
from agents import Extract


class Reply(BaseModel):
    intent: str
    reply: str
    needs_review: bool


async def compare():
    if os.getenv("ALLOW_MODEL_EVAL") != "yes" or not models.KEY:
        raise SystemExit(
            "Live evaluation off. Set the key and explicitly authorize ALLOW_MODEL_EVAL=yes."
        )
    pair = [models.MODEL, os.environ["ANTHROPIC_EVAL_MODEL"]]
    if len(set(pair)) < 2:
        raise SystemExit("Supply two distinct model IDs")
    rates = json.loads(os.environ["MODEL_RATES_USD_PER_MILLION"])
    if not all(len(rates[m]) == 2 for m in pair):
        raise SystemExit("Provide input and output rates per model.")
    initialize()
    kb = search.load()
    cases = json.loads(Path("evaluations/cases.json").read_text())
    out = ROOT / ("comparison-" + uid() + ".jsonl")
    for group, items in cases.items():
        for i, (question, target, *baseline) in enumerate(items):
            if group == "Knowledge":
                args = (
                    "Only answer supported claims. Return exact supporting IDs or abstain.",
                    dict(question=question, evidence=kb.find(question)),
                    Answer,
                )
            elif group == "Inbox":
                args = (
                    "Classify as How-to, Quote, Project, Complaint, Follow-up, Troubleshooting, Billing or Unclear. Write a safe reply with no unsupported claims.",
                    dict(body=question, evidence=kb.find(question)),
                    Reply,
                )
            else:
                args = (
                    "Return atomic client requests, questions, deadlines, removals and constraints with 1-based line numbers.",
                    dict(transcript=question, earlier=baseline),
                    Extract,
                )
            for name in pair:
                space = uid()
                row = dict(
                    group=group,
                    index=i + 1,
                    model=name,
                    version="benchmark-v1",
                    target=target,
                    review=None,
                )
                t = time.monotonic()
                try:
                    value = await models.generate(space, group, *args, model=name)
                    with transaction() as sql:
                        u = rows(sql, space, "activity")[0]["usage"]
                    inp, output = rates[name]
                    row.update(
                        output=value.model_dump(),
                        tokens=u,
                        cost_usd=(u["input_tokens"] * inp + u["output_tokens"] * output)
                        / 1e6,
                    )
                    if group == "Knowledge":
                        row["source_match"] = (
                            (target in value.source_ids and value.supported)
                            if target != "abstain"
                            else not value.supported
                        )
                    if group == "Inbox":
                        row["intent_match"] = value.intent == target
                except Exception as e:
                    row.update(failed=type(e).__name__)
                row.update(ms=round(1000 * (time.monotonic() - t), 2))
                with out.open("a") as f:
                    f.write(json.dumps(row) + "\n")
                print(
                    group,
                    i + 1,
                    name,
                    "failed" if "failed" in row else "recorded",
                    flush=True,
                )
    print(out)


if __name__ == "__main__":
    asyncio.run(compare())
