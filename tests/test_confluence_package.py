"""The publishing package (confluence-package/): the HTML site is self-contained and its links work, the Confluence pages are well-formed and
reference only attachments that exist, the publishers create the tree in the right order against fake servers, and the reference page lists
everything the product has."""
import csv
import http.server
import json
import os
import re
import subprocess
import sys
import threading
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "confluence-package"
SITE, CONF, JIRA = PKG / "site", PKG / "confluence", PKG / "jira"
MANIFEST = json.loads((CONF / "manifest.json").read_text(encoding="utf-8"))


def site_pages():
    return [SITE / "index.html", *sorted((SITE / "pages").glob("*.html"))]


# ------------------------------------------------------------------------------------------------ the HTML site
def test_the_tree_has_one_parent_and_a_page_for_every_child():
    titles = [p["title"] for p in MANIFEST["pages"]]
    assert len(titles) == len(set(titles)) and [p for p in MANIFEST["pages"] if p["parent"] is None] == [MANIFEST["pages"][0]]
    assert all(p["parent"] in titles for p in MANIFEST["pages"][1:])
    order = {t: i for i, t in enumerate(titles)}
    assert all(order[p["parent"]] < order[p["title"]] for p in MANIFEST["pages"][1:])            # parents are published before their children
    assert len(site_pages()) == len(titles)
    assert MANIFEST["pages"][0]["title"] == "Autopilot: AI test automation"
    # the three variants are children of the parent
    kids = [p["title"] for p in MANIFEST["pages"] if p["parent"] == MANIFEST["parent"]]
    assert {"Variant 1: Web app (hub)", "Variant 2: Chrome extension", "Variant 3: Scripts, CLI and CI"} <= set(kids)


def test_every_link_and_resource_of_the_site_resolves_and_nothing_is_external():
    anchors = {}
    for p in site_pages():
        anchors[p.resolve()] = set(re.findall(r'\bid="([^"]+)"', p.read_text(encoding="utf-8")))
    bad = []
    for p in site_pages():
        text = p.read_text(encoding="utf-8")
        for attr, ref in re.findall(r'\b(href|src|poster)="([^"]*)"', text):
            if ref.startswith(("http://", "https://")) and attr != "href":
                bad.append((p.name, "external resource", ref))
            if ref.startswith(("http:", "https:", "mailto:")):
                continue
            path, _, frag = ref.partition("#")
            target = (p.parent / path).resolve() if path else p.resolve()
            if not target.exists():
                bad.append((p.name, "missing", ref))
            elif frag and target.suffix == ".html" and frag not in anchors.get(target, set()):
                bad.append((p.name, "missing anchor", ref))
        assert "<script" not in text, p.name
    assert not bad, bad[:10]


def test_videos_and_screenshots_are_embedded_in_the_pages():
    gallery = (SITE / "pages" / "gallery.html").read_text(encoding="utf-8")
    assert gallery.count("<video") >= 10 and gallery.count("<img") >= 30
    for clip in ("automation-schedules", "automation-hooks-alerts", "flaky-baselines", "guided-steps", "getting-started", "extension-panel", "e2e-demo"):
        assert f"{clip}.mp4" in gallery, clip
        assert any(SITE.rglob(f"{clip}.mp4"))
    demo = (SITE / "pages" / "demo.html").read_text(encoding="utf-8")
    assert "<video" in demo and "e2e-demo.vtt" in demo                                            # the narrated demo has its captions
    assert all(f.stat().st_size > 1000 for f in SITE.rglob("*.mp4"))
    assert (SITE / "assets" / "media" / "screens" / "automation-schedules.png").exists()
    assert len(list((SITE / "assets" / "diagrams").glob("*.png"))) >= 30                         # every diagram is a picture, no script needed


def test_the_three_variants_and_the_parent_page_say_what_they_should():
    home = (SITE / "index.html").read_text(encoding="utf-8")
    for word in ("Web app", "Chrome extension", "Scripts", "same engine"):
        assert word in home
    assert "automation-schedules.png" in (SITE / "pages" / "variant-web-app.html").read_text(encoding="utf-8")


# ------------------------------------------------------------------------------------------------ Confluence storage format
def test_confluence_pages_are_well_formed_and_use_only_attachments_that_exist():
    names = {a["filename"] for a in MANIFEST["attachments"]}
    ns = 'xmlns:ac="http://atlassian.com/content" xmlns:ri="http://atlassian.com/resource/identifier"'
    for p in MANIFEST["pages"]:
        text = (CONF / p["file"]).read_text(encoding="utf-8")
        root = ET.fromstring(f"<root {ns}>{text}</root>")                                          # well-formed XML
        files = {e.get("{http://atlassian.com/resource/identifier}filename") for e in root.iter("{http://atlassian.com/resource/identifier}attachment")}
        assert files <= names, (p["slug"], files - names)
        titles = {e.get("{http://atlassian.com/resource/identifier}content-title") for e in root.iter("{http://atlassian.com/resource/identifier}page")}
        assert titles <= {q["title"] for q in MANIFEST["pages"]}, (p["slug"], titles)
        assert not re.search(r'<img |href="page:|href="asset:|src="asset:|@@VIDEO', text), p["slug"]
        assert text.startswith('<ac:structured-macro ac:name="toc"')
    for a in MANIFEST["attachments"]:
        assert (CONF / MANIFEST["assets_dir"] / a["asset"]).resolve().exists(), a
    gallery = (CONF / "pages" / "gallery.storage.html").read_text(encoding="utf-8")
    assert gallery.count('ac:name="multimedia"') >= 10 and gallery.count("<ac:image") >= 30
    assert 'ac:name="code"' in (CONF / "pages" / "variant-scripts-ci.storage.html").read_text(encoding="utf-8")


# ------------------------------------------------------------------------------------------------ the publishers, against fake servers
class FakeConfluence:
    def __init__(self):
        self.pages, self.attachments, self.log = {}, {}, []
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, doc, code=200):
                b = json.dumps(doc).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                q = urllib.parse.parse_qs(u.query)
                assert self.headers["Authorization"].startswith("Basic ")
                if u.path == "/wiki/rest/api/content":
                    hit = [p for p in outer.pages.values() if p["title"] == q["title"][0]]
                    return self._send({"results": [{"id": p["id"], "version": {"number": p["version"]}} for p in hit]})
                m = re.match(r"/wiki/rest/api/content/(\d+)/child/attachment", u.path)
                if m:
                    files = outer.attachments.get(m.group(1), {})
                    name = q.get("filename", [""])[0]
                    return self._send({"results": [{"id": f"att-{name}", "extensions": {"fileSize": files[name]}}] if name in files else []})
                self._send({}, 404)

            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                if self.path == "/wiki/rest/api/content":
                    doc = json.loads(body)
                    pid = str(100 + len(outer.pages))
                    outer.pages[pid] = {"id": pid, "title": doc["title"], "version": 1, "ancestors": [a["id"] for a in doc.get("ancestors", [])],
                                        "body": doc["body"]["storage"]["value"], "space": doc["space"]["key"]}
                    outer.log.append(("create", doc["title"]))
                    return self._send({"id": pid})
                m = re.match(r"/wiki/rest/api/content/(\d+)/child/attachment(?:/att-.*/data)?$", self.path)
                if m:
                    assert self.headers["X-Atlassian-Token"] == "no-check"
                    name = re.search(rb'filename="([^"]+)"', body).group(1).decode()
                    size = len(body.split(b"\r\n\r\n", 1)[1].rsplit(b"\r\n--", 2)[0]) if False else None
                    outer.attachments.setdefault(m.group(1), {})[name] = len(body.split(b"\r\n\r\n", 1)[1].split(b"\r\n--")[0])
                    outer.log.append(("attach", name))
                    return self._send({"results": [{}]})
                self._send({}, 404)

            def do_PUT(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                pid = self.path.rsplit("/", 1)[1]
                assert body["version"]["number"] == outer.pages[pid]["version"] + 1
                outer.pages[pid]["version"] += 1
                outer.pages[pid]["body"] = body["body"]["storage"]["value"]
                outer.log.append(("update", body["title"]))
                self._send({"id": pid})
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_port}/wiki"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()


def run_script(script, env, *args):
    return subprocess.run([sys.executable, str(script), *args], env={**os.environ, **env}, capture_output=True, text=True, cwd=script.parent, timeout=600)


def test_the_confluence_publisher_creates_the_tree_attaches_the_media_and_updates_in_place():
    fake = FakeConfluence()
    env = {"CONFLUENCE_URL": fake.url, "CONFLUENCE_USER": "me@example.com", "CONFLUENCE_TOKEN": "t"}
    script = CONF / "publish_to_confluence.py"
    dry = run_script(script, {}, "--space", "DOCS", "--dry-run")
    assert dry.returncode == 0 and "Would publish 23 pages" in dry.stdout and "Variant 2: Chrome extension" in dry.stdout, dry.stdout + dry.stderr
    assert not fake.pages                                                                           # a dry run touches nothing
    r = run_script(script, env, "--space", "DOCS", "--parent-id", "42")
    assert r.returncode == 0, r.stdout + r.stderr
    by_title = {p["title"]: p for p in fake.pages.values()}
    assert len(by_title) == 23
    parent = by_title[MANIFEST["parent"]]
    assert parent["ancestors"] == ["42"] and all(p["space"] == "DOCS" for p in by_title.values())
    for p in MANIFEST["pages"][1:]:
        assert by_title[p["title"]]["ancestors"] == [by_title[p["parent"]]["id"]], p["title"]       # the hierarchy is the manifest's
    assert len(fake.attachments[parent["id"]]) == len(MANIFEST["attachments"])                      # all media on the parent page
    assert fake.log.index(("create", MANIFEST["parent"])) < fake.log.index(("attach", MANIFEST["attachments"][0]["filename"])) < fake.log.index(("create", MANIFEST["pages"][1]["title"]))
    again = run_script(script, env, "--space", "DOCS")
    assert again.returncode == 0, again.stdout + again.stderr
    assert len(fake.pages) == 23 and all(p["version"] == 2 for p in fake.pages.values())             # updated, not duplicated
    assert [x for x in fake.log if x[0] == "attach"].__len__() == len(MANIFEST["attachments"])        # unchanged attachments are not uploaded again
    bad = run_script(script, {"CONFLUENCE_URL": fake.url}, "--space", "DOCS")
    assert bad.returncode != 0 and "CONFLUENCE_USER" in (bad.stdout + bad.stderr)


def test_the_jira_package_and_publisher():
    issues = json.loads((JIRA / "issues.json").read_text(encoding="utf-8"))["issues"]
    epics = [i for i in issues if i["type"] == "Epic"]
    stories = [i for i in issues if i["type"] == "Story"]
    assert len(epics) >= 10 and len(stories) >= 35 and all(s["epic"] in {e["epic_name"] for e in epics} for s in stories)
    assert all("Acceptance criteria" in s["description"] for s in stories)
    rows = list(csv.DictReader(open(JIRA / "issues.csv", encoding="utf-8")))
    assert len(rows) == len(issues) and rows[0]["Issue Type"] == "Epic" and {r["Epic Link"] for r in rows if r["Issue Type"] == "Story"} <= {r["Epic Name"] for r in rows}
    assert "h2. " in (JIRA / "release-notes.wiki.txt").read_text(encoding="utf-8")

    created = []

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            doc = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            created.append(doc["fields"])
            b = json.dumps({"key": f"ABC-{len(created)}"}).encode()
            self.send_response(201)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    script = JIRA / "publish_to_jira.py"
    env = {"JIRA_URL": f"http://127.0.0.1:{srv.server_port}", "JIRA_USER": "me", "JIRA_TOKEN": "t"}
    dry = run_script(script, {}, "--project", "ABC", "--dry-run")
    assert dry.returncode == 0 and f"{len(issues)} issues would be created" in dry.stdout and not created
    r = run_script(script, env, "--project", "ABC", "--epic-name-field", "customfield_10011")
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(created) == len(issues) and created[0]["issuetype"]["name"] == "Epic" and created[0]["customfield_10011"] == epics[0]["epic_name"]
    first_story = next(f for f in created if f["issuetype"]["name"] == "Story")
    assert first_story["customfield_10014"] == "ABC-1" and first_story["project"]["key"] == "ABC" and "Acceptance criteria" in first_story["description"]
    created.clear()
    r = run_script(script, env, "--project", "ABC", "--use-parent")
    assert next(f for f in created if f["issuetype"]["name"] == "Story")["parent"] == {"key": "ABC-1"}
    srv.shutdown()


# ------------------------------------------------------------------------------------------------ the reference is the product's
def test_the_reference_page_lists_every_step_kind_and_run_option():
    from aiauto.models import Action, RunConfig
    text = (ROOT / "docs" / "reference.md").read_text(encoding="utf-8")
    for a in Action:
        assert f"| `{a.value}` |" in text, a
    for name in RunConfig.model_fields:
        assert f"| `{name}` |" in text, name
    assert "${totp:seed}" in text and "update_baselines" in text
    html = (SITE / "pages" / "reference.html").read_text(encoding="utf-8")
    assert "assert_accessible" in html and "remote_attach" in html


def test_the_package_is_up_to_date_with_the_docs():
    """Rebuilding changes nothing: the committed package is what the build makes from the current docs (diagrams excluded: they are pictures)."""
    before = {p.name: p.read_text(encoding="utf-8") for p in (CONF / "pages").glob("*.storage.html")}
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "confluence_package" / "build.py"), "--no-diagrams"], capture_output=True, text=True, cwd=ROOT, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    after = {p.name: p.read_text(encoding="utf-8") for p in (CONF / "pages").glob("*.storage.html")}
    assert before == after


def test_pictures_are_desktop_shaped_and_never_run_for_thousands_of_pixels():
    """Side-panel strips and phone shots used to be shown at full height; the pages now use desktop-shaped versions, and anything tall is capped."""
    from PIL import Image
    tall_shown, bad = [], []
    for p in site_pages():
        text = p.read_text(encoding="utf-8")
        for cls, alt, src, width in re.findall(r'<img class="([^"]*)" alt="([^"]*)" src="([^"]+)"(?: width="(\d+)")?', text):
            with Image.open((p.parent / src).resolve()) as im:
                w, h = im.size
            if h / w > 1.15 and not src.split("/")[-2] == "diagrams":
                tall_shown.append((p.name, src))
            shown_w = int(width) if width else w
            if cls != "tall" and shown_w * h / w > 3000 and "diagrams/" not in src:
                bad.append((p.name, src, round(shown_w * h / w)))
    assert not tall_shown, tall_shown                      # only flowcharts are tall
    assert not bad, bad
    for name in ("extension-run-desktop", "extension-newtab-desktop", "extension-signup-desktop", "extension-recorder-desktop", "extension-options-desktop", "phones-desktop", "paragraph-breakdown", "guided-steps"):
        with Image.open(SITE / "assets" / "media" / "screens" / f"{name}.png") as im:
            assert abs(im.width / im.height - 1.6) < 0.05, (name, im.size)                 # 16:10, like a desktop window
    ext = (SITE / "pages" / "variant-chrome-extension.html").read_text(encoding="utf-8")
    assert "extension-run-desktop.png" in ext and "extension-recorder-desktop.png" in ext and "extension-panel.mp4" in ext   # screens and the video
    old = [p.name for p in (ROOT / "docs" / "media").glob("extension-*.png")]
    assert old == ["extension-run-on-hub.png"], old                                               # the tall panel-only strips are gone
    para = (SITE / "pages" / "features.html").read_text(encoding="utf-8")
    assert "paragraph-breakdown.png" in para and "extension-newtab-desktop.png" in para


def test_diagrams_are_sharp_and_their_text_stays_readable():
    """Diagrams are drawn at 3x (crisp when enlarged) with an SVG beside each PNG, wrapped labels keep them narrow, and shown at a width where
    their 18 px text is still at least 10 px on a 1,500 px window (most are 12 px or more)."""
    from PIL import Image
    pngs = sorted((SITE / "assets" / "diagrams").glob("*.png"))
    assert len(pngs) >= 30
    small = []
    for p in pngs:
        assert p.with_suffix(".svg").exists(), p.name
        with Image.open(p) as im:
            css_w = im.width // 3
        shown = min(css_w, 1118)                               # the column of a 1,500 px window
        if 18 * shown / css_w < 10:
            small.append((p.name, css_w))
    assert not small, small
    css = (SITE / "assets" / "site.css").read_text(encoding="utf-8")
    assert "div.figure" in css and "max-width:1360px" in css  # a picture is not squeezed into a text line
    arch = (SITE / "pages" / "architecture.html").read_text(encoding="utf-8")
    assert '<div class="figure"><a class="pic diagram"' in arch
