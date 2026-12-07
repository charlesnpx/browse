---
name: browse
description: Use this skill only when the user explicitly asks for browser verification, screenshots, or directly invokes the skill. It drives localhost or dev pages in a real browser through daemon-backed inspect/action loops.
---

# Browse

Use this skill only for explicit browser verification.

Run every `browse` command with your shell command tool. When this skill is in use, do not use a built-in browser tool or browser subagent: the user wants the `browse` CLI and its visible Chrome window. If the `browse` executable is not on `PATH`, stop and tell the user it is missing instead of falling back to another browser.

## Workflow

1. Identify the exact URL to open, usually a localhost or staging page.
2. Ensure the browser+daemon supervisor is running. `browse chrome` is both the visible browser and the daemon — there is no separate `browse session start`. Check status first; only start if missing:
   ```bash
   browse session status || BROWSE_CHROME_CHANNEL=chrome browse chrome --background
   ```
   `BROWSE_CHROME_CHANNEL=chrome` is required on macOS — Playwright's bundled Chromium is unsigned and AMFI kills it on launch. If Google Chrome is not installed and the user set up browse with `browse install --bundled-chromium`, start it with `browse chrome --background` instead. `--background` detaches the supervisor and returns once the daemon socket is responsive (or fails fast with a log path).

   If the app needs auth, instruct the user to sign in inside the visible Chrome window after the supervisor starts.
3. Run `browse url` to see which page is selected. A running session may still show a page from an earlier task. If it is not the requested page, run `browse open "<url>"`, and confirm the destination after any sign-in. Then run `browse inspect` and choose `target_id`s from its semantic JSON output.
4. Prefer short loops: inspect → action → inspect.
5. Use primitives for clear single-step actions:
   - `browse click <target_id>`
   - `browse type <target_id> "..."`
   - `browse press Enter`
   - `browse wait --target <target_id>`
6. Use composites for hostile widgets:
   - `browse choose <target_id> "Completed"`
   - `browse pick-date <target_id> 2026-04-30`
   - `browse submit`
7. Use `--if-version` when acting on a previously observed state.
8. Capture the verified state with `browse screenshot --output /tmp/page.png` before claiming visual success. Do not use `browse snapshot` for this: when a base URL is configured it navigates there first and discards the state you just set up.
9. Inspect the JSON response and open any written screenshot file to look at it before reporting results.

## Notes

- `browse chrome` (with `BROWSE_CHROME_CHANNEL=chrome`) launches the user's installed Google Chrome.app under Playwright control with a dedicated profile at `~/.browse/chrome-profile`. The same process serves the daemon socket — no separate `session start`.
- The user's daily Chrome and `browse`'s Chrome use different `--user-data-dir` so they don't interfere.
- To shut down: `browse session stop` (graceful) or `browse chrome --cleanup` (force-kill any browse-profile Chrome processes).
- If a composite fails, inspect its trace and drop down to primitives at the failed step.
- If the configured base URL is missing or outdated, instruct the user to run `browse config`.
- A response with `"ok": false` makes the CLI exit with code 1.
- `browse select-page <page_id>` stays selected for later commands until that tab closes.

## Network routes

Use `browse route` to test error and loading states without changing server code:

```bash
browse route add "**/reports/*/scorecard" --status 500 --body '{"error":"boom"}'
browse route add "**/api/slow" --abort --abort-code timedout --times 1
browse route list
browse route clear
```

- Defaults: `--status 500`, empty `--body`, `--content-type application/json`. `--abort` ignores those.
- The glob matches the full URL including the query string. Add `*` at the end if the request has a query string.
- Only requests made after `route add` are affected. Reload or repeat the action, then confirm `hits` is above 0 in `browse route list`. Each hit also appears in `browse console` with type `route`.
- Run `browse route clear` when done. Routes last until cleared or the daemon stops.

## Native MUI Select fallback

If `browse choose` returns `ok: false` on a button-style MUI v4 `<Select>`, the menu is usually still open. Fall back to keyboard navigation: `browse press ArrowDown` then `browse press Enter`. This works even when the role/name match is ambiguous in the open menu.

## Slow daemon responses

If a CLI call errors with "did not respond within Ns", the daemon may still be running the action. Raise `BROWSE_TIMEOUT=<seconds>` in the environment before retrying — the default is 60s.

## Year-only and month-only date pickers

`browse pick-date` is for day-grid pickers. On a year-only / month-only picker it returns `ok: false` with `failed_at: "open-picker"` and `view: "year"|"month"` — do not retry. Use `browse click` on the year/month cell directly, or `browse type` if the trigger accepts free-form text. `pick-date` also runs a post-action `verify` step that reads the value back and compares to the requested ISO date; treat outer `ok: false` as authoritative.

## Sign-in persistence

Auth survives `browse chrome` restarts only if the dev app uses persistent cookies / localStorage. Run `browse chrome --status` to print profile-dir diagnostics (cookies file size/mtime, Chrome PIDs using the profile).
