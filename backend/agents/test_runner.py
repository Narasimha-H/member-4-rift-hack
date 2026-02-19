import os
import subprocess
import shlex
import tempfile
from typing import Dict

from agents import repo_analyzer


def discover_tests(repo_path: str):
    return repo_analyzer.discover_tests(repo_path)


def run_pytest_in_docker(repo_path: str, timeout: int = 300) -> Dict:
    """Run pytest inside a docker python sandbox and return dict with returncode and output."""
    # Use the official slim image so dependencies are isolated.
    cmd = (
        "docker run --rm -v \"{repo}\":/workspace -w /workspace python:3.11-slim "
        "bash -lc \"python -m pip install -q -r requirements.txt 2>/dev/null || true && python -m pip install -q pytest && pytest -q -rA\""
    ).format(repo=repo_path.replace('\\', '/'))

    try:
        proc = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
        output = (proc.stdout or "") + "\n" + (proc.stderr or "")
        return {"returncode": proc.returncode, "output": output}
    except subprocess.TimeoutExpired as e:
        return {"returncode": 124, "output": f"TIMEOUT after {timeout}s\n" + str(e)}
