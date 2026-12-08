"""Normalize authorized files locally. Text payloads are always inert."""
import hashlib
import json
import math
import os
import re
import sqlite3
import zipfile
from datetime import datetime, timezone
from pathlib import Path

LIMIT = 64 * 1024 * 1024
PROVIDERS = ("chatgpt", "claude")


class MirrorError(ValueError):
    """User-facing message with no untrusted input interpolated."""


class ImportProblem(MirrorError):
    messages = {
        "schema_unknown": "Formato de exportación desconocido. Revisá el origen elegido y la estructura JSON.",
        "incomplete_file": "Archivo incompleto o JSON dañado. Terminá la copia y volvé a importar.",
        "missing_parts": "Faltan partes numeradas o se mezclaron exportaciones. Reuní las partes del mismo export.",
    }

    def __init__(self, code):
        self.code = code
        super().__init__(self.messages[code])


def issue_code(exc):
    return exc.code if isinstance(exc, ImportProblem) else "check_format_permission_or_incomplete_copy"


def require(ok, message):
    if not ok:
        raise MirrorError(message)


def instant(value):
    if value is None:
        return None
    if type(value) in (int, float) and math.isfinite(value):
        dt = datetime.fromtimestamp(value, timezone.utc)
    else:
        require(isinstance(value, str), "Fecha inválida.")
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        require(dt.tzinfo is not None, "La fecha necesita zona horaria.")
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds")


def digest(parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def event(source, kind, thread, message, role, when, body):
    require(all(isinstance(x, str) and 0 < len(x.strip()) <= 512 for x in (thread, message)),
            "Falta el identificador de procedencia.")
    require(isinstance(body, str) and 0 < len(body.strip()) <= 500_000, "Texto vacío o demasiado largo.")
    return {"id": digest([source, kind, thread, message]), "source": source, "kind": kind,
            "thread": thread, "message": message, "role": role, "at": instant(when), "text": body.strip()}


def member_names(archive):
    require(len(archive.infolist()) <= 20000, "Demasiadas entradas ZIP.")
    files = [i for i in archive.infolist() if re.fullmatch(r"(?:[^/]+/)*conversations(?:-\d+)?\.json", i.filename)]
    if not files:
        raise ImportProblem("schema_unknown")
    require(sum(i.file_size for i in files) <= LIMIT, "Contenido JSON del ZIP demasiado grande.")
    require(len({i.filename for i in files}) == len(files), "ZIP con nombres repetidos.")
    indices = [re.search(r"conversations-(\d+)\.json$", i.filename) for i in files]
    if len(files) > 1 and not any(indices):
        raise ImportProblem("missing_parts")
    if any(indices):
        numbers = sorted(int(m[1]) for m in indices if m)
        if (not all(indices) or numbers[0] not in (0,1) or
                any(b != a+1 for a,b in zip(numbers,numbers[1:])) or
                len({Path(i.filename).parent for i in files}) != 1):
            raise ImportProblem("missing_parts")
    return sorted(files, key=lambda i: i.filename)


def histories(path, provider, skipped, snapshots, observed, filename=None):
    name = filename or (Path(path).name if not hasattr(path, "read") else "")
    standalone = bool(re.fullmatch(r"conversations-\d+\.json", name))
    if standalone:
        skipped["standalone_part"] += 1
    def parse(data):
        if not isinstance(data,list):
            raise ImportProblem("schema_unknown")
        for conv in data:
            if not isinstance(conv, dict):
                raise ImportProblem("schema_unknown")
            thread = (conv.get("conversation_id") or conv.get("id")) if provider == "chatgpt" else conv.get("uuid")
            if not isinstance(thread,str) or not thread.strip():
                raise ImportProblem("schema_unknown")
            required_key = "mapping" if provider == "chatgpt" else "chat_messages"
            if not isinstance(conv.get(required_key), dict if provider == "chatgpt" else list):
                raise ImportProblem("schema_unknown")
            if not standalone:
                snapshots.add((provider, thread))
            elif provider == "chatgpt":
                # Reconcile explicitly supplied nodes, including a previous active branch.
                for node_id, node in conv["mapping"].items():
                    message = node.get("message")
                    if message:
                        observed.add(digest([provider, "history", thread, message.get("id") or node_id]))
            else:
                for message in conv["chat_messages"]:
                    if message.get("uuid"):
                        observed.add(digest([provider, "history", thread, message["uuid"]]))
            if provider == "chatgpt":
                yield from chatgpt(conv, skipped)
            else:
                yield from claude(conv, skipped)
    require(file_size(path) <= 256 * 1024 * 1024, "Archivo superior a 256 MiB. Elegí los JSON por separado.")
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            members = member_names(z)
            skipped["archive_members_ignored"] += sum(not i.is_dir() for i in z.infolist()) - len(members)
            for info in members:
                yield from parse(json.loads(z.read(info)))
    else:
        yield from parse(json.loads(limited(path)))


def file_size(path):
    if hasattr(path, "getbuffer"):
        return path.getbuffer().nbytes
    return os.fstat(path.fileno()).st_size if hasattr(path, "read") else Path(path).stat().st_size


def limited(path):
    if hasattr(path, "read"):
        path.seek(0)
        raw = path.read(LIMIT + 1)
    else:
        with Path(path).open("rb") as file:
            raw = file.read(LIMIT + 1)
    require(len(raw) <= LIMIT, "Archivo demasiado grande.")
    return raw


def chatgpt(conv, skipped):
    thread = conv.get("conversation_id") or conv.get("id")
    nodes = conv.get("mapping")
    require(isinstance(nodes, dict), "Falta mapping de ChatGPT.")
    current = conv.get("current_node")
    if current is None and nodes:
        parents = {v.get("parent") for v in nodes.values() if isinstance(v, dict)}
        leaves = set(nodes) - parents
        require(len(leaves) == 1, "Ramas ambiguas sin current_node.")
        current = leaves.pop()
    seen = set()
    branch = []
    while current is not None:
        require(current in nodes and current not in seen, "Rama inválida.")
        seen.add(current)
        node = nodes[current]
        branch.append((current, node))
        current = node.get("parent")
    skipped["inactive_nodes"] += len(nodes) - len(seen)
    for node_id, node in reversed(branch):
        msg = node.get("message")
        if not msg:
            continue
        role = msg.get("author", {}).get("role")
        metadata = msg.get("metadata") or {}
        if metadata.get("is_visually_hidden_from_conversation") or msg.get("recipient") not in (None, "all"):
            skipped["hidden_or_directed"] += 1
            continue
        content = msg.get("content", {})
        if role not in ("user", "assistant") or content.get("content_type") not in ("text", "multimodal_text"):
            skipped["other_messages"] += 1
            continue
        parts = content.get("parts", [])
        if not isinstance(parts,list):
            raise ImportProblem("schema_unknown")
        skipped["nontext_blocks"] += sum(not isinstance(x,str) for x in parts)
        attachments = metadata.get("attachments", [])
        if isinstance(attachments,list):
            skipped["attachment_entries"] += len(attachments)
        body = "\n".join(x for x in parts if isinstance(x, str)).strip()
        if body:
            yield event("chatgpt", "history", thread, msg.get("id") or node_id, role, msg.get("create_time"), body)
        else:
            skipped["other_messages"] += 1


def claude(conv, skipped):
    messages = conv.get("chat_messages")
    require(isinstance(messages, list), "Falta chat_messages de Claude.")
    for msg in messages:
        role = {"human": "user", "assistant": "assistant"}.get(msg.get("sender"))
        blocks = msg.get("content") or []
        if not isinstance(blocks,list):
            raise ImportProblem("schema_unknown")
        skipped["attachment_entries"] += sum(len(msg[k]) for k in ("attachments","files") if isinstance(msg.get(k),list))
        skipped["nontext_blocks"] += sum(not isinstance(b,dict) or b.get("type") != "text" for b in blocks)
        body = "\n".join(b["text"] for b in blocks if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str))
        if not blocks:
            body = msg.get("text")
        if role and isinstance(body, str) and body.strip():
            yield event("claude", "history", conv.get("uuid"), msg.get("uuid"), role, msg.get("created_at"), body)
        else:
            skipped["other_messages"] += 1


def memories(path, provider, filename=None):
    name = filename.lower() if filename else Path(path).name.lower()
    require(file_size(path) <= 256 * 1024 * 1024, "Archivo superior a 256 MiB. Elegí los JSON por separado.")
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            matches = [i for i in archive.infolist() if Path(i.filename).name.lower() in
                       ("memories.json", "memory.json", "memories.txt", "memory.txt", "memories.md", "memory.md")]
            require(len(matches) == 1 and matches[0].file_size <= LIMIT, "Elegí un archivo de memoria específico.")
            name = matches[0].filename.lower()
            raw = archive.read(matches[0]).decode("utf-8-sig")
    else:
        raw = limited(path).decode("utf-8-sig")
    if name.endswith(".json"):
        data = json.loads(raw)
        entries = data.get("memories", [data]) if isinstance(data, dict) else data
        require(isinstance(entries, list), "Se esperaba una lista o el campo memories.")
    else:
        entries = [raw]
    for item in entries:
        if provider == "claude" and isinstance(item, dict) and ("conversations_memory" in item or "project_memories" in item):
            summary = item.get("conversations_memory")
            if summary:
                yield event(provider, "memory", "saved-memory", "overview", "summary", None, summary)
            projects = item.get("project_memories") or {}
            require(isinstance(projects, dict), "Formato de memorias de proyecto desconocido.")
            for project, body in projects.items():
                if isinstance(body, dict):
                    body = body.get("memory") or body.get("text")
                if body:
                    yield event(provider, "memory", project, "overview", "summary", None, body)
            continue
        if isinstance(item, str):
            item = {"text": item}
        require(isinstance(item, dict), "Memoria inválida.")
        body = item.get("text") or item.get("content") or item.get("memory")
        require(isinstance(body, str) and body.strip(), "Falta el texto de la memoria.")
        mid = item.get("id") or digest([body.strip()])
        yield event(provider, "memory", "saved-memory", str(mid), "summary", item.get("created_at"), body)


def selection(data):
    require(data.get("schema") == "mirror.selection.v1" and data.get("source") in PROVIDERS
            and data.get("own_words") is True, "Sólo se admiten selecciones confirmadas como propias.")
    require(isinstance(data.get("text"), str) and len(data["text"]) <= 16000, "Selección demasiado larga.")
    when = instant(data.get("at"))
    msg = data.get("message") or digest([data["text"].strip(), when])
    return event(data["source"], "selection", data.get("thread"), msg, "user", when, data["text"])


def legacy(path):
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    db = sqlite3.connect(uri, uri=True)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        require(db.execute("SELECT type FROM sqlite_master WHERE name='notes'").fetchone() == ("table",),
                "Falta la tabla notes de v0.2.")
        for mid, at, kind, body in db.execute("SELECT id,created,kind,body FROM notes"):
            yield event("mirror-v0.2", "note", "legacy-notes", str(mid), "user", at, body)
    finally:
        db.close()
