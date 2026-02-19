import os
import re
from git import Repo


def clone_repo(repo_url: str, dest_dir: str) -> str:
    """Clone the repository into dest_dir. Returns path to the cloned repo root."""
    Repo.clone_from(repo_url, dest_dir)
    return dest_dir


def discover_tests(repo_path: str):
    tests = []
    for root, _, files in os.walk(repo_path):
        for f in files:
            if f.startswith("test_") and f.endswith(".py") or f.endswith("_test.py"):
                tests.append(os.path.join(root, f))
    return tests


def parse_github_owner_repo(repo_url: str):
    # supports git@github.com:owner/repo.git or https://github.com/owner/repo(.git)
    m = re.search(r"github.com[:/](?P<owner>[^/]+)/(?P<repo>[^/.]+)", repo_url)
    if not m:
        return None, None
    return m.group('owner'), m.group('repo')
