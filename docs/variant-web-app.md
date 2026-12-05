# Variant 1: the web app (hub)

The hub is a small server with a web app. It parses tests, runs them (itself or on agents), keeps every result in SQLite, and serves the pages
below. Start it with `./start.sh` (macOS, Linux) or `start.bat` (Windows), or `docker compose up`; open **http://localhost:8000**.
First sign-in: with `--demo` data, `admin` / `autopilot-demo`; otherwise the hub prints a one-time setup code to create the admin account.

![Overview](media/screens/overview.png)

## The pages

| Page | What it is for |
|---|---|
| **Overview** | Pass rate, runs in the last 24 hours, what needs attention, flaky tests, what is running now, how each story is covered. A **Getting started** checklist for new users |
| **Test design** | A story (from Jira / Azure DevOps, or pasted) and its code become positive, negative and boundary test cases, linked to runs and written back to trackers and test tools |
| **Studio** | Describe a test, watch it run live with every element highlighted, edit the steps, keep the script |
| **Runs** | Every run, grouped by launch, with its report, video, screenshots, scripts and replay |
| **Library** | Reusable scripts with native locators; run on any engine or machine; **Schedule** a script |
| **Saved logins** | Cookies and local storage a run can start with (SSO, MFA) |
| **Automation** | Schedules, CI hooks, alerts, flaky tests, visual baselines |
| **Machines** | The hub, agents and browser grids that run tests |
| **Admin** | AI providers, integrations, sign-in and SSO, users, projects |

## Studio

![Studio](media/screens/studio-live.png)

1. **Describe the test** in English, or switch to **From library** to run a saved script.
2. **Break down into steps** to see (and edit) what Autopilot understood. Steps that are more than "a thing and a value" (API call, network
   rule, visual check, accessibility scan) have their own fields.
3. **Test data**: values as a table, JSON, or **iterations** (a grid: one run per row, each with its own browser and values). Mark values as secret.
4. **Settings and Sign-in**: browser, timeout, video, live view, highlight, self-heal, AI; start from a saved login.
5. Choose the **engine** (Playwright, Selenium or both) and the **machine** (this hub, any free machine, several), then **Run test**.

While it runs you see the browser live, each element framed in green (dashed when found, solid when done), and a screenshot per step.

## A run's page

Steps with their screenshots (and, for a visual check, the baseline, the picture and the difference with **Accept the new look**), the video,
scripts and files, the HTML report, data and settings. From here you can **Replay** the script on any engine, browser or machine, or **save it to
the Library**.

![A run](media/screens/run-overview.png)

## Automation

![Automation](media/screens/automation-schedules.png)

Schedules, CI hook URLs, alert channels, flaky-test list and baselines: see [Automation](automation.md).

## Teams

Accounts with roles (admin: everything; tester: write; viewer: read), SSO with OpenID Connect, projects that keep each team's runs, scripts and
logins apart, and each person's own AI. See [User guide](user-guide.md) and [Architecture](architecture.md).

## Videos

![Studio run](media/videos/studio-run.gif)

*[Watch: writing a test and watching it run](media/videos/studio-run.mp4)*
