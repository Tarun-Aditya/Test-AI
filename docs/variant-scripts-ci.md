# Variant 3: scripts, command line and CI

You do not need the web app to benefit from Autopilot. Every run produces scripts that run on their own, and the hub has a REST API, hook URLs
and a command line for pipelines.

## The generated scripts

Each run leaves, next to its report:

| File | What it is |
|---|---|
| `test_playwright.py`, `test_selenium.py` | The test as a plain script with each engine's **native locators**, the same steps, highlight boxes, screenshots and report |
| `autopilot_runtime.py` | One standalone file the scripts import (browser setup, report, video, JUnit). No dependency on Autopilot |
| `script.json` | The machine-readable test: steps, locators, fallbacks. What replays use |
| `report.html`, `video.webm`, `summary.json`, `junit.xml` | Results |

Copy `test_playwright.py` and `autopilot_runtime.py` anywhere with Playwright installed and run `python test_playwright.py`; same for Selenium.
Secrets are read from environment variables (`AIAUTO_SECRET_<NAME>`), never stored in the script. Override anything with environment variables:
`BROWSER`, `HEADLESS=1`, `NO_VIDEO=1`, `STEP_TIMEOUT`, `RESULTS_DIR`, `STORAGE_STATE`, `REMOTE_URL`, `BASELINES_DIR`, `UPDATE_BASELINES`.

## Exported project

`GET /api/runs/{id}/export` (or the **Export** button) downloads a zip with `run.py`, `tests/`, the data files, `requirements.txt`, a README and an
`.env.example`: a project that runs in any CI with only Playwright or Selenium installed.

## Command line

```bash
python -m aiauto run -f examples/shop_cart.txt --data examples/shop_data.json --engine selenium   # run English
python -m aiauto replay artifacts/<run>/test_playwright.py --engine selenium --data new.json      # replay a script
python -m aiauto parse -f examples/shop_cart.txt                                                   # show the parsed steps
python -m aiauto server --port 8000                                                                # the hub
python -m aiauto agent --server http://HUB:8000 --token <token> --slots 2                          # a machine that runs tests
```

## From CI

* **Hook URL**: create one for a saved script (Automation → CI hooks, or `POST /api/hooks`). Your pipeline calls `POST /api/hooks/run/<token>`
  after a deploy, with optional `{"data": {...}}`. No sign-in: the secret is the URL.
* **REST API**: `POST /api/runs` starts runs, `GET /api/runs/{id}` tells you the result. See [API](api.md), with a CI example that fails the build.
* **Schedules**: a cron expression per saved script, run by the hub ([Automation](automation.md)).
* **Alerts**: Slack, Teams, webhook or email when a run fails, or when a failing test passes again.

```yaml
# GitHub Actions
- run: |
    id=$(curl -s -X POST "$HUB/api/hooks/run/$HOOK_TOKEN" | python -c "import sys,json;print(json.load(sys.stdin)['run_ids'][0])")
    while :; do s=$(curl -s "$HUB/api/runs/$id" | python -c "import sys,json;print(json.load(sys.stdin)['status'])"); [ "$s" = passed ] && exit 0; [ "$s" = failed ] && exit 1; sleep 5; done
```

## Checks that need nothing but the script

The scripts support every step kind: API calls, network mocks, accessibility scan, visual comparison (baselines in `./baselines`), and one-time
passwords (`${totp:seed}`). A Selenium script finds an element inside a shadow root by its recorded locator, then its alternates, then its
visible text, so ids that change on every page load do not break it.
