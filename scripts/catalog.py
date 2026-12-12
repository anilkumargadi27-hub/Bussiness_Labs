"""Publish search metadata only, never a dump of the support site."""

import sys, json, math, collections
from pathlib import Path

sys.path[:0] = [".", "task1-knowledge-brain"]
from storage import rows, transaction, get
from search import terms

with transaction() as sql:
    docs = sorted(rows(sql, "kb", "article", 100000), key=lambda d: d["id"])
    state = get(sql, "kb", "job", "latest")
assert state["status"] == "finished"
counts = collections.Counter()
freqs = {}
for d in docs:
    if d.get("removed"):
        continue
    f = collections.Counter(terms(" ".join(c["text"] for c in d["chunks"])))
    freqs[d["id"]] = f
    counts.update(f.keys())
out = []
for d in docs:
    if d.get("removed"):
        continue
    f = freqs[d["id"]]
    tags = sorted(
        [
            w
            for w in f
            if w.isalpha()
            and w.isascii()
            and len(w) > 3
            and counts[w] >= 4
            and w not in terms(d["title"])
        ],
        key=lambda w: -math.log(len(docs) / counts[w]) * math.log(1 + f[w]),
    )[:6]
    out.append(
        [d["url"].split("/articles/")[-1], d["category"], d["folder"], " ".join(tags)]
    )
p = Path("datasets/catalog")
p.mkdir(exist_ok=True)
for n in range(0, len(out), 300):
    (p / f"{n // 300}.json").write_text(
        "[\n"
        + ",\n".join(json.dumps(r, ensure_ascii=False) for r in out[n : n + 300])
        + "\n]\n"
    )
Path("evaluations/results/crawl.json").write_text(
    json.dumps(
        dict(
            **state,
            chunks=sum(len(d["chunks"]) for d in docs),
            image_references=sum(len(d["images"]) for d in docs),
            categories=len({d["category"] for d in docs}),
            folders=len({d["folder"] for d in docs}),
            scope="local bulk text pass, distinct from the curated starter and its 8 OCR reviews",
        ),
        indent=2,
    )
)
