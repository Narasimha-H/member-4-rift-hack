from agents import test_runner


def verify(repo_path: str) -> dict:
    return test_runner.run_pytest_in_docker(repo_path)
