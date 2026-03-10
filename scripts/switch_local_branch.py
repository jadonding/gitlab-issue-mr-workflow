#!/usr/bin/env python3
import argparse
import subprocess
import sys


def parse_args():
    parser = argparse.ArgumentParser(description="Fetch and switch to a remote Git branch.")
    parser.add_argument("branch", help="Branch to switch to.")
    parser.add_argument("remote", nargs="?", default="origin", help="Remote name. Defaults to origin.")
    return parser.parse_args()


def run_git(*args):
    subprocess.run(["git", *args], check=True)


def local_branch_exists(branch):
    result = subprocess.run(
        ["git", "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"],
        check=False,
    )
    return result.returncode == 0


def main():
    args = parse_args()

    run_git("fetch", args.remote, args.branch)

    if local_branch_exists(args.branch):
        run_git("switch", args.branch)
        subprocess.run(
            ["git", "branch", f"--set-upstream-to={args.remote}/{args.branch}", args.branch],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return

    run_git("switch", "-c", args.branch, "--track", f"{args.remote}/{args.branch}")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from error
