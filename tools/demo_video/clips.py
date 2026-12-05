"""Short silent feature clips (MP4 + GIF, 1440x900) for the docs, made the same way as the demo: Playwright drives the real web app
while Chrome's screencast captures it, with a visible pointer. It starts its own throwaway hub (nothing of yours is touched), seeds
what each clip needs, and writes docs/media/videos/<name>.mp4 and .gif.

    python tools/demo_video/clips.py                 # every clip
    python tools/demo_video/clips.py automation-schedules flaky-baselines
    AIAUTO_CHROME_BINARY=/path/to/chrome python tools/demo_video/clips.py   # a Chrome Playwright cannot find itself
"""
import base64, functools, http.server, json, os, shutil, socket, subprocess, sys, tempfile, threading, time, urllib.request
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "media" / "videos"
FF = imageio_ffmpeg.get_ffmpeg_exe()
W, H = 1440, 900
CHROME = os.getenv("AIAUTO_CHROME_BINARY") or None

CURSOR = """(() => { const add = () => { if (document.getElementById('__demo_cursor') || !document.documentElement) return;
  const c = document.createElement('div'); c.id = '__demo_cursor';
  c.style.cssText = 'position:fixed;left:-50px;top:-50px;width:24px;height:24px;margin:-12px 0 0 -12px;border-radius:50%;' +
    'background:rgba(79,70,229,.28);border:2px solid #4f46e5;box-shadow:0 0 0 4px rgba(79,70,229,.12);z-index:2147483647;' +
    'pointer-events:none;transition:transform .12s ease';
  document.documentElement.appendChild(c);
  const p = JSON.parse(sessionStorage.getItem('__demo_xy') || 'null'); if (p) { c.style.left = p[0] + 'px'; c.style.top = p[1] + 'px'; }
  addEventListener('mousemove', e => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px';
    sessionStorage.setItem('__demo_xy', JSON.stringify([e.clientX, e.clientY])); }, true);
  addEventListener('mousedown', () => c.style.transform = 'scale(.6)', true);
  addEventListener('mouseup', () => c.style.transform = 'scale(1)', true); };
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', add); else add(); })();"""


# ------------------------------------------------------------------------------------------------ a throwaway hub and pages
def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Hub:
    def __init__(self):
        self.dir = Path(tempfile.mkdtemp(prefix="clips-"))
        self.port = free_port()
        self.base = f"http://127.0.0.1:{self.port}"
        env = {**os.environ, "AIAUTO_AUTH": "off", "AIAUTO_DISABLE_LLM": "1", "ANTHROPIC_API_KEY": "", "AIAUTO_DB": str(self.dir / "hub.db"),
               "AIAUTO_ARTIFACTS": str(self.dir / "art")}
        self.p = subprocess.Popen([sys.executable, "-m", "aiauto", "server", "--host", "127.0.0.1", "--port", str(self.port)], env=env,
                                  cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(120):
            try:
                urllib.request.urlopen(self.base + "/api/health", timeout=1)
                return
            except Exception:
                time.sleep(0.25)
        raise RuntimeError("the hub did not start")

    def call(self, path, body=None, method=None):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode() if body is not None else None,
                                     method=method or ("POST" if body is not None else "GET"),
                                     headers={"Content-Type": "application/json", "X-Requested-With": "autopilot"})
        return json.loads(urllib.request.urlopen(req, timeout=60).read() or b"{}")

    def run(self, library, wait=True, **cfg):
        c = {"engine": "playwright", "record_video": False, "use_llm": False, "timeout_ms": 8000, "headless": True, **cfg}
        ids = self.call("/api/runs", {"library": library, "config": c})["run_ids"]
        if wait:
            end = time.time() + 90
            while time.time() < end and any(r["status"] in ("queued", "dispatched", "running") for r in self.call("/api/runs") if r["run_id"] in ids):
                time.sleep(0.4)
        return ids[0]

    def stop(self):
        self.p.terminate()
        shutil.rmtree(self.dir, ignore_errors=True)


def serve(directory):
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(directory)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_port}"


def receiver():
    got = []

    class R(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            got.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), R)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_port}", got


def script(name, steps):
    return {"name": name, "base_url": None, "data": {}, "sensitive": [], "steps": steps}


# ------------------------------------------------------------------------------------------------ recording
class Clip:
    def __init__(self, ctx, page, name):
        self.name, self.page, self.frames, self.t0 = name, page, [], time.time()
        self.dir = Path(tempfile.mkdtemp(prefix=f"clip-{name}-"))
        self.s = ctx.new_cdp_session(page)
        self.s.on("Page.screencastFrame", self._on)
        self.s.send("Page.startScreencast", {"format": "jpeg", "quality": 88, "maxWidth": W, "maxHeight": H})
        self.xy = (W / 2, H / 2)
        self.snap()

    def _add(self, data):
        n = f"{len(self.frames):05d}.jpg"
        (self.dir / n).write_bytes(data)
        self.frames.append((round(time.time() - self.t0, 3), n))

    def _on(self, ev):
        if getattr(self, "done", False):
            return
        self._add(base64.b64decode(ev["data"]))
        try:
            self.s.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})
        except Exception:
            pass

    def snap(self):
        """A frame on demand: a page that stops repainting sends no screencast frames."""
        self._add(self.page.screenshot(type="jpeg", quality=90))

    def wait(self, secs):
        time.sleep(secs)
        self.snap()

    # pointer helpers
    def move(self, x, y, steps=22):
        self.page.mouse.move(x, y, steps=steps)
        self.xy = (x, y)

    def click(self, loc, pause=0.35):
        loc = loc.first
        loc.scroll_into_view_if_needed()
        bb = loc.bounding_box()
        self.move(bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2)
        time.sleep(pause)
        self.page.mouse.click(*self.xy)

    def type(self, loc, text, delay=45):
        self.click(loc)
        self.page.keyboard.type(text, delay=delay)

    def nav(self, label):
        self.click(self.page.locator(".navgroup").get_by_text(label, exact=True))
        time.sleep(1.0)

    def finish(self):
        end = round(time.time() - self.t0, 3)
        self.done = True                       # frames that are still on their way are dropped
        try:
            self.s.send("Page.stopScreencast")
        except Exception:
            pass
        lines = []
        for i, (ts, n) in enumerate(self.frames):
            nxt = self.frames[i + 1][0] if i + 1 < len(self.frames) else end + 0.6
            lines.append(f"file '{n}'\nduration {max(0.02, nxt - ts):.3f}")
        lines.append(f"file '{self.frames[-1][1]}'")
        (self.dir / "frames.txt").write_text("\n".join(lines))
        OUT.mkdir(parents=True, exist_ok=True)
        mp4, gif = OUT / f"{self.name}.mp4", OUT / f"{self.name}.gif"
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "frames.txt",
                        "-vf", f"fps=25,scale={W}:{H}:flags=lanczos:in_range=pc:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "slow",
                        "-crf", "27", "-movflags", "+faststart", str(mp4)], check=True, cwd=self.dir)
        subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(mp4), "-vf",
                        "fps=10,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4", str(gif)], check=True)
        shutil.rmtree(self.dir, ignore_errors=True)
        print(f"  {mp4.name}  {end:.0f}s  {mp4.stat().st_size // 1024} KB  ·  {gif.name} {gif.stat().st_size // 1024} KB", flush=True)


def open_page(browser, hub, hash_="dashboard", **storage):
    ctx = browser.new_context(viewport={"width": W, "height": H})
    ctx.add_init_script("try { localStorage.setItem('aiauto.theme', JSON.stringify('light')); localStorage.setItem('aiauto.getstarted_off', 'true'); } catch (e) {}")
    ctx.add_init_script(CURSOR)
    pg = ctx.new_page()
    pg.goto(f"{hub.base}/#/{hash_}")
    pg.wait_for_selector(".app")
    time.sleep(0.8)
    return ctx, pg


# ------------------------------------------------------------------------------------------------ the clips
def seed_basic(hub, site):
    hub.call("/api/library", {"name": "checkout-flow", "test": script("Checkout flow", [
        {"action": "navigate", "value": site + "/index.html", "raw": f"Open {site}/index.html"},
        {"action": "assert_text", "value": "Shop", "raw": 'Verify the page shows "Shop"'}])})
    hub.run("checkout-flow")


def clip_schedules(browser, hub, site):
    seed_basic(hub, site)
    ctx, pg = open_page(browser, hub, "library")
    c = Clip(ctx, pg, "automation-schedules")
    c.wait(1.2)
    c.click(pg.locator(".card", has=pg.locator("h4", has_text="checkout-flow")).get_by_role("button", name="Schedule"))
    pg.wait_for_selector("[role=form][aria-label=Schedule]")
    c.wait(1.0)
    form = pg.get_by_role("form", name="Schedule")
    c.type(form.get_by_label("Name"), "Nightly checkout", 60)
    c.click(form.get_by_label("How often"))
    form.get_by_label("How often").select_option("0 9 * * mon-fri")
    c.wait(1.6)
    c.click(form.get_by_label("How often"))
    form.get_by_label("How often").select_option("30 2 * * *")
    c.wait(1.8)
    c.move(700, 640, 18)
    c.wait(0.8)
    c.click(form.get_by_role("button", name="Save schedule"))
    pg.wait_for_selector(".card h4:has-text('Nightly checkout')")
    c.wait(1.6)
    card = pg.locator(".card", has=pg.locator("h4", has_text="Nightly checkout"))
    for _ in range(3):
        c.click(card.get_by_role("button", name="Run now"))
        c.wait(2.2)
    pg.wait_for_function("() => document.querySelectorAll('.card .dots i').length >= 3", timeout=60000)
    pg.wait_for_selector(".card .dotc.ok", timeout=60000)
    c.move(620, 330, 25)
    c.wait(2.8)
    c.finish()
    ctx.close()


def clip_hooks_alerts(browser, hub, site):
    seed_basic(hub, site)
    srv, rurl, got = receiver()
    ctx, pg = open_page(browser, hub, "automation/hooks")
    c = Clip(ctx, pg, "automation-hooks-alerts")
    c.wait(1.2)
    c.click(pg.get_by_role("button", name="New hook"))
    form = pg.get_by_role("form", name="CI hook")
    c.click(form.get_by_label("Script"))
    form.get_by_label("Script").select_option("checkout-flow")
    c.type(form.get_by_label("Name"), "After staging deploy", 55)
    c.wait(0.8)
    c.click(form.get_by_role("button", name="Create hook"))
    pg.wait_for_selector("text=shown once")
    c.move(760, 300, 20)
    c.wait(3.0)
    c.click(pg.get_by_role("button", name="I've saved it"))
    c.wait(1.0)
    c.click(pg.get_by_role("tab", name="Alerts"))
    c.wait(1.0)
    c.click(pg.get_by_role("button", name="Add a channel"))
    form = pg.get_by_role("form", name="Alert channel")
    c.wait(0.8)
    c.type(form.get_by_label("Webhook URL"), rurl + "/slack", 25)
    c.click(form.get_by_label("Tell me"))
    form.get_by_label("Tell me").select_option("failed")
    c.wait(0.8)
    c.click(form.get_by_role("button", name="Send a test first"))
    pg.wait_for_selector("text=Test message sent")
    c.wait(2.2)
    c.click(form.get_by_role("button", name="Save channel"))
    pg.wait_for_selector(".card h4:has-text('Slack')")
    c.move(620, 330, 20)
    c.wait(2.2)
    c.finish()
    ctx.close()
    srv.shutdown()


def clip_flaky_baselines(browser, hub, site):
    d = Path(tempfile.mkdtemp(prefix="pages-"))
    page = d / "p.html"
    psrv, purl = serve(d)
    hub.call("/api/library", {"name": "wobbly", "test": script("Account page", [
        {"action": "navigate", "value": purl + "/p.html", "raw": "Open the account page"},
        {"action": "assert_text", "value": "FINE", "raw": 'Verify the page shows "FINE"'}])})
    hub.call("/api/library", {"name": "look", "test": script("Home look", [
        {"action": "navigate", "value": purl + "/q.html", "raw": "Open the home page"},
        {"action": "assert_visual", "value": "front", "raw": "Verify the page looks the same as front"}])})
    for text in ("FINE", "BAD", "FINE", "BAD", "FINE", "FINE"):
        page.write_text(f"<html><body><h1>{text}</h1></body></html>")
        hub.run("wobbly")
    q = d / "q.html"
    q.write_text('<html lang="en"><body style="margin:0;font:28px sans-serif"><div style="background:#3366cc;color:#fff;padding:40px">Welcome back</div><p style="padding:20px">Your plan renews on the 1st.</p></body></html>')
    hub.run("look")
    q.write_text('<html lang="en"><body style="margin:0;font:28px sans-serif"><div style="background:#cc3333;color:#fff;padding:40px">Welcome back</div><p style="padding:20px">Your plan renews on the 1st.</p></body></html>')
    bad = hub.run("look")
    ctx, pg = open_page(browser, hub, "automation/flaky")
    c = Clip(ctx, pg, "flaky-baselines")
    pg.wait_for_selector("tr:has-text('Account page')")
    c.wait(1.4)
    c.move(520, 420, 20)
    c.wait(2.4)
    c.click(pg.get_by_role("tab", name="Baselines"))
    pg.wait_for_selector("figure.thumb img")
    c.wait(2.2)
    pg.goto(f"{hub.base}/#/runs/{bad}")
    pg.wait_for_selector(".srow.failed")
    c.wait(1.2)
    c.click(pg.locator(".srow", has_text="looks the same"))
    region = pg.get_by_role("region", name="Visual check")
    region.wait_for()
    region.scroll_into_view_if_needed()
    c.wait(2.8)
    c.click(region.get_by_role("button", name="Accept the new look"))
    pg.get_by_role("alertdialog").wait_for()
    c.wait(1.6)
    c.click(pg.get_by_role("alertdialog").get_by_role("button", name="Accept new look"))
    pg.wait_for_selector("text=Baseline updated")
    c.wait(2.6)
    c.finish()
    ctx.close()
    psrv.shutdown()


def clip_new_steps(browser, hub, site):
    steps = [
        {"action": "navigate", "target": None, "value": site + "/index.html", "source": "user", "raw": "Open the shop"},
        {"action": "api", "target": "GET " + hub.base + "/api/health", "value": json.dumps({"expect_status": 200}), "source": "user", "raw": "Call the health endpoint"},
        {"action": "mock", "target": "/api/cart", "value": json.dumps({"status": 500, "body": ""}), "source": "user", "raw": "Make the cart fail"},
        {"action": "assert_accessible", "target": None, "value": "critical", "source": "user", "raw": "Check accessibility"},
        {"action": "assert_visual", "target": None, "value": "shop-home:0.5", "source": "user", "raw": "Check the page looks the same"},
    ]
    form = {"text": "x", "name": "", "steps": steps, "stepsText": "x", "srcMode": "text", "headless": True, "engine": "playwright", "browser": "chromium",
            "useLlm": False, "video": False, "shots": True, "live": True, "highlight": True, "heal": True, "timeout": 10000}
    ctx, pg = open_page(browser, hub, "studio")
    pg.evaluate(f"localStorage.setItem('aiauto.form2', {json.dumps(json.dumps(form))})")
    pg.reload()
    pg.wait_for_selector(".guided")
    c = Clip(ctx, pg, "guided-steps")
    c.wait(1.4)
    api_box = pg.get_by_label("API call")
    c.move(700, 330, 18)
    c.type(api_box.get_by_label("Answer contains"), "ok", 90)
    c.wait(0.8)
    net = pg.get_by_label("Network rule")
    c.click(net.get_by_label("What to do"))
    net.get_by_label("What to do").select_option("block")
    c.wait(1.2)
    c.click(pg.get_by_label("Accessibility scan").get_by_label("Fail on"))
    pg.get_by_label("Accessibility scan").get_by_label("Fail on").select_option("serious")
    c.wait(1.0)
    c.click(pg.get_by_role("button", name="Run test"))
    pg.wait_for_selector("text=Recent runs", timeout=20000)
    time.sleep(5)
    c.wait(3.0)
    c.finish()
    ctx.close()


def clip_getting_started(browser, hub, site):
    ctx = browser.new_context(viewport={"width": W, "height": H})
    ctx.add_init_script("try { localStorage.setItem('aiauto.theme', JSON.stringify('light')); } catch (e) {}")
    ctx.add_init_script(CURSOR)
    pg = ctx.new_page()
    pg.goto(f"{hub.base}/#/dashboard")
    pg.wait_for_selector(".app")
    pg.get_by_role("region", name="Getting started").wait_for()
    c = Clip(ctx, pg, "getting-started")
    c.wait(2.0)
    c.move(520, 330, 20)
    c.wait(1.4)
    c.click(pg.get_by_role("region", name="Getting started").get_by_role("button", name="Try an example"))
    pg.wait_for_selector("h1:has-text('Studio')")
    c.wait(2.4)
    c.finish()
    ctx.close()


CLIPS = {"automation-schedules": clip_schedules, "automation-hooks-alerts": clip_hooks_alerts, "flaky-baselines": clip_flaky_baselines,
         "guided-steps": clip_new_steps, "getting-started": clip_getting_started}


def main(names):
    names = names or list(CLIPS)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROME)
        for n in names:
            print(n, flush=True)
            hub = Hub()                                                    # a fresh hub for every clip: each starts from the state it needs
            site_srv, site = serve(ROOT / "examples" / "shop")
            try:
                CLIPS[n](browser, hub, site)
            finally:
                site_srv.shutdown()
                hub.stop()
        browser.close()


if __name__ == "__main__":
    main(sys.argv[1:])
