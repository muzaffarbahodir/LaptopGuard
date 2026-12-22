# Security

## Known limitations

- No liveness check: a photo or video of the owner will likely unlock the laptop.
- It stays unlocked while the owner and another person are both in frame.
- Ctrl+Alt+Del and the Windows sign-in screen cannot be blocked.
- A USB drive that is already plugged in keeps working.
- If the camera stops delivering frames for 10 seconds, the lock is released on purpose so you are never locked out.
- The emergency phrase is stored as a salted PBKDF2 hash (20,000 iterations) that local users can read. A short phrase can be brute-forced offline, so use a long one.
- Models and settings live in `C:\ProgramData\LaptopGuard`. The installer limits writes to administrators and SYSTEM, but has not been hardened against a folder that a local user created before installation.

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting (Security tab, "Report a vulnerability") instead of a public issue.
