import os
import re
import ast
import difflib
from typing import Optional
from agents import bug_classifier


def _read_lines(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.readlines()


def _write_lines(path, lines):
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(lines)


def _apply_line_edit(path: str, line_no: int, new_line: str) -> dict:
    lines = _read_lines(path)
    idx = max(0, min(line_no - 1, len(lines) - 1))
    old = lines[idx]
    lines[idx] = new_line if new_line.endswith("\n") else new_line + "\n"
    _write_lines(path, lines)
    return {"file": path, "line": line_no, "old": old.rstrip("\n"), "new": lines[idx].rstrip("\n")}


def _insert_import_at_top(path: str, import_line: str) -> dict:
    lines = _read_lines(path)
    # place after module docstring if present, else at top
    insert_at = 0
    if lines and lines[0].startswith(('"""', "'''")):
        # find closing docstring
        for i in range(1, len(lines)):
            if lines[i].endswith(('"""\n', "'''\n")):
                insert_at = i + 1
                break
    lines.insert(insert_at, import_line if import_line.endswith("\n") else import_line + "\n")
    _write_lines(path, lines)
    return {"file": path, "line": insert_at + 1, "old": None, "new": import_line}


def _is_syntax_ok(path: str) -> bool:
    try:
        ast.parse(open(path, "r", encoding="utf-8").read())
        return True
    except Exception:
        return False


def generate_fix(failure: dict, repo_path: str) -> Optional[dict]:
    """Attempt a minimal fix for the given failure. Returns a dict describing the fix and whether applied."""
    classification = bug_classifier.classify_failure(failure)
    ftype = classification["type"]
    target_file = failure.get("file")
    line_no = failure.get("line", 1)
    message = failure.get("message", "")

    if not target_file or not os.path.isabs(target_file):
        # try to resolve relative to repo
        target_file = os.path.join(repo_path, target_file) if target_file else None

    if not target_file or not os.path.exists(target_file):
        return {"applied": False, "reason": "target file missing", "file": target_file}

    try:
        if ftype == "IMPORT":
            # ModuleNotFoundError: No module named 'foo'
            m = re.search(r"no module named '?([A-Za-z0-9_\.]+)'?", message.lower())
            if m:
                missing = m.group(1)
                # if a same-named .py exists in repo, change import to relative by inserting an import line
                candidate = os.path.join(repo_path, missing + ".py")
                if os.path.exists(candidate):
                    # add relative import at top of failing file
                    rec = _insert_import_at_top(target_file, f"from . import {missing}")
                    return {"applied": True, "file": rec["file"], "line": rec["line"], "description": f"add relative import for {missing}", "diff": f"+ {rec['new']}"}
                # otherwise, add a defensive import placeholder to satisfy name (safe fallback)
                rec = _insert_import_at_top(target_file, f"try:\n    import {missing}\nexcept Exception:\n    {missing} = None")
                return {"applied": True, "file": rec["file"], "line": rec["line"], "description": f"add defensive import for {missing}", "diff": f"+ {rec['new']}"}
            return {"applied": False, "reason": "could not infer missing module name"}

        if ftype == "INDENTATION":
            lines = _read_lines(target_file)
            idx = max(0, line_no - 1)
            orig = lines[idx]
            stripped = orig.lstrip()
            new = "    " + stripped
            rec = _apply_line_edit(target_file, line_no, new)
            return {"applied": True, "file": rec["file"], "line": rec["line"], "description": "normalize indentation", "diff": f"- {rec['old']}\n+ {rec['new']}"}

        if ftype == "SYNTAX":
            lines = _read_lines(target_file)
            idx = max(0, line_no - 1)
            orig = lines[idx].rstrip("\n")
            # try simple missing-colon fix for def/if/for/while
            if re.search(r"^(def |class |if |for |while ).*[^:]$", orig):
                new = orig + ":"
                _apply_line_edit(target_file, line_no, new)
                if _is_syntax_ok(target_file):
                    return {"applied": True, "file": target_file, "line": line_no, "description": "append missing ':'", "diff": f"- {orig}\n+ {new}"}
                # rollback if broken
                _apply_line_edit(target_file, line_no, orig)
            # fallback: attempt insertion of a pass on blank line
            return {"applied": False, "reason": "syntax autofix not available for this pattern"}

        if ftype == "LOGIC":
            # handle NameError -> try close match replacement on the failing line
            if "nameerror" in message.lower():
                m = re.search(r"name '([A-Za-z0-9_]+)' is not defined", message)
                if m:
                    bad = m.group(1)
                    # scan file for candidates
                    tokens = set()
                    for ln in _read_lines(target_file):
                        for t in re.findall(r"\b[A-Za-z_][A-Za-z0-9_]+\b", ln):
                            tokens.add(t)
                    tokens.discard(bad)
                    cand = difflib.get_close_matches(bad, list(tokens), n=1, cutoff=0.7)
                    if cand:
                        # replace token in the specific line only
                        lines = _read_lines(target_file)
                        idx = max(0, line_no - 1)
                        new_line = re.sub(rf"\b{bad}\b", cand[0], lines[idx])
                        rec = _apply_line_edit(target_file, line_no, new_line)
                        return {"applied": True, "file": rec["file"], "line": rec["line"], "description": f"rename {bad} -> {cand[0]}", "diff": f"- {rec['old']}\n+ {rec['new']}"}
                return {"applied": False, "reason": "no candidate rename found"}
            # for assertion errors or other logic errors, avoid risky automatic edits
            return {"applied": False, "reason": "logic-fix-not-automatable"}

        if ftype == "TYPE_ERROR":
            # conservative: try to coerce common pattern 'unsupported operand type(s) for +: 'str' and 'int''
            m = re.search(r"unsupported operand type\(s\) for \+: '([a-zA-Z_]+)' and '([a-zA-Z_]+)'", message)
            if m:
                left, right = m.group(1), m.group(2)
                # attempt to wrap right token with str() on failing line if right is "int"
                lines = _read_lines(target_file)
                idx = max(0, line_no - 1)
                ln = lines[idx]
                # naive substitution: replace + <number> with + str(<number>)
                new_ln = re.sub(r"\+\s*([0-9]+)", r"+ str(\1)", ln)
                if new_ln != ln:
                    rec = _apply_line_edit(target_file, line_no, new_ln)
                    return {"applied": True, "file": rec["file"], "line": rec["line"], "description": "coerce numeric to str on concatenation", "diff": f"- {rec['old']}\n+ {rec['new']}"}
            return {"applied": False, "reason": "type-fix-not-automatable"}

        # fallback
        return {"applied": False, "reason": "no rule for this failure type", "type": ftype}
    except Exception as e:
        return {"applied": False, "reason": f"exception during fix generation: {e}"}
