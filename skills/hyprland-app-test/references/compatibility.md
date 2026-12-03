# Compatibility record

Qualified locally on 2026-11-16. Fresh agents received only the skill and an
app task, not implementation context, coordinates or debugging hints.

| App | Verified native operations | Result |
|---|---|---|
| Zed | Multiline ASCII/punctuation; selection, edits, undo/redo; Find; command palette; GUI save/readback; clean shutdown | All stated checks passed, twice |
| Chrome | Text, selection/replacement, caret/word editing, undo/redo; tabs, address bar and local-page navigation | Passed; final full run clean, first shutdown required SIGKILL |
| foot | GUI-typed commands/punctuation, cursor/backspace edit, Ctrl+C interruption, subsequent command | Passed, clean shutdown |
| imv | Generated images, zoom/reset, next image, command-bar open/dismiss | Partial; command typing repeats characters and previous-image attempt failed |
| Writer | No usable window; exit 81 in preset runs and custom attempt failed too | Blocked |

**3/5 named app scenarios have a complete passing cold-agent run (60%).**
This is not a percentage of all installed apps or a repeated-run reliability
estimate. imv is not counted as a full success. “100% Zed” means every operation
in this stated regression scenario, not every Zed feature.

Read-only package metadata: Hyprland 0.56.2-4, Chrome 157.0.8103.78-1,
foot 1.28.0-2, imv 5.0.1-2 and LibreOffice Fresh 26.8.1-2.
Zed used `/home/som2/devcave/zed/target/debug/zed`; no version claim.
The final cold run built nothing and confirmed unchanged binary inode, size
and mtime before and after.

## Main-agent development checks

- Zed opens privately. The first stock-build keyboard attempt failed because
  GPUI rebound to the plugin's synthetic seats.
- The vendored plugin now has `advertise_background_seat = false`. A fresh
  session accepts Ctrl+N and opens an editor without modifying or
  rebuilding Zed. Native ASCII text and punctuation were verified visually.
- Chrome initially failed ownership discovery because its sandbox restricts
  `/proc/environ`. Ownership now uses the supervisor-reserved app process,
  process group or verified ancestry, not readable process memory.
- Chrome's fresh private profile and local page visibly accept letters,
  digits, spaces and punctuation. Its sandbox was not disabled.
- foot visibly accepts GUI-typed commands and punctuation. One initial
  command failed Bash history expansion because it used double quotes around
  `!?`; a single-quoted command produced the expected marker. That was a shell
  quoting mistake, not a keyboard failure.
- foot's controlled teardown can report 230 after its child receives HUP.
  Only the observed log-confirmed case after an intentional stop is normalized;
  pre-existing failures or forced shutdown remain errors.

## Fresh-agent evaluation

The initial evaluation used ten new/old-skill runs, followed by fresh final
Zed/Chrome verification. Generated reports, screenshots, grades, reviews and
test-session data were deleted at the user's request. This document retains
the findings, not links to removed evidence.

The initial new-skill total is 21/27 passing assertions. This is not an
app-compatibility percentage: imv passes a permissive bounded-failure
assertion despite command typing being broken. The app table above uses
actual operation success instead.

The original skill cannot launch non-Zed apps. Those app operations were
blocked, not passes. Its Zed baseline ran its documented `up`, which rebuilt
Zed despite a no-build instruction and rewrote the binary during the first
generalized test. That baseline is policy-contaminated. The final fresh Zed
run removed the binary-change ambiguity. Original source/skill files were
not changed by the generalized tool (`git status` for the old skill is clean).

96 automated checks pass, including four event-order model tests. Those
models are not live-plugin certification; see `imv-repeat.md`. Doctor passes.
The plugin is `cua-hyprland-plugin-34d8dbae3981c0f7.so`.
Token counts and agent durations were unavailable, not zero.
A clean Chrome rerun does not erase the first forced-shutdown failure.

## Known limits

Hyprland 0.56.2 only; Wayland only; ASCII injection only; no native accessibility
tree or D-Bus/portal validation in the no-bus display. No claim of Unicode/IME
or every application on the machine. The original Zed skill is unchanged.
