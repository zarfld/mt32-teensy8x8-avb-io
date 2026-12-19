#!/usr/bin/env bash
# Update only the managed preview branch; never force-push or write to main.
set -euo pipefail

source_sha="$1"
stage="$(realpath "$2")"
worktree="$3"
[[ "$source_sha" =~ ^[0-9a-f]{40}$ ]]
python3 - "$stage/index.json" "$source_sha" <<'PY'
import json
import sys
from pathlib import Path
index = json.loads(Path(sys.argv[1]).read_text())
if index.get("schema_version") != 1 or index.get("source_commit") != sys.argv[2]:
    raise SystemExit("Staged previews do not identify the expected source commit")
PY

is_latest_main() {
    local remote_ref
    remote_ref="$(git ls-remote --exit-code origin refs/heads/main)" || {
        echo "Cannot verify current main ref" >&2
        exit 1
    }
    [[ "${remote_ref%%$'\t'*}" == "$source_sha" ]]
}
if ! is_latest_main; then
    echo "Publication skipped: main advanced beyond $source_sha"
    exit 0
fi

git fetch --no-tags origin refs/heads/pcb-previews:refs/remotes/origin/pcb-previews
git worktree add --detach "$worktree" refs/remotes/origin/pcb-previews
trap 'git worktree remove --force "$worktree"' EXIT
# Guard against accidentally replacing an unrelated branch.
python3 - "$worktree/index.json" <<'PY'
import json
import sys
from pathlib import Path
index = json.loads(Path(sys.argv[1]).read_text())
if index.get("schema_version") != 1 or "projects" not in index:
    raise SystemExit("Target is not a managed preview branch")
PY

git -C "$worktree" rm -r --ignore-unmatch -- .
cp -a -- "$stage/." "$worktree/"
git -C "$worktree" add --all
if git -C "$worktree" diff --cached --quiet; then
    echo "Preview assets unchanged"
    exit 0
fi
git -C "$worktree" -c user.name="github-actions[bot]" \
    -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
    commit -m "Publish PCB previews for $source_sha"

if ! is_latest_main; then
    echo "Publication skipped: main advanced during staging"
    exit 0
fi
# A racing publisher or manual update is rejected by the normal fast-forward rule.
git -C "$worktree" push origin HEAD:refs/heads/pcb-previews
