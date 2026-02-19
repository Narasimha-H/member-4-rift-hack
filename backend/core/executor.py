import os
import shutil
import time
import asyncio
from pathlib import Path
from typing import Optional

from agents import repo_analyzer, test_runner, bug_classifier, fix_generator, git_manager, verification_agent
from core import error_parser, retry_controller

_update_callback = None

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "workspaces"))
os.makedirs(WORKSPACE_ROOT, exist_ok=True)


def _now_ts():
    return int(time.time())


def _update_job(job_id: str, patch: dict):
    if _update_callback:
        # schedule onto event loop
        try:
            coro = _update_callback(job_id, patch)
            if asyncio.iscoroutine(coro):
                asyncio.create_task(coro)
        except Exception:
            pass


def _register_update_callback(cb):
    global _update_callback
    _update_callback = cb


async def run_job(job_id: str, req: dict):
    start_ts = _now_ts()
    repo_url = req["repository"]
    retry_limit = int(req.get("retry_limit", 5))
    team = req.get("team_name", "TEAM")
    leader = req.get("leader_name", "LEAD")

    workspace = os.path.join(WORKSPACE_ROOT, job_id)
    if os.path.exists(workspace):
        shutil.rmtree(workspace)
    os.makedirs(workspace, exist_ok=True)

    # record timeline
    timeline = []
    _update_job(job_id, {"timeline": timeline})

    # Clone repository
    try:
        repo_path = repo_analyzer.clone_repo(repo_url, workspace)
        timeline.append({"ts": _now_ts(), "event": "cloned_repository", "path": repo_path})
        _update_job(job_id, {"timeline": timeline})
    except Exception as e:
        _update_job(job_id, {"status": "FAILED", "timeline": timeline + [{"ts": _now_ts(), "event": "clone_failed", "detail": str(e)}]})
        return

    # detect tests
    tests = repo_analyzer.discover_tests(repo_path)
    if not tests:
        _update_job(job_id, {"status": "FAILED", "timeline": timeline + [{"ts": _now_ts(), "event": "no_tests_found"}], "ci_status": "FAILED"})
        return

    iterations = 0
    fixes_applied = 0
    total_failures = 0
    ci_status = "PENDING"
    fixes = []

    while iterations < retry_limit:
        iterations += 1
        _update_job(job_id, {"iterations": iterations, "timeline": timeline})

        # run tests inside Docker sandbox
        timeline.append({"ts": _now_ts(), "event": "test_run_started", "iteration": iterations})
        _update_job(job_id, {"timeline": timeline})

        tr = test_runner.run_pytest_in_docker(repo_path, timeout=300)
        timeline.append({"ts": _now_ts(), "event": "test_run_finished", "iteration": iterations, "returncode": tr["returncode"]})
        _update_job(job_id, {"timeline": timeline})

        parsed = error_parser.parse_pytest_output(tr["output"]) if tr["returncode"] != 0 else []
        if not parsed:
            # tests passed
            ci_status = "PASSED"
            _update_job(job_id, {"status": "COMPLETED", "ci_status": ci_status, "fixes_applied": fixes_applied, "total_failures": total_failures, "branch": "", "fixes": fixes, "timeline": timeline})
            break

        total_failures = len(parsed)
        _update_job(job_id, {"total_failures": total_failures})

        # classify first failure (one commit per iteration)
        failure = parsed[0]
        classification = bug_classifier.classify_failure(failure)
        timeline.append({"ts": _now_ts(), "event": "failure_classified", "iteration": iterations, "classification": classification})
        _update_job(job_id, {"timeline": timeline})

        # generate fix
        fix = fix_generator.generate_fix(failure, repo_path)
        if not fix or not fix.get("applied"):
            timeline.append({"ts": _now_ts(), "event": "fix_failed", "iteration": iterations, "detail": fix})
            _update_job(job_id, {"status": "FAILED", "timeline": timeline, "ci_status": "FAILED"})
            return

        fixes_applied += 1
        fixes.append({"iteration": iterations, **fix})
        _update_job(job_id, {"fixes_applied": fixes_applied, "fixes": fixes})

        # git commit & push
        branch = git_manager.create_branch_name(team, leader)
        commit_msg = f"[AI-AGENT] {fix.get('description','autofix')}"
        git_manager.create_branch_and_commit(repo_path, branch, commit_msg, [fix["file"]])
        timeline.append({"ts": _now_ts(), "event": "pushed_fix", "iteration": iterations, "branch": branch})
        _update_job(job_id, {"branch": branch, "timeline": timeline})

        # monitor GitHub Actions for the pushed branch
        repo_owner, repo_name = repo_analyzer.parse_github_owner_repo(repo_url)
        gh_token = os.environ.get("GITHUB_TOKEN")
        ci_result = git_manager.monitor_github_actions(repo_owner, repo_name, branch, gh_token, timeout=300)
        timeline.append({"ts": _now_ts(), "event": "ci_result", "iteration": iterations, "result": ci_result})
        _update_job(job_id, {"timeline": timeline, "ci_status": "PASSED" if ci_result == "success" else "FAILED"})

        # re-run tests locally in the sandbox
        tr_after = test_runner.run_pytest_in_docker(repo_path, timeout=300)
        parsed_after = error_parser.parse_pytest_output(tr_after["output"]) if tr_after["returncode"] != 0 else []
        timeline.append({"ts": _now_ts(), "event": "post_fix_test_run", "iteration": iterations, "returncode": tr_after["returncode"]})
        _update_job(job_id, {"timeline": timeline})

        if not parsed_after:
            ci_status = "PASSED"
            _update_job(job_id, {"status": "COMPLETED", "ci_status": ci_status, "fixes_applied": fixes_applied, "total_failures": 0, "branch": branch, "fixes": fixes, "timeline": timeline})
            break

        # still failing — continue to next iteration
        timeline.append({"ts": _now_ts(), "event": "still_failing", "iteration": iterations, "remaining_failures": len(parsed_after)})
        _update_job(job_id, {"timeline": timeline})

    else:
        # exhausted retries
        _update_job(job_id, {"status": "FAILED", "ci_status": "FAILED", "timeline": timeline})

    # scoring
    elapsed = _now_ts() - start_ts
    score = 100
    if elapsed < 300:
        score += 10
    if fixes_applied > 20:
        score -= 2 * (fixes_applied - 20)
    _update_job(job_id, {"score": score})

    # cleanup workspace (keep for inspection by default)
    # shutil.rmtree(workspace, ignore_errors=True)


# expose registration function for main to call
_register_update_callback = _register_update_callback
