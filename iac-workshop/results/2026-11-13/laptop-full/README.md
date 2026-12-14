# Laptop, full stack, 2026-11-13, 18:15 CST

I ran this on my laptop (Apple M4, 24 GB; Colima with 6 CPUs and 14 GB; full stack) on the v1.3 code, commit `802834f`. Later v1.3 edits touch only the docs and the start-page text.

- `preflight.txt`: `make preflight`, every workshop step live: 21 beats and 2 break-and-catch beats in 239 s, GO.
- [`../gates-181926.log`](../gates-181926.log): `make test`: 22 of 22 team-side and 6 of 6 auditor checks, ALL CHECKS PASSED (run-20261113-181926).
- `doctor.txt`: `make doctor`: HEALTHY.
- [`../gates-181823.log`](../gates-181823.log) and [`../gates-181858.log`](../gates-181858.log): the break-and-catch beats inside preflight. The deliberate break fails exactly the two predicted checks (21 of 22, 5 of 6); the revert passes again (22 of 22, 6 of 6).

The stack was already running, so this run covers the workshop steps, not a fresh install. The fresh installs are the [x86](../x86-light/) and [Windows](../windows-wsl2/) runs.
