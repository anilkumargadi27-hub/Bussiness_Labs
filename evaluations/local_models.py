"""Compare two local classification baselines. Never reports generative quality."""

import json
import math
import re
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path[:0] = [".", "task3-meeting-to-scope"]
from agents import TOPICS

ROOT = Path(__file__).resolve().parents[1]


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


class Bayes:
    """Word multinomial naive Bayes with Laplace smoothing and equal priors."""

    def __init__(self, examples):
        self.counts = defaultdict(Counter)
        self.vocab = set()
        for text, label in examples:
            features = words(text)
            self.counts[label].update(features)
            self.vocab.update(features)
        self.totals = {
            label: sum(counter.values()) + len(self.vocab)
            for label, counter in self.counts.items()
        }

    def predict(self, text):
        features = [x for x in words(text) if x in self.vocab]
        if not features:
            return "abstain"

        def score(label):
            return sum(
                math.log((1 + self.counts[label][x]) / self.totals[label])
                for x in features
            )

        return max(self.counts, key=score)


class Nearest:
    """One nearest neighbour using cosine distance over weighted character trigrams."""

    def __init__(self, examples):
        frequencies = Counter()
        for text, _ in examples:
            frequencies.update(set(self.fragments(text)))
        self.idf = {
            f: 1 + math.log((len(examples) + 1) / (n + 1))
            for f, n in frequencies.items()
        }
        self.items = [(self.vector(text), label) for text, label in examples]

    @staticmethod
    def fragments(text):
        for word in words(text):
            padded = " " + word + " "
            for i in range(len(word)):
                yield padded[i : i + 3]

    def vector(self, text):
        row = {
            t: n * self.idf[t]
            for t, n in Counter(self.fragments(text)).items()
            if t in self.idf
        }
        norm = math.sqrt(sum(x * x for x in row.values()))
        return {t: n / norm for t, n in row.items()} if norm else {}

    def predict(self, text):
        row = self.vector(text)
        if not row:
            return "abstain"

        def similarity(item):
            return sum(n * item[0].get(t, 0) for t, n in row.items())

        return max(self.items, key=similarity)[1]


def comparison():
    cases = json.loads((ROOT / "evaluations/cases.json").read_text())
    docs = json.loads((ROOT / "datasets/knowledge.json").read_text())
    emails = json.loads((ROOT / "datasets/emails.json").read_text())
    train = {
        "Knowledge": [
            (
                " ".join(
                    [d["title"], d.get("tags", "")] + [c["text"] for c in d["chunks"]]
                ),
                d["id"],
            )
            for d in docs
        ],
        "Inbox": [(m["subject"] + " " + m["body"], m["expected"]) for m in emails],
        "Scope": [
            (
                label + " " + query + " " + " ".join(re.findall("[a-z]{3,}", pattern)),
                label,
            )
            for label, pattern, query in TOPICS
        ],
    }
    # A single topic classifier cannot predict a whole scope. Label only
    # the first mentioned feature, including features that clients remove.
    first = "map grid coupon logo radius payment filters mobile checkout notice search radius grid checkout logo map grid map radius logo payment deadline".split()
    assert len(first) == len(cases["Scope"])
    report = []
    for group, samples in train.items():
        for kind, name in [(Bayes, "Multinomial NB"), (Nearest, "Trigram 1-NN")]:
            model = kind(samples)
            rows = []
            times = []
            for i, (text, label, *_) in enumerate(cases[group]):
                target = first[i] if group == "Scope" else label
                start = time.perf_counter_ns()
                for _ in range(25):
                    predicted = model.predict(text)
                elapsed = (time.perf_counter_ns() - start) / 25e6
                times.append(elapsed)
                rows.append(
                    dict(
                        case=i + 1,
                        expected=target,
                        predicted=predicted,
                        match=target == predicted,
                        ms=round(elapsed, 4),
                    )
                )
            report.append(
                dict(
                    group=group,
                    model=name,
                    correct=sum(x["match"] for x in rows),
                    total=len(rows),
                    median_ms=round(statistics.median(times), 4),
                    p95_ms=round(
                        statistics.quantiles(times, n=20, method="inclusive")[18], 4
                    ),
                    provider_calls=0,
                    rows=rows,
                )
            )
    return report


if __name__ == "__main__":
    result = comparison()
    (ROOT / "evaluations/results/local_models.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )
    for row in result:
        print({k: v for k, v in row.items() if k != "rows"})
