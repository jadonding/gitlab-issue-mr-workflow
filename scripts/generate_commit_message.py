#!/usr/bin/env python3
import argparse
import re
import subprocess
import sys


ALLOWED_TYPES = {"feature", "fix", "docs", "style", "refactor", "test", "chore"}


def parse_args():
    parser = argparse.ArgumentParser(description="Generate a commit message by repo convention.")
    parser.add_argument("--type", required=True, choices=sorted(ALLOWED_TYPES))
    parser.add_argument("--scope", help="Optional scope.")
    parser.add_argument("--subject", required=True, help="Chinese subject.")
    return parser.parse_args()


def current_branch():
    result = subprocess.run(
        ["git", "branch", "--show-current"],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    return result.stdout.strip()


def extract_issue_id(branch_name):
    match = re.match(r"^(\d+)", branch_name)
    return match.group(1) if match else None


def validate_subject(subject):
    trimmed = subject.strip()
    if not trimmed:
        raise SystemExit("subject 不能为空")
    if len(trimmed) > 50:
        raise SystemExit("subject 长度不能超过 50 个字符")
    if trimmed.endswith(".") or trimmed.endswith("。"):
        raise SystemExit("subject 不能以句号结尾")
    if not re.search(r"[\u4e00-\u9fff]", trimmed):
        raise SystemExit("subject 必须包含中文")
    return trimmed


def main():
    args = parse_args()
    branch_name = current_branch()
    issue_id = extract_issue_id(branch_name)
    subject = validate_subject(args.subject)

    head = args.type
    if args.scope:
        head = "{}({})".format(head, args.scope)

    if issue_id:
        message = "{}: #{} {}".format(head, issue_id, subject)
    else:
        message = "{}: {}".format(head, subject)

    sys.stdout.write(message + "\n")


if __name__ == "__main__":
    main()
