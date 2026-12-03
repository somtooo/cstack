# Provenance

This skill is a copy of the Hyprland test setup from the Zed worktree's
`zed-cua-test` skill. After copying, nothing here needs the Zed repository at
run time. The original skill is left as it was.

## What came from where

| Path in this skill | Origin | Changes |
|---|---|---|
| `vendor/cua-hyprland-plugin/` | `zed/.agents/skills/zed-cua-test/cua-hyprland-plugin/` | README setup names generalized. Added the `advertise_background_seat` configuration gate in `plugin.cpp` and `input_experiment.{cpp,hpp}`. Foreground guards remain intact. Further changes, if any, are recorded below. |
| `vendor/cua-hyprland-plugin/LICENSE.md` | Same. MIT, Copyright (c) 2025 Cua AI, Inc. | None. |
| `vendor/virtual-devices.c` | `zed/.agents/skills/zed-cua-test/scripts/virtual-devices.c` | None (byte-identical). |
| `vendor/cage-xdg-v6.c` | `zed/.agents/skills/zed-cua-test/scripts/cage-xdg-v6.c` | None (byte-identical). |
| `scripts/bootstrap.py` | Written for this skill. Rewritten from the setup functions in `zedtest` (original lines 35–220). | New. Stdlib only. Runs setup and doctor, nothing else. |
| `scripts/headless.py`, `hypr-child.py` | Copied from `zed-cua-test/scripts/` | Supervisor generalized for argv, private profiles, child-process windows, ASCII batch validation and helper cleanup. Child launcher unchanged. |

SHA-256 of the vendored single files:

- `vendor/virtual-devices.c`: `4a0a2adee5fda4bbf1ca31d86f28080b1845f54e75f6e2f8de9db2e36ee831d2`
- `vendor/cage-xdg-v6.c`: `a728422701dcd3a967aa7581a64f46f4a53775f31336467d7c24243082a2d0a2`

## Plugin upstream

The plugin's own README gives its history. In short:

1. Cua at commit `c82d32e3e1adbc6578a148962002ddf6e3e8a15a` (release 0.33.2),
   `libs/cua-driver/hyprland-plugin`. Upstream: https://github.com/trycua/cua
2. `patches/omarchy-downstream.patch`: Omarchy's `downstream.patch`
   (SHA-256 `87d3f560cfbd195748321a7e7ad2cb921c77cc022877de7890d3a711940f6e3c`),
   from https://github.com/omacom/omarchy-pkgs/tree/master/pkgbuilds/cua-hyprland-plugin.
3. `patches/wheel-detents.patch`: sends the wheel-click count with each scroll.
   Proposed upstream in https://github.com/trycua/cua/pull/6489. Drop it once
   Cua ships the fix.

Qualified against Hyprland 0.56.2 only. `bootstrap.py` refuses other versions.

Two source comments in `src/input_experiment.cpp` and
`patches/wheel-detents.patch` mention Zed as an example of an app that ignores
wheel scrolls. They are left as written, because editing them would change
the patched source.

## Pinned Arch packages (Cage)

Cage 0.3.1 needs wlroots 0.20, which Omarchy does not ship. `bootstrap.py`
downloads these three exact packages from `archive.archlinux.org`, checks each
SHA-256 before unpacking, and unpacks only `usr/` into the cache:

| Package | SHA-256 |
|---|---|
| `cage-0.3.1-1-x86_64.pkg.tar.zst` | `d8a8a33d864b8aa85b63990ffd1956be20d56df2f50acde1713fd820d60f61a0` |
| `wlroots0.20-0.20.2-1-x86_64.pkg.tar.zst` | `8b1da3fbf29cc45908d8de771bd22a5813b298a9049462df5b8952f23c3ffb8f` |
| `libliftoff-0.5.0-1-x86_64.pkg.tar.zst` | `59cf08c21500673a14287b83b89b6db5389134cc24c97d9222c7cddefa639ccf` |

Licences for these come with the packages (`usr/share/licenses/` inside the
unpacked cache). They are not vendored here. All three are MIT-style
permission licences: cage (Jente Hidskes, The Sway authors), wlroots (Drew
DeVault and the wlroots contributors) and libliftoff (Simon Ser).

`cage-xdg-v6.c` is a small shim that answers wlroots' xdg-shell version 5 with
version 6. It has no licence header. Its licence is not stated in the copied
material, so its status is open. som2 should decide what licence the skill
ships under before it is shared.

## Reuse of the original cache

`bootstrap.py` can read an earlier cache through `HYPRLAND_APP_TEST_SEED_CACHE`.
It copies an artifact only when the check for that artifact passes:

- Cage: the stamp equals the hash of the pinned package list plus the shim, and
  `ldd` finds no missing libraries.
- Virtual devices: the stamp equals the SHA-256 of `vendor/virtual-devices.c`.
- Plugin: the file name matches the new key (see below). The original cache's
  plugin was keyed differently, so it is not reused. It is rebuilt once.

The seed cache is only read. Nothing is written to it.

Plugin key: the new cache keys the plugin on the build inputs only
(`CMakeLists.txt`, `cmake/`, `include/`, `src/`), the Hyprland version, and the
g++ version line. The README, LICENSE and patches do not change the key. The
original keyed on the whole tree, so the README edit would have changed it.

## Setup run record

Run once, on this machine, with Hyprland 0.56.2 and the seed cache
`~/.cache/zed-cua-test/v1`. Result: Cage and virtual devices reused from the
seed; plugin built once (`cua-hyprland-plugin-bb4fbe37f0d7aed4.so`). Doctor
passed.
