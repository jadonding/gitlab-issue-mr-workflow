#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

ENV_FILE=""
ISSUE_TITLE=""
ISSUE_DESCRIPTION=""
ISSUE_DESCRIPTION_FILE=""
MR_TITLE=""
MR_DESCRIPTION=""
MR_DESCRIPTION_FILE=""
TARGET_BRANCH=""
BRANCH_SOURCE_REF=""
BRANCH_NAME=""
BRANCH_SUFFIX=""
COMMIT_TYPE=""
COMMIT_SCOPE=""
COMMIT_SUBJECT=""
AUTO_STAGE="false"
PUSH_AFTER_COMMIT="false"

usage() {
  cat <<'EOF'
usage:
  run_full_flow.sh --env-file <path> --issue-title <title> [options]

GitLab:
  --issue-description <text>
  --issue-description-file <path>
  --mr-title <title>
  --mr-description <text>
  --mr-description-file <path>
  --target-branch <branch>
  --branch-source-ref <ref>
  --branch-name <branch>
  --branch-suffix <suffix>

Commit:
  --commit-type <feature|fix|docs|style|refactor|test|chore>
  --commit-scope <scope>
  --commit-subject <中文主题>
  --auto-stage
  --push
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --env-file) ENV_FILE="$2"; shift 2 ;;
    --issue-title) ISSUE_TITLE="$2"; shift 2 ;;
    --issue-description) ISSUE_DESCRIPTION="$2"; shift 2 ;;
    --issue-description-file) ISSUE_DESCRIPTION_FILE="$2"; shift 2 ;;
    --mr-title) MR_TITLE="$2"; shift 2 ;;
    --mr-description) MR_DESCRIPTION="$2"; shift 2 ;;
    --mr-description-file) MR_DESCRIPTION_FILE="$2"; shift 2 ;;
    --target-branch) TARGET_BRANCH="$2"; shift 2 ;;
    --branch-source-ref) BRANCH_SOURCE_REF="$2"; shift 2 ;;
    --branch-name) BRANCH_NAME="$2"; shift 2 ;;
    --branch-suffix) BRANCH_SUFFIX="$2"; shift 2 ;;
    --commit-type) COMMIT_TYPE="$2"; shift 2 ;;
    --commit-scope) COMMIT_SCOPE="$2"; shift 2 ;;
    --commit-subject) COMMIT_SUBJECT="$2"; shift 2 ;;
    --auto-stage) AUTO_STAGE="true"; shift ;;
    --push) PUSH_AFTER_COMMIT="true"; shift ;;
    -h|--help) usage; exit 0 ;;
    *)
      echo "unknown argument: $1" >&2
      usage
      exit 1
      ;;
  esac
done

if [[ -z "$ENV_FILE" || -z "$ISSUE_TITLE" ]]; then
  echo "--env-file 和 --issue-title 为必填参数" >&2
  usage
  exit 1
fi

if [[ -n "$COMMIT_SCOPE" && -z "$COMMIT_TYPE" ]]; then
  echo "传入 --commit-scope 时必须同时传入 --commit-type" >&2
  exit 1
fi

if [[ -n "$COMMIT_TYPE" && -z "$COMMIT_SUBJECT" ]]; then
  echo "传入 --commit-type 时必须同时传入 --commit-subject" >&2
  exit 1
fi

if [[ -z "$COMMIT_TYPE" && -n "$COMMIT_SUBJECT" ]]; then
  echo "传入 --commit-subject 时必须同时传入 --commit-type" >&2
  exit 1
fi

RESULT_JSON="$(mktemp)"
trap 'rm -f "$RESULT_JSON"' EXIT

CREATE_CMD=(
  python3 "$SCRIPT_DIR/create_issue_and_mr.py"
  --env-file "$ENV_FILE"
  --issue-title "$ISSUE_TITLE"
)

[[ -n "$ISSUE_DESCRIPTION" ]] && CREATE_CMD+=(--issue-description "$ISSUE_DESCRIPTION")
[[ -n "$ISSUE_DESCRIPTION_FILE" ]] && CREATE_CMD+=(--issue-description-file "$ISSUE_DESCRIPTION_FILE")
[[ -n "$MR_TITLE" ]] && CREATE_CMD+=(--mr-title "$MR_TITLE")
[[ -n "$MR_DESCRIPTION" ]] && CREATE_CMD+=(--mr-description "$MR_DESCRIPTION")
[[ -n "$MR_DESCRIPTION_FILE" ]] && CREATE_CMD+=(--mr-description-file "$MR_DESCRIPTION_FILE")
[[ -n "$TARGET_BRANCH" ]] && CREATE_CMD+=(--target-branch "$TARGET_BRANCH")
[[ -n "$BRANCH_SOURCE_REF" ]] && CREATE_CMD+=(--branch-source-ref "$BRANCH_SOURCE_REF")
[[ -n "$BRANCH_NAME" ]] && CREATE_CMD+=(--branch-name "$BRANCH_NAME")
[[ -n "$BRANCH_SUFFIX" ]] && CREATE_CMD+=(--branch-suffix "$BRANCH_SUFFIX")

"${CREATE_CMD[@]}" > "$RESULT_JSON"

BRANCH_NAME_RESULT="$(
  python3 - "$RESULT_JSON" <<'PY'
import json
import sys
with open(sys.argv[1], 'r', encoding='utf-8') as handle:
    data = json.load(handle)
print(data["branch"])
PY
)"

ISSUE_URL="$(
  python3 - "$RESULT_JSON" <<'PY'
import json
import sys
with open(sys.argv[1], 'r', encoding='utf-8') as handle:
    data = json.load(handle)
print(data["issue"]["web_url"])
PY
)"

MR_URL="$(
  python3 - "$RESULT_JSON" <<'PY'
import json
import sys
with open(sys.argv[1], 'r', encoding='utf-8') as handle:
    data = json.load(handle)
print(data["mr"]["web_url"])
PY
)"

# 先切到 GitLab 刚创建的远程分支，后续 commit message 会自动从分支名前缀提取 issue id。
bash "$SCRIPT_DIR/switch_local_branch.sh" "$BRANCH_NAME_RESULT"

COMMIT_MESSAGE=""
if [[ -n "$COMMIT_TYPE" ]]; then
  if [[ "$AUTO_STAGE" == "true" ]]; then
    git add -A
  fi

  if git diff --cached --quiet; then
    echo "没有已暂存的变更可提交；如需自动暂存请传 --auto-stage" >&2
    exit 1
  fi

  MESSAGE_CMD=(
    python3 "$SCRIPT_DIR/generate_commit_message.py"
    --type "$COMMIT_TYPE"
    --subject "$COMMIT_SUBJECT"
  )
  [[ -n "$COMMIT_SCOPE" ]] && MESSAGE_CMD+=(--scope "$COMMIT_SCOPE")
  COMMIT_MESSAGE="$("${MESSAGE_CMD[@]}")"

  git commit -m "$COMMIT_MESSAGE"

  if [[ "$PUSH_AFTER_COMMIT" == "true" ]]; then
    git push -u origin "$BRANCH_NAME_RESULT"
  fi
fi

echo "issue_url=$ISSUE_URL"
echo "mr_url=$MR_URL"
echo "branch=$BRANCH_NAME_RESULT"
if [[ -n "$COMMIT_MESSAGE" ]]; then
  echo "commit_message=$COMMIT_MESSAGE"
fi
