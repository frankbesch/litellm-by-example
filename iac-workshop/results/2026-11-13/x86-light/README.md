# x86 Linux run, 2026-11-13

GitHub-hosted runner `ubuntu-latest`: x86_64, 2 vCPU, 7 GB RAM. Workflow `.github/workflows/x86.yml`, light mode (`LITE=1`, no Langfuse).

- `test.txt`, `summary.txt`, `check.txt`, `memory.txt`, `models.txt`: run 43439254026, all three models. `make test`: 22 of 22 team-side checks, 5 of 5 auditor checks, ALL CHECKS PASSED. The Langfuse trace check reports SKIP in light mode.
- `test-reduced.txt`: run 43439246098, the two small models only. 20 of 22 and 4 of 5: the three failures are the checks that call `roic-reasoning` (qwen3:4b-instruct), which this path does not download.
- `check.txt`: `make check LITE=1` reports FIX for memory on this runner (7 GB against the 11 GB it asks for); the light stack still passed. Memory in use after start: `memory.txt`.
- `doctor.txt`: `make doctor` on the running light stack, run 43439254026: HEALTHY (one WARN: this runner has 7 GB, light mode asks for 11). `doctor-reduced.txt`, run 43439246098: one FIX, the model that path skips, with the command that loads it.
- `reinstall.txt`: `YES=1 make reinstall LITE=1` after that, run 43439254026: data and keys deleted, models kept, then up, seed and test again: 22 of 22 and 5 of 5, ALL CHECKS PASSED. The reduced run's reinstall ended with the same three expected failures.
- Rerun on the v1.3 code (commit 38ae3bb: the v1.3 tree plus the CI trigger), runs 43466011385 and 43466003640: both passed, with the same results, and doctor's advice keeps light mode (`make up LITE=1`). Those logs are on GitHub Actions, not in this folder.
- `summary.txt` is headed "reduced path" by the workflow's name; its body is the all-models run (27 PASS, 1 SKIP, exit 0).
