import re
from typing import List


def parse_pytest_output(output: str) -> List[dict]:
    """Parse pytest textual output and return list of failure dicts with file, line, test, message, traceback."""
    failures = []
    if not output:
        return failures

    # Split into blocks by pytest failure headers (a line of underscores is common)
    blocks = re.split(r"\n_{10,}.*?_{10,}\n", output, flags=re.DOTALL)
    for blk in blocks:
        # look for a File "...", line N
        m = re.search(r'File "(?P<file>[^"]+)", line (?P<line>\d+)', blk)
        if not m:
            continue
        file_path = m.group("file")
        line = int(m.group("line"))

        # test/function name
        t = None
        tm = re.search(r"def (?P<test>test_[A-Za-z0-9_]+)", blk)
        if tm:
            t = tm.group("test")

        # capture first E   message (pytest prefixes exception lines with 'E')
        em = re.search(r"^E\s+(?P<msg>.+)$", blk, flags=re.MULTILINE)
        msg = em.group("msg").strip() if em else "(no message)"

        failures.append({
            "file": file_path,
            "line": line,
            "test": t,
            "message": msg,
            "traceback": blk.strip(),
        })
    return failures
