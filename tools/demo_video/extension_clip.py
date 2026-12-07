"""The Chrome extension clip (docs/media/videos/extension-panel.mp4 + .gif): the page being tested on the left and the side panel on the right in
one 1440x900 window. Run a scenario, then record a flow and check its replay. Real Chromium with the extension loaded, a throwaway hub.

    AIAUTO_CHROME_BINARY=/path/to/chromium python tools/demo_video/extension_clip.py

Chrome gives a background tab no screencast, and the panel and the page are two tabs, so both are photographed several times a second and
joined into one frame each time.
"""
import io, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import imageio_ffmpeg
from playwright.sync_api import sync_playwright

import clips as K
import extension_shots as X
from tests.test_extension import EXT, _serve, _start_hub, close_extra, ready
from tests.test_extension_server import ORDER

FF = imageio_ffmpeg.get_ffmpeg_exe()
OUT = ROOT / "docs" / "media" / "videos"


class Film:
    def __init__(self, page, panel, url):
        self.page, self.panel, self.url = page, panel, url
        self.dir = Path(tempfile.mkdtemp(prefix="extclip-"))
        self.frames, self.t0 = [], time.time()
        self.speed, self.vt, self.last = 1.0, 0.0, time.time()           # waiting for the hub is shown sped up: a virtual clock

    def grab(self):
        try:
            a = self.page.screenshot(type="jpeg", quality=80)
            b = self.panel.screenshot(type="jpeg", quality=80)
        except Exception:
            return
        n = f"{len(self.frames):05d}.jpg"
        X.render(a, b, self.url, 1).save(self.dir / n, quality=88)
        now = time.time()
        self.vt += (now - self.last) / self.speed
        self.last = now
        self.frames.append((round(self.vt, 3), n))

    def hold(self, secs, every=0.12):
        end = time.time() + secs
        while time.time() < end:
            self.grab()
            time.sleep(every)

    def until(self, cond, timeout=60, every=0.15):
        end = time.time() + timeout
        while time.time() < end:
            self.grab()
            try:
                if cond():
                    return True
            except Exception:
                pass
            time.sleep(every)
        return False

    def type(self, loc, text, chunk=3, delay=35):
        for i in range(0, len(text), chunk):
            loc.press_sequentially(text[i:i + chunk], delay=delay)
            self.grab()

    def finish(self, name):
        end = round(self.vt + 0.8, 3)
        lines = []
        for i, (ts, n) in enumerate(self.frames):
            nxt = self.frames[i + 1][0] if i + 1 < len(self.frames) else end
            lines.append(f"file '{n}'\nduration {max(0.02, nxt - ts):.3f}")
        lines.append(f"file '{self.frames[-1][1]}'")
        (self.dir / "frames.txt").write_text("\n".join(lines))
        OUT.mkdir(parents=True, exist_ok=True)
        mp4, gif = OUT / f"{name}.mp4", OUT / f"{name}.gif"
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "frames.txt", "-vf", "fps=25,scale=1440:900:flags=lanczos,format=yuv420p",
                        "-c:v", "libx264", "-preset", "slow", "-crf", "27", "-movflags", "+faststart", str(mp4)], check=True, cwd=self.dir)
        subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(mp4), "-vf", "fps=10,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4",
                        str(gif)], check=True)
        shutil.rmtree(self.dir, ignore_errors=True)
        print(f"  {mp4.name}  {end:.0f}s  {mp4.stat().st_size // 1024} KB  ·  {gif.name} {gif.stat().st_size // 1024} KB  ({len(self.frames)} frames)")


def main():
    hub_proc, hub = _start_hub(Path(tempfile.mkdtemp(prefix="extclip-hub-")))
    srv, site = _serve(ROOT / "examples")
    pw = sync_playwright().start()
    try:
        ctx = pw.chromium.launch_persistent_context(
            tempfile.mkdtemp(prefix="extprof-"), headless=False, executable_path=os.getenv("AIAUTO_CHROME_BINARY") or None,
            viewport={"width": 1100, "height": 800}, args=["--headless=new", f"--disable-extensions-except={EXT}", f"--load-extension={EXT}", "--no-sandbox"])
        sw = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker", timeout=15000)
        ext = sw.url.split("/")[2]
        sw.evaluate("(hub) => chrome.storage.local.set({hub, askBeforeRunning: false, welcomed: true, seenBarNote: true})", hub)
        ctx.on("dialog", lambda d: None)
        ctx.add_init_script(K.CURSOR)
        url = site + "/extension/order.html"
        page = ctx.new_page()
        page.goto(url)
        page.bring_to_front()
        panel = ctx.new_page()
        panel.goto(f"chrome-extension://{ext}/panel.html")
        ready(panel)
        page.set_viewport_size({"width": X.W - X.PANEL, "height": X.H - X.BAR})
        panel.set_viewport_size({"width": X.PANEL, "height": X.H - X.BAR})
        f = Film(page, panel, url.replace("http://", ""))
        f.hold(1.6)
        # 1. run a scenario written in English on the open page
        f.type(panel.locator("#text"), ORDER, chunk=4, delay=22)
        f.hold(0.8)
        panel.locator("#run").click()
        f.speed = 3.0
        f.until(lambda: panel.locator("#banner:not([hidden])").count() > 0, 90)
        f.speed = 1.0
        f.hold(3.0)
        # 2. record a flow by using the page, add a check, and check the replay
        page.goto(url)
        panel.locator("#mrec").click()
        f.hold(1.0)
        panel.locator("#recstart").click()
        panel.wait_for_selector("#recstop:not([hidden])")
        f.hold(0.8)
        page.click("#name")
        f.type(page.locator("#name"), "Asha", chunk=1, delay=60)
        page.focus("#qty")
        page.keyboard.press("ArrowDown")
        f.hold(0.7)
        page.check("#news")
        f.hold(0.7)
        page.click("#go")
        page.wait_for_selector("#out:has-text('Thanks, Asha')")
        f.hold(0.8)
        f.type(panel.locator("#checktext"), "Thanks, Asha")
        panel.locator("#checkadd").click()
        f.hold(1.2)
        panel.locator("#recstop").click()
        panel.wait_for_selector("#recout:not([hidden])")
        f.hold(2.4)
        page.goto(url)
        panel.locator("#reccheck").click()
        f.speed = 3.0
        f.until(lambda: panel.locator("#checkres:not([hidden])").count() > 0, 90)
        f.speed = 1.0
        f.hold(3.4)
        f.finish("extension-panel")
        ctx.close()
    finally:
        pw.stop()
        srv.shutdown()
        hub_proc.terminate()


if __name__ == "__main__":
    main()
