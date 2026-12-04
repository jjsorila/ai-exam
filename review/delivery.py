"""Publish validated file changes while preserving edits and the Git index."""
import os
import shutil
import tempfile
from pathlib import Path


def publish(baseline, snapshot, dest):
    changes = []
    for source in snapshot.rglob("*"):
        if not source.is_file():
            continue
        name = source.relative_to(snapshot)
        before = (baseline / name).read_bytes()
        after = source.read_bytes()
        if after == before:
            continue
        target = dest / name
        if (not target.is_file() or target.resolve() != dest.resolve() / name
                or target.is_symlink()):
            return str(name)
        actual = target.read_bytes()
        if actual != before:
            if actual.replace(b"\r\n", b"\n") != before.replace(b"\r\n", b"\n"):
                return str(name)
            after = after.replace(b"\r\n", b"\n")
            if b"\r\n" in actual:
                after = after.replace(b"\n", b"\r\n")
        changes.append((target, actual, after))

    def replace(target, data):
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as handle:
            temp = Path(handle.name)
        try:
            temp.write_bytes(data)
            shutil.copymode(target, temp)
            os.replace(temp, target)
        finally:
            temp.unlink(missing_ok=True)

    written = []
    try:
        for target, before, after in changes:
            if target.read_bytes() != before:
                raise OSError("concurrent edit")
            replace(target, after)
            written.append((target, before, after))
    except OSError:
        failed = target.relative_to(dest)
        for target, before, after in reversed(written):
            if target.is_file() and target.read_bytes() == after:
                replace(target, before)
        return str(failed)
    return None
