"""Desktop screenshots of the Chrome extension (docs/media/screens/extension-*-desktop.png): the page being tested on the left and the side panel
on the right in one 1440x900 window, the way a person sees it. Uses a real Chromium with the extension loaded and a throwaway hub.

    AIAUTO_CHROME_BINARY=/path/to/chromium python tools/demo_video/extension_shots.py
"""
import io, os, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

from tests.test_extension import EXT, _record_order_flow, _serve, _start_hub, close_extra, ready, run_scenario
from tests.test_extension_server import ORDER

OUT = ROOT / "docs" / "media" / "screens"
S = 2                                   # the screenshots are made at 2x, like every other one
W, H, BAR, PANEL = 1440, 900, 46, 450


def font(size, bold=False):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf" % ("-Bold" if bold else ""), "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, size * S)
        except Exception:
            pass
    return ImageFont.load_default()


def render(page_png, panel_png, url, s=S):
    """A browser window: toolbar with the address, the page on the left, the extension's side panel on the right (scale `s`: 2 for a screenshot, 1 for video)."""
    def font(size, bold=False):
        for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf" % ("-Bold" if bold else ""), "DejaVuSans.ttf"):
            try:
                return ImageFont.truetype(f, size * s)
            except Exception:
                pass
        return ImageFont.load_default()
    im = Image.new("RGB", (W * s, H * s), "#dfe3ea")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W * s, BAR * s], fill="#eef0f4")
    for i, c in enumerate(("#ff5f57", "#febc2e", "#28c840")):
        d.ellipse([(18 + i * 22) * s, 16 * s, (30 + i * 22) * s, 28 * s], fill=c)
    d.rounded_rectangle([110 * s, 9 * s, (W - 190) * s, 37 * s], radius=14 * s, fill="#ffffff")
    d.text((128 * s, 12 * s), url, fill="#44505f", font=font(15))
    d.text(((W - 176) * s, 12 * s), "✦ Autopilot", fill="#4f46e5", font=font(15, True))
    page = Image.open(io.BytesIO(page_png)).convert("RGB")
    panel = Image.open(io.BytesIO(panel_png)).convert("RGB")
    im.paste(page.resize(((W - PANEL) * s, (H - BAR) * s)), (0, BAR * s))
    d.line([(W - PANEL) * s, BAR * s, (W - PANEL) * s, H * s], fill="#c5cbd6", width=s)
    im.paste(panel.resize((PANEL * s, (H - BAR) * s)), ((W - PANEL) * s, BAR * s))
    return im


def compose(page_png, panel_png, url, out):
    OUT.mkdir(parents=True, exist_ok=True)
    render(page_png, panel_png, url).save(OUT / f"{out}.png", optimize=True)
    print("  ", out + ".png", flush=True)


def shoot(page, panel, url, out):
    page.set_viewport_size({"width": W - PANEL, "height": H - BAR})
    panel.set_viewport_size({"width": PANEL, "height": H - BAR})
    time.sleep(0.8)
    compose(page.screenshot(), panel.screenshot(), url, out)


def main():
    hub_proc, hub = _start_hub(Path(tempfile.mkdtemp(prefix="extshots-")))
    srv, site = _serve(ROOT / "examples")
    pw = sync_playwright().start()
    try:
        ctx = pw.chromium.launch_persistent_context(
            tempfile.mkdtemp(prefix="extprof-"), headless=False, executable_path=os.getenv("AIAUTO_CHROME_BINARY") or None,
            viewport={"width": 1100, "height": 800}, device_scale_factor=S, args=["--headless=new", f"--disable-extensions-except={EXT}", f"--load-extension={EXT}", "--no-sandbox"])
        sw = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker", timeout=15000)
        ext = sw.url.split("/")[2]
        sw.evaluate("(hub) => chrome.storage.local.set({hub, askBeforeRunning: false, welcomed: true, seenBarNote: true})", hub)
        ctx.on("dialog", lambda d: None)
        b = (ctx, ext)

        status, steps, panel, page = run_scenario(b, site + "/extension/order.html", ORDER)
        assert status == "passed", steps
        shoot(page, panel, site.replace("http://", "") + "/extension/order.html", "extension-run-desktop")

        close_extra(b)
        status, steps, panel, page = run_scenario(
            b, site + "/extension/newtab.html",
            "The visitor clicks the Open the order form link. In the new tab, the visitor enters the name Asha, selects 2 as the quantity and "
            "clicks Place order. The page should show Thanks, Asha.")
        assert status == "passed", steps
        order = next(p for p in ctx.pages if p.url.endswith("/order.html"))
        panel.bring_to_front()
        shoot(order, panel, site.replace("http://", "") + "/extension/order.html", "extension-newtab-desktop")

        close_extra(b)
        status, steps, panel, page = run_scenario(
            b, site + "/signup/signup.html",
            "The visitor lands on the sign up page and enters a valid email address test.user@example.com, a username testuser, age 30 and a "
            "password of at least 8 characters, then submits the registration form. The system should confirm that the account was created successfully.")
        assert status == "passed", steps
        shoot(page, panel, site.replace("http://", "") + "/signup/signup.html", "extension-signup-desktop")

        panel, page = _record_order_flow(b, {"site": site})
        shoot(page, panel, site.replace("http://", "") + "/extension/order.html", "extension-recorder-desktop")

        close_extra(b)
        opts = ctx.new_page()
        opts.set_viewport_size({"width": W, "height": H})
        opts.goto(f"chrome-extension://{ext}/options.html")
        time.sleep(0.8)
        opts.screenshot(path=str(OUT / "extension-options-desktop.png"))
        print("   extension-options-desktop.png")
        ctx.close()
    finally:
        pw.stop()
        srv.shutdown()
        hub_proc.terminate()


if __name__ == "__main__":
    main()
