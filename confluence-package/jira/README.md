# Jira package

* `issues.csv`: 11 epics and 41 stories for Jira's own importer (System settings → External system import → CSV). Map
  *Issue Type*, *Summary*, *Description*, *Labels*, *Epic Name* and *Epic Link*. Descriptions are in Jira wiki markup.
* `issues.json` + `publish_to_jira.py`: creates the same issues through the REST API (`--dry-run` first).
* `release-notes.wiki.txt`: a release note to paste into a Jira description, comment or Confluence.

```bash
export JIRA_URL=https://yourcompany.atlassian.net JIRA_USER=you@example.com JIRA_TOKEN=<api token>   # Jira Server / DC: JIRA_PAT=<personal access token>
python publish_to_jira.py --project ABC --dry-run
python publish_to_jira.py --project ABC
```

Team-managed (next-gen) projects link stories to epics with `--use-parent`; company-managed ones use the *Epic Link* field
(`--epic-link-field customfield_10014`; look the id up under Jira settings → Fields).
