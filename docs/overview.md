# Autopilot: overview

Autopilot is AI-assisted browser test automation. You describe a test in plain English (or record it), it runs the test with **Playwright or
Selenium** on real browsers, and every run leaves a **report, a video, screenshots and plain scripts** that run on their own, with no AI and no
Autopilot. AI is optional: built-in rules and heuristics do the work, and an AI (your Claude, Copilot or Cursor subscription, an API key, or any
model through LiteLLM) only helps with free-form wording, look-alike elements and canvas.

```mermaid
flowchart LR
  E["Plain English<br/>or a recording"] --> R["First run<br/>finds each element on the live page"]
  R --> S["Generated scripts<br/>Playwright + Selenium, native locators"]
  S --> P["Replays<br/>fast, no AI, self-healing"]
  P --> C["CI, schedules, hooks<br/>alerts, flaky detection"]
  R --> O["Report · video · screenshots"]
```

## Three ways to use it

All three use the **same engine**, so a test behaves the same way in each. They differ in where you work.

| | 1. Web app (hub) | 2. Chrome extension | 3. Scripts, CLI and CI |
|---|---|---|---|
| You work in | A browser tab on the hub (Studio, Runs, Library, Automation) | A side panel next to the page you are testing | A terminal, an editor and your CI |
| Best for | Writing and managing tests, teams, history, machines, scheduling | Trying a test on the page you have open; recording a flow by clicking | Running without a hub or AI: exported projects, pipelines |
| Needs | A hub (one command, or Docker) | A hub, and the extension in Chrome 126+ | Python and Playwright or Selenium only (for exported scripts) |
| Runs the test | On the hub or on any connected machine | In **your own tab**, driven by the hub's engine | Wherever you run it |
| Output | Run page: steps, screenshots, video, report, scripts, stats | The same run, shown in the panel and on the hub | Report, video, JUnit XML, screenshots from the script itself |
| Details | [Web app](variant-web-app.md) | [Chrome extension](variant-chrome-extension.md) | [Scripts, CLI and CI](variant-scripts-ci.md) |

The extension is another **mode of the server**, not a lite copy: it forwards Chrome's debugging protocol to the hub, and the hub runs the same
engine against your tab. Runs it starts are normal runs on the hub, with live view, video, report, stats and replay.

## What you can do with it

| Area | Capabilities |
|---|---|
| **Write tests** | English sentences or business paragraphs; `${placeholders}` with test data, iterations (one run per data row, each with its own browser); editable step breakdown; recording by clicking (extension); import of Chrome Recorder files |
| **Run them** | Playwright and Selenium, side by side; Chromium, Chrome, Edge, Firefox, WebKit, Safari; visible or headless; locally, on agents (Windows, macOS, Linux, Docker) or on browser grids (BrowserStack, Sauce Labs, LambdaTest, Selenium Grid) |
| **Hard pages** | Shadow roots (also closed), nested and cross-origin iframes, lazy and virtualised lists, dialogs, drag and drop, file uploads, custom-styled dropdowns, canvas (with AI), look-alike buttons (never guessed silently) |
| **Keep them working** | Replay with stored native locators; self-healing from the step's description; checks never heal; **Check replay** marks every step that does not reproduce |
| **Take them away** | Playwright and Selenium scripts per run; an exported project for CI; JUnit XML; reports with video |
| **More kinds of steps** | API calls, network mocks and blocks, accessibility scan, visual comparison with baselines, one-time passwords and codes from an inbox |
| **Automate** | Schedules (cron), CI hook URLs, Slack / Teams / webhook / email alerts, flaky-test detection |
| **Teams** | Accounts, roles, SSO (OIDC), projects, each person's own AI; secrets masked everywhere |
| **Connect** | Jira, Azure DevOps, Confluence, GitHub, local Git, Zephyr Scale, Xray: design test cases from a story and write results back |
| **Data** | Everything in SQLite with reporting views for SQL, spreadsheets and dashboards |

## Modes at a glance

| Choice | Options |
|---|---|
| **Where the hub runs** | One computer (`start.sh` / `start.bat`), Docker, a team server (HTTPS, accounts, SSO) |
| **Where tests run** | The hub itself; agents on other machines; a browser grid; your own Chrome tab (extension) |
| **How steps are made** | AI (Claude and others) or the built-in rule parser; or edited by hand; or recorded; or replayed from a script |
| **Engine** | Playwright, Selenium, or both at once |
| **Replay mode** | Script mode: stored native locators, no AI parsing, self-heal on a broken locator |
| **Accounts** | Single user (no sign-in) or accounts with roles (admin, tester, viewer) and SSO |

## Where to go next

* New here: [Getting started](getting-started.md), then the page for the variant you will use.
* How it works inside: [Architecture](architecture.md) and the [diagrams](diagrams.md).
* Every option and step kind: [Reference](reference.md).
* Videos and screenshots of every feature: [Feature tour](features.md) and [Videos and screenshots](gallery.md).
