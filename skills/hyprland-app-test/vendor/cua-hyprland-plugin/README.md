# Patched Cua Hyprland plugin (vendored)

This is the Cua Hyprland plugin that `scripts/bootstrap.py setup` builds and
loads into the private Hyprland used by the app tests. It is the build source only (`src`, `include`, `cmake`,
`CMakeLists.txt`), without upstream's tests and docs. License: MIT
(`LICENSE.md`, Cua AI, Inc.).

It starts from Omarchy's `cua-hyprland-plugin` package, plus two patches, plus
one local change (below):

1. Cua at commit `c82d32e3e1adbc6578a148962002ddf6e3e8a15a` (release 0.33.2),
   `libs/cua-driver/hyprland-plugin`.
2. `patches/omarchy-downstream.patch`: Omarchy's `downstream.patch` from
   https://github.com/omacom/omarchy-pkgs/tree/master/pkgbuilds/cua-hyprland-plugin
   (SHA-256 `87d3f560cfbd195748321a7e7ad2cb921c77cc022877de7890d3a711940f6e3c`).
   The harness needs the `ime_popup_guard` status it adds.
3. `patches/wheel-detents.patch`: sends the wheel-click count with each scroll.
   Without it Zed ignores scrolls, because it ignores a wheel event that has
   no `axis_value120` or `axis_discrete`. Proposed upstream in
   https://github.com/trycua/cua/pull/6489.
4. Local change, `plugin:cua:advertise_background_seat` (see below). It is not
   in upstream or Omarchy's package.

## Foreground-only mode: `plugin:cua:advertise_background_seat`

The plugin creates two synthetic `wl_seat` globals, one per input lane, for the
background route. A client that binds every seat and uses the last one (GPUI
does) then binds a synthetic seat and never gets the human keyboard. A
foreground key then refuses with `foreground_keyboard_resources`, because the
primary seat has no `wl_keyboard`.

Set this to `false` to stop advertising the synthetic seats. The primary seat
becomes the only `wl_seat`, so such a client binds the human keyboard. This is
the expected result from reading the code. Confirm it with a foreground key
test before relying on it.

- Default: `true`. This matches upstream behaviour.
- Read when the plugin first starts input, at desktop start. Changing it later
  needs a desktop restart. A running desktop keeps the value it started with.
- While `false`, `TARGET` (the background route) is refused with
  `{"ok":false,"code":"unsupported"}` before any route is bound. `FOREGROUND_TARGET`
  and everything behind it is unchanged.
- `cua:status` JSON reports the value in use as `input.background_seat_advertised`.
  Its `protocol`, `test_only`, `transport_ready` and the other existing fields keep
  their names and meanings.

Hyprland config (Lua), in the same block as `enabled`:

```lua
hl.config({ plugin = { cua = { enabled = true, advertise_background_seat = false } } })
```

It was qualified with Hyprland 0.56.2. To update it after a Hyprland or Cua
release, take the commit named in Omarchy's current `PKGBUILD`, apply its
`downstream.patch` and `wheel-detents.patch` (drop the latter once Cua ships
the fix), and copy the four build paths here. Then run `scripts/bootstrap.py setup`
and a short test that clicks, types and scrolls.
