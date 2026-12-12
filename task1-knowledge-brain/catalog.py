"""Small title and TF-IDF keyphrase index. A title alone is never an answer."""

import os, json, asyncio, time, re, math, collections
from pathlib import Path
from urllib.robotparser import RobotFileParser
from urllib.parse import urlsplit
import httpx
import crawl, search
from storage import get, transaction, put

ROOT = "https://support.brilliantdirectories.com/support/solutions/articles/"
catalog = {}
frequencies = collections.Counter()
for file in sorted(Path("datasets/catalog").glob("*.json")):
    for slug, category, folder, tags in json.loads(file.read_text()):
        if not re.fullmatch(r"\d+[\w%-]*", slug):
            continue
        id = slug.split("-")[0]
        title = slug[len(id) + 1 :].replace("-", " ")
        words = set(search.terms(title + " " + tags))
        catalog[id] = dict(
            id=id,
            url=ROOT + slug,
            category=category,
            folder=folder,
            title=title.capitalize(),
            words=words,
        )
        frequencies.update(words)


def closest(q):
    terms = set(search.terms(q))
    if not terms or re.search(
        "ignore .*instruction|system prompt|disregard .*rule", q, re.I
    ):
        return
    matches = []
    for id, doc in catalog.items():
        common = terms & doc["words"]
        if len(common) < max(1, len(terms) * 0.55):
            continue
        if len(common) == 1 and min(frequencies[w] for w in common) > 6:
            continue
        score = sum(
            math.log(len(catalog) / frequencies[w]) for w in common
        ) / math.sqrt(len(doc["words"]))
        matches.append((score, id))
    if matches:
        return max(matches)[1]


gate = asyncio.Lock()
last = 0.0


async def lookup(q):
    global last
    if (
        os.environ.get("USE_CATALOG") != "1"
        or crawl.HOST != "support.brilliantdirectories.com"
    ):
        return []
    id = closest(q)
    if not id:
        return []
    url = catalog[id]["url"]
    async with gate:
        with transaction() as sql:
            cached = get(sql, "kb", "on-demand", id, {})
            stored = get(sql, "kb", "article", id, {})
        if stored.get("removed"):
            return []
        if stored:
            return search.Index([stored]).find(q)
        if time.time() - cached.get("time", 0) < 86400:
            return search.Index([cached["doc"]]).find(q)
        if time.monotonic() - last < 1:
            return []
        last = time.monotonic()
        try:
            async with httpx.AsyncClient(
                headers={"User-Agent": crawl.UA}, timeout=7
            ) as client:
                robot = RobotFileParser()
                robot.parse(
                    (
                        await client.get(
                            "https://" + urlsplit(url).netloc + "/robots.txt"
                        )
                    )
                    .raise_for_status()
                    .text.splitlines()
                )
                if not robot.can_fetch(crawl.UA, url):
                    return []
                await asyncio.sleep(max(1, robot.crawl_delay(crawl.UA) or 0))
                raw = (await client.get(url)).raise_for_status().content
                if len(raw) > 8000000:
                    return []
                doc = dict(crawl.parse(raw, url), id=id)
            with transaction(True) as sql:
                put(sql, "kb", "on-demand", id, dict(time=time.time(), doc=doc))
            return search.Index([doc]).find(q)
        except (ValueError, httpx.HTTPError, AttributeError):
            return []
