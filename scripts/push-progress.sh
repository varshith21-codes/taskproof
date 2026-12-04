#!/bin/bash
# Push a running factory job's event log and candidate records to the factory-progress
# branch, so progress can be followed while the job runs. Used by .github/workflows/factory.yml.
set -euo pipefail
run_dir="${1:-runs/click-factory}"
[ -f "$run_dir/events.jsonl" ] || exit 0
tmp=$(mktemp -d)
mkdir -p "$tmp/progress/candidates"
cp "$run_dir/events.jsonl" "$tmp/progress/"
for f in "$run_dir"/candidates/*/candidate.json; do
  [ -f "$f" ] && cp "$f" "$tmp/progress/candidates/$(basename "$(dirname "$f")").json"
done
# Readable digest: one line per event, without the long fields.
python3 - "$run_dir/events.jsonl" > "$tmp/progress/events.txt" <<'EOF'
import json, sys, time
for line in open(sys.argv[1], encoding="utf-8"):
    e = json.loads(line)
    t = time.strftime("%H:%M:%S", time.gmtime(e.pop("t", 0)))
    name = e.pop("event", "")
    print(t, name, ", ".join(f"{k}={str(v)[:160]}" for k, v in e.items()))
EOF
cd "$tmp"
git init -q
git checkout -q -b factory-progress
git add progress
git -c user.name="taskproof-bot" -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
  commit -qm "progress $(date -u +%Y-%m-%dT%H:%MZ)"
git push -qf "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" factory-progress
