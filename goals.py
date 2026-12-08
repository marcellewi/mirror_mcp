"""Editable first-person goals are distinct from immutable imported provenance."""
from datetime import datetime, timezone
from uuid import uuid4

from formats import event, require


def save_goal(state, body, key="", revision=0):
    require(isinstance(body, str) and 8 <= len(body.strip()) <= 300, "Usá entre 8 y 300 caracteres.")
    now = datetime.now(timezone.utc).isoformat()
    if key:
        row = state["events"].get(key, {})
        require(row.get("kind") == "goal" and row.get("source") == "mirror", "Objetivo inexistente.")
        require(row["revision"] == revision, "El objetivo cambió. Volvé a abrirlo antes de editar.")
        if row["text"] == body.strip():
            return key
        row["previous"].append({k: row[k] for k in ("at", "text", "revision")})
        row.update(text=body.strip(), at=now, revision=revision + 1)
    else:
        row = event("mirror", "goal", "goals", str(uuid4()), "user", now, body)
        row.update(previous=[], revision=1)
        state["events"][row["id"]] = row
    state["insight"] = None
    return row["id"]
