"""Run against a started server with BASE_URL, optionally CHROME, SCREEN_DIR and VIDEO_DIR."""

from playwright.sync_api import sync_playwright
import os, pathlib

base = os.getenv("BASE_URL", "http://127.0.0.1:8000")
folder = pathlib.Path(os.getenv("SCREEN_DIR", "/tmp/screens"))
folder.mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=os.getenv("CHROME"),
        args=["--no-sandbox", "--disable-dev-shm-usage"],
        proxy={"server": os.environ["HTTPS_PROXY"]}
        if base.startswith("https") and os.getenv("HTTPS_PROXY")
        else None,
    )
    ctx = browser.new_context(
        viewport=dict(width=1366, height=824),
        record_video_dir=os.getenv("VIDEO_DIR"),
        record_video_size=dict(width=1366, height=824)
        if os.getenv("VIDEO_DIR")
        else None,
    )
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "response",
        lambda r: (
            errors.append((r.status, r.url))
            if r.status >= 400 and r.url.startswith(base)
            else None
        ),
    )
    page.set_default_timeout(50000 if base.startswith("https") else 12000)
    page.goto(base, wait_until="domcontentloaded", timeout=105000)

    def shot(name):
        page.wait_for_timeout(900 if os.getenv("VIDEO_DIR") else 250)
        page.screenshot(path=str(folder / (name + ".jpg")), quality=78)
        print(name, page.url, flush=True)

    def click(name):
        page.get_by_role("button", name=name, exact=True).first.click()

    def see(name):
        page.get_by_text(name, exact=False).first.wait_for()

    def ask(q):
        page.get_by_label("Question", exact=True).fill(q)
        click("Ask question")

    def overflow():
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        ), page.url

    try:
        see("Browse sources")
        shot("home")
        click("Browse sources")
        page.get_by_placeholder("Search all article titles and folders").fill("radius")
        page.locator("a.listitem").first.wait_for()
        assert "radius" in page.locator("a.listitem").first.inner_text().lower()
        click("New chat")
        for w in [375, 768, 1024, 1440]:
            page.set_viewport_size(dict(width=w, height=850))
            overflow()
            if w == 375:
                shot("mobile")
        click("How do I change the default search radius?")
        see("Screenshot evidence")
        page.locator("summary").first.click()
        shot("knowledge")
        click("New chat")
        unknown = "Can our team reserve a blue bicycle on Neptune?"
        ask(unknown)
        see("View expert request")
        shot("unanswered")
        click("View expert request")
        page.get_by_placeholder("Enter a verified answer").first.fill(
            "The demonstration workspace has no bicycle reservation service."
        )
        click("Save expert answer")
        see("Version 1")
        click("Knowledge Brain")
        ask(unknown)
        see("no bicycle reservation")
        shot("expert")
        click("Inbox Agent")
        click("Draft reply")
        see("Reply draft")
        field = page.get_by_label("Reply", exact=True)
        field.fill(field.input_value() + "\nThank you.")
        shot("inbox")
        click("Approve & simulate send")
        see("Simulated delivery recorded")
        click("New email")
        page.get_by_placeholder("Sender name").fill("Robin")
        page.get_by_placeholder("Subject", exact=True).fill("Check my radius")
        page.get_by_placeholder("Message · fictional data only").fill(
            "Can I change my search radius?"
        )
        click("Save email")
        see("Message saved")
        see("1 distinct messages")
        with page.expect_download() as info:
            click("Export emails")
        assert b"Check my radius" in info.value.path().read_bytes()
        click("Scope Builder")
        see("A · Directory discovery")
        see("Meeting audio")
        assert page.get_by_role("button",name="Record meeting").is_disabled()
        page.locator('input[type="file"]').set_input_files(
            {
                "name": "meeting.vtt",
                "mimeType": "text/vtt",
                "buffer": b"WEBVTT\n\n00:00:01.000 --> 00:00:03.500\n<v Client>Add a logo.</v>",
            }
        )
        page.wait_for_function(
            "document.querySelector('textarea').value === 'Client: Add a logo.'"
        )
        click("A · Directory discovery")
        click("Build scope")
        see("Approve scope")
        shot("scope")
        click("Approve scope")
        see("Approved")
        click("C · Directory follow-up")
        see("Comparing against approved")
        click("Build scope")
        see("Removed ·")
        see("Modified")
        see("Added")
        shot("revisions")
        with page.expect_download() as info:
            click("Proposal PDF")
        assert info.value.path().read_bytes().startswith(b"%PDF")
        with page.expect_download() as info:
            click("Export JSON")
        assert b"REQ-RADIUS" in info.value.path().read_bytes()
        for w in (375, 768, 1024, 1440):
            page.set_viewport_size(dict(width=w, height=850))
            overflow()
        click("Evaluations")
        see("Regression results")
        see("Workspace feedback")
        see("Trigram 1-NN")
        see("Edited or replaced")
        shot("evaluations")
        click("Settings")
        see("Workspace activity")
        with page.expect_download() as info:
            click("Export recent work")
        assert b"Check my radius" in info.value.path().read_bytes()
        page.reload()
        see("Workspace activity")
        see("Camera introduction")
        see("Last encrypted browser copy")
        click("Inbox Agent")
        see("Check my radius")
        assert not errors, errors
        print("Browser workflows passed")
    except Exception:
        print(page.locator("body").inner_text()[:750], errors)
        shot("failure")
        raise
    finally:
        ctx.close()
        browser.close()
