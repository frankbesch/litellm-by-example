# Platforms: where this lab has been shown to run

Last updated 2026-11-13. This page claims only what has run. Anything else says UNTESTED. The x86 and Windows rows ran on the older versions (LiteLLM v1.106.6). On the 2026-12-17 versions only macOS on Apple silicon has run.

| Platform | Status | Evidence | Notes |
|---|---|---|---|
| macOS, Apple silicon (arm64), Colima, 6 CPU, 14 GiB | TESTED 2026-11-12 | `results/2026-11-12/gates-231411.log`: `ALL CHECKS PASSED` (full stack, with Langfuse) | The first platform where `make test` passed; x86 Linux passed on 2026-11-13 (row below). |
| amd64 images on the same Mac (emulated, linux/amd64) | PARTLY TESTED 2026-11-13 | Route 1 below: 3 of 11 images pulled and started | An emulation check, not an x86 test. The other 8 images were not run on this pass. |
| x86 Linux, GitHub-hosted runner (`ubuntu-latest`, 2 vCPU, 7 GB) | TESTED 2026-11-13, light mode | [results/2026-11-13/x86-light](../results/2026-11-13/x86-light/README.md): run 43439254026, all three models, ALL CHECKS PASSED (22 of 22, 5 of 5); run 43439246098, two models, only the three `roic-reasoning` checks fail. Then `make doctor` and `make reinstall LITE=1`: with all three models, doctor reports HEALTHY and reinstall rebuilds to ALL CHECKS PASSED; with two models, doctor names only the missing model and reinstall rebuilds to the same three expected failures, which the workflow accepts by design. Rerun on the final tree: runs 43448227821 and 43448218629, same results | `.github/workflows/x86.yml`. Full stack (with Langfuse) not run on x86. |
| Windows 11 with WSL2 and Docker Desktop | TESTED 2026-11-13, full stack | [results/2026-11-13/windows-wsl2](../results/2026-11-13/windows-wsl2/README.md): fresh Azure VM, Docker Desktop 4.99.0, Ubuntu 24.04, ALL CHECKS PASSED (22 of 22, 6 of 6); doctor HEALTHY | First attempt with WSL integration off stopped at `make check`; that case now names its fix. Windows 10 not run. |
| Docker Desktop on macOS or Linux | UNTESTED | none (Docker Desktop is tested on Windows, row above) | |
| Native Linux, 6 CPU / 14 GB | UNTESTED | none | The x86 runner below may be smaller than the stated need. |

## Route 1: can the Apple-silicon VM run amd64 containers? (2026-11-13)

Setup: Colima profile `default`, aarch64, macOS Virtualization.Framework, 6 CPU, 14 GiB; Docker 29.5.2 with the containerd image store. The running stack was not stopped or changed.

`docker run --rm --platform linux/amd64 alpine uname -m` printed `x86_64` (2.2 s including the pull). So amd64 emulation works.

One trivial start per pinned image (amd64 variant):

| Image | Arch | Command | Result | Seconds |
|---|---|---|---|---|
| docker.litellm.ai/berriai/litellm:v1.106.6 | amd64 | `--help` | OK: prints `Usage: litellm [OPTIONS] [CLI_ARGS]...` | pull 11, run 20 |
| docker.io/postgres:16@sha256:5db6dac2... | amd64 | `postgres --version` | OK: PostgreSQL 16.15 (Debian 16.15-1.pgdg13+2) | pull 5, run under 1 |
| docker.io/python:3.13.12-slim (base of `roic-mcp`) | amd64 | `python --version` | OK: Python 3.13.12. Base image only; the `pip install` layer was not built | pull 3, run under 1 |
| ollama/ollama:0.40.8 | amd64 | `--version` | NOT RUN on this pass | pull 18 |
| ghcr.io/open-webui/open-webui:v0.12.3-slim | amd64 | `python --version` | NOT RUN on this pass | pull 7 |
| docker.langfuse.com/langfuse/langfuse:4.63.0 | amd64 | `node --version` | NOT RUN on this pass | pull 4 |
| docker.langfuse.com/langfuse/langfuse-worker:4.63.0 | amd64 | `node --version` | NOT RUN on this pass | 0 |
| clickhouse/clickhouse-server:26.3.62.3 | amd64 | `--version` | NOT RUN on this pass | 0 |
| cgr.dev/chainguard/minio:latest@sha256:3c60a2a8... | amd64 | `--version` | NOT RUN on this pass | 0 |
| docker.io/redis:7@sha256:b6b6e3dc... | amd64 | `redis-server --version` | NOT RUN on this pass | 0 |
| docker.io/postgres:17@sha256:3b0cda93... | amd64 | `postgres --version` | NOT RUN on this pass | 0 |

Reading: emulation is available and three images start as amd64. The other eight are UNVERIFIED on amd64. The x86 workflow runs (row above) started every image the light stack uses on amd64.

## Route 2: what the x86 workflow runs and skips (status: passed 2026-11-13)

File: `.github/workflows/x86.yml` at the repository root. Triggers: a push to branch `ci/x86`, or run it by hand (Actions tab, "Run workflow").

Runs, on `ubuntu-latest` (x86_64; may be only 2 vCPU and 7 GB RAM):
1. Host facts: `uname -m`, `nproc`, `free -g`, `df -h`.
2. Frees disk, then `make check LITE=1`. The output is kept. It may print FIX for memory (needs 11 GB); the step continues.
3. Loads two models: `granite3.3:2b` and `nomic-embed-text`.
4. `make up LITE=1` (includes the readiness check), `make seed`, `make test` (team-side gates, then auditor checks).
5. Summary of PASS, SKIP and FAIL lines. Uploads `results/` and all logs as an artifact, even on failure.

Skips: Langfuse and its five services (the Langfuse trace check reports SKIP); `qwen3:4b-instruct` unless the "full_models" box is ticked (the three checks that need `roic-reasoning` are expected to fail without it); Open WebUI, the console, preflight, demo, latency measurements.

What the green x86 runs prove: the gateway, database, model server and three tool servers start on x86 Linux and the gates pass with all three models; with one chat model, only the three checks that need `roic-reasoning` fail. They do not prove the full stack with Langfuse, or the 14 GB path.

## Route 3: Windows (WSL2) readiness audit, static (then tested: row above)

I wrote this audit before the Windows run; the tested row above supersedes it. The browser step on Windows is still unverified.

| Item | Finding | Risk | Fix |
|---|---|---|---|
| `.gitattributes` | `* text=auto eol=lf`; pdf, pptx, png binary. | Low. Git for Windows honours it at checkout. | None. If a clone predates the file, set `git config core.autocrlf false`, then re-checkout the files, or clone again inside WSL. |
| Shebangs | Five `.sh` files use `#!/bin/bash` or `#!/usr/bin/env bash`; Python scripts use `#!/usr/bin/env python3`. | Low. A CRLF shebang fails with `bad interpreter`. | Clone inside WSL (LF). `make check` flags CR characters. |
| Execute bits | `record-versions.sh` is not executable. The Makefile calls scripts as `bash scripts/x.sh`, so it does not matter. | Low. On `/mnt/c` all files look executable and bits are unreliable. | Clone in the Linux filesystem. |
| Makefile shell | No `SHELL` set, so recipes run under `/bin/sh` (dash on Ubuntu). Recipes use POSIX `[ ]`, `read`, `. file`, `$$(seq)`. `scripts/check-host.sh` uses bash features but runs under `bash`. | Low. Not run on dash. UNVERIFIED. | If a recipe fails on `[[` or `source`, run `make SHELL=/bin/bash ...`. |
| Tools `make check` expects | `make`, `curl`, `jq`, `openssl`, `python3` 3.10 or newer, Docker engine, Compose v2. A fresh Ubuntu in WSL usually lacks `make` and `jq`. | Medium. | `sudo apt update && sudo apt install -y make jq curl openssl python3 git`. Ubuntu 22.04 and 24.04 ship Python 3.10 and 3.12. |
| WSL2 memory | WSL2 caps itself at a share of host RAM; Microsoft's documented default is 50% (UNVERIFIED here, confirm in Microsoft's WSL docs). A 16 GB PC gets about 8 GB, below the 11 GB (LITE) and 14 GB (full) needs. `make check` reports FIX for memory. | High on a 16 GB PC. | Create `%UserProfile%\.wslconfig` with `[wsl2]`, `memory=16GB` (`memory=12GB` with `LITE=1`), `processors=6`. Then `wsl --shutdown` in PowerShell and reopen Ubuntu. A PC with less than 24 GB RAM is marginal: use LITE=1 and close other apps. |
| CPUs | Fewer than 6 only warns; calls get slower. | Low. | `processors=6` in `.wslconfig` if the PC has them. |
| Ports | 127.0.0.1: 4000, 3000, 3001, 4100. `make check` looks only inside WSL, so a Windows program on a port is not seen. Windows can also reserve port ranges. | Medium. | PowerShell: `netstat -ano` and look for `:4000` and `:3000`; `netsh interface ipv4 show excludedportrange protocol=tcp`. Stop the program using the port. |
| Paths and clone location | `make check` warns when the repo is under `/mnt/`. Bind mounts from `/mnt/c` are slow and can carry CRLF. Docker's data lives in a virtual disk on `C:`. | Medium. | `cd ~ && git clone <repo URL>`. Keep 15 GB free on `C:`. |
| Docker engine | Docker Desktop with the WSL2 backend and WSL integration for the distro. Without it `make check` says "Docker engine not reachable". The Makefile uses the Colima socket only if it exists. | Medium. | Settings, Resources, WSL integration. Start Docker Desktop first. |
| Shell | Git Bash, MSYS and PowerShell are refused by `make check`. | Low. | Use the Ubuntu terminal only. |
| Browser | `http://127.0.0.1:4000/ui` and `:4100` should work from Windows because Docker Desktop forwards localhost. UNVERIFIED. | Low. | Try `http://localhost:4000/ui`. |
| CPU architecture | A typical Windows PC is x86_64, so images run natively. Windows on Arm is UNTESTED and out of scope. | Low. | Check that `uname -m` prints `x86_64`. |

## WSL2 setup steps

1. Windows 10 (22H2) or 11, with virtualization enabled in the BIOS. Admin rights for the first install.
2. PowerShell as administrator: `wsl --install -d Ubuntu`, then restart if asked.
3. Install Docker Desktop (WSL2 backend). Settings, Resources, WSL integration: switch on Ubuntu.
4. Write `%UserProfile%\.wslconfig`:
   ```
   [wsl2]
   memory=16GB
   processors=6
   ```
   Use `memory=12GB` for `LITE=1` on a PC with 16 to 24 GB. Run `wsl --shutdown`, then reopen Ubuntu.
5. In Ubuntu: `sudo apt update && sudo apt install -y make jq curl openssl python3 git`.
6. `cd ~ && git clone <repo URL> litellm-by-example && cd litellm-by-example/iac-workshop`.
7. `make check` (add `LITE=1` on a small PC), then `make models`, `make up` (`LITE=1` if needed), `make seed`, `make test`.
8. Clean up: `make uninstall` (type `yes`).

A tester's result goes in the first table of this page only after the files they send back show `ALL CHECKS PASSED`.
