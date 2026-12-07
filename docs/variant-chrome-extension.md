# Variant 2: the Chrome extension

The extension puts Autopilot in a side panel next to the page you are testing. It is **another mode of the server**: the page is driven by the
hub's own engine through Chrome's debugging protocol, so a test runs exactly as it would on the hub, with the same locators, healing, scripts,
reports and videos. Every run it starts appears on the hub as a normal run.

## What you can do

| | |
|---|---|
| **Run a scenario** | Paste a scenario (English, a paragraph) and run it on the tab you have open; it follows new tabs, and works through iframes and shadow roots |
| **Record a flow** | Click through the page; every click, entry, choice, hover, drag, upload, dialog, scroll and key becomes a step in the same format. Pause, undo, add a check |
| **Check replay** | Replays a recording now, on the tab, and marks every step that does not reproduce |
| **Fix a step** | Pick the right element on the page when a step fails |
| **Edit a recording** | Change values, reorder, turn a typed value into a data variable, add checks, remove steps |
| **Run step by step** | Pause before each step, **Next step**, **Stop** |
| **From the hub** | Replay a saved script or a past run on this tab; **Save as a script** to the library |

## How it fits together

```mermaid
flowchart LR
  P["Page you are testing<br/>(your Chrome tab)"] <-->|"chrome.debugger"| X["Extension<br/>(thin bridge + recorder)"]
  X <-->|"WebSocket"| H["Hub"]
  H --> E["The same engine as a server run<br/>(Playwright over a CDP relay)"]
  E --> O["Run on the hub:<br/>live view · video · report · scripts · stats"]
```

The extension holds no test logic of its own. It forwards DevTools commands to the hub and shows the hub's events in the panel; the hub
presents your tab to Playwright as a browser it can attach to.

## Setup

1. Run a hub (`./start.sh`).
2. In Chrome 126+ (or Edge and other Chromium browsers): `chrome://extensions` → Developer mode → **Load unpacked** → the `extension/` folder.
3. Open the panel (toolbar icon), enter the hub address (and sign in if the hub has accounts).
4. Chrome shows a **"debugging this browser"** bar while a run or recording is active. That is how real clicks and typing reach the page; do not
   press Cancel on it (that stops the run).

The panel asks before running on a site you have not allowed (Settings), and before risky steps.

## Screens and video

[![The extension: run, record, check replay](media/videos/extension-panel.gif)](media/videos/extension-panel.mp4)

*[Watch the video (MP4)](media/videos/extension-panel.mp4)*

![The panel after a run](media/screens/extension-run-desktop.png)

![A run that followed a new tab](media/screens/extension-newtab-desktop.png)

![A business paragraph on a sign-up page](media/screens/extension-signup-desktop.png)

![Recording a flow](media/screens/extension-recorder-desktop.png)

Full details, replay strategy and tests: [Chrome extension guide](chrome-extension.md).
