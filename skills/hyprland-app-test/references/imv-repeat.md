# imv command-bar repeat limitation

The cold test entered `prev` correctly, then the last character kept repeating.
`ab` likewise became `abbbbb…`. Immediate screenshots can miss it because
the repeat starts about 600 ms later.

The plugin sends a complete key press and release in one handler, including
foreground KEY (`vendor/cua-hyprland-plugin/src/input_experiment.cpp`,
`foreground_request` and `foreground_key`). No key is deliberately held.
`wl_keyboard` has no frame event to add.

Source inspection suggests this imv event order explains the observed fault:

1. imv's key-press callback pushes a key event.
2. It calls `wl_display_roundtrip()`, which can dispatch the already-buffered
   key release and disarm the repeat timer.
3. The original press callback then arms the timer, after the release.

The inspection used upstream `src/wl_window.c`; the installed imv is 5.0.1.
The investigator could not obtain the exact release-tag source. Function
imports and the file's history support the explanation, but it is not a
line-by-line match to the installed executable. Treat it as the likely cause,
not an instrumented runtime proof.

No plugin timing change was made. Deferring a release would change the
protocol's completion/cleanup guarantees and needs separate engineering.
Disabling repeat with a zero rate is also unsafe for clients that divide by
that rate. A bare non-repeating modifier tap is a possible workaround, but
has **not** been live-qualified and is not in the documented workflow.

`scripts/test_key_release.py` contains four event-order model tests. They
describe the hypothesis; they do not test the actual plugin or certify imv.
The cold agent observed the repeat in actual screenshots and action records.
Those generated outputs were subsequently deleted at the user's request.
