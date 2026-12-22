# Contributing

Issues and pull requests are welcome, in English or Russian.

Run `tests\test_protection.py` after any change to the protection loop (see README), then check on real hardware: walk away, come back, type the phrase.

## Rules that must not be broken

These keep the user from being locked out or exposed.

- Injected (software) input always passes through the hooks.
- If the main loop hangs for more than 15 s, input is no longer blocked.
- If the camera stops delivering frames, the lock is released.
- Without an emergency phrase, keyboard and mouse are not blocked.
- The overlay is shown only if it can be excluded from screen capture.
- Frames are never saved or sent anywhere. The phrase is stored only as a hash and never logged.

## Ideas

- Liveness detection
- English interface
- Behaviour when a second face is in frame
- More reliable remote-session detection
