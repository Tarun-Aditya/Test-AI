"""The Jira side of the package: one epic per feature area with a story for each capability (what the product does, written as work that is
done, with acceptance criteria), as JSON for publish_to_jira.py, as a CSV for Jira's own importer, and a release note in Jira wiki markup."""
import csv, json
from pathlib import Path

# (epic name, epic summary, epic description, labels, [(story summary, description, [acceptance criteria])])
EPICS = [
    ("Writing tests", "Write tests in plain English or by recording",
     "Testers describe a test as sentences or a business paragraph, or record it by clicking; Autopilot turns it into steps.",
     ["autopilot", "authoring"], [
        ("English and business paragraphs become steps", "Sentences, step lists and free paragraphs are split into actions, targets and values by built-in rules (AI optional).",
         ["The step kinds in the Reference can be written in English", "A paragraph with a password lifts the password into masked data", "Unparsed sentences are reported by name"]),
        ("Test data, secrets and iterations", "`${name}` placeholders, secret values, and one run per data row with its own browser.",
         ["Secrets are masked in live view, screenshots, video, reports and scripts", "Iterations run in parallel and are grouped as one launch"]),
        ("Editable step breakdown", "Review and edit what was understood before running; guided fields for API, mock, visual and accessibility steps.",
         ["Edits survive until the text changes", "Guided fields write the same JSON the API accepts"]),
        ("Recorder that captures everything", "Click, type, select, hover that reveals something, drag and drop, upload, sliders, rich-text editors, keys, scrolling, dialogs, frames of any origin.",
         ["Events are kept in the order they happened", "Secrets typed while recording become masked data", "Chrome Recorder JSON can be imported"]),
     ]),
    ("Running tests", "Run on Playwright and Selenium, any browser, any machine",
     "One engine layer drives Playwright and Selenium with their native locators on real browsers, locally, on agents or on grids.",
     ["autopilot", "engine"], [
        ("Playwright and Selenium side by side", "Chromium, Chrome, Edge, Firefox, WebKit and Safari, visible or headless; both engines at once.",
         ["A run can use both engines in parallel", "Each engine uses its native locator strategies"]),
        ("Hard pages", "Shadow roots (also closed), nested and cross-origin iframes, virtualised lists, dialogs, drag and drop, custom dropdowns, canvas with AI.",
         ["Nested shadow roots and iframes in shadow roots work on both engines", "Look-alike elements are never guessed silently"]),
        ("Live view, video and screenshots", "Every element is framed in green while the run is live; each step has a screenshot; a video is kept.",
         ["Secrets never appear in the live view or the video", "A failed step gets a screenshot and a red frame"]),
        ("Pause, resume and step through", "Hold a run before each step, let one step through, resume or stop.",
         ["A stopped run keeps its report and video"]),
        ("Machines, agents and grids", "Windows, macOS, Linux and Docker agents connect out to the hub with a token; cloud grids plug in.",
         ["A run can target one machine, any free machine, several, or a pool", "Agents work behind firewalls"]),
     ]),
    ("Replay and self-healing", "Replay scripts fast, repair them when the page changes",
     "Stored native locators are replayed without AI; broken ones are repaired from the step's description; checks never heal.",
     ["autopilot", "replay"], [
        ("Script mode replay", "Replay uses the stored locators, then fallbacks, then re-finds by description, then a visual fallback, then fails clearly.",
         ["Assertions never heal", "A healed step is flagged and the new locators are saved in a new script"]),
        ("Locator refresh", "When a stored semantic locator matched only loosely, it is replaced by a fresh, exact one.", ["Playwright and Selenium agree on the element"]),
        ("Check replay", "Replay a recording at once and mark every step that does not reproduce.", ["Each failing step names its reason"]),
     ]),
    ("Scripts that run on their own", "Generated Playwright and Selenium scripts and exported projects",
     "Every run and replay leaves plain scripts that need neither Autopilot nor AI.", ["autopilot", "scripts"], [
        ("Standalone scripts", "test_playwright.py and test_selenium.py with one runtime file, report, video, screenshots and JUnit XML.",
         ["A script runs when copied to another folder", "Secrets are read from AIAUTO_SECRET_* variables"]),
        ("Exported project", "A zip for CI with run.py, tests, data files, requirements and an env example.", ["It runs with only Playwright or Selenium installed"]),
        ("Robust element lookup in scripts", "Alternates, optional steps, custom dropdowns, shadow roots, and elements whose id is new on every load.",
         ["A Selenium script finds a shadow-root element by its visible text when its id is gone"]),
     ]),
    ("More kinds of steps", "API calls, network mocks, accessibility, visual checks, one-time passwords",
     "Checks beyond clicking and typing, working in English, the editor, the API and the generated scripts.", ["autopilot", "steps"], [
        ("API call steps", "Call an endpoint, check status, text and JSON, and save values for later steps.", ["`${name}` of a saved value works in later steps"]),
        ("Network mocks and blocks", "Answer or block the page's fetch and XHR calls by URL.", ["The newest rule for a URL wins", "Clear removes all rules"]),
        ("Accessibility scan", "Built-in rules (names, labels, alt text, language, title, duplicate ids) at a chosen impact level.", ["The failure lists each issue with its rule and element"]),
        ("Visual comparison", "Compare the page with a baseline picture within a tolerance; accept a change on purpose.",
         ["The first run saves the baseline", "A failure shows baseline, picture and difference"]),
        ("One-time passwords and inbox codes", "`${totp:seed}` and `${code:inbox}` in any value.", ["The code is masked like the secret it comes from"]),
     ]),
    ("Automation on the hub", "Schedules, CI hooks, alerts and flaky-test detection",
     "The hub starts runs by itself, tells people when they fail, and shows which tests cannot be trusted.", ["autopilot", "automation"], [
        ("Scheduled runs", "Cron schedules per saved script with a next-run preview, the hub's time zone and a history of launches.",
         ["A schedule fires once in its minute, even across a restart", "A schedule that cannot start records why"]),
        ("CI hook URLs", "A private URL per script that a pipeline calls after a deploy.", ["The secret is shown once", "Optional data overrides in the call"]),
        ("Alerts", "Slack, Teams, webhook or email when a run fails, passes again, or always; try a channel before saving.", ["A channel that is down never affects a run"]),
        ("Flaky-test detection", "Tests ranked by how unstable their recent results are.", ["A test that broke and stayed broken is failing, not flaky"]),
        ("Baselines page", "View, delete and accept visual baselines.", ["Accepting from a failed run updates the baseline"]),
     ]),
    ("Web app", "The hub's web application",
     "Overview, Test design, Studio, Runs, Library, Saved logins, Automation, Machines and Admin.", ["autopilot", "web-app"], [
        ("Studio", "Describe, break down, run live, edit, keep the script.", ["Engine and machine can be chosen per run"]),
        ("Runs and the run page", "Every run grouped by launch with report, video, scripts, data and replay.", ["Replay on another engine, browser or machine"]),
        ("Library", "Reusable scripts; upload, run, schedule.", ["A script can be uploaded as script.json or a generated test file"]),
        ("Getting started and accessibility", "A first-use checklist; keyboard-operable tabs and dialogs; dark theme; phone layout.", ["No horizontal scrolling at phone width"]),
     ]),
    ("Chrome extension", "Autopilot in a side panel, as another mode of the server",
     "The server's own engine drives the person's tab through a DevTools relay; runs appear on the hub.", ["autopilot", "extension"], [
        ("Run a scenario on the open tab", "Paste a scenario and run it; follows new tabs; frames and shadow roots work.", ["The run appears on the hub with video and report"]),
        ("Record, check, fix and edit", "Record a flow, check the replay, pick the right element for a failed step, edit and parameterise.", ["Pause and undo while recording"]),
        ("Safety and setup", "Allowed sites, risky-step prompts, the debugging-bar note, hub sign-in.", ["The panel asks before running on an unallowed site"]),
     ]),
    ("Teams and security", "Accounts, roles, SSO, projects, secrets",
     "Admin, tester and viewer roles; OpenID Connect SSO; projects keep teams apart; each person's own AI; secrets masked everywhere.",
     ["autopilot", "security"], [
        ("Accounts, roles and SSO", "Sign-in with roles; Okta, Entra ID, Google or Keycloak via OIDC.", ["A viewer cannot change anything"]),
        ("Projects", "Runs, scripts and saved logins per project.", ["Another project's runs are invisible"]),
        ("Secrets handling", "Masked in events, screenshots, video, reports and scripts; kept on the hub's vault or the agent's environment.", ["No secret value appears in a hub file"]),
     ]),
    ("Integrations", "Trackers, code and test-management tools",
     "Design test cases from a story and write results back.", ["autopilot", "integrations"], [
        ("Test design from a story", "Positive, negative and boundary cases from a Jira or Azure DevOps story, or a pasted one, plus its code.", ["Cases link to runs and results"]),
        ("Write-back", "Results to Zephyr Scale, Xray, Azure DevOps and Jira (comment, transition, bugs).", ["Each write-back is logged"]),
        ("GitHub, local Git and Confluence", "Read code and docs for context.", ["Tokens are stored encrypted"]),
     ]),
    ("Deployment and quality", "Run it anywhere; prove it works on every OS",
     "One computer, Docker, a team server, agents; CI on Windows, macOS and Linux.", ["autopilot", "ops"], [
        ("Deployment modes", "start.sh / start.bat, Docker, team server with HTTPS, agents.", ["One command per mode"]),
        ("Cross-platform CI", "Hub, agents, browser matrix, extension, new steps and the web app on Windows, macOS and Linux; real-site scenarios.", ["All three systems green"]),
        ("Data and reporting", "SQLite with reporting views for SQL, spreadsheets and dashboards.", ["Backup is a file copy"]),
     ]),
]


def wiki(epic_or_story, criteria=()):
    out = epic_or_story.strip()
    if criteria:
        out += "\n\nh3. Acceptance criteria\n" + "\n".join(f"* {c}" for c in criteria)
    return out


def issues():
    out = []
    for name, summary, desc, labels, stories in EPICS:
        out.append({"type": "Epic", "epic_name": name, "summary": summary, "description": wiki(desc), "labels": labels})
        for s, d, ac in stories:
            out.append({"type": "Story", "epic": name, "summary": s, "description": wiki(d, ac), "labels": labels})
    return out


RELEASE_NOTE = """h2. Autopilot: what's new

h3. Automation on the hub
* Schedules (cron), CI hook URLs, alerts (Slack, Teams, webhook, email) and flaky-test detection
* Baselines page and a visual difference with "Accept the new look"

h3. More kinds of steps
* API calls, network mocks and blocks, accessibility scan, visual comparison, one-time passwords and inbox codes

h3. Chrome extension
* Runs the server's own engine in your tab; recorder that captures everything; check replay

h3. Scripts
* Standalone scripts for runs and replays, robust to generated ids, shadow roots and iframes

h3. Web app
* Automation page, Getting started checklist, guided step fields, keyboard-operable tabs and dialogs
"""


def write(outdir: Path, pages):
    outdir = Path(outdir)
    data = issues()
    (outdir / "issues.json").write_text(json.dumps({"issues": data}, indent=2, ensure_ascii=False), encoding="utf-8")
    with open(outdir / "issues.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Issue Type", "Summary", "Description", "Labels", "Epic Name", "Epic Link"])
        for i in data:
            w.writerow([i["type"], i["summary"], i["description"], " ".join(i["labels"]), i.get("epic_name", ""), i.get("epic", "")])
    (outdir / "release-notes.wiki.txt").write_text(RELEASE_NOTE, encoding="utf-8")
    n_epics = sum(1 for i in data if i["type"] == "Epic")
    (outdir / "README.md").write_text(f"""# Jira package

* `issues.csv`: {n_epics} epics and {len(data) - n_epics} stories for Jira's own importer (System settings → External system import → CSV). Map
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
""", encoding="utf-8")
