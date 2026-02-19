import os
import time
import re
import requests
from git import Repo


def create_branch_name(team: str, leader: str) -> str:
    base = f"{team}_{leader}_AI_Fix"
    name = re.sub(r"\s+", "_", base).upper()
    return name


def create_branch_and_commit(repo_path: str, branch: str, commit_message: str, files: list):
    repo = Repo(repo_path)
    # never touch main directly
    current = repo.active_branch.name if not repo.head.is_detached else "HEAD"
    if current == "main" or branch.lower() == "main":
        raise RuntimeError("refusing to operate on main branch")

    # create or checkout branch
    if branch in repo.heads:
        repo.heads[branch].checkout()
    else:
        repo.git.checkout("-b", branch)

    # stage files and commit
    repo.index.add(files)
    repo.index.commit(commit_message)

    # push
    origin = repo.remotes.origin
    gh_token = os.environ.get("GITHUB_TOKEN")
    if gh_token:
        # temporarily set remote url with token to allow push in CI environment
        url = origin.url
        # if https remote, insert token
        if url.startswith("https://") and "@" not in url:
            secure = url.replace("https://", f"https://{gh_token}@")
            origin.set_url(secure)
            try:
                origin.push(refspec=f"{branch}:{branch}")
            finally:
                origin.set_url(url)
        else:
            origin.push(refspec=f"{branch}:{branch}")
    else:
        origin.push(refspec=f"{branch}:{branch}")


def monitor_github_actions(owner: str, repo: str, branch: str, github_token: str = None, timeout: int = 300) -> str:
    """Poll GitHub Actions for the branch. Returns 'success'|'failure'|'unknown'"""
    if not github_token:
        return "unknown"
    headers = {"Authorization": f"token {github_token}", "Accept": "application/vnd.github.v3+json"}
    url = f"https://api.github.com/repos/{owner}/{repo}/actions/runs?branch={branch}&per_page=5"
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            r = requests.get(url, headers=headers, timeout=10)
            if r.status_code != 200:
                time.sleep(2)
                continue
            data = r.json()
            runs = data.get("workflow_runs", [])
            if not runs:
                time.sleep(2)
                continue
            latest = runs[0]
            status = latest.get("status")
            conclusion = latest.get("conclusion")
            if status == "completed":
                return conclusion or "failure"
        except Exception:
            pass
        time.sleep(3)
    return "timeout"
