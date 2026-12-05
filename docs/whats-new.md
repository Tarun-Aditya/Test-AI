# What's new

The latest additions, newest areas first. Each links to the guide that explains it.

## Automation on the hub ([Automation](automation.md))

* **Schedules**: run a saved script on a cron schedule (`30 2 * * *`, `*/15 9-17 * * mon-fri`, `@daily`). The hub's clock and time zone are shown; each schedule remembers its last ten launches.
* **CI hook URLs**: a private URL per script; a pipeline calls it after a deploy. The secret is shown once.
* **Alerts**: Slack, Microsoft Teams, any webhook, or email, when a run fails, after every run, or when a failing test passes again. Try a channel before saving it.
* **Flaky-test detection**: tests ranked by how unstable their recent results are; a test that broke and stayed broken is failing, not flaky.
* **Baselines**: the pictures visual checks compare with, viewable in the app; a failed check shows the baseline, the picture and the difference, with **Accept the new look**.

## More kinds of steps

* **API calls** with checks on status, text and JSON, and values saved for later steps.
* **Network mocks and blocks** for the page's fetch / XHR calls.
* **Accessibility scan** at a chosen impact level.
* **Visual comparison** against baseline screenshots with a tolerance.
* **One-time passwords** (`${totp:seed}`) and **codes from an inbox** (`${code:inbox}`).

All of them work from English, in the editor (with guided fields), through the API, and in the generated Playwright and Selenium scripts.

## The Chrome extension as a mode of the server ([Chrome extension](chrome-extension.md))

* The extension runs the **server's own engine** in your tab through a DevTools relay; runs appear on the hub with live view, video, report, stats and replay.
* **Recorder** that captures everything: hover that reveals something, drag and drop, uploads, sliders, rich-text editors, keys and shortcuts, scrolling, native dialogs, frames of any origin, in the order they happened.
* **Check replay**, step-by-step runs, pick-the-right-element fixes, editing and parameterising a recording, setup card with sign-in, allowed sites, accessibility and dark theme.

## Scripts that run on their own

* Scripts from runs **and replays** run standalone on both engines, including custom dropdowns, shadow roots, iframes in shadow roots, optional steps, and elements whose id is new on every page load.
* Replay refreshes a script's locators when a stored one matched only loosely.

## Web app

* **Automation** page, **Getting started** checklist, a styled confirmation dialog, keyboard-operable tabs, summaries and status dots, guided fields for API / mock / visual / accessibility steps.

## Platforms

* CI on Windows, macOS and Linux covers the hub, agents, the browser matrix, the extension in real Chromium, the new steps and the web app.
