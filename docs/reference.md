# Reference: step types and run options

*Generated from the code (`aiauto/models.py`) by `tools/confluence_package/build.py`: the lists below are always the ones the product has.*

## Step types

Every step is one of these actions. In English, write the sentence; in the editor and the API, set `action`, `target` (the element, in words, or an address) and `value`.

| Action | What it does | Example in English |
|---|---|---|
| `navigate` | – | Open https://example.com/login |
| `click` | – | Click Sign in |
| `double_click` | – | Double-click the row Invoice 42 |
| `right_click` | – | Right-click the file report.pdf |
| `type` | clear + fill | Type "${user.email}" into Email |
| `append` | type without clearing | Append " (copy)" to Name |
| `press` | keyboard key, e.g. Enter | Press Enter |
| `hover` | – | Hover over Products |
| `select` | &lt;select&gt; option (value may be "A/B" for multi-select) | Select "India" from Country |
| `check` | – | Check Remember me |
| `uncheck` | – | Uncheck Newsletter |
| `drag` | target = source element, value = destination element description | Drag the card Todo to the column Done |
| `scroll` | – | Scroll down 600 |
| `wait` | seconds, or until target visible | Wait for 3 seconds · Wait until the spinner disappears |
| `pause` | headed runs: give a human N seconds (e.g. SSO / MFA login) | Pause 90 seconds for SSO login |
| `assert_text` | page / element contains text | Verify the page shows "Welcome" |
| `assert_no_text` | page / element does NOT contain text (stays absent while the page settles) | Verify the page does not show "Error" |
| `assert_visible` | – | Verify the Checkout button is visible |
| `assert_url` | – | Verify the URL contains "/cart" |
| `assert_title` | – | Verify the title contains "Cart" |
| `assert_dialog` | last alert/confirm/prompt text contains value | Verify the alert says "Saved" |
| `dialog` | value accept/dismiss  -&gt; policy for the next dialogs | Accept the next alert |
| `screenshot` | – | Take a screenshot named cart |
| `back` | – | Go back |
| `refresh` | – | Refresh the page |
| `upload` | – | Upload "cv.pdf" to Resume |
| `switch_tab` | value: index (0 = first) or "last" | Switch to the new tab |
| `assert_visual` | the page looks like its baseline screenshot; value: name[:tolerance%] | Verify the page looks the same as home within 0.5% |
| `assert_accessible` | no accessibility issues at or above the level in value (default serious) | Verify the page has no serious accessibility issues |
| `api` | target "GET https://..."; value: JSON {headers, body, expect_status, expect_contains, expect_json, save} | Call GET /api/health expecting status 200 containing "ok" |
| `mock` | target: URL pattern; value: JSON {status, body, block, method, delay, clear} | Mock /api/cart to return 500 · Block requests to analytics · Stop mocking |

## Data in steps

| Syntax | Meaning |
|---|---|
| `${name}` or `{{name}}` | The value called `name` from the test data (dotted paths like `${user.email}`) |
| `${totp:seed}` | The current one-time password for the authenticator secret in `seed` (RFC 6238, 6 digits) |
| `${code:inbox}` | A 4-8 digit code read from the inbox URL in `inbox` (a mail catcher or webhook inbox), waiting up to 30 s |
| Secrets | Mark a value as secret (the `*` in `password* = ...`, a checkbox in the UI, `sensitive` in the API): masked in live view, screenshots, video, reports and scripts; scripts read it from `AIAUTO_SECRET_<NAME>` |
| Iterations | A list of rows: one run per row, each with its own values and optional browser |

## Engines and browsers

| Engine | Browsers | Notes |
|---|---|---|
| Playwright | Chromium, Chrome, Edge, Firefox, WebKit | Native locators: `get_by_role`, `get_by_label`, `get_by_test_id`, and so on |
| Selenium | Chrome, Edge, Firefox, Safari | Native locators: `By.ID`, `By.NAME`, CSS, XPath, link text; shadow roots and iframes entered explicitly |
| Both | Any of the above | Every run once per engine, in parallel |

Visible or headless. Remote browsers: a Selenium Grid / BrowserStack / Sauce Labs / LambdaTest URL, or a Playwright browser server.

## Run options

These are the options of a run (`config` in `POST /api/runs`, the Settings tab in Studio, command-line flags). Defaults are shown.

| Option | Default | What it does |
|---|---|---|
| `engine` | `"playwright"` | playwright / selenium |
| `headless` | `true` |  |
| `browser` | `"chromium"` | chromium / chrome / msedge / firefox / webkit |
| `remote_url` | `–` |  |
| `remote_caps` | `{}` | Selenium capabilities (platformName, bstack:options, ...) |
| `update_baselines` | `false` | visual checks: accept what the page looks like now as the new baseline |
| `baselines_dir` | `–` | where baseline screenshots live (default: next to the artifacts, per test) |
| `start_paused` | `false` | hold before the first step: the person steps through (Next step) or resumes |
| `remote_attach` | `false` | remote_url is the Chrome extension's DevTools relay: drive the person's own tab, don't open a browser |
| `ext_token` | `–` | that relay's session (set by the hub, never by a client) |
| `record_video` | `true` |  |
| `screenshot_each_step` | `true` |  |
| `full_page_screenshots` | `false` |  |
| `timeout_ms` | `10000` |  |
| `viewport_width` | `1366` |  |
| `viewport_height` | `900` |  |
| `use_llm` | `true` | use Claude for parsing / locator disambiguation if a key is available |
| `self_heal` | `true` | when replaying, re-resolve broken locators |
| `dialogs` | `"accept"` | default answer to alert/confirm/prompt: accept / dismiss |
| `slow_mo_ms` | `0` |  |
| `live_view` | `true` |  |
| `highlight` | `true` | green box on the element: dashed when located, solid once the action is done |
| `highlight_ms` | `300` | how long the "located" box is shown before acting (visible in video / live view)                # stream live frames + per-step screenshots to the web UI |
| `live_fps` | `1.5` |  |
| `use_ax_tree` | `true` |  |
| `use_playwright_snapshot` | `true` | Playwright: candidates from page.aria_snapshot + Playwright's locator generator |
| `open_closed_shadow_roots` | `true` | inject a script that creates shadow roots open (closed ones are otherwise invisible) |
| `visual_fallback` | `true` | element not in DOM/accessibility tree (canvas…): ask Claude on a screenshot (needs AI) |
| `on_ambiguous` | `"fail"` | two different elements tie and nothing settles it: "fail" (say which) / "best"              # Selenium on Chrome/Edge: take roles + accessible names from the CDP accessibility tree |
| `profile_dir` | `–` | Chrome user-data-dir to reuse (saved passwords, SSO cookies) |
| `profile_name` | `–` | e.g. "Default", "Profile 1" |
| `session` | `–` | name of a saved session (cookies + localStorage) to load |
| `save_session` | `–` | save the session at the end of the run under this name |
| `session_state` | `–` | injected by the hub / CLI, never persisted |
| `user_agent` | `–` |  |
| `locale` | `–` |  |

## Where each option lives

| You want to | Use |
|---|---|
| Run one test now | Studio, the extension panel, `python -m aiauto run`, or `POST /api/runs` |
| Run a saved script | Library → Run, `POST /api/runs {library}`, a hook URL, a schedule |
| Run on another machine | `agent` in `POST /api/runs`; the machine picker in Studio |
| Run with different data | Iterations in Studio, `iterations` in the API, `--data` on the command line |
| Start logged in | A saved login: `session` / `save_session` in the config |
| Accept a changed visual baseline | `update_baselines` in the config, or **Accept the new look** on the run's page |
