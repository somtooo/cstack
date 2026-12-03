---
name: hyprland-app-test
description: Use this skill whenever testing a desktop application on a machine running Hyprland or Omarchy. This includes checking a UI change, reproducing a bug, testing keyboard or mouse behavior, exploring an app, and independently validating that a feature works. Run the application in a private test display instead of asking the user to click through it. Any agent can use it directly or delegate independent tests to subagents. Not for operating the user's existing desktop session.
compatibility: Linux x86_64, Hyprland 0.56.2, Python 3, C/C++ build tools, a GPU render node and cua-driver. Currently supports native Wayland applications.
---

# Test desktop applications on Hyprland

Start the application in a private display, exercise it with real keyboard
and mouse input, and check the result. Each run has its own compositor, HOME,
profile and working directory. Use `scripts/app_test.py` inside this skill
for all test-session control.

## Test yourself or delegate

Any agent can use this skill directly. Your model or reasoning level is not
a prerequisite; do not make checking it a blocker.

**Test directly when:**
- You are implementing a change and checking the next small step.
- The check is short or depends on context you already hold.
- The next action depends on the result of the current one.
- Delegation is unavailable or would cost more coordination than it saves.

Do not delegate merely to avoid checking your own change. Build and test
incrementally rather than leaving all UI validation until the end.

**Use tester subagents when:**
- You need an independent final check, without implementation assumptions.
- Several test scenarios are independent and can run in parallel.
- You want broader exploratory testing or multiple perspectives.

If you are already a tester subagent, run your assigned tests yourself;
do not create another layer of testers.

### Tester model allowlist

Only these models and reasoning levels may be used for tester subagents.
This is a cost guardrail, not a list of suggestions.

| Cost order | Model | Provider | Reasoning | Selection |
|---|---|---|---|---|
| 1 — cheapest | GPT-6 Luna | OpenAI | Extra high (`xhigh`) | Default for routine checks and well-defined scenarios |
| 2 | Haiku 5.5 | Claude Agent | Extra high (`xhigh`); maximum (`max`) for more involved checks | Use when the test warrants it; start with extra high |
| 3 — most expensive | GPT-6.1 Terra | OpenAI | High (`high`) | Reserve for complex testing that needs the stronger model |

Exact model selections:
- `openai/gpt-6-luna#xhigh`
- `claude-agent/haiku#xhigh` or `claude-agent/haiku#max`
- `openai/gpt-6.1-terra#high`

Do not use free models, “Fast” variants, other models, other reasoning levels
or an unspecified harness default. Choose the least expensive allowed option
that fits the test; do not escalate just to launch more testers.

Set the model and reasoning explicitly in the actual delegation call.
Naming them in a prompt does not select them. If the tool separates model
and reasoning, set both fields. If the exact allowed selection cannot be
made, test directly or report the restriction; do not silently substitute.
If quota is exhausted, use another allowed selection only, or report blocked.
Record the selected model and reasoning in the tester's report. These rules
govern newly spawned testers, not the model of the already-running agent.

### Running multiple testers

Parallelize only tests that can run independently. Private displays isolate
windows and input, **not shared files, builds, services or network state**.
Do not assume separate sessions alone prevent races.

Before dispatching, the controller must:
1. Prepare harness dependencies and the intended app build once. Give testers
   the exact executable/argv and build identifier. Keep that artifact unchanged
   until all its testers finish. Use separate worktrees/build directories for
   different builds; never rebuild or replace a binary while testers use it.
2. Select each tester from the allowlist above and respect any stricter
   applicable restrictions. If no allowed selection is available, test directly.
3. Assign one bounded task and expected behavior to each tester. Give fresh
   copies of mutable inputs, a unique session name and a separate report
   directory under `~/.cache/hyprland-app-test/`. Share only read-only inputs
   and immutable build assets.
4. Separate every writable resource: app process, HOME/profile, work directory,
   temporary files, output paths, service ports and backend/database state.
   When services are needed, use private instances and namespaces; allocate
   ports atomically, such as by binding port 0, rather than racing to claim a
   port that merely looked unused. Do not attach the user's bus or services.
5. Check for app-wide single-instance behavior or external integrations that
   could redirect a private launch into another session. If they cannot be
   isolated, report blocked or serialize an otherwise safe test; do not drive
   another agent's app or the user's existing instance.
6. Run shared-state or order-dependent checks sequentially. A test that consumes
   another test's output is not independent. Do not parallelize setup, mutation
   or cleanup of the same resource. Never have two agents control one window.
7. Start a small parallel batch within memory/GPU limits. A resource-starved
   timeout is not automatically an app bug. Only the controller changes the
   shared test plan or prepares a replacement build between batches.
8. Require each tester to run its own `up` through `down`, stop only its own
   session and write only its assigned output. The controller waits for cleanup
   reports before deleting shared read-only fixtures or build artifacts.
9. Review evidence and collect expected versus actual results. Give independent
   testers the behavior to verify, not coordinates or a conclusion to confirm.

Each tester prompt must include:
- This skill's path, the selected model/reasoning and the exact app build/argv.
- Its bounded task, expected result and exclusively owned resources/paths.
- A unique session name, disposable inputs and report destination.
- The rule to use only this helper, never the user's desktop/profile or another
  tester's session. No nested testers, source edits or builds during the check.
- A requirement to report evidence, model/reasoning, blockers and cleanup,
  including running `down` after failed operations.

## Prepare the test

- Define the behavior and expected result before acting.
- Identify the intended executable. If checking a code change, build it with
  the project's normal build process first; do not test a stale binary.
- Learn the application's controls from its UI, help, documentation or source.
  Do not guess its shortcuts or mistake an unbound key for failed input.
- Choose launch arguments that keep it on Wayland with a fresh profile.
  Find the application's own profile flags when needed; changing HOME alone
  does not guarantee every application ignores an existing instance.
- Use synthetic or disposable data. Do not open the user's files or accounts.

The helper accepts a JSON argument array, not a shell command. Launch
placeholders are `{work}`, `{profile}`, `{home}` and `{runtime}`. They expand
only in launch arguments, not in text typed later.

## Example

Replace the executable and arguments with those appropriate for the app:

```bash
python3 -I -B ~/.agents/skills/hyprland-app-test/scripts/app_test.py doctor
python3 -I -B ~/.agents/skills/hyprland-app-test/scripts/app_test.py up check-01 --command '["/absolute/path/to/app","{work}/notes.txt"]'
python3 -I -B ~/.agents/skills/hyprland-app-test/scripts/app_test.py shot check-01 initial
```

`up` prepares harness dependencies as needed and prints the private `runtime`,
disposable `work` directory and persistent `evidence` directory.
Read the screenshot, locate the relevant control, and perform your test.
For example, **after confirming an editable field has focus**:

```bash
python3 -I -B ~/.agents/skills/hyprland-app-test/scripts/app_test.py type check-01 entered --text 'Keyboard check 123 !?'
```

Inspect its returned screenshot to check the actual text. Continue using the
application's own controls, then always stop your session:

```bash
python3 -I -B ~/.agents/skills/hyprland-app-test/scripts/app_test.py down check-01
```

Use a new session name for every run. Names and evidence labels use lowercase
letters, numbers and hyphens, up to 40 characters. Existing evidence is not
overwritten. Run `up --help` for optional launch presets; they are conveniences,
not a restriction on which applications you can test.

## Observe, act, verify

| Command | Purpose |
|---|---|
| `shot NAME LABEL` | Capture the exact app window |
| `click NAME LABEL X Y [--button right]` | Click window-relative coordinates |
| `type NAME LABEL --text TEXT` or `--file PATH` | Type literal ASCII text |
| `key NAME LABEL KEY` | Send a key or chord, such as `enter` or `shift+left` |
| `act NAME LABEL JSON` | Batch known steps; `act --help` lists fields |
| `windows NAME` | List this app's verified windows and their IDs |
| `status NAME` | Check whether the supervised session is active |
| `down NAME` | Stop this session and report cleanup |

- Inspect before choosing coordinates. Coordinates refer to the latest
  screenshot of that exact window, not the display.
- Confirm focus before typing, especially after opening a view or dialog.
- Each input command captures a fresh screenshot and saves its full JSON
  record. `ok: true` confirms delivery/capture, not application behavior.
  Verify the result visually or through an independent file/log check.
- `type` does not append Enter. A newline is real input and may execute a
  command or submit a form. Use `key` for special keys and `type` for literal
  punctuation. Native typing is key-by-key, not a paste; undo grouping may differ.
- Batch only known dependent steps, up to 16 per `act`. Inspect before making
  the next decision. Never blindly replay a partial or unknown batch.
- UI updates are asynchronous. If the image is stale or capture fails after
  delivery, pause and retry only `shot`, with a new label. Do not repeat input
  or fall back to a full-display capture.
- For another app window, use `windows`, then supply its returned ID with
  `--window-id` on the observation or action. A closed main window is not
  silently replaced by a different one.
- If the same step fails twice in the same way, stop and report it. Distinguish
  application behavior, incorrect test assumptions and harness limitations.

## Guardrails and isolation

- Drive test windows only through this helper. Do not substitute desktop
  automation, global Cua tools or direct driver calls: they can target a
  different session. A missing capability is a blocker, not permission to
  switch to the user's desktop.
- Each run uses a private compositor, Wayland socket, input transport, HOME
  and profile. Input called “foreground” is foreground only in that display.
- This prevents accidental session interference; it is **not a filesystem or
  network sandbox**. The app still runs as the user. Keep operations scoped to
  disposable data; preserve app security controls and sandboxing.
- No user credentials, cookies, profiles or D-Bus connection are copied.
  Accessibility trees may be sparse, and bus/portal-dependent features may
  fail. Do not attach the user's bus to bypass that limitation.
- Exact-window ownership and input-safety checks remain enabled. Do not weaken
  them to get a test through. Only the supervised process family is targetable.
- Current qualification is Hyprland 0.56.2 and native Wayland. Other versions
  fail explicitly. X11-only applications are unsupported.
- Native text input supports ASCII only, up to 4096 characters per action,
  using a canonical US keymap. Unicode/IME and independent held-key down/up
  are not supported. Do not claim them from an ASCII test.
- Do not install packages, change desktop settings, update tools or rebuild
  applications unless the task authorizes that work.

## Cleanup and output

Always run `down NAME` for a session that started, including after failures.
It stops owned process groups and checks compositor exit and remaining helpers.
Never kill processes by application name or manually signal a stored PID.
Other testers' sessions are not your leftovers.

`forced: true` means shutdown needed SIGKILL; report it as an unclean shutdown
even if no process remains. Inspect the full cleanup record for app-specific
exit handling rather than assuming every nonzero code means the same thing.

If startup fails before session metadata is written, `down` cannot address it.
Startup automatically attempts cleanup. Inspect `cleanup.json`, `hypr-exit.json`
and the app/driver logs in the retained runtime named in the error.

Reports, screenshots and action records belong under
`~/.cache/hyprland-app-test/`, never inside `~/.agents/skills/`.
`down` preserves run evidence and copies runtime logs into its evidence folder.
The private `/tmp/z-*` directory is retained for diagnosis, not kept running.
When removing output, confirm the session is stopped and remove only its exact
directories, never a wildcard or another tester's run. Delete output when the
user requests it; preserve reusable harness dependencies unless told otherwise.

## Report results

Give the outcome first. Include:
1. What was tested: executable/build, session and relevant conditions; for a
   tester subagent, its selected model and reasoning level too.
2. Each operation as **passed**, **failed** or **blocked**.
3. Steps, expected result, actual result and evidence paths for findings.
4. Whether a finding was reproduced or observed only once. Separate observed
   behavior from a suspected cause.
5. Cleanup outcome, including forced termination or remaining processes.
6. Important coverage gaps. Launching an app alone does not prove its input
   or features work, and correctly reporting a blocker is not a feature pass.

Use a short chat report for a small check. For a broader run, save `report.md`
in its evidence folder and summarize it in chat.

For harness compatibility issues, consult `references/compatibility.md`.
Dependency origins and build details are in `references/provenance.md`.
