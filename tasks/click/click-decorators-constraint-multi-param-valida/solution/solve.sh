#!/bin/bash
# Oracle: applies the reference implementation to /app.
# SOLUTION=2 selects the second, independently generated implementation.
set -euo pipefail
patch=/solution/solution.patch
if [ "${SOLUTION:-1}" != "1" ] && [ -f "/solution/solution_${SOLUTION}.patch" ]; then
  patch="/solution/solution_${SOLUTION}.patch"
fi
cd /app
git apply --whitespace=nowarn "$patch"
echo "applied $(basename "$patch")"
