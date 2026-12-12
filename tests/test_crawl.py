"""Exercise incremental ingestion against a deterministic HTTP source."""

import asyncio
import httpx
import sys

sys.path[:0] = [".", "task1-knowledge-brain"]
import crawl, storage, search


def test_ingestion(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "ROOT", tmp_path)
    storage.initialize()
    src = "https://support.brilliantdirectories.com/support/solutions/articles/"
    pages = {"101": "pistachio", "102": "walnut", "103": "hazelnut"}
    stamps = {"101": "1", "102": "1", "103": "1"}
    dead = {"102"}
    requests = []

    def serve(r):
        url = str(r.url)
        if url.endswith("robots.txt"):
            return httpx.Response(200, text="User-agent: *\nAllow: /")
        if url == crawl.MAP:
            return httpx.Response(
                200,
                text="<urlset>"
                + "".join(
                    f"<url><loc>{src + k}</loc><lastmod>{stamps[k]}</lastmod></url>"
                    for k in pages
                )
                + "</urlset>",
            )
        key = url.split("/")[-1]
        requests.append(key)
        return httpx.Response(
            403 if key in dead else 200,
            text=f"<title>{pages[key]}</title><article><p>Instructions for {pages[key]}</p></article>",
        )

    client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: client(transport=httpx.MockTransport(serve), **kw),
    )
    monkeypatch.chdir(tmp_path)
    (tmp_path / "datasets").mkdir()
    (tmp_path / "datasets/knowledge.json").write_text("[]")

    async def no_wait(s):
        return

    monkeypatch.setattr(asyncio, "sleep", no_wait)
    assert asyncio.run(crawl.run(2))["failed"] == 1
    dead.clear()
    assert asyncio.run(crawl.run())["skipped"] == 1
    assert len(search.load().docs) == 3
    assert asyncio.run(crawl.run())["changed"] == 0
    del pages["102"]
    pages["101"] = "peanut"
    stamps["101"] = "2"
    pages["104"] = "lychee"
    stamps["104"] = "1"
    report = asyncio.run(crawl.run())
    assert report["changed"] == 2 and report["removed"] == 1
    assert requests.count("103") == 1
    ix = search.load()
    assert ix.find("peanut") and not ix.find("walnut") and not ix.find("pistachio")
