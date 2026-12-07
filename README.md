# browse

`browse` is a Playwright-backed CLI for real-browser UI verification. `browse chrome` starts one process that opens a visible Chrome window with a dedicated profile and serves a daemon socket. The CLI sends short JSON commands to that daemon so an agent can inspect and act on the page in small steps.

- Python 3.11+, Playwright as the automation library
- Chrome is controlled over a pipe, not a debugging port, so only `browse` can drive it
- a dedicated profile at `~/.browse/chrome-profile` keeps sign-in between restarts
- JSON output from every daemon-backed command
- explicit-use Claude/Codex/Antigravity skills

## Install

```bash
pipx install git+https://github.com/charlesnpx/browse.git
```

or from a local checkout:

```bash
pipx install ~/WebstormProjects/browse
```

Then run:

```bash
browse --version
browse init
```

`browse init`:
- verifies Playwright importability
- installs Playwright's Chromium (idempotent)
- installs bundled Claude/Codex/Antigravity skills
- runs first-time interactive config if needed

On recent macOS, Playwright's bundled Chromium is unsigned and can be killed at launch. Set `BROWSE_CHROME_CHANNEL=chrome` to use your installed Google Chrome instead. When Playwright is upgraded (for example after `mise-en-place upgrade browse`), run `browse install` again so the matching browser build is present.

## Recommended workflow

1. Start the browser and daemon in the background:

```bash
browse session status || BROWSE_CHROME_CHANNEL=chrome browse chrome --background
```

   `--background` returns when the daemon answers, or fails with the path of the supervisor log. Do not start a second copy: one profile can only be open once.

2. Sign in in the visible window if your app requires authentication.

3. Drive the page in short observe/act loops:

```bash
browse inspect
browse click <target_id>
browse inspect
browse choose <target_id> "Completed"
browse pick-date <target_id> 2026-04-30
browse submit
browse screenshot --output /tmp/final.png
```

4. Stop with `browse session stop`. This closes Chrome and the supervisor.

## Commands

### Bootstrap

```bash
browse init
browse install
browse config
browse chrome --background
browse chrome --status
browse chrome --cleanup
browse session status
browse session stop
```

- `browse chrome` without `--background` runs the supervisor in the foreground until you close the window or press Ctrl+C. The supervisor also exits when you close Chrome.
- `browse --version` prints the installed version, for example `browse 0.4.2`.
- `browse chrome --status` prints profile diagnostics: cookie file size and time, and the Chrome processes using the profile.
- `browse chrome --cleanup` stops Chrome processes that were started with this exact profile, and their helper processes. It does not touch other Chrome or Playwright browsers.

Saved config lives at `~/.browse/config.json` and stores:
- `base_url`
- `chrome_port`
- `chrome_profile_dir`

### Inspect and act

```bash
browse inspect
browse pages
browse select-page page-2
browse click <target_id>
browse type <target_id> "hello"
browse press Enter
browse wait --target <target_id>
browse wait --url-contains /review
browse wait --milliseconds 500
browse choose <target_id> "Application X"
browse pick-date <target_id> 2026-04-30
browse submit
browse console --limit 25
browse url
browse back
browse screenshot --output /tmp/page.png
```

`browse select-page` stays in effect for later commands until you select another tab or that tab closes. `browse console --limit` must be at least 1.

### Network routes

`browse route` makes matching requests fail or return a fixed response in the attached browser. Routes apply to every tab in the context, stay active across reloads, and last until you clear them or the daemon stops. Each match is added to `browse console` with type `route`.

```bash
browse route add "**/reports/*/scorecard" --status 500 --body '{"error":"boom"}'
browse route add "**/api/slow" --abort --abort-code timedout --times 1
browse route list
browse route clear <route_id>
browse route clear
```

- Without `--abort`, a match gets `--status` (default `500`), `--body` (default empty) and `--content-type` (default `application/json`).
- `--abort` fails the request with `--abort-code` (default `failed`) and ignores status, body and content type.
- `--times N` removes the route after N matches. N must be at least 1.
- The glob matches the full URL, including the query string. `**/scorecard` does not match `/scorecard?x=1`; use `**/scorecard*` for that.
- The route only affects requests made after it is added. Reload or repeat the action, then check that `hits` is above 0 in `browse route list`.

### Convenience wrappers

These now run through the same daemon/session model:

```bash
browse open
browse open http://localhost:3000/app/investment-management/amots/87
browse snapshot --output /tmp/page.png
browse snapshot http://localhost:3000/app/investment-management/amots/87 --output /tmp/page.png
```

## Output contract

Daemon-backed commands return JSON with fields like:
- `ok`
- `command`
- `page_id`
- `state_version`
- command-specific payload

When a response has `"ok": false`, the CLI exits with code 1, so `browse click t1 && browse inspect` stops at the failure.

`browse inspect` returns grouped actionable nodes, each with a `target_id` plus semantic metadata such as role, accessible name, and state.

When overlays share a z-index (for example a MUI popover over a MUI dialog, both at 1300), the later one in the DOM is treated as the active scope.

Mutating commands accept `--if-version <n>` to guard against stale UI state:

```bash
browse inspect
browse click target-123 --if-version 4
```

If the human changes the page in the meantime, the daemon returns a structured stale-state error instead of acting on an old assumption.

## Complex widget support

`browse` includes a small composite layer for hostile UI widgets:
- `choose` for combobox/autocomplete flows
- `pick-date` for day-grid date pickers. It searches for the day and the OK button inside the open picker only, then reads the field back and compares the parsed date with the requested one.
- `submit` for the primary button of the active dialog or page. It prefers an exact name such as `Save` or `OK` over a partial match, and searches the whole page if the active scope has no such button.

Composite failures are transparent: the JSON response includes the executed steps, the failure point, the active scope, and an inspect snapshot so the agent can recover with primitives.

## Skills

Install the bundled skills with:

```bash
browse install-skills
browse install-skills --install --target all --json --install-root /tmp/browse-skill-stage
```

Installed locations:
- Claude: `~/.claude/skills/browse/SKILL.md`
- Codex: `~/.codex/skills/browse/`
- Antigravity (agy): `~/.gemini/config/skills/browse/SKILL.md`

`--install-root` is for delegated installers such as `mise-en-place`; it stages
files under the supplied directory as if it were `$HOME` and reports those
staged absolute paths in JSON.

The skills are explicit-use only. They are for direct browser verification requests, not general coding.

## Troubleshooting

### `browse chrome --background` exits with code 1

Read the supervisor log it prints (`~/.browse/chrome-profile/supervisor.log`).
- "Executable doesn't exist" means Playwright was upgraded without its browser. Run `browse install`.
- A crash at launch on macOS usually means the bundled Chromium was blocked. Use `BROWSE_CHROME_CHANNEL=chrome`.
- If another copy already holds the profile, run `browse session status`, or `browse chrome --cleanup` if it is stuck.

### No session is running

```bash
BROWSE_CHROME_CHANNEL=chrome browse chrome --background
```

### A command times out

The daemon may still be running the action. Set `BROWSE_TIMEOUT=120` or higher. A timeout does not restart the daemon or close Chrome.

### New command not found after an upgrade

A supervisor that was started before the upgrade still runs the old code. From 0.4.1, commands detect this and fail with a message that gives both versions. Run `browse session stop`, then start it again with `browse chrome --background`. Use `browse --version` to see the installed version.

### Invalid or missing config

```bash
browse config
```

### Login expired

Re-open the dedicated `browse` browser window and sign in again there:

```bash
BROWSE_CHROME_CHANNEL=chrome browse chrome --background
```
