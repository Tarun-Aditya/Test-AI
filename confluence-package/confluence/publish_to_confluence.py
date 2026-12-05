#!/usr/bin/env python3
"""Publish this package to Confluence: the parent page and its child pages (in the order and hierarchy of manifest.json), with every image and
video attached to the parent page. Standard library only.

    export CONFLUENCE_URL=https://yourcompany.atlassian.net/wiki        # Server / Data Center: https://confluence.yourcompany.com
    export CONFLUENCE_USER=you@example.com CONFLUENCE_TOKEN=<API token>  # Server / Data Center: CONFLUENCE_PAT=<personal access token> instead
    python publish_to_confluence.py --space DOCS --dry-run               # show what would happen
    python publish_to_confluence.py --space DOCS                         # create or update the pages
    python publish_to_confluence.py --space DOCS --parent-id 123456      # put the whole tree under an existing page

Re-running updates the same pages (found by title in the space) and replaces changed attachments. Nothing is deleted.
"""
import argparse, base64, json, mimetypes, os, sys, urllib.error, urllib.parse, urllib.request, uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent


class Api:
    def __init__(self, base, user, token, pat, dry):
        base = base.rstrip("/")
        self.base = base + ("/rest/api" if not base.endswith("/rest/api") else "")
        self.dry = dry
        if pat:
            self.auth = f"Bearer {pat}"
        else:
            self.auth = "Basic " + base64.b64encode(f"{user}:{token}".encode()).decode()

    def call(self, method, path, body=None, headers=None, raw=False):
        url = path if path.startswith("http") else self.base + path
        data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
        h = {"Authorization": self.auth, "Accept": "application/json", **({"Content-Type": "application/json"} if isinstance(body, dict) else {}), **(headers or {})}
        req = urllib.request.Request(url, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                txt = r.read()
        except urllib.error.HTTPError as e:
            raise SystemExit(f"{method} {url.split('?')[0]} -> {e.code}: {e.read().decode('utf-8', 'replace')[:300]}")
        return txt if raw else (json.loads(txt) if txt else {})

    def find(self, space, title):
        r = self.call("GET", f"/content?spaceKey={urllib.parse.quote(space)}&title={urllib.parse.quote(title)}&type=page&expand=version")
        return (r.get("results") or [None])[0]

    def upsert(self, space, title, storage, parent_id):
        existing = self.find(space, title)
        doc = {"type": "page", "title": title, "space": {"key": space}, "body": {"storage": {"value": storage, "representation": "storage"}}}
        if parent_id:
            doc["ancestors"] = [{"id": str(parent_id)}]
        if existing:
            doc["version"] = {"number": existing["version"]["number"] + 1}
            return self.call("PUT", f"/content/{existing['id']}", doc), "updated"
        return self.call("POST", "/content", doc), "created"

    def attach(self, page_id, name, path):
        existing = self.call("GET", f"/content/{page_id}/child/attachment?filename={urllib.parse.quote(name)}").get("results") or []
        size = path.stat().st_size
        if existing and existing[0].get("extensions", {}).get("fileSize") == size:
            return "unchanged"
        boundary = uuid.uuid4().hex
        ctype = mimetypes.guess_type(name)[0] or "application/octet-stream"
        head = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: {ctype}\r\n\r\n').encode()
        tail = f'\r\n--{boundary}\r\nContent-Disposition: form-data; name="minorEdit"\r\n\r\ntrue\r\n--{boundary}--\r\n'.encode()
        url = f"/content/{page_id}/child/attachment" + (f"/{existing[0]['id']}/data" if existing else "")
        self.call("POST", url, head + path.read_bytes() + tail, {"Content-Type": f"multipart/form-data; boundary={boundary}", "X-Atlassian-Token": "no-check"})
        return "replaced" if existing else "uploaded"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--space", required=True, help="space key, e.g. DOCS")
    ap.add_argument("--url", default=os.getenv("CONFLUENCE_URL"))
    ap.add_argument("--parent-id", help="put the whole tree under this existing page")
    ap.add_argument("--manifest", default=str(HERE / "manifest.json"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-attachments", action="store_true")
    a = ap.parse_args(argv)
    m = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
    pages, assets = m["pages"], (Path(a.manifest).parent / m["assets_dir"]).resolve()
    if a.dry_run:
        print(f"Would publish {len(pages)} pages to space {a.space}" + (f" under page {a.parent_id}" if a.parent_id else "") + ":")
        for p in pages:
            print(f"  {'  ' if p['parent'] else ''}{p['title']}" + (f"   (child of {p['parent']})" if p["parent"] else "   (parent)"))
        print(f"and attach {len(m['attachments'])} files ({sum(x['bytes'] for x in m['attachments']) / 1e6:.1f} MB) to the parent page.")
        return 0
    if not a.url:
        sys.exit("set CONFLUENCE_URL (or --url)")
    pat, user, token = os.getenv("CONFLUENCE_PAT"), os.getenv("CONFLUENCE_USER"), os.getenv("CONFLUENCE_TOKEN")
    if not pat and not (user and token):
        sys.exit("set CONFLUENCE_USER and CONFLUENCE_TOKEN (Cloud), or CONFLUENCE_PAT (Server / Data Center)")
    api = Api(a.url, user, token, pat, False)
    ids = {}
    for p in pages:
        storage = (Path(a.manifest).parent / p["file"]).read_text(encoding="utf-8")
        parent_id = ids[p["parent"]] if p["parent"] else a.parent_id
        # the parent page is created first (empty of attachments), then the attachments the pages refer to, then the rest
        r, what = api.upsert(a.space, p["title"], storage, parent_id)
        ids[p["title"]] = r["id"]
        print(f"{what:8} {p['title']}  (id {r['id']})", flush=True)
        if not p["parent"] and not a.no_attachments:
            for i, att in enumerate(m["attachments"], 1):
                res = api.attach(r["id"], att["filename"], assets / att["asset"])
                if res != "unchanged" or i % 20 == 0:
                    print(f"   attachment {i}/{len(m['attachments'])} {att['filename']}: {res}", flush=True)
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
