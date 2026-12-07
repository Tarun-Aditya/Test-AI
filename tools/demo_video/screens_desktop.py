"""Desktop-shaped versions of screenshots that used to be tall strips: the paragraph breakdown and the guided step fields (a 1440x900 window each),
and the two phone screenshots side by side on one canvas. Same throwaway hub as the other screenshot scripts.

    AIAUTO_CHROME_BINARY=/path/to/chromium python tools/demo_video/screens_desktop.py
"""
import json, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clips as K
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

OUT = K.ROOT / "docs" / "media" / "screens"
PARAGRAPH = ("The visitor lands on the sign up page and enters a valid email address test.user@example.com, a username testuser, age 30 and a "
             "password of at least 8 characters, then submits the registration form. The system should confirm that the account was created successfully.")


def phones():
    """phone-overview + phone-run on one desktop-shaped canvas (the originals are tall strips)."""
    a, b = Image.open(OUT / "phone-overview.png").convert("RGB"), Image.open(OUT / "phone-run.png").convert("RGB")
    W, H = 2880, 1800
    im = Image.new("RGB", (W, H), "#e9ecf2")
    d = ImageDraw.Draw(im)
    for i, (img, label) in enumerate(((a, "Overview on a phone"), (b, "A run on a phone"))):
        h = 1560
        img = img.resize((round(img.width * h / img.height), h))
        x = W // 4 - img.width // 2 + i * W // 2
        d.rounded_rectangle([x - 16, 100 - 16, x + img.width + 16, 100 + h + 16], radius=60, fill="#1f2430")
        im.paste(img, (x, 100))
        try:
            f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 40)
        except Exception:
            f = ImageFont.load_default()
        d.text((x + img.width // 2 - d.textlength(label, font=f) // 2, 1700), label, fill="#44505f", font=f)
    im.save(OUT / "phones-desktop.png", optimize=True)
    print("   phones-desktop.png")


def paragraph_composite(left_png, right_png):
    """Left: the business paragraph and what to check before running. Right: the steps it became. 16:10, like a desktop window."""
    import io
    W, H, S = 1440, 900, 2
    im = Image.new("RGB", (W * S, H * S), "#eef0f4")
    d = ImageDraw.Draw(im)
    try:
        big, small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22 * S), ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 17 * S)
    except Exception:
        big = small = ImageFont.load_default()
    boxes = ((36, 600, "1  You write a business paragraph"), (668, 736, "2  Autopilot splits it into steps"))
    for (x, w, title), png in zip(boxes, (left_png, right_png)):
        d.text((x * S, 26 * S), title, fill="#1c2230", font=big)
        img = Image.open(io.BytesIO(png)).convert("RGB")
        scale = min(w * S / img.width, (H - 130) * S / img.height)
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
        d.rounded_rectangle([x * S - 8, 72 * S - 8, x * S + img.width + 8, 72 * S + img.height + 8], radius=14, fill="#ffffff", outline="#d7dbe4", width=2)
        im.paste(img, (x * S, 72 * S))
    d.text((36 * S, (H - 36) * S), "The words the paragraph used are kept next to each step, and anything missing is listed under 'Check before you run'.", fill="#5b6472", font=small)
    im.save(OUT / "paragraph-breakdown.png", optimize=True)
    print("   paragraph-breakdown.png")


def main():
    hub = K.Hub()
    site_srv, site = K.serve(K.ROOT / "examples" / "shop")
    try:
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
            ctx = b.new_context(viewport={"width": K.W, "height": K.H}, device_scale_factor=2)
            ctx.add_init_script("try { localStorage.setItem('aiauto.theme', JSON.stringify('light')); localStorage.setItem('aiauto.getstarted_off', 'true'); } catch (e) {}")
            pg = ctx.new_page()
            # the business paragraph (left) and the steps it became, with what to check (right): one desktop-shaped picture
            pg.goto(f"{hub.base}/#/studio")
            pg.wait_for_selector(".app")
            pg.locator("textarea").first.fill(PARAGRAPH)
            pg.get_by_role("button", name="Break down into steps").click()
            pg.wait_for_selector(".bd-list")
            time.sleep(1.0)
            pg.evaluate("() => window.scrollTo(0, 0)")
            time.sleep(0.4)
            rect = pg.evaluate("""() => {
                const abs = (el) => { const r = el.getBoundingClientRect(); return {x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height}; };
                const ta = document.querySelector('textarea');
                let card = ta; while (card.parentElement && card.parentElement.getBoundingClientRect().width < ta.getBoundingClientRect().width + 40) card = card.parentElement;
                card = card.parentElement;                                   // the column the editor lives in
                const check = [...document.querySelectorAll('.callout')].find((c) => c.innerText.includes('Check before you run'));
                const c = abs(card), t = abs(ta), k = check ? abs(check) : t;
                return {x: c.x, y: t.y - 70, w: c.w, h: (k.y + k.h) - (t.y - 70)};
            }""")
            left_clip = {"x": rect["x"], "y": rect["y"], "width": rect["w"], "height": rect["h"]}
            full = pg.screenshot(full_page=True, clip=left_clip)
            right = pg.locator(".breakdown").screenshot()
            paragraph_composite(full, right)
            # the guided fields
            pg.evaluate(f"localStorage.setItem('aiauto.form2', {json.dumps(json.dumps(form))})")
            pg.reload()
            pg.wait_for_selector(".guided")
            pg.get_by_label("API call").scroll_into_view_if_needed()
            pg.evaluate("() => window.scrollBy(0, -140)")
            time.sleep(0.6)
            pg.screenshot(path=str(OUT / "guided-steps.png"))
            print("   guided-steps.png")
            b.close()
        phones()
    finally:
        site_srv.shutdown()
        hub.stop()


if __name__ == "__main__":
    main()
