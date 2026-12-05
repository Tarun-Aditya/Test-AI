# Autopilot: publishing package

The product documentation, ready for Jira and Confluence, in three self-contained parts. Everything is generated from the repository's `docs/`
(see `tools/confluence_package/build.py`), so it matches the product; nothing needs a network connection to read.

```
confluence-package/
  site/                 A self-contained HTML tree: open site/index.html (the parent page); child pages in site/pages/, media in site/assets/
  confluence/           The same pages in Confluence storage format + manifest.json + publish_to_confluence.py
  jira/                 Epics and stories (CSV and JSON), a Jira release note, publish_to_jira.py
```

## 1. Read it now (no Confluence needed)

Open `site/index.html` in any browser, or copy `site/` to any web server or file share. It has a page tree, a table of contents per page, working
links, diagrams, screenshots and **embedded videos** (the end-to-end demo has captions). There are no external scripts, fonts or images.

## 2. Publish to Confluence when you have a connection

The tree is: the parent page *Autopilot: AI test automation* and its child pages (three variants, reference, architecture, deployment, integrations,
feature tour, development, troubleshooting, what's new), some with grandchildren. Every image and video is attached once, to the parent page, and
the child pages refer to those attachments.

```bash
cd confluence
export CONFLUENCE_URL=https://yourcompany.atlassian.net/wiki          # Server / Data Center: https://confluence.yourcompany.com
export CONFLUENCE_USER=you@example.com CONFLUENCE_TOKEN=<API token>   # Server / Data Center: CONFLUENCE_PAT=<personal access token>
python publish_to_confluence.py --space DOCS --dry-run                # shows the tree and the attachments
python publish_to_confluence.py --space DOCS                          # creates the pages, or updates them if they exist (matched by title)
```

Options: `--parent-id <page id>` puts the whole tree under an existing page; `--no-attachments` skips the media.
Without a script: in Confluence, create a page, **Insert → Markup** (or the storage-format editor in the page's `...` menu where your version has
it), paste a file from `confluence/pages/`, and attach the files that page lists in `manifest.json`. Videos use the *multimedia* macro, code uses the
*code* macro, links between pages use page links, and each page starts with a *table of contents* macro.

## 3. Jira

`jira/issues.csv` has epics (one per feature area) and stories (one per capability, with acceptance criteria): import it with Jira's CSV importer,
or run `python publish_to_jira.py --project ABC --dry-run` and then without `--dry-run` (see `jira/README.md`). `release-notes.wiki.txt` is a release
note in Jira markup.

## Updating it

When the documentation changes: `python tools/confluence_package/build.py`, then publish again; existing pages are updated in place.
The three variants are described in `docs/overview.md`: (1) the web app (hub), (2) the Chrome extension, (3) scripts, CLI and CI.
