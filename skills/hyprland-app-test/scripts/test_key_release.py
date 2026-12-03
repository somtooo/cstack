"""Model tests for the key-release ordering that makes imv repeat its last key.

Run with: python3 -I -B -m unittest discover -s scripts -p test_key_release.py

This is a model, not a live client. It copies the event order of two pieces
of code and checks what the repeat timer is left doing afterwards:

- The plugin's KEY request (vendor/cua-hyprland-plugin/src/input_experiment.cpp,
  foreground_request KEY branch, lines 1330-1334; foreground_key, lines
  1016-1029). Press, modifiers and release are written in one burst.
- imv 5.0.1 keyboard_key() in src/wl_window.c (upstream master; the file has
  had no commits since 2021). A key press calls push_keypress(), then
  wl_display_roundtrip(), then arms the repeat timer if the key repeats. A key
  release disarms the timer. The roundtrip dispatches any events already read
  from the socket, so a release in the same burst is handled before the timer
  is armed. The timer is then never disarmed.

The model answers one question: after a burst, which key is still repeating?
Live confirmation belongs to the app_test.py runs, not this file.
"""

import collections
import unittest

SHIFT = 42  # evdev keycode for Shift_L; xkb modifiers do not repeat.


class ImvKeyboardModel:
    """Event-order model of imv's wl_keyboard handling in src/wl_window.c."""

    def __init__(self, repeating_keys=None):
        self.queue = collections.deque()
        self.repeating = repeating_keys  # None means every key except Shift repeats.
        self.timer = None  # scancode whose repeat timer is armed, or None.
        self.pushed = []   # keypresses imv would push as events.

    def _repeats(self, code):
        if self.repeating is None:
            return code != SHIFT
        return code in self.repeating

    def deliver(self, events):
        """One socket read: every event in events is queued before dispatch."""
        self.queue.extend(events)
        self._dispatch_pending()

    def _dispatch_pending(self):
        while self.queue:
            _, code, pressed = self.queue.popleft()
            self._keyboard_key(code, pressed)

    def _keyboard_key(self, code, pressed):
        if not pressed:
            self.timer = None  # imv stops the timer on any release.
            return
        self.pushed.append(code)
        # wl_display_roundtrip(): dispatches queued events, which may include
        # the release sent in the same burst, before the timer below is armed.
        self._dispatch_pending()
        if self._repeats(code):
            self.timer = code


def key_tap(code):
    """The plugin's KEY burst: press and release written together."""
    return [("key", code, True), ("key", code, False)]


V, P, R, E = 47, 25, 19, 18  # evdev codes for v, p, r, e.


class ImvRepeatAfterPluginBursts(unittest.TestCase):
    def test_same_burst_leaves_the_last_key_repeating(self):
        imv = ImvKeyboardModel()
        for code in (P, R, E, V):
            imv.deliver(key_tap(code))
        # Matches the report: "prev" arrives, then the final "v" repeats.
        self.assertEqual(imv.pushed, [P, R, E, V])
        self.assertEqual(imv.timer, V)

    def test_release_delivered_after_press_stops_the_repeat(self):
        imv = ImvKeyboardModel()
        imv.deliver([("key", V, True)])   # press read alone
        self.assertEqual(imv.timer, V)    # armed; release not yet seen
        imv.deliver([("key", V, False)])  # release in a later read
        self.assertIsNone(imv.timer)

    def test_non_repeating_key_tap_clears_a_stuck_repeat(self):
        # Shift does not repeat, so the nested release disarms the timer and
        # the press does not re-arm it. Model-level only; not yet live-tested.
        imv = ImvKeyboardModel()
        imv.deliver(key_tap(V))
        self.assertEqual(imv.timer, V)
        imv.deliver(key_tap(SHIFT))
        self.assertIsNone(imv.timer)

    def test_a_shift_tap_is_not_pushed_as_text_by_itself(self):
        # The model pushes every press; imv's command bar must ignore a
        # keyname with no text. That behaviour is checked live, not here.
        imv = ImvKeyboardModel()
        imv.deliver(key_tap(SHIFT))
        self.assertEqual(imv.pushed, [SHIFT])


if __name__ == "__main__":
    unittest.main()
