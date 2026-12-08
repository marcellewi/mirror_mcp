"""Explicit per-profile drop folders. Only immediate regular files are candidates."""
import collections
import os
import stat
import zipfile
from pathlib import Path
from types import SimpleNamespace

from formats import digest, require
from intake import apply_import, record
from vault import private_dir

KINDS = ("chatgpt", "claude", "chatgpt-memory", "claude-memory", "selection")
EXTENSIONS = {"chatgpt": {".json", ".zip"}, "claude": {".json", ".zip"}, "selection": {".json"}}
MEMORY_EXTENSIONS = {".txt", ".md", ".json", ".zip"}
INPUT_ERRORS = (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError,
                OSError, zipfile.BadZipFile, NotImplementedError, RuntimeError)


def folder(vault, kind):
    require(kind in KINDS, "Tipo de bandeja inválido.")
    return vault.file.parent / (vault.profile + ".inbox." + kind)


def identity(info):
    return [info.st_dev, info.st_ino]


def signature(info):
    return [*identity(info), info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def configure_inbox(vault, kind, enabled):
    path = folder(vault, kind)
    with vault.transaction(write=True) as state:
        configs = state.setdefault("inboxes", {})
        if enabled:
            private_dir(path)
            configs[kind] = identity(path.lstat())
        else:
            configs.pop(kind, None)
        return {"kind": kind, "enabled": enabled, "directory": str(path) if enabled else None}


def summary(state):
    return {"count": len(state["events"]), "grants": state["grants"], "schedule": state["schedule"],
            "last_run": state.get("last_run"),
            "inboxes": sorted(state.get("inboxes", {})), "recent_imports": state.get("recent_imports", [])}


def read_one(vault, kind, directory, expected, filename, retry):
    key = digest([kind, filename])
    stamp = None
    try:
        with vault.transaction(write=True) as state:
            if state.get("inboxes", {}).get(kind) != expected:
                return "revoked"
            flags = os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW
            with os.fdopen(os.open(filename, flags, dir_fd=directory), "rb") as stream:
                info = os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid():
                    return "ignored"
                stamp = signature(info)
                receipts = state.setdefault("receipts", {})
                old = receipts.get(key, {})
                if old.get("signature") == stamp and (old.get("ok") or not retry):
                    return "unchanged"
                apply_import(state, SimpleNamespace(cmd="import", kind=kind, file=stream, filename=filename))
                require(signature(os.fstat(stream.fileno())) == stamp, "Archivo en escritura.")
                receipts[key] = {"signature": stamp, "ok": True}
                return "imported"
    except INPUT_ERRORS:
        # The failed transaction rolled back every event. Persist a bounded content-free status.
        with vault.transaction(write=True) as state:
            if state.get("inboxes", {}).get(kind) == expected:
                if stamp:
                    state.setdefault("receipts", {})[key] = {"signature": stamp, "ok": False}
                record(state, kind, "check_format_permission_or_incomplete_copy")
        return "rejected"


def scan(vault, retry=False):
    with vault.transaction() as state:
        configs = dict(state.get("inboxes", {}))
    totals = collections.Counter()
    for kind, expected in configs.items():
        try:
            directory = os.open(folder(vault, kind), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                current = os.fstat(directory)
                require(identity(current) == expected and current.st_uid == os.getuid() and not current.st_mode & 0o077,
                        "Cambió la carpeta autorizada.")
                files = []
                for name in os.listdir(directory):
                    if name.startswith(".") or Path(name).suffix.lower() not in EXTENSIONS.get(kind, MEMORY_EXTENSIONS):
                        continue
                    try:
                        info = os.stat(name, dir_fd=directory, follow_symlinks=False)
                    except FileNotFoundError:
                        continue
                    if stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid():
                        files.append((info.st_mtime_ns, name))
                for _, name in sorted(files):
                    totals[read_one(vault, kind, directory, expected, name, retry)] += 1
            finally:
                os.close(directory)
        except (OSError, ValueError):
            totals["folder_unavailable"] += 1
            with vault.transaction(write=True) as state:
                last = state.get("recent_imports", [])[-1:]
                if state.get("inboxes", {}).get(kind) == expected and not any(
                        r["kind"] == kind and r["status"] == "folder_unavailable" for r in last):
                    record(state, kind, "folder_unavailable")
    return dict(totals)
