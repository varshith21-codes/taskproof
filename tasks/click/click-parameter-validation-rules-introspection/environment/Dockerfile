# Environment for click-parameter-validation-rules-introspection: pallets/click at cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 (8.5.1).
FROM python:3.13.14-slim-trixie@sha256:9662417aace5ae7b8e2609cce472b72a8958e134ba372808abe9cc1a0c0125e6

# less: Click's echo_via_pager tests run it, so the full suite passes at the base commit.
RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates less \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Fetch exactly the base commit, without later history, then drop the remote
# so the agent cannot read upstream commits.
RUN git init -q /app \
 && git -C /app remote add origin https://github.com/pallets/click \
 && git -C /app fetch -q --depth 1 origin cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 \
 && git -C /app -c advice.detachedHead=false checkout -q -b main FETCH_HEAD \
 && git -C /app remote remove origin \
 && git config --global --add safe.directory /app \
 && test "$(git -C /app rev-parse HEAD)" = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"

RUN python -m pip install --no-cache-dir "pytest==9.0.2" \
 && python -m pip install --no-cache-dir -e /app

ENV PYTHONDONTWRITEBYTECODE=1
