#!/usr/bin/env python3
import argparse
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from urllib.error import HTTPError


def parse_args():
    parser = argparse.ArgumentParser(description="Create GitLab issue, branch, and merge request.")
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
    return parser.parse_args()


def load_env_file(path):
    env = {}
    with open(path, "r", encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip()
    return env


def read_text_arg(text_value, file_path):
    if file_path:
        with open(file_path, "r", encoding="utf-8") as handle:
            return handle.read()
    return text_value or ""


def current_local_branch():
    result = subprocess.run(
        ["git", "branch", "--show-current"],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    branch_name = result.stdout.strip()
    if not branch_name:
        raise SystemExit("无法获取本地当前分支名，请先切换到一个本地分支")
    return branch_name


def current_project_id_from_git():
    result = subprocess.run(
        ["git", "remote", "get-url", "origin"],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    remote_url = result.stdout.strip()
    if not remote_url:
        return None

    ssh_match = re.match(r"^git@[^:]+:(.+?)(?:\.git)?$", remote_url)
    if ssh_match:
        return ssh_match.group(1)

    http_match = re.match(r"^(?:https?|ssh)://[^/]+/(.+?)(?:\.git)?$", remote_url)
    if http_match:
        return http_match.group(1)

    return None


def require_env(env, key_names):
    for key_name in key_names:
        value = env.get(key_name)
        if value:
            return value
    raise SystemExit("Missing required env var: {}".format(" or ".join(key_names)))


def resolve_project_id(env):
    project_id = current_project_id_from_git()
    if project_id:
        return project_id
    return require_env(env, ["GITLAB_PROJECT_ID"])


def encode_payload(payload):
    if payload is None:
        return None
    return urllib.parse.urlencode(payload).encode("utf-8")


def api_request(base_url, token, method, path, payload=None):
    url = "{}/api/v4/{}".format(base_url.rstrip("/"), path.lstrip("/"))
    data = encode_payload(payload)
    request = urllib.request.Request(url, data=data, method=method.upper())
    request.add_header("PRIVATE-TOKEN", token)
    if payload is not None:
        request.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(request) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")
        raise SystemExit("GitLab API request failed: {} {} {}".format(method.upper(), url, body))


def project_api_request(base_url, project_id, token, method, endpoint, payload=None):
    encoded_project = urllib.parse.quote(project_id, safe="")
    path = "projects/{}/{}".format(encoded_project, endpoint.lstrip("/"))
    return api_request(base_url, token, method, path, payload)


def get_project(base_url, project_id, token):
    encoded_project = urllib.parse.quote(project_id, safe="")
    return api_request(base_url, token, "GET", "projects/{}".format(encoded_project))


def slugify(text):
    lowered = text.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", lowered).strip("-")
    return slug or "work-item"


def build_branch_name(issue_iid, issue_title, branch_name, branch_suffix):
    if branch_name:
        return branch_name
    suffix = branch_suffix or slugify(issue_title)
    return "{}-{}".format(issue_iid, suffix)


def build_default_mr_title(issue):
    return 'Resolve "{}"'.format(issue["title"])


def ensure_issue_reference(mr_description, issue):
    close_token = "Closes #{}".format(issue["iid"])
    if close_token.lower() in mr_description.lower():
        return mr_description
    if not mr_description.strip():
        return close_token
    return "{}\n\n{}".format(mr_description.rstrip(), close_token)


def git_config_value(key):
    result = subprocess.run(
        ["git", "config", "--get", key],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    value = result.stdout.strip()
    return value or None


def lookup_users(base_url, token, search_value):
    if not search_value:
        return []
    query = urllib.parse.quote(search_value, safe="")
    return api_request(base_url, token, "GET", "users?search={}".format(query))


def match_user(users, email, name):
    normalized_email = (email or "").strip().lower()
    normalized_name = (name or "").strip().lower()
    for user in users:
        user_email = str(user.get("email", "")).strip().lower()
        public_email = str(user.get("public_email", "")).strip().lower()
        username = str(user.get("username", "")).strip().lower()
        full_name = str(user.get("name", "")).strip().lower()
        if normalized_email and normalized_email in {user_email, public_email, username}:
            return user
        if normalized_name and normalized_name in {username, full_name}:
            return user
    return None


def resolve_assignee_id(base_url, token, env):
    git_email = git_config_value("user.email")
    git_name = git_config_value("user.name")

    for search_value in [git_email, git_name]:
        matched_user = match_user(lookup_users(base_url, token, search_value), git_email, git_name)
        if matched_user:
            return matched_user.get("id")

    assignee_id = env.get("GITLAB_ASSIGNEE_ID")
    if assignee_id:
        return assignee_id
    return None


def maybe_add_assignee(payload, assignee_id):
    if assignee_id:
        payload["assignee_id"] = assignee_id


def current_upstream_branch():
    result = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if result.returncode != 0:
        return None

    upstream_ref = result.stdout.strip()
    if not upstream_ref:
        return None

    if "/" in upstream_ref:
        _, branch_name = upstream_ref.split("/", 1)
        return branch_name or None
    return upstream_ref


def resolve_target_branch(args, env, base_url, project_id, token):
    if args.target_branch:
        return args.target_branch

    upstream_branch = current_upstream_branch()
    if upstream_branch:
        return upstream_branch

    env_target_branch = env.get("GITLAB_TARGET_BRANCH")
    if env_target_branch:
        return env_target_branch

    project = get_project(base_url, project_id, token)
    default_branch = project.get("default_branch")
    if default_branch:
        return default_branch

    raise SystemExit(
        "无法确定 MR 的目标分支：本地 git 未配置 upstream，未设置 GITLAB_TARGET_BRANCH，且 GitLab 项目未返回默认分支"
    )


def main():
    args = parse_args()
    env = load_env_file(args.env_file)

    base_url = require_env(env, ["GITLAB_BASE_URL"])
    project_id = resolve_project_id(env)
    token = require_env(env, ["GITLAB_TOKEN", "GITLAB_PRIVATE_TOKEN"])
    target_branch = resolve_target_branch(args, env, base_url, project_id, token)
    branch_source_ref = args.branch_source_ref or current_local_branch()
    assignee_id = resolve_assignee_id(base_url, token, env)

    issue_description = read_text_arg(args.issue_description, args.issue_description_file)
    mr_description = read_text_arg(args.mr_description, args.mr_description_file)

    issue_payload = {
        "title": args.issue_title,
        "description": issue_description,
    }
    maybe_add_assignee(issue_payload, assignee_id)
    issue = project_api_request(base_url, project_id, token, "POST", "issues", issue_payload)

    branch_name = build_branch_name(issue["iid"], issue["title"], args.branch_name, args.branch_suffix)
    branch_payload = {
        "branch": branch_name,
        "ref": branch_source_ref,
    }
    branch = project_api_request(base_url, project_id, token, "POST", "repository/branches", branch_payload)

    mr_payload = {
        "source_branch": branch_name,
        "target_branch": target_branch,
        "title": args.mr_title or build_default_mr_title(issue),
        "description": ensure_issue_reference(mr_description, issue),
        "remove_source_branch": "true",
    }
    maybe_add_assignee(mr_payload, assignee_id)
    mr = project_api_request(base_url, project_id, token, "POST", "merge_requests", mr_payload)

    result = {
        "issue": {
            "id": issue["id"],
            "iid": issue["iid"],
            "title": issue["title"],
            "web_url": issue["web_url"],
        },
        "branch": branch["name"],
        "mr": {
            "id": mr["id"],
            "iid": mr["iid"],
            "title": mr["title"],
            "web_url": mr["web_url"],
            "source_branch": mr["source_branch"],
            "target_branch": mr["target_branch"],
        },
    }
    json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
