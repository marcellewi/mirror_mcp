"""The single commit path for manual imports, selections and inbox imports."""
import collections
import json
import sys
import zipfile
from datetime import datetime, timezone
from formats import ImportProblem, PROVIDERS, histories, legacy, limited, memories, require, selection


def load_rows(args, skipped, snapshots, observed):
    if args.cmd == "capture":
        return [selection({"schema": "mirror.selection.v1", "source": args.provider, "thread": args.thread,
                           "message": args.message, "at": args.at, "own_words": args.own_words,
                           "text": sys.stdin.read(16001)})]
    if args.kind in PROVIDERS:
        return histories(args.file, args.kind, skipped, snapshots, observed, getattr(args,"filename",None))
    if args.kind == "selection":
        return [selection(json.loads(limited(args.file)))]
    if args.kind == "legacy":
        return legacy(args.file)
    return memories(args.file, args.kind.split("-")[0], getattr(args, "filename", None))


def merge_rows(state, rows, skipped, snapshots, observed=()):
    counts = {"added": 0, "updated": 0, "unchanged": 0, "retired": 0}
    seen = set()
    deleted = set(state.get("deleted", []))
    events = state["events"]
    cited = {fact["id"] for fact in (state.get("insight") or {}).get("evidence", [])}
    invalidated = False
    for row in rows:
        if row["kind"] == "selection":
            require(row["source"] in state["grants"], "Captura deshabilitada para este proveedor.")
        key = row["id"]
        if key in deleted:
            skipped["previously_deleted"] += 1
            continue
        old = events.get(key)
        require(key not in seen or old == row, "Dos versiones del mismo mensaje en el archivo.")
        seen.add(key)
        counts["unchanged" if old == row else "updated" if old else "added"] += 1
        if key in cited and old != row:
            invalidated = True
        events[key] = row
    # Refresh only conversations present in this explicit snapshot.
    retired = [k for k, r in events.items() if r["kind"] == "history" and
               ((r["source"], r["thread"]) in snapshots or k in observed) and k not in seen]
    for k in retired:
        del events[k]
    counts["retired"] = len(retired)
    if invalidated or cited.intersection(retired):
        state["insight"] = None
    return counts | {"skipped": dict(skipped)}


def record(state, kind, status, counts=None):
    recent = state.setdefault("recent_imports", [])
    recent.append({"at": datetime.now(timezone.utc).isoformat(), "kind": kind,
                   "status": status, "counts": counts or {}})
    del recent[:-12]


def apply_import(state, args):
    skipped = collections.Counter()
    snapshots = set()
    try:
        observed = set()
        rows = load_rows(args, skipped, snapshots, observed)
        result = merge_rows(state, rows, skipped, snapshots, observed)
    except (json.JSONDecodeError, UnicodeDecodeError, zipfile.BadZipFile, EOFError) as exc:
        raise ImportProblem("incomplete_file") from exc
    except (AttributeError, TypeError, KeyError) as exc:
        raise ImportProblem("schema_unknown") from exc
    record(state, args.provider if args.cmd == "capture" else args.kind, "imported", result)
    return result


def ingest(vault, args):
    with vault.transaction(write=True) as state:
        return apply_import(state, args)
