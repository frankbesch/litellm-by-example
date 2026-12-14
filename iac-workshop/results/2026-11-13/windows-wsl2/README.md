# Windows 11 with WSL2 and Docker Desktop, 2026-11-13

A fresh Azure VM: Windows 11 Pro, `Standard_D8s_v4` (8 vCPU, 32 GB; nested virtualization for WSL2). WSL 3.0.5, Ubuntu 24.04 (Canonical's WSL image), Docker Desktop 4.99.0 with the WSL2 backend, `.wslconfig` memory 16 GB and 6 processors. Full stack, with Langfuse. The repo was cloned inside Ubuntu (not under `/mnt/c`), from release commit `3f1f6f5`, and every command ran in Ubuntu. Since that commit, v1.3 changed only the WSL-integration hint in `make check` and `make doctor` (written after this run) and the start-page text.

- `check.txt`: `make check`: READY (WSL2 detected, LF line endings, Docker Desktop reachable, 6 CPUs, about 15 GB).
- `models.txt`, `up.txt`, `seed.txt`: models loaded in about 8.5 minutes; `make up` READY.
- `test.txt`: `make test`: 22 of 22 team-side checks, 6 of 6 auditor checks, ALL CHECKS PASSED (run-20261113-084116).
- `doctor.txt`: `make doctor`: HEALTHY.
- `check-integration-off.txt`: the first attempt, before Docker Desktop's WSL integration was switched on for Ubuntu: `make check` stopped at "Docker engine not reachable". `make check` and `make doctor` now name that case and its fix (Docker Desktop, Settings, Resources, WSL integration).

Not covered: Windows on Arm, Docker Desktop on macOS, and the browser side on Windows (the run was unattended; no browser opened the console or the admin UIs).
