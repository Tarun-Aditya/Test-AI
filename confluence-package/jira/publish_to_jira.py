#!/usr/bin/env python3
"""Create this package's epics and stories in Jira through the REST API (v2, wiki-markup descriptions). Standard library only.

    export JIRA_URL=https://yourcompany.atlassian.net JIRA_USER=you@example.com JIRA_TOKEN=<API token>   # Server / DC: JIRA_PAT=<personal access token>
    python publish_to_jira.py --project ABC --dry-run
    python publish_to_jira.py --project ABC                                  # company-managed: stories linked with the Epic Link field
    python publish_to_jira.py --project ABC --use-parent                     # team-managed: stories are children of their epic
    python publish_to_jira.py --project ABC --epic-link-field customfield_10014 --epic-name-field customfield_10011

The created keys are written to created.json. Running it twice creates the issues twice: check with --dry-run, and use Jira's CSV importer
(issues.csv) if you prefer to review first.
"""
import argparse, base64, json, os, sys, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent


def call(base, auth, method, path, body=None):
    req = urllib.request.Request(base.rstrip("/") + path, data=json.dumps(body).encode() if body is not None else None, method=method,
                                 headers={"Authorization": auth, "Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path} -> {e.code}: {e.read().decode('utf-8', 'replace')[:300]}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True, help="project key, e.g. ABC")
    ap.add_argument("--url", default=os.getenv("JIRA_URL"))
    ap.add_argument("--issues", default=str(HERE / "issues.json"))
    ap.add_argument("--use-parent", action="store_true", help="team-managed project: a story's parent is its epic")
    ap.add_argument("--epic-link-field", default="customfield_10014", help="company-managed: the Epic Link field id")
    ap.add_argument("--epic-name-field", default="", help="company-managed projects need the Epic Name field id (customfield_10011 on most sites)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    issues = json.loads(Path(a.issues).read_text(encoding="utf-8"))["issues"]
    if a.dry_run:
        for i in issues:
            print(("EPIC  " if i["type"] == "Epic" else "  story ") + i["summary"])
        print(f"{len(issues)} issues would be created in {a.project}")
        return 0
    pat, user, token = os.getenv("JIRA_PAT"), os.getenv("JIRA_USER"), os.getenv("JIRA_TOKEN")
    if not a.url or not (pat or (user and token)):
        sys.exit("set JIRA_URL and JIRA_USER + JIRA_TOKEN (Cloud) or JIRA_PAT (Server / Data Center)")
    auth = f"Bearer {pat}" if pat else "Basic " + base64.b64encode(f"{user}:{token}".encode()).decode()
    epics, created = {}, []
    for i in issues:
        f = {"project": {"key": a.project}, "issuetype": {"name": i["type"]}, "summary": i["summary"], "description": i["description"], "labels": i["labels"]}
        if i["type"] == "Epic" and a.epic_name_field:
            f[a.epic_name_field] = i["epic_name"]
        if i["type"] == "Story":
            if a.use_parent:
                f["parent"] = {"key": epics[i["epic"]]}
            else:
                f[a.epic_link_field] = epics[i["epic"]]
        r = call(a.url, auth, "POST", "/rest/api/2/issue", {"fields": f})
        if i["type"] == "Epic":
            epics[i["epic_name"]] = r["key"]
        created.append({"key": r["key"], "type": i["type"], "summary": i["summary"]})
        print(r["key"], i["summary"], flush=True)
    Path("created.json").write_text(json.dumps(created, indent=2), encoding="utf-8")
    print(f"{len(created)} issues created; keys in created.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
