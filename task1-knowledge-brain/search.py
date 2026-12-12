"""A sparse conceptual vector index with a latent semantic reranker."""

import re, math, collections, json, numpy as np
from pathlib import Path
from storage import transaction, rows

STOP = set(
    "i me my we do how the they them what where when why you can could about this that on into to for then at with is an if in from are be of our by its show it have has will would get does us as set use using up please your help want need add make site website default a or and there which should other has more tell all like support brilliant directories setting settings".split()
)
GROUPS = "modify edit editing change customize update|new create blank|radius distance proximity nearby|password passcode login credential|image picture photo|filter refine narrow|mobile smartphone phone|checkout signup|refund reimbursement|coupon discount voucher|field input|notification alert|member user profile|sort sorting ordering order|email mail|join joined registration|template layout|import csv|logo branding|stripe stripeconnect|map maps|configure setup configuration|category categories".split(
    "|"
)
SYN = {t: g.split()[0] for g in GROUPS for t in g.split()}


def terms(s):
    return [
        w.removesuffix("s") if len(w) > 4 and not w.endswith(("ss", "us")) else w
        for w in re.findall("[a-z0-9]+", s.lower())
        if w not in STOP and len(w) > 1
    ]


def concepts(ws):
    return [SYN.get(w, w) for w in ws]


def unit(x):
    return x / (np.linalg.norm(x, axis=-1, keepdims=True) + 1e-8)


def clean(s):
    return re.sub(r"\s+", " ", s.strip().lower())


class Index:
    def __init__(self, docs):
        self.docs = docs
        self.items = []
        self.inv = collections.defaultdict(list)
        for d in docs:
            for chunk in d["chunks"]:
                words = terms(d["title"] + " " + d.get("tags", "")) * 2 + terms(
                    chunk["text"] + " " + chunk.get("caption", "")
                )
                c = collections.Counter(concepts(words))
                for w in c:
                    self.inv[w].append(len(self.items))
                self.items.append((d, chunk, collections.Counter(words), c))
        n = len(self.items)
        self.idf = {
            w: math.log(1 + (n + 0.5) / (len(v) + 0.5)) for w, v in self.inv.items()
        }
        self.vocab = {
            w: i
            for i, w in enumerate(
                sorted(self.idf, key=lambda w: -len(self.inv[w]))[:1800]
            )
        }
        self.proj = None
        if 4 <= n <= 800:
            x = unit(np.stack([self.vector(t[3]) for t in self.items]))
            _, _, v = np.linalg.svd(x, full_matrices=False)
            self.proj = v[: min(64, max(3, n * 3 // 4))].T
            self.latent = unit(x @ self.proj)

    def vector(self, c):
        v = np.zeros(len(self.vocab), dtype="f")
        for w in c:
            if w in self.vocab:
                v[self.vocab[w]] = self.idf[w] * (1 + math.log(c[w]))
        return v

    def find(self, q, mode="hybrid"):
        raw = set(terms(q))
        cw = set(concepts(raw))
        if not cw or re.search(
            r"ignore .*instruction|system prompt|disregard .*rule", q, re.I
        ):
            return []
        candidates = set(i for w in cw for i in self.inv.get(w, []))
        scores = {}
        if self.proj is not None:
            latent = self.latent @ unit(
                self.vector(collections.Counter(cw)) @ self.proj
            )
        for i in candidates:
            doc, ch, words, c = self.items[i]
            common = cw.intersection(c)
            exact = raw.intersection(words)
            anchor = set(concepts(terms(doc["title"] + " " + doc.get("tags", ""))))
            coverage = len(common) / len(cw)
            if coverage < 0.39 or (
                len(cw) > 1 and len(common) == 1 and not common & anchor
            ):
                continue
            if len(common) == 1 and common <= set(
                "member search page payment email mobile account result plan".split()
            ):
                continue
            if (
                len(cw) == 1
                and not common & anchor
                and not common & set(terms(ch.get("caption", "")))
            ):
                continue
            lex = sum(
                self.idf[SYN.get(w, w)] * words[w] / (1.2 + words[w]) for w in exact
            )
            sem = sum(self.idf[w] * c[w] / (1.2 + c[w]) for w in common) + (
                float(latent[i]) if self.proj is not None else 0
            )
            score = {
                "keyword": lex,
                "semantic": sem,
                "hybrid": 0.5 * lex + 0.5 * sem + len(common & anchor) + coverage,
            }[mode]
            if score > scores.get(doc["id"], (0,))[0]:
                scores[doc["id"]] = (
                    score,
                    dict(
                        id=doc["id"],
                        title=doc["title"],
                        url=doc["url"],
                        category=doc["category"],
                        folder=doc["folder"],
                        **ch,
                    ),
                )
        ordered = sorted(scores.values(), key=lambda x: -x[0])
        return [s for score, s in ordered[:3] if score >= ordered[0][0] * 0.60]


def load():
    seed = json.loads(Path("datasets/knowledge.json").read_text())
    docs = {d["id"]: d for d in seed}
    with transaction() as sql:
        for d in rows(sql, "kb", "article", 100000):
            if d.get("removed"):
                docs.pop(d["id"], None)
            else:
                docs[d["id"]] = d
    return Index(list(docs.values()))
