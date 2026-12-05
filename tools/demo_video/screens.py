"""Named screenshots of the automation features (docs/media/screens/*.png), made with the same throwaway hub and seeds as the clips.

    python tools/demo_video/screens.py
"""
import json, os, sys, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clips as K
from playwright.sync_api import sync_playwright

OUT = K.ROOT / "docs" / "media" / "screens"


def shoot(browser, hub, hash_, name, prep=None, scheme="light", full=False, wait=".app", w=K.W, h=K.H):
    ctx = browser.new_context(viewport={"width": w, "height": h}, color_scheme=scheme, device_scale_factor=2)
    ctx.add_init_script(f"try {{ localStorage.setItem('aiauto.theme', JSON.stringify('{scheme}')); localStorage.setItem('aiauto.getstarted_off', 'true'); }} catch (e) {{}}")
    pg = ctx.new_page()
    pg.goto(f"{hub.base}/#/{hash_}")
    pg.wait_for_selector(wait)
    time.sleep(0.8)
    if prep:
        prep(pg)
    time.sleep(0.6)
    OUT.mkdir(parents=True, exist_ok=True)
    pg.screenshot(path=str(OUT / f"{name}.png"), full_page=full)
    print("  ", name + ".png", flush=True)
    ctx.close()


def main():
    hub = K.Hub()
    site_srv, site = K.serve(K.ROOT / "examples" / "shop")
    d = Path(tempfile.mkdtemp(prefix="pages-"))
    page, q = d / "p.html", d / "q.html"
    psrv, purl = K.serve(d)
    rsrv, rurl, _ = K.receiver()
    try:
        hub.call("/api/library", {"name": "checkout-flow", "test": K.script("Checkout flow", [
            {"action": "navigate", "value": site + "/index.html", "raw": f"Open {site}/index.html"},
            {"action": "assert_text", "value": "Shop", "raw": 'Verify the page shows "Shop"'}])})
        hub.call("/api/library", {"name": "wobbly", "test": K.script("Account page", [
            {"action": "navigate", "value": purl + "/p.html", "raw": "Open the account page"},
            {"action": "assert_text", "value": "FINE", "raw": 'Verify the page shows "FINE"'}])})
        hub.call("/api/library", {"name": "look", "test": K.script("Home look", [
            {"action": "navigate", "value": purl + "/q.html", "raw": "Open the home page"},
            {"action": "assert_visual", "value": "front", "raw": "Verify the page looks the same as front"}])})
        for text in ("FINE", "BAD", "FINE", "BAD", "FINE", "FINE"):
            page.write_text(f"<html><body><h1>{text}</h1></body></html>")
            hub.run("wobbly")
        q.write_text('<html lang="en"><body style="margin:0;font:28px sans-serif"><div style="background:#3366cc;color:#fff;padding:40px">Welcome back</div><p style="padding:20px">Your plan renews on the 1st.</p></body></html>')
        hub.run("look")
        q.write_text('<html lang="en"><body style="margin:0;font:28px sans-serif"><div style="background:#cc3333;color:#fff;padding:40px">Welcome back</div><p style="padding:20px">Your plan renews on the 1st.</p></body></html>')
        bad = hub.run("look")
        hub.run("checkout-flow")
        sid = hub.call("/api/schedules", {"name": "Nightly checkout", "library": "checkout-flow", "cron": "30 2 * * *", "config": {"headless": True}}, method="PUT")["id"]
        hub.call("/api/schedules", {"name": "Weekday morning smoke", "library": "checkout-flow", "cron": "0 9 * * mon-fri", "config": {"headless": True}}, method="PUT")
        for _ in range(3):
            hub.call(f"/api/schedules/{sid}/run", {})
            time.sleep(2.5)
        hub.call("/api/hooks", {"name": "After staging deploy", "library": "checkout-flow", "config": {"headless": True}})
        hub.call("/api/notifications", {"kind": "slack", "url": rurl + "/slack", "on": "failed"}, method="PUT")
        hub.call("/api/notifications", {"kind": "email", "to": "qa-team@example.com", "on": "recovered"}, method="PUT")
        time.sleep(3)
        steps = [
            {"action": "navigate", "target": None, "value": site + "/index.html", "source": "user", "raw": "Open the shop"},
            {"action": "api", "target": "GET " + hub.base + "/api/health", "value": json.dumps({"expect_status": 200}), "source": "user", "raw": "Call the health endpoint"},
            {"action": "mock", "target": "/api/cart", "value": json.dumps({"status": 500, "body": ""}), "source": "user", "raw": "Make the cart fail"},
            {"action": "assert_accessible", "target": None, "value": "critical", "source": "user", "raw": "Check accessibility"},
            {"action": "assert_visual", "target": None, "value": "shop-home:0.5", "source": "user", "raw": "Check the page looks the same"}]
        form = {"text": "x", "name": "", "steps": steps, "stepsText": "x", "srcMode": "text", "headless": True, "engine": "playwright", "browser": "chromium",
                "useLlm": False, "video": False, "shots": True, "live": True, "highlight": True, "heal": True, "timeout": 10000}

        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=K.CHROME)
            shoot(b, hub, "automation/schedules", "automation-schedules", wait=".card h4")
            shoot(b, hub, "automation/schedules", "automation-schedules-dark", scheme="dark", wait=".card h4")
            shoot(b, hub, "automation/schedules", "automation-schedule-form", wait=".card h4",
                  prep=lambda pg: (pg.get_by_role("button", name="New schedule").click(), pg.wait_for_selector("text=Next runs:")), full=True)
            shoot(b, hub, "automation/hooks", "automation-hooks", wait=".card h4")
            shoot(b, hub, "automation/alerts", "automation-alerts", wait=".card h4")
            shoot(b, hub, "automation/flaky", "automation-flaky", wait="tr:has-text('Account page')")
            shoot(b, hub, "automation/baselines", "automation-baselines", wait="figure.thumb img")
            shoot(b, hub, f"runs/{bad}", "visual-check", wait=".srow.failed",
                  prep=lambda pg: (pg.locator(".srow", has_text="looks the same").click(), pg.get_by_role("region", name="Visual check").wait_for(),
                                   pg.get_by_role("region", name="Visual check").scroll_into_view_if_needed()), full=True)

            def studio(pg):
                pg.evaluate(f"localStorage.setItem('aiauto.form2', {json.dumps(json.dumps(form))})")
                pg.reload()
                pg.wait_for_selector(".guided")
            shoot(b, hub, "studio", "guided-steps", prep=studio, full=True)
            shoot(b, hub, "dashboard", "overview-flaky-panel", wait="h3:has-text('Flaky tests')")
            b.close()
        # a fresh hub for the first-use checklist
        hub2 = K.Hub()
        try:
            with sync_playwright() as pw:
                b = pw.chromium.launch(executable_path=K.CHROME)
                ctx = b.new_context(viewport={"width": K.W, "height": K.H}, device_scale_factor=2)
                pg = ctx.new_page()
                pg.goto(f"{hub2.base}/#/dashboard")
                pg.get_by_role("region", name="Getting started").wait_for()
                time.sleep(0.8)
                pg.screenshot(path=str(OUT / "getting-started.png"))
                print("   getting-started.png")
                b.close()
        finally:
            hub2.stop()
    finally:
        for s in (site_srv, psrv, rsrv):
            s.shutdown()
        hub.stop()


if __name__ == "__main__":
    main()
