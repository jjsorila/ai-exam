"""Request a bounded source edit. Only the trusted harness writes candidate files."""
import json
import os
import re
import ast
from hashlib import sha256
from pathlib import Path
from urllib.request import Request, urlopen


def checked(root, name):
    path = root / name
    if Path(name).is_absolute() or ".." in Path(name).parts or root.resolve() not in path.resolve().parents:
        raise ValueError("invalid target")
    if any(p.is_symlink() for p in [path, *path.parents] if p != root.parent):
        raise ValueError("symbolic link")
    return path


def windows(root, findings):
    result = {}
    sensitive = {(f["path"], n) for f in findings if f["tool"] == "gitleaks"
                 for n in range(f["line"], f.get("end_line", f["line"]) + 1)}
    for item in findings:
        name = item["path"]
        if not name.endswith(".py") or any(p.startswith(".") or p in {"tests", "hooks"}
                                           for p in Path(name).parts):
            continue
        if Path(name).name.startswith("test_") or Path(name).stem.endswith("_test"):
            continue
        path = checked(root, name)
        lines = path.read_bytes().decode().splitlines()
        n = item.get("line")
        if not isinstance(n, int) or not 1 <= n <= len(lines):
            continue
        key = (name, n)
        entry = result.setdefault(key, {"path": name, "line": n, "text": lines[n-1], "hints": [],
                                        "_digest": sha256(lines[n-1].encode()).hexdigest()})
        entry["hints"].append(item["hint"])
        if key not in sensitive and item["tool"] == "semgrep" and item["rule"].endswith("inventory-parameterize-query"):
            entry["hints"].append("Keep the whole return expression including fetchone()[0]. "
                                  "For SQLite use ? in the SQL and pass the existing expression "
                                  "as a one-element tuple, for example execute('SELECT ?', (1,)). "
                                  "Retain the original table and column names.")
            # Constant interpolation can also be removed altogether without changing query semantics.
            line = lines[n-1]
            try:
                tree = ast.parse(line.lstrip())
            except SyntaxError:
                tree = None
            if tree:
                for node in ast.walk(tree):
                    if isinstance(node, ast.JoinedStr) and all(
                        isinstance(x, ast.Constant) or (
                            isinstance(x, ast.FormattedValue) and x.conversion == -1
                            and x.format_spec is None and isinstance(x.value, ast.Constant)
                            and type(x.value.value) is int) for x in node.values
                    ):
                        literal = "".join(str(x.value.value) if isinstance(x, ast.FormattedValue)
                                          else str(x.value) for x in node.values)
                        entry["hints"].append("All substitutions are fixed constants. Replace ONLY "
                                              "the f-string with the plain literal " + repr(literal)
                                              + " and keep the single execute argument.")
                        original = ast.get_source_segment(line.lstrip(), node)
                        if original and line.count(original) == 1:
                            entry["suggested_lines"] = [line.replace(original, repr(literal))]
        if item.get("rule") == "python:S1481" and key not in sensitive:
            entry["suggested_lines"] = []
        if key in sensitive:
            var = re.match(r"^(\s*[A-Za-z_]\w*\s*=)", lines[n-1])
            entry["text"] = (var[1] if var else "") + " [REDACTED]"
            if var:
                name = var[1].split("=")[0].strip()
                entry["hints"].append(f"Preserve the assignment. Use {name} = __import__('os').getenv('{name}').")
                entry["suggested_lines"] = [var[1] + f" __import__('os').getenv('{name}')"]
    return list(result.values())


def propose(slots, retry):
    # Give each source window its own schema field. Numeric slots were easy to mix up
    # when a small local model repaired several findings in the same file.
    names = [f"{s['path']}:{s['line']}" for s in slots]
    properties = {name: {"type": "array", "items": {"type": "string"}, "maxItems": 15}
                  for name in names}
    schema = {"type": "object", "additionalProperties": False,
              "properties": properties, "required": names}
    visible = {name: {k: v for k, v in slot.items() if k in ("text", "hints", "suggested_lines")}
               for name, slot in zip(names, slots)}
    instruction = ("Return a JSON object keyed by the exact file:line names below. "
                   "For each key return complete replacement Python lines for that line only, preserving indentation. "
                   "Copy suggested_lines when they solve that finding. An empty array removes that line. "
                   "Keep application behavior and variable names.\n")
    payload = {"model": os.environ["EXAM_MODEL"], "stream": False, "format": schema,
               "options": {"temperature": 0, "num_predict": 900},
               "prompt": instruction + json.dumps({"windows": visible, "previous_errors": retry})}
    request = Request("http://127.0.0.1:11434/api/generate", json.dumps(payload).encode(),
                      {"Content-Type": "application/json"})
    with urlopen(request, timeout=300) as response:
        replacements = json.loads(json.load(response)["response"])
    if not isinstance(replacements, dict) or set(replacements) != set(names):
        raise ValueError("invalid slot")
    return {"edits": [{"slot": i, "lines": replacements[name]} for i, name in enumerate(names)]}


def apply(root, slots, patch):
    changes = {}
    seen = set()
    edits = patch.get("edits") if isinstance(patch, dict) else None
    if not isinstance(edits, list) or not edits:
        raise ValueError("expected edits")
    for edit in edits:
        idx = edit["slot"]
        if type(idx) is not int or not 0 <= idx < len(slots) or idx in seen:
            raise ValueError("invalid slot")
        seen.add(idx)
        new = edit["lines"]
        if not isinstance(new, list) or len(new) > 15 or any(
                not isinstance(x, str) or len(x) > 500 or any(c in x for c in "\r\n\0") for x in new):
            raise ValueError("invalid replacement lines")
        slot = slots[idx]
        current = checked(root, slot["path"]).read_bytes().decode().splitlines()[slot["line"] - 1]
        if sha256(current.encode()).hexdigest() != slot["_digest"]:
            raise ValueError("source window changed")
        if "[REDACTED]" in slot["text"] and "=" in slot["text"]:
            lhs = slot["text"].split("=", 1)[0].strip()
            new = [line for line in new if line.strip()]
            if len(new) != 1 or not re.match(re.escape(lhs) + r"\s*=(?!=)", new[0].lstrip()):
                raise ValueError("redacted assignment must keep its name")
            new = [current[:len(current) - len(current.lstrip())] + new[0].lstrip()]
        changes.setdefault(slot["path"], []).append((slot["line"] - 1, new))
    for name, parts in changes.items():
        path = checked(root, name)
        lines = path.read_bytes().decode().splitlines(keepends=True)
        for n, replacement in sorted(parts, reverse=True):
            newline = "\r\n" if lines[n].endswith("\r\n") else "\n"
            text = newline.join(replacement)
            if replacement and lines[n].endswith("\n"):
                text += newline
            lines[n:n+1] = [text]
        path.write_bytes("".join(lines).encode())
