#!/usr/bin/env bash
# Pass or fail the x86 job from the completed make test output.
# Usage: ci-summary.sh <test.txt> <make test exit code> <full_models true|false>
# Full models: needs "ALL CHECKS PASSED" and exit 0.
# Reduced: needs both completed totals (20 of 22, 4 of 5) and exactly the three FAIL lines that need
# qwen3:4b-instruct. A crash, a missing total or any other FAIL line fails the job.
set -u
log=$1; code=$2; full=$3
[ -s "$log" ] || { echo "No make test output ($log)."; exit 1; }
fails=$(grep '^FAIL' "$log")
if [ "$full" = true ]; then
  if [ "$code" = 0 ] && grep -q '^ALL CHECKS PASSED' "$log" && [ -z "$fails" ]; then
    echo "Full models: ALL CHECKS PASSED."; exit 0
  fi
  echo "Full models: expected ALL CHECKS PASSED and exit 0; make test exit $code."; exit 1
fi
ok=1
grep -q '^20 of 22 team-side checks passed$' "$log" || { echo "Missing: 20 of 22 team-side checks passed"; ok=0; }
grep -q '^4 of 5 auditor checks passed$' "$log" || { echo "Missing: 4 of 5 auditor checks passed"; ok=0; }
[ "$(printf '%s\n' "$fails" | grep -c .)" = 3 ] || { echo "Expected exactly 3 FAIL lines."; ok=0; }
printf '%s\n' "$fails" | grep -q '^FAIL  G2  data-science key on the same model' || { echo "Missing expected G2 failure."; ok=0; }
printf '%s\n' "$fails" | grep -q '^FAIL  G4  card number in a model RESPONSE' || { echo "Missing expected G4 failure."; ok=0; }
printf '%s\n' "$fails" | grep -q '^FAIL  AUDIT  G4 response-check' || { echo "Missing expected AUDIT G4 failure."; ok=0; }
unexpected=$(printf '%s\n' "$fails" | grep . | grep -v -E '^FAIL  (G2  data-science key on the same model|G4  card number in a model RESPONSE|AUDIT  G4 response-check)')
[ -z "$unexpected" ] || { echo "Unexpected failures:"; echo "$unexpected"; ok=0; }
grep -q '^CHECKS FAILED (run-[0-9-]*): team-side exit 1, auditor exit 1$' "$log" || { echo "Missing the final CHECKS FAILED line with team-side exit 1, auditor exit 1."; ok=0; }
[ "$code" != 0 ] || { echo "make test exited 0, but the reduced path expects the three known failures."; ok=0; }
[ $ok = 1 ] && { echo "Reduced path: only the three failures that need qwen3:4b-instruct."; exit 0; }
exit 1
