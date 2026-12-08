"""Builds confluence-package/: Autopilot's documentation as a self-contained HTML site (parent + child pages), the same pages in Confluence
storage format with a publisher script, and Jira issues. Everything is generated from docs/ and docs/media/, so re-run it after the docs change.

    python tools/confluence_package/build.py            # writes confluence-package/ (and docs/reference.md, docs/gallery.md)
    python tools/confluence_package/build.py --no-diagrams   # skip rendering the mermaid diagrams (reuses the PNGs already built)

Needs: pip install markdown==3.11.4 (CI pins it: the output must be identical everywhere) ; Playwright with Chromium (to render the diagrams) ; npm (once, to fetch mermaid).
"""
import argparse, datetime, html, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

import markdown

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DOCS = ROOT / "docs"
PKG = ROOT / "confluence-package"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

# (slug, title, source file in docs/, parent slug). The first page is the parent of the whole tree.
PAGES = [
    ("overview", "Autopilot: AI test automation", "overview.md", None),
    ("getting-started", "Getting started", "getting-started.md", "overview"),
    ("variant-web-app", "Variant 1: Web app (hub)", "variant-web-app.md", "overview"),
    ("user-guide", "User guide", "user-guide.md", "variant-web-app"),
    ("automation", "Automation: schedules, hooks, alerts, flaky tests", "automation.md", "variant-web-app"),
    ("machines", "Machines, agents and Docker", "machines.md", "variant-web-app"),
    ("variant-chrome-extension", "Variant 2: Chrome extension", "variant-chrome-extension.md", "overview"),
    ("chrome-extension", "Chrome extension guide", "chrome-extension.md", "variant-chrome-extension"),
    ("variant-scripts-ci", "Variant 3: Scripts, CLI and CI", "variant-scripts-ci.md", "overview"),
    ("api", "REST API", "api.md", "variant-scripts-ci"),
    ("reference", "Reference: step types and run options", "reference.md", "overview"),
    ("configuration", "Configuration (environment variables)", "configuration.md", "reference"),
    ("database", "Database and reporting views", "database.md", "reference"),
    ("architecture", "Architecture: how it works", "architecture.md", "overview"),
    ("diagrams", "All diagrams", "diagrams.md", "architecture"),
    ("deployment", "Deployment: every mode", "deployment.md", "overview"),
    ("integrations", "Integrations: Jira, Confluence, GitHub, test tools", "integrations.md", "overview"),
    ("features", "Feature tour", "features.md", "overview"),
    ("demo", "End-to-end demo (voice-over)", "demo.md", "features"),
    ("gallery", "Videos and screenshots", "gallery.md", "features"),
    ("development", "Development and testing", "development.md", "overview"),
    ("troubleshooting", "Troubleshooting", "troubleshooting.md", "overview"),
    ("whats-new", "What's new", "whats-new.md", "overview"),
]
BY_SLUG = {p[0]: p for p in PAGES}
FILE_TO_SLUG = {p[2]: p[0] for p in PAGES}
PARENT = PAGES[0][0]

# ------------------------------------------------------------------------------------------------ generated pages
EXAMPLES = {
    "navigate": "Open https://example.com/login", "click": "Click Sign in", "double_click": "Double-click the row Invoice 42",
    "right_click": "Right-click the file report.pdf", "type": 'Type "${user.email}" into Email', "append": 'Append " (copy)" to Name',
    "press": "Press Enter", "hover": "Hover over Products", "select": 'Select "India" from Country', "check": "Check Remember me",
    "uncheck": "Uncheck Newsletter", "drag": "Drag the card Todo to the column Done", "scroll": "Scroll down 600",
    "wait": "Wait for 3 seconds · Wait until the spinner disappears", "pause": "Pause 90 seconds for SSO login",
    "upload": 'Upload "cv.pdf" to Resume', "assert_text": 'Verify the page shows "Welcome"', "assert_no_text": 'Verify the page does not show "Error"',
    "assert_visible": "Verify the Checkout button is visible", "assert_url": 'Verify the URL contains "/cart"', "assert_title": 'Verify the title contains "Cart"',
    "assert_dialog": 'Verify the alert says "Saved"', "dialog": "Accept the next alert", "screenshot": "Take a screenshot named cart",
    "back": "Go back", "refresh": "Refresh the page", "switch_tab": "Switch to the new tab",
    "assert_visual": "Verify the page looks the same as home within 0.5%", "assert_accessible": "Verify the page has no serious accessibility issues",
    "api": 'Call GET /api/health expecting status 200 containing "ok"', "mock": "Mock /api/cart to return 500 · Block requests to analytics · Stop mocking",
}


def cell(text):
    """Text for a markdown table cell: pipes and angle brackets must not become table columns or HTML tags."""
    return (text or "").replace("|", "/").replace("<", "&lt;").replace(">", "&gt;")


def gen_reference():
    from aiauto.models import Action, RunConfig
    src = (ROOT / "aiauto" / "models.py").read_text(encoding="utf-8")
    action_doc = {}
    for m in re.finditer(r'^\s+([A-Z_]+) = "([a-z_]+)"\s*(?:#\s*(.*))?$', src, re.M):
        action_doc[m.group(2)] = (m.group(3) or "").strip()
    cfg_src = src[src.index("class RunConfig"):]
    cfg_doc = {}
    for m in re.finditer(r"^\s+(\w+):\s*[^=\n]+=[^#\n]*#\s*(.*)$", cfg_src, re.M):
        cfg_doc.setdefault(m.group(1), m.group(2).strip())
    out = ["# Reference: step types and run options", "",
           "*Generated from the code (`aiauto/models.py`) by `tools/confluence_package/build.py`: the lists below are always the ones the product has.*", "",
           "## Step types", "",
           "Every step is one of these actions. In English, write the sentence; in the editor and the API, set `action`, `target` (the element, in words, or an address) and `value`.", "",
           "| Action | What it does | Example in English |", "|---|---|---|"]
    for a in Action:
        out.append(f"| `{a.value}` | {cell(action_doc.get(a.value, '')) or '–'} | {cell(EXAMPLES.get(a.value, ''))} |")
    out += ["", "## Data in steps", "",
            "| Syntax | Meaning |", "|---|---|",
            "| `${name}` or `{{name}}` | The value called `name` from the test data (dotted paths like `${user.email}`) |",
            "| `${totp:seed}` | The current one-time password for the authenticator secret in `seed` (RFC 6238, 6 digits) |",
            "| `${code:inbox}` | A 4-8 digit code read from the inbox URL in `inbox` (a mail catcher or webhook inbox), waiting up to 30 s |",
            "| Secrets | Mark a value as secret (the `*` in `password* = ...`, a checkbox in the UI, `sensitive` in the API): masked in live view, screenshots, video, reports and scripts; scripts read it from `AIAUTO_SECRET_<NAME>` |",
            "| Iterations | A list of rows: one run per row, each with its own values and optional browser |", "",
            "## Engines and browsers", "",
            "| Engine | Browsers | Notes |", "|---|---|---|",
            "| Playwright | Chromium, Chrome, Edge, Firefox, WebKit | Native locators: `get_by_role`, `get_by_label`, `get_by_test_id`, and so on |",
            "| Selenium | Chrome, Edge, Firefox, Safari | Native locators: `By.ID`, `By.NAME`, CSS, XPath, link text; shadow roots and iframes entered explicitly |",
            "| Both | Any of the above | Every run once per engine, in parallel |", "",
            "Visible or headless. Remote browsers: a Selenium Grid / BrowserStack / Sauce Labs / LambdaTest URL, or a Playwright browser server.", "",
            "## Run options", "",
            "These are the options of a run (`config` in `POST /api/runs`, the Settings tab in Studio, command-line flags). Defaults are shown.", "",
            "| Option | Default | What it does |", "|---|---|---|"]
    for name, f in RunConfig.model_fields.items():
        default = f.default
        if f.default_factory is not None:
            default = f.default_factory()
        d = "–" if default is None else json.dumps(default) if not isinstance(default, str) else f'"{default}"'
        out.append(f"| `{name}` | `{d}` | {cell(cfg_doc.get(name, ''))} |")
    out += ["", "## Where each option lives", "",
            "| You want to | Use |", "|---|---|",
            "| Run one test now | Studio, the extension panel, `python -m aiauto run`, or `POST /api/runs` |",
            "| Run a saved script | Library → Run, `POST /api/runs {library}`, a hook URL, a schedule |",
            "| Run on another machine | `agent` in `POST /api/runs`; the machine picker in Studio |",
            "| Run with different data | Iterations in Studio, `iterations` in the API, `--data` on the command line |",
            "| Start logged in | A saved login: `session` / `save_session` in the config |",
            "| Accept a changed visual baseline | `update_baselines` in the config, or **Accept the new look** on the run's page |", ""]
    (DOCS / "reference.md").write_text("\n".join(out), encoding="utf-8")


GALLERY_VIDEOS = [
    ("demo/e2e-demo", "End-to-end demo with voice-over (3:45)", "Every feature in one narrated walk-through, with captions."),
    ("videos/studio-run", "Writing a test and watching it run", "Studio: describe a test in English, break it into steps, run it live."),
    ("videos/iterations", "Iterations on both engines across two machines", "One test, a grid of data rows, Playwright and Selenium side by side."),
    ("videos/run-page", "Touring a run and replaying it", "Steps with screenshots, video, scripts, report, data, and a replay."),
    ("videos/run-recording", "The recording a run makes", "What the video of a run looks like."),
    ("videos/test-design", "Designing test cases from a story", "A pasted story becomes positive, negative and boundary cases."),
    ("videos/machines", "Machines and the add-a-machine instructions", "Hub, agents and grids."),
    ("videos/automation-schedules", "Scheduling a saved script", "From the Library to a nightly schedule, with next-run preview and run history."),
    ("videos/automation-hooks-alerts", "CI hook URLs and alerts", "Create a hook (the URL is shown once), add a Slack channel and send a test."),
    ("videos/flaky-baselines", "Flaky tests and visual baselines", "The flaky list, the baselines, and accepting a changed look from the failed run."),
    ("videos/guided-steps", "Guided fields for API, mock, visual and accessibility steps", "Editing the new step kinds without hand-written JSON, then running them."),
    ("videos/getting-started", "The Getting started checklist", "What a new user sees first."),
    ("videos/extension-panel", "The Chrome extension: run, record, check replay", "The page on the left and the side panel on the right: a scenario in English runs on the open page, then a flow is recorded and its replay checked."),
]


def gen_gallery():
    out = ["# Videos and screenshots", "",
           "*Generated by `tools/confluence_package/build.py` from `docs/media/`.*", "",
           "## Videos", "",
           "Silent clips unless noted; each is an MP4 (a GIF preview sits next to it in the repository).", ""]
    for key, title, text in GALLERY_VIDEOS:
        mp4 = DOCS / "media" / f"{key}.mp4"
        if not mp4.exists():
            continue
        poster = next((f"media/{key}{ext}" for ext in (".gif", "-poster.jpg") if (DOCS / "media" / f"{key}{ext}").exists()), "")
        out += [f"### {title}", "", f"[![{title}]({poster})](media/{key}.mp4)" if poster else f"[{title}](media/{key}.mp4)", "", f"*{text}*", ""]
    out += ["## Screenshots", "", "Named files in `docs/media/screens/` (and the extension's in `docs/media/`).", ""]
    groups = {}
    from PIL import Image
    for p in sorted((DOCS / "media" / "screens").glob("*.png")) + sorted((DOCS / "media").glob("extension-*.png")):
        stem = p.stem
        with Image.open(p) as im:
            if im.height / im.width > 1.15:          # tall strips (a side panel alone, a phone) are not shown here: the desktop versions are
                continue
        g = ("Chrome extension" if stem.startswith("extension-") else "Automation and new steps" if stem.startswith(("automation-", "visual-", "guided-", "getting-", "overview-flaky"))
             else "Admin" if stem.startswith(("admin-", "sign-in", "my-ai", "saved-logins")) else "Runs" if stem.startswith(("run-", "report-", "runs")) else
             "Studio and test design" if stem.startswith(("studio-", "paragraph", "test-design")) else "Overview, library, machines and phone")
        groups.setdefault(g, []).append(p)
    for g in ("Overview, library, machines and phone", "Studio and test design", "Runs", "Automation and new steps", "Chrome extension", "Admin"):
        if g not in groups:
            continue
        out += [f"### {g}", ""]
        for p in groups[g]:
            rel = p.relative_to(DOCS).as_posix()
            out += [f"**{p.stem}**", "", f"![{p.stem}]({rel})", ""]
    (DOCS / "gallery.md").write_text("\n".join(out), encoding="utf-8")


# ------------------------------------------------------------------------------------------------ diagrams
MERMAID_VERSION = "11.4.1"


def mermaid_js():
    cache = HERE / "_cache"
    js = cache / "mermaid.min.js"
    if not js.exists():
        cache.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(["npm", "pack", f"mermaid@{MERMAID_VERSION}"], cwd=t, check=True, capture_output=True)
            subprocess.run(["tar", "xzf", f"mermaid-{MERMAID_VERSION}.tgz"], cwd=t, check=True)
            shutil.copyfile(Path(t) / "package" / "dist" / "mermaid.min.js", js)
    return js


MERMAID_CSS = """
.node rect, .node polygon, .node circle, .node ellipse, .node path { stroke-width: 1.6px; }
.node rect { rx: 10; ry: 10; }
.cluster rect { rx: 14; ry: 14; stroke-dasharray: 6 4; stroke-width: 1.4px; }
.cluster-label foreignObject { overflow: visible; }
.cluster-label .nodeLabel, .cluster-label p, .cluster-label div { white-space: nowrap !important; max-width: none !important; }
.cluster-label .nodeLabel, .cluster-label span { font-weight: 700; color: #334155 !important; }
.edgePath .path, .flowchart-link { stroke-width: 1.8px; }
.edgeLabel, .edgeLabel p, .edgeLabel span { background: #fff !important; color: #334155 !important; font-size: 15px; }
.labelBkg { background: #fff !important; }
.edgeLabel rect { fill: #fff !important; opacity: 1 !important; }
.actor { stroke-width: 1.6px; rx: 8; ry: 8; }
.messageText { font-size: 16px; }
.note { rx: 8; ry: 8; }
.entityBox, .node.default rect { rx: 8; }
"""

MERMAID_CONFIG = {
    "startOnLoad": False, "theme": "base", "securityLevel": "loose", "themeCSS": MERMAID_CSS,
    "themeVariables": {
        "fontSize": "18px", "fontFamily": "-apple-system, Segoe UI, Roboto, Arial, sans-serif",
        "primaryColor": "#EEF2FF", "primaryBorderColor": "#6366F1", "primaryTextColor": "#1E1B4B",
        "secondaryColor": "#ECFDF5", "secondaryBorderColor": "#10B981", "tertiaryColor": "#F8FAFC",
        "lineColor": "#64748B", "textColor": "#1E293B", "clusterBkg": "#F8FAFC", "clusterBorder": "#94A3B8",
        "edgeLabelBackground": "#FFFFFF", "noteBkgColor": "#FEF9C3", "noteBorderColor": "#EAB308", "noteTextColor": "#713F12",
        "actorBkg": "#EEF2FF", "actorBorder": "#6366F1", "actorTextColor": "#1E1B4B", "actorLineColor": "#A5B4FC",
        "signalColor": "#334155", "signalTextColor": "#334155", "activationBkgColor": "#E0E7FF",
        "labelBoxBkgColor": "#EEF2FF", "labelBoxBorderColor": "#6366F1", "loopTextColor": "#312E81",
        "sequenceNumberColor": "#FFFFFF",
        "attributeBackgroundColorOdd": "#FFFFFF", "attributeBackgroundColorEven": "#F8FAFC",
    },
    "flowchart": {"htmlLabels": True, "useMaxWidth": False, "nodeSpacing": 34, "rankSpacing": 46, "padding": 14,
                  "wrappingWidth": 240, "curve": "basis"},
    "sequence": {"useMaxWidth": False, "mirrorActors": False, "actorMargin": 20, "messageMargin": 38,
                 "boxMargin": 12, "noteMargin": 12, "wrap": True, "width": 120, "showSequenceNumbers": True},
    "er": {"useMaxWidth": False, "fontSize": 22, "minEntityWidth": 170, "minEntityHeight": 56, "entityPadding": 22,
           "layoutDirection": "LR"},
    "state": {"useMaxWidth": False},
}


DIRECTION = {"diagrams-12": "LR", "diagrams-2": "TB"}


def tidy(src, name=""):
    """Package-only touch-ups: URLs in labels must not be read as markdown links; one look for all flowcharts."""
    src = re.sub(r"(https?):(//)", r"\1#58;\2", src)
    if name in DIRECTION:
        src = re.sub(r"^(\s*(?:flowchart|graph))\s+(TD|TB|LR|RL|BT)", r"\1 " + DIRECTION[name], src, count=1)
    if re.match(r"\s*(flowchart|graph)\b", src):
        src += ("\n  classDef default fill:#EEF2FF,stroke:#6366F1,color:#1E1B4B;")
    return src


def render_diagrams(blocks, outdir):
    """blocks: {name: mermaid source}. Writes <name>.png and <name>.svg."""
    from playwright.sync_api import sync_playwright
    outdir.mkdir(parents=True, exist_ok=True)
    js = mermaid_js()
    import os
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("AIAUTO_CHROME_BINARY") or None)
        page = b.new_page(viewport={"width": 2000, "height": 1000}, device_scale_factor=3)
        page.set_content("<html><body style='margin:0;background:#fff'><div id=host style='display:inline-block;padding:16px;background:#fff'></div></body></html>")
        page.add_script_tag(path=str(js))
        page.evaluate("(cfg) => mermaid.initialize(cfg)", MERMAID_CONFIG)
        for name, src in blocks.items():
            try:
                svg = page.evaluate("async ([id, s]) => (await mermaid.render(id, s)).svg", ["d" + re.sub(r"\W", "", name), tidy(src, name)])
            except Exception as e:
                print(f"  diagram {name} could not be drawn: {str(e)[:120]}")
                continue
            (outdir / f"{name}.svg").write_text(svg, encoding="utf-8")
            page.evaluate("(s) => { document.getElementById('host').innerHTML = s; }", svg)
            page.locator("#host").screenshot(path=str(outdir / f"{name}.png"))
        b.close()


# ------------------------------------------------------------------------------------------------ markdown -> html with markers
MERMAID = re.compile(r"```mermaid\n(.*?)\n```", re.S)
VIDEO_LINK = re.compile(r"\[!\[([^\]]*)\]\(([^)]+?\.(?:gif|jpg|png))\)\]\(([^)]+?\.mp4)\)")
LINK = re.compile(r"(?<!!)\[([^\]]+)\]\((?!https?:|#|page:|asset:|mailto:)([^)\s]+)\)")
IMG = re.compile(r"!\[([^\]]*)\]\((?!https?:)([^)\s]+)\)")


def prep(slug, text, diagrams):
    n = [0]

    def mm(m):
        n[0] += 1
        name = f"{slug}-{n[0]}"
        diagrams[name] = m.group(1)
        return f"\n![Diagram {n[0]}](asset:diagrams/{name}.png)\n"
    text = MERMAID.sub(mm, text)
    text = VIDEO_LINK.sub(lambda m: f"\n\n@@VIDEO|{m.group(1)}|{asset_of(m.group(3))}|{asset_of(m.group(2))}@@\n\n", text)

    def link(m):
        label, target = m.group(1), m.group(2)
        path, _, anchor = target.partition("#")
        base = path.split("/")[-1]
        if path.startswith(("media/", "./media/")):
            return f"[{label}](asset:{asset_of(path)})"
        if base in FILE_TO_SLUG and not path.startswith(".."):
            return f"[{label}](page:{FILE_TO_SLUG[base]}{'#' + anchor if anchor else ''})"
        return label                                                       # a file of the repository: shown as plain text
    text = LINK.sub(link, text)
    text = IMG.sub(lambda m: f"![{m.group(1)}](asset:{asset_of(m.group(2))})" if m.group(2).startswith(("media/", "./media/")) else m.group(0), text)
    return text


def asset_of(p):
    return "media/" + p.split("media/", 1)[1] if "media/" in p else p


def convert(slug, text, diagrams):
    md = markdown.Markdown(extensions=["tables", "fenced_code", "toc", "sane_lists"], extension_configs={"toc": {"permalink": False}},
                           output_format="xhtml")
    body = md.convert(prep(slug, text, diagrams))
    toc = [(t["level"], t["id"], t["name"]) for top in md.toc_tokens for t in [top, *top.get("children", [])] if t["level"] in (2, 3)]
    title = next((t["name"] for t in md.toc_tokens if t["level"] == 1), BY_SLUG[slug][1])
    body = re.sub(r"^\s*<h1[^>]*>.*?</h1>\s*", "", body, count=1, flags=re.S)       # the page title is shown by the template
    return body, toc, title


# ------------------------------------------------------------------------------------------------ site rendering
def rel_page(frm, to):
    if frm == PARENT:
        return "index.html" if to == PARENT else f"pages/{to}.html"
    return "../index.html" if to == PARENT else f"{to}.html"


def img_size(path):
    """(css width, css height) of a picture: our PNGs are made at 2x, so the page shows them at half their pixels."""
    try:
        from PIL import Image
        with Image.open(PKG / "site" / "assets" / path) as im:
            w, h = im.size
    except Exception:
        return None
    if path.startswith("diagrams/"):
        return w // 3, h // 3                      # diagrams are drawn at 3x
    return (w // 2, h // 2) if path.lower().endswith(".png") else (w, h)


MAX_W, MAX_TALL_H = 1240, 640


def img_attrs(path):
    """Class and size for a picture: wide ones fill the column up to a readable width; tall, narrow ones (a side panel, a phone) are
    capped in height and centred so they do not run for thousands of pixels."""
    size = img_size(path)
    if not size:
        return "", None
    w, h = size
    if path.startswith("diagrams/"):                      # a vertical flowchart is meant to be read top to bottom: shown whole
        return "diagram", (min(w, MAX_W), None)
    if h / max(w, 1) > 1.15:
        return "tall", (min(w, round(w * MAX_TALL_H / h)) if h > MAX_TALL_H else w, min(h, MAX_TALL_H))
    return ("diagram" if path.startswith("diagrams/") else "shot"), (min(w, MAX_W), None)


def site_html(slug, body):
    prefix = "" if slug == PARENT else "../"
    body = re.sub(r'href="page:([a-z0-9-]+)(#[^"]*)?"', lambda m: f'href="{rel_page(slug, m.group(1))}{m.group(2) or ""}"', body)
    def pic(m):
        alt, path = m.group(1), m.group(2)
        cls, size = img_attrs(path)
        dims = f' width="{size[0]}"' if size else ""
        return (f'<a class="pic {cls}" href="{prefix}assets/{path}" target="_blank" rel="noopener" title="Open full size">'
                f'<img class="{cls}" alt="{alt}" src="{prefix}assets/{path}"{dims}/></a>')
    body = re.sub(r'<img alt="([^"]*)" src="asset:([^"]+)" ?/>', pic, body)
    body = re.sub(r'<p>(<a class="pic[^>]*>.*?</a>)</p>', r'<div class="figure">\1</div>', body, flags=re.S)       # a picture is not limited to a line length
    body = re.sub(r'(src|href)="asset:([^"]+)"', lambda m: f'{m.group(1)}="{prefix}assets/{m.group(2)}"', body)

    def video(m):
        alt, mp4, poster = m.group(1), m.group(2), m.group(3)
        vtt = mp4[:-4] + ".vtt"
        track = f'<track kind="captions" srclang="en" label="English" src="{prefix}assets/{vtt}">' if (PKG / "site" / "assets" / vtt).exists() else ""
        return (f'<figure class="video"><video controls preload="metadata" poster="{prefix}assets/{poster}" loop>'
                f'<source src="{prefix}assets/{mp4}" type="video/mp4">{track}Your browser cannot play this video: '
                f'<a href="{prefix}assets/{mp4}">download the MP4</a>.</video><figcaption>{html.escape(alt)} · '
                f'<a href="{prefix}assets/{mp4}">MP4</a></figcaption></figure>')
    body = re.sub(r"<p>@@VIDEO\|([^|]*)\|([^|]*)\|([^@]*)@@</p>", video, body)
    return body


def children_of(slug):
    return [p for p in PAGES if p[3] == slug]


def tree_html(current):
    def node(slug):
        _, title, _, _ = BY_SLUG[slug]
        href = rel_page(current, slug)
        kids = children_of(slug)
        li = f'<li><a href="{href}"{" class=on" if slug == current else ""}>{html.escape(title)}</a>'
        if kids:
            li += "<ul>" + "".join(node(k[0]) for k in kids) + "</ul>"
        return li + "</li>"
    return f'<nav class="tree" aria-label="Pages"><div class="grp">Documentation</div><ul>{node(PARENT)}</ul></nav>'


def page_template(slug, title, body, toc):
    prefix = "" if slug == PARENT else "../"
    order = [p[0] for p in PAGES]
    i = order.index(slug)
    prev_, next_ = (order[i - 1] if i else None), (order[i + 1] if i + 1 < len(order) else None)
    crumbs, s = [], BY_SLUG[slug]
    while s:
        crumbs.append(s)
        s = BY_SLUG.get(s[3])
    crumbs = " › ".join(f'<a href="{rel_page(slug, c[0])}">{html.escape(c[1])}</a>' for c in reversed(crumbs[1:])) if len(crumbs) > 1 else ""
    toc_html = ""
    if len(toc) > 3:
        toc_html = '<div class="toc"><b>On this page</b><ul>' + "".join(
            f'<li style="margin-left:{(lvl - 2) * 14}px"><a href="#{i_}">{html.escape(n)}</a></li>' for lvl, i_, n in toc) + "</ul></div>"
    kids = ""
    if children_of(slug):
        kids = '<h2 id="child-pages">Pages in this section</h2><div class="children">' + "".join(
            f'<a href="{rel_page(slug, k[0])}"><b>{html.escape(k[1])}</b></a>' for k in children_of(slug)) + "</div>"
    pager = '<div class="pager"><span>' + (f'← <a href="{rel_page(slug, prev_)}">{html.escape(BY_SLUG[prev_][1])}</a>' if prev_ else "") + "</span><span>" + (
        f'<a href="{rel_page(slug, next_)}">{html.escape(BY_SLUG[next_][1])}</a> →' if next_ else "") + "</span></div>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} · Autopilot</title><link rel="stylesheet" href="{prefix}assets/site.css"></head>
<body><div class="top"><b>✦ Autopilot</b><small>AI test automation · documentation</small><span class="sp"></span><a href="{prefix}index.html">Home</a></div>
<div class="wrap">{tree_html(slug)}<main><div class="crumbs">{crumbs}</div><h1>{html.escape(title)}</h1>{toc_html}{body}{kids}{pager}</main></div>
<footer>Generated {datetime.date.today().isoformat()} from the product's documentation. Self-contained: no external scripts, fonts or images.</footer></body></html>"""


# ------------------------------------------------------------------------------------------------ confluence storage rendering
def attach_name(path):
    return path.replace("/", "-")                                    # assets are one flat list of attachments on the parent page


def storage_body(body, used):
    """Turn the marker HTML into Confluence storage format; `used` collects the asset paths the page needs."""
    parent_title = html.escape(BY_SLUG[PARENT][1])

    def att(path):
        used.add(path)
        return f'<ri:attachment ri:filename="{attach_name(path)}"><ri:page ri:content-title="{parent_title}"/></ri:attachment>'

    def video(m):
        alt, mp4, poster = m.group(1), m.group(2), m.group(3)
        used.add(poster)
        return (f'<p><ac:structured-macro ac:name="multimedia" ac:schema-version="1"><ac:parameter ac:name="name">{att(mp4)}</ac:parameter>'
                f'<ac:parameter ac:name="autostart">false</ac:parameter><ac:parameter ac:name="width">900</ac:parameter></ac:structured-macro></p>'
                f'<p><em>{html.escape(alt)}</em></p>')
    body = re.sub(r"<p>@@VIDEO\|([^|]*)\|([^|]*)\|([^@]*)@@</p>", video, body)

    def code(m):
        lang = m.group(1) or "none"
        text = html.unescape(re.sub(r"</?span[^>]*>", "", m.group(2)))
        lang = {"sh": "bash", "shell": "bash", "yml": "yaml", "js": "javascript", "mermaid": "none", "text": "none"}.get(lang, lang)
        return (f'<ac:structured-macro ac:name="code"><ac:parameter ac:name="language">{lang}</ac:parameter>'
                f'<ac:plain-text-body><![CDATA[{text.rstrip(chr(10)).replace("]]>", "]]]]><![CDATA[>")}]]></ac:plain-text-body></ac:structured-macro>')
    body = re.sub(r'<pre><code(?: class="language-([\w+-]+)")?>(.*?)</code></pre>', code, body, flags=re.S)

    def img(m):
        tag = m.group(0)
        src = re.search(r'src="asset:([^"]+)"', tag).group(1)
        alt = re.search(r'alt="([^"]*)"', tag)
        cls, size = img_attrs(src)
        dim = f' ac:height="{size[1]}"' if cls == "tall" and size and size[1] else f' ac:width="{min(size[0], 1000 if src.startswith('diagrams/') else 900) if size else 900}"'
        return f'<ac:image{dim}{" ac:alt=" + chr(34) + alt.group(1) + chr(34) if alt and alt.group(1) else ""}>{att(src)}</ac:image>'
    body = re.sub(r'<img [^>]*src="asset:[^"]+"[^>]*/>', img, body)

    def link(m):
        slug, anchor, text = m.group(1), (m.group(2) or "").lstrip("#"), m.group(3)
        a = f' ac:anchor="{anchor}"' if anchor else ""
        return f'<ac:link{a}><ri:page ri:content-title="{html.escape(BY_SLUG[slug][1])}"/><ac:link-body>{text}</ac:link-body></ac:link>'
    body = re.sub(r'<a href="page:([a-z0-9-]+)(#[^"]*)?">(.*?)</a>', link, body, flags=re.S)

    def asset_link(m):
        return f'<ac:link><ri:attachment ri:filename="{attach_name(m.group(1))}"><ri:page ri:content-title="{parent_title}"/></ri:attachment><ac:link-body>{m.group(2)}</ac:link-body></ac:link>'
    body = re.sub(r'<a href="asset:([^"]+)">(.*?)</a>', lambda m: (used.add(m.group(1)), asset_link(m))[1], body, flags=re.S)
    body = re.sub(r'<table>', '<table><colgroup/>', body) if False else body
    body = body.replace("<br />", "<br/>")
    return body


def storage_page(slug, body, used):
    kids = ""
    if children_of(slug):
        kids = '<h2>Pages in this section</h2><ac:structured-macro ac:name="children"><ac:parameter ac:name="all">false</ac:parameter></ac:structured-macro>'
    toc = '<ac:structured-macro ac:name="toc"><ac:parameter ac:name="minLevel">2</ac:parameter><ac:parameter ac:name="maxLevel">3</ac:parameter></ac:structured-macro>'
    return toc + storage_body(body, used) + kids


# ------------------------------------------------------------------------------------------------ main
def copy_assets(site_assets, used_assets):
    """Copy docs/media/** into the site, and return every media file (relative to assets/)."""
    for p in (DOCS / "media").rglob("*"):
        if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".gif", ".mp4", ".vtt", ".srt", ".webm"):
            dest = site_assets / "media" / p.relative_to(DOCS / "media")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, dest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-diagrams", action="store_true")
    args = ap.parse_args()
    gen_reference()
    gen_gallery()
    cache0 = HERE / "_diagrams"
    if args.no_diagrams and not cache0.exists() and (PKG / "site" / "assets" / "diagrams").exists():
        shutil.copytree(PKG / "site" / "assets" / "diagrams", cache0)               # reuse the pictures already in the package
    if PKG.exists():
        for sub in ("site", "confluence", "jira"):
            shutil.rmtree(PKG / sub, ignore_errors=True)
    site, conf, jira = PKG / "site", PKG / "confluence", PKG / "jira"
    for d in (site / "pages", site / "assets", conf / "pages", jira):
        d.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE / "site.css", site / "assets" / "site.css")

    diagrams, pages = {}, {}
    for slug, title, src, parent in PAGES:
        text = (DOCS / src).read_text(encoding="utf-8")
        body, toc, ptitle = convert(slug, text, diagrams)
        pages[slug] = (body, toc)
    cache = HERE / "_diagrams"
    if not args.no_diagrams:
        shutil.rmtree(cache, ignore_errors=True)
        render_diagrams(diagrams, cache)
    (site / "assets" / "diagrams").mkdir(parents=True, exist_ok=True)
    for f in cache.glob("*"):
        shutil.copyfile(f, site / "assets" / "diagrams" / f.name)
    copy_assets(site / "assets", None)

    manifest = {"parent": BY_SLUG[PARENT][1], "assets_dir": "../site/assets", "pages": [], "attachments": []}
    all_used = set()
    for slug, title, src, parent in PAGES:
        body, toc = pages[slug]
        out = site / ("index.html" if slug == PARENT else f"pages/{slug}.html")
        out.write_text(page_template(slug, title, site_html(slug, body), toc), encoding="utf-8")
        used = set()
        (conf / "pages" / f"{slug}.storage.html").write_text(storage_page(slug, body, used), encoding="utf-8")
        all_used |= used
        manifest["pages"].append({"slug": slug, "title": title, "parent": BY_SLUG[parent][1] if parent else None, "file": f"pages/{slug}.storage.html",
                                  "source": f"docs/{src}"})
    for path in sorted(all_used):
        src = site / "assets" / path
        if not src.exists():
            print("  missing asset:", path)
            continue
        manifest["attachments"].append({"filename": attach_name(path), "asset": path, "bytes": src.stat().st_size})
    (conf / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    shutil.copyfile(HERE / "publish_to_confluence.py", conf / "publish_to_confluence.py")

    import jira_issues
    jira_issues.write(jira, PAGES)
    shutil.copyfile(HERE / "publish_to_jira.py", jira / "publish_to_jira.py")
    (PKG / "README.md").write_text((HERE / "PACKAGE_README.md").read_text(encoding="utf-8"), encoding="utf-8")
    n_assets = sum(1 for _ in (site / "assets").rglob("*") if _.is_file())
    size = sum(f.stat().st_size for f in PKG.rglob("*") if f.is_file()) / 1e6
    print(f"{len(PAGES)} pages · {len(diagrams)} diagrams · {n_assets} assets · {len(manifest['attachments'])} attachments · {size:.1f} MB -> {PKG}")


if __name__ == "__main__":
    main()
