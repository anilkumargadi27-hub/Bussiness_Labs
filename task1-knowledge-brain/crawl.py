"""Run with PYTHONPATH=. python task1-knowledge-brain/crawl.py. Only the operator chooses the origin."""

import asyncio, hashlib, json, os, re, time, subprocess, xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser
from bs4 import BeautifulSoup
import httpx
from storage import initialize, get, put, rows, transaction

MAP = os.getenv(
    "SITEMAP_URL", "https://support.brilliantdirectories.com/support/sitemap.xml"
)
HOST = urlsplit(MAP).netloc
UA = "ConsultantDocs/1.0"


def digest(b):
    return hashlib.sha256(b).hexdigest()


def parse_map(content):
    root = ET.fromstring(content)
    urls = {}
    for node in root:
        url = node.findtext("{*}loc", "").strip().split("#")[0]
        if not url.startswith("https://" + HOST + "/"):
            continue
        if root.tag.endswith("sitemapindex"):
            urls[url] = None
        elif m := re.search(r"/articles/(\d+)", url):
            urls[m[1]] = (url, node.findtext("{*}lastmod", ""))
    return urls


def parse(content, url):
    soup = BeautifulSoup(content, "html.parser")
    root = soup.select_one("#article-body, article")
    if not root:
        raise ValueError("Article missing")
    path = [a.get_text(" ", strip=True) for a in soup.select(".breadcrumb a")]
    title = path[-1] if path else soup.title.get_text(strip=True)
    for node in root.select("script,style,.copy-link-to-section,h1"):
        node.decompose()
    section = title
    text = ""
    chunks = []
    images = []

    def flush():
        if text.strip():
            chunks.append(dict(section=section, text=text.strip(), part=len(chunks)))

    for node in root.find_all(["h2", "h3", "h4", "p", "li", "tr", "img"]):
        if node.name == "img":
            src = urljoin(url, node.get("src", ""))
            if src.startswith("https://"):
                images.append(
                    dict(
                        image=src,
                        alt=node.get("alt", ""),
                        section=section,
                        position=len(chunks),
                        context=text[-260:],
                    )
                )
            continue
        if node.find_parent(["li", "tr"]) and node.name != "li":
            continue
        s = node.get_text(" ", strip=True)
        if not s or s.startswith("Link: https"):
            continue
        if node.name.startswith("h"):
            flush()
            text = ""
            section = s
            continue
        if len(text) + len(s) > 1100:
            flush()
            text = text[-100:] if text else ""
        text += " " + s
        while len(text) > 1550:
            old = text
            text = old[:1300]
            flush()
            text = old[1200:]
    if not text and not chunks:
        text = root.get_text(" ", strip=True)[:1500]
    flush()
    if not chunks:
        raise ValueError("No text")
    return dict(
        title=title,
        url=url,
        category=path[-3].removeprefix("Section: ") if len(path) > 2 else "Other",
        folder=path[-2] if len(path) > 1 else "Other",
        chunks=chunks,
        images=images,
        links=[urljoin(url, a["href"]) for a in root.select("a[href]")][:100],
    )


def ocr(raw):
    return (
        subprocess.run(
            ["tesseract", "stdin", "stdout"],
            input=raw,
            capture_output=True,
            timeout=20,
            check=True,
        )
        .stdout.decode(errors="replace")
        .strip()[:1000]
    )


def rotate_fresh_batch(queue, limit, day):
    """Distribute the first batch over the calendar, even on a fresh disk."""
    if limit and len(queue) > limit:
        start = (day * limit) % len(queue)
        return queue[start:] + queue[:start]
    return queue


async def run(limit=0, force=False):
    image_limit = int(os.getenv("IMAGE_LIMIT", "2"))
    vision = os.getenv("ENABLE_VISION") == "true"
    image_policy = f"{image_limit}:{vision}"
    gate = asyncio.Lock()
    ocr_slot = asyncio.Semaphore(1)
    robot = RobotFileParser()
    interval = float(os.getenv("CRAWL_INTERVAL", "1"))
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=18) as client:

        async def fetch(url, image=False):
            if image:
                if not url.startswith(
                    (
                        "https://s3.amazonaws.com/cdn.freshdesk.com/",
                        "https://cdn.freshdesk.com/",
                    )
                ):
                    raise ValueError("external image")
            elif not robot.can_fetch(UA, url):
                raise ValueError("robots")
            for retry in range(3):
                async with gate:
                    await asyncio.sleep(max(interval, 0.3))
                try:
                    async with client.stream("GET", url) as r:
                        r.raise_for_status()
                        data = bytearray()
                        async for block in r.aiter_bytes():
                            data.extend(block)
                            if len(data) > 8_000_000:
                                raise ValueError("too large")
                        return bytes(data)
                except httpx.HTTPError as e:
                    status = getattr(getattr(e, "response", None), "status_code", 500)
                    if retry == 2 or (status < 500 and status != 429):
                        raise
                    await asyncio.sleep(max(2**retry, 10 if status == 429 else 0))

        rules = await client.get("https://" + HOST + "/robots.txt")
        robot.parse(rules.raise_for_status().text.splitlines())
        interval = max(interval, robot.crawl_delay(UA) or 0)
        urls = {}
        pending = [MAP]
        seen = set()
        while pending:
            current = pending.pop()
            if current in seen:
                continue
            seen.add(current)
            for k, v in parse_map(await fetch(current)).items():
                if v is None:
                    pending.append(k)
                else:
                    urls[k] = v
        with transaction(True) as sql:
            previous = {d["id"]: d for d in rows(sql, "kb", "manifest", 100000)}
            history = get(sql, "kb", "job", "latest", {})
            if not urls or len(urls) < history.get("total", 0) * 0.8:
                raise ValueError("Incomplete sitemap")
            known = set(previous)
            known.update(
                row[0]
                for row in sql(
                    "SELECT id FROM records WHERE space=? AND kind=?", "kb", "on-demand"
                )
            )
            if HOST == "support.brilliantdirectories.com":
                from pathlib import Path

                if Path("datasets/knowledge.json").exists():
                    known.update(
                        d["id"] for d in json.load(open("datasets/knowledge.json"))
                    )
                # A catalog page that has never been downloaded may also disappear.
                asset_dir = Path("datasets/catalog")
                for asset in asset_dir.glob("*.json"):
                    known.update(
                        row[0].split("-")[0] for row in json.loads(asset.read_text())
                    )
            removed = known - set(urls)
            if len(removed) > max(10, len(known) * 0.2):
                raise ValueError("Unexpected sitemap removals")
            for id in removed:
                put(sql, "kb", "article", id, dict(id=id, removed=True))
                put(sql, "kb", "manifest", id, dict(id=id, status="removed"))
            queue = []
            for id, (url, stamp) in urls.items():
                m = previous.get(id, {})
                if (
                    not force
                    and m.get("status") == "ok"
                    and m.get("image_policy") == image_policy
                    and stamp
                    and stamp == m.get("stamp")
                    and url == m.get("url")
                    and time.time() - m["checked"] < 604800
                ):
                    continue
                queue.append((id, url, stamp))
            queue.sort(key=lambda entry: previous.get(entry[0], {}).get("checked", 0))
            if not previous and not force and os.getenv("ROTATE_DAILY") == "1":
                queue = rotate_fresh_batch(queue, limit, int(time.time() // 86400))
            state = dict(
                started=time.time(),
                total=len(urls),
                removed=len(removed),
                skipped=len(urls) - len(queue),
                changed=0,
                failed=0,
                checked=0,
                ocr=0,
                image_attempts=0,
                unreadable=0,
                status="running",
            )
            put(sql, "kb", "job", "latest", state)
        todo = iter(queue[:limit] if limit else queue)

        async def worker():
            for id, url, stamp in todo:
                m = dict(id=id, url=url, stamp=stamp, checked=time.time())
                m["image_policy"] = image_policy
                try:
                    raw = await fetch(url)
                    d = parse(raw, url)
                    selected = (
                        d["images"] if image_limit < 0 else d["images"][:image_limit]
                    )
                    for im in selected:
                        state["image_attempts"] += 1
                        try:
                            data = await fetch(im["image"], True)
                            h = digest(data)
                            cache_key = ("vision-" if vision else "ocr-") + h
                            with transaction() as sql:
                                caption = get(sql, "kb", "ocr", cache_key, {}).get(
                                    "text"
                                )
                            if not caption:
                                async with ocr_slot:
                                    caption = await asyncio.to_thread(ocr, data)
                                if vision:
                                    import models

                                    caption = await models.describe(
                                        data, im["context"], caption
                                    )
                                with transaction(True) as sql:
                                    put(sql, "kb", "ocr", cache_key, dict(text=caption))
                            im.update(hash=h, caption=caption)
                            if caption:
                                d["chunks"].append(
                                    dict(
                                        text=im["context"] or im["section"],
                                        caption=caption,
                                        image=im["image"],
                                        section=im["section"],
                                        part=len(d["chunks"]),
                                    )
                                )
                                state["ocr"] += 1
                            else:
                                im["uncertain"] = True
                                state["unreadable"] += 1
                        except Exception:
                            state["unreadable"] += 1
                            im["uncertain"] = True
                    h = digest(json.dumps(d, sort_keys=True).encode())
                    if h != previous.get(id, {}).get("hash"):
                        with transaction(True) as sql:
                            put(
                                sql,
                                "kb",
                                "article",
                                id,
                                dict(**d, id=id, hash=h, updated=stamp),
                            )
                        state["changed"] += 1
                    m.update(status="ok", hash=h)
                except Exception as e:
                    if isinstance(
                        e, httpx.HTTPStatusError
                    ) and e.response.status_code in (404, 410):
                        with transaction(True) as sql:
                            put(sql, "kb", "article", id, dict(id=id, removed=True))
                    m.update(status="failed", error=type(e).__name__)
                    state["failed"] += 1
                state["checked"] += 1
                with transaction(True) as sql:
                    put(sql, "kb", "manifest", id, m)
                    put(sql, "kb", "job", "latest", state)
                if state["checked"] % 25 == 0:
                    print(state, flush=True)

        await asyncio.gather(
            *(worker() for _ in range(min(5, int(os.getenv("CRAWL_CONCURRENCY", "3")))))
        )
        state.update(
            status="finished",
            finished=time.time(),
            remaining=len(queue) - state["checked"],
        )
        with transaction(True) as sql:
            put(sql, "kb", "job", "latest", state)
        return state


if __name__ == "__main__":
    initialize()
    print(asyncio.run(run(int(os.getenv("LIMIT", "0")))))
