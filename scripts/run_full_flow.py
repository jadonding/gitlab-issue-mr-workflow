#!/usr/bin/env python3
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent


def parse_args():
    parser = argparse.ArgumentParser(
        description="Create GitLab issue, branch, MR, switch local branch, and optionally commit/push."
    )

    parser.add_argument("--env-file", required=True, help="Path to the GitLab env file.")
    parser.add_argument("--issue-title", required=True, help="Issue title.")
    parser.add_argument("--issue-description", default="", help="Issue description.")
    parser.add_argument("--issue-description-file", help="File containing issue description.")
    parser.add_argument("--mr-title", help="Merge request title.")
    parser.add_argument("--mr-description", default="", help="Merge request description.")
    parser.add_argument("--mr-description-file", help="File containing merge request description.")
    parser.add_argument("--target-branch", help="Target branch for MR.")
    parser.add_argument("--branch-source-ref", help="Source ref used to create the branch.")
    parser.add_argument("--branch-name", help="Explicit branch name.")
    parser.add_argument("--branch-suffix", help="Optional suffix used when branch name is auto-generated.")

    parser.add_argument("--commit-type", choices=["feature", "fix", "docs", "style", "refactor", "test", "chore"])
    parser.add_argument("--commit-scope", help="Optional commit scope.")
    parser.add_argument("--commit-subject", help="Chinese commit subject.")
    parser.add_argument("--auto-stage", action="store_true", help="Run git add -A before commit.")
    parser.add_argument("--push", action="store_true", help="Push after commit.")

    return parser.parse_args()


def run_command(cmd, capture_output=False):
    return subprocess.run(
        cmd,
        check=True,
        text=True,
        stdout=subprocess.PIPE if capture_output else None,
        stderr=subprocess.PIPE if capture_output else None,
    )


def ensure_commit_args(args):
    if args.commit_scope and not args.commit_type:
        raise SystemExit("传入 --commit-scope 时必须同时传入 --commit-type")
    if args.commit_type and not args.commit_subject:
        raise SystemExit("传入 --commit-type 时必须同时传入 --commit-subject")
    if not args.commit_type and args.commit_subject:
        raise SystemExit("传入 --commit-subject 时必须同时传入 --commit-type")


def build_create_command(args):
    cmd = [
        sys.executable,
        str(SCRIPT_DIR / "create_issue_and_mr.py"),
        "--env-file",
        args.env_file,
        "--issue-title",
        args.issue_title,
    ]

    optional_pairs = [
        ("--issue-description", args.issue_description),
        ("--issue-description-file", args.issue_description_file),
        ("--mr-title", args.mr_title),
        ("--mr-description", args.mr_description),
        ("--mr-description-file", args.mr_description_file),
        ("--target-branch", args.target_branch),
        ("--branch-source-ref", args.branch_source_ref),
        ("--branch-name", args.branch_name),
        ("--branch-suffix", args.branch_suffix),
    ]
    for flag, value in optional_pairs:
        if value:
            cmd.extend([flag, value])
    return cmd


def build_message_command(args):
    cmd = [
        sys.executable,
        str(SCRIPT_DIR / "generate_commit_message.py"),
        "--type",
        args.commit_type,
        "--subject",
        args.commit_subject,
    ]
    if args.commit_scope:
        cmd.extend(["--scope", args.commit_scope])
    return cmd


def has_staged_changes():
    result = subprocess.run(["git", "diff", "--cached", "--quiet"], check=False)
    return result.returncode != 0


def main():
    args = parse_args()
    ensure_commit_args(args)

    with tempfile.NamedTemporaryFile("w+", encoding="utf-8", suffix=".json", delete=True) as handle:
        create_result = run_command(build_create_command(args), capture_output=True)
        handle.write(create_result.stdout)
        handle.flush()
        payload = json.loads(create_result.stdout)

    branch_name = payload["branch"]
    issue_url = payload["issue"]["web_url"]
    mr_url = payload["mr"]["web_url"]

    # Switch after branch creation so the commit message can pick up the issue id from the branch name.
    run_command([sys.executable, str(SCRIPT_DIR / "switch_local_branch.py"), branch_name])

    commit_message = ""
    if args.commit_type:
        if args.auto_stage:
            run_command(["git", "add", "-A"])

        if not has_staged_changes():
            raise SystemExit("没有已暂存的变更可提交；如需自动暂存请传 --auto-stage")

        commit_message = run_command(build_message_command(args), capture_output=True).stdout.strip()
        run_command(["git", "commit", "-m", commit_message])

        if args.push:
            run_command(["git", "push", "-u", "origin", branch_name])

    print(f"issue_url={issue_url}")
    print(f"mr_url={mr_url}")
    print(f"branch={branch_name}")
    if commit_message:
        print(f"commit_message={commit_message}")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from error
