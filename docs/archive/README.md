# Archive: the Workbench UI revamp (unfinished)

`ui-revamp-workbench.patch` is the single commit of the branch `claude/ui-revamp-workbench` (18 Nov 2026, commit `10e27ba`), kept here so the
idea is not lost. It restyles the web app in a "Workbench" look: IBM Plex fonts, quiet greys with one blue accent, a dark rail for navigation, new
colour tokens and a redesigned run page. It touches `web/src/App.jsx`, `web/src/components/RunDrawer.jsx`, `web/src/icons.jsx` and `web/src/styles.css`.

**Status:** unfinished. The commit says so itself: it is *not buildable* (the Inbox view was never written), and it was made before the
Automation page, the confirmation dialog, the visual-check panel and the other additions, so it conflicts with the current UI in all three of the
files above.

To look at it: `git checkout -b workbench <commit before the work>` and `git apply docs/archive/ui-revamp-workbench.patch` on the version of the
app it was written against (`59e4f37`), or port its tokens (`styles.css`, the `:root` blocks) onto the current UI.
