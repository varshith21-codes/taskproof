# Environment for {{task_id}}: pallets/click at {{base_commit}} ({{release}}).
FROM {{python_image}}

# less: Click's echo_via_pager tests run it, so the full suite passes at the base commit.
RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates less \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Fetch exactly the base commit, without later history, then drop the remote
# so the agent cannot read upstream commits.
RUN git init -q /app \
 && git -C /app remote add origin {{repo_url}} \
 && git -C /app fetch -q --depth 1 origin {{base_commit}} \
 && git -C /app -c advice.detachedHead=false checkout -q -b main FETCH_HEAD \
 && git -C /app remote remove origin \
 && git config --global --add safe.directory /app \
 && test "$(git -C /app rev-parse HEAD)" = "{{base_commit}}"

RUN python -m pip install --no-cache-dir "pytest=={{pytest_version}}" \
 && python -m pip install --no-cache-dir -e /app

ENV PYTHONDONTWRITEBYTECODE=1
