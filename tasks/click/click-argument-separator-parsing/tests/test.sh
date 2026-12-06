#!/bin/bash
# Verifier entry point. Harbor runs this after the agent finishes.
# grade.py resets the repository's own tests to the base commit, adds the
# hidden feature tests, runs pytest and writes /logs/verifier/reward.txt.
set -uo pipefail
mkdir -p /logs/verifier
rm -f /logs/verifier/reward.txt
python /tests/grader/grade.py 2>&1 | tee /logs/verifier/grade.log
if [ ! -s /logs/verifier/reward.txt ]; then
  echo "[grade] no reward was written; scoring 0" | tee -a /logs/verifier/grade.log
  echo 0 > /logs/verifier/reward.txt
fi
exit 0
