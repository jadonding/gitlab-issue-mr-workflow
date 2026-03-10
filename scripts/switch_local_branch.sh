#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "usage: switch_local_branch.sh <branch> [remote]" >&2
  exit 1
fi

branch="$1"
remote="${2:-origin}"

git fetch "$remote" "$branch"

if git show-ref --verify --quiet "refs/heads/$branch"; then
  git switch "$branch"
  git branch --set-upstream-to="$remote/$branch" "$branch" >/dev/null 2>&1 || true
else
  git switch -c "$branch" --track "$remote/$branch"
fi
