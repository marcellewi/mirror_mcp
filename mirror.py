"""Mirror local CLI and scheduled processing."""
import argparse
import json
import sqlite3
import sys
import time
import zipfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

from cryptography.exceptions import InvalidTag
from formats import MirrorError, PROVIDERS, instant, require
from intake import ingest
from inbox import KINDS, configure_inbox, scan, summary
from reflection import reflect
from vault import Vault


def options():
    p = argparse.ArgumentParser(description="Mirror · reflexión local")
    p.add_argument("--profile", default="personal")
    commands = p.add_subparsers(dest="cmd", required=True)
    for name in ("init", "list", "show", "status", "sources", "stdio"):
        commands.add_parser(name)
    for name in ("worker", "desk"):
        sub = commands.add_parser(name)
        sub.add_argument("--interval", type=int, default=15)
    for name in ("inbox-on", "inbox-off"):
        sub = commands.add_parser(name)
        sub.add_argument("kind", choices=KINDS)
    sub = commands.add_parser("scan")
    sub.add_argument("--retry", action="store_true")
    for name in ("grant", "revoke"):
        sub = commands.add_parser(name)
        sub.add_argument("provider", choices=PROVIDERS)
    sub = commands.add_parser("import")
    sub.add_argument("kind", choices=(*PROVIDERS, "chatgpt-memory", "claude-memory", "selection", "legacy"))
    sub.add_argument("file", type=Path)
    sub.add_argument("--consent", required=True, action="store_true")
    sub = commands.add_parser("capture")
    sub.add_argument("provider", choices=PROVIDERS)
    sub.add_argument("--thread", required=True)
    sub.add_argument("--message")
    sub.add_argument("--at", help="Fecha del mensaje con zona horaria")
    sub.add_argument("--own-words", action="store_true", required=True)
    sub.add_argument("--consent", action="store_true", required=True)
    sub = commands.add_parser("schedule")
    group = sub.add_mutually_exclusive_group(required=True)
    group.add_argument("--hours", type=int)
    group.add_argument("--off", action="store_true")
    sub.add_argument("--start", help="Primera ejecución, ISO 8601 con zona")
    sub = commands.add_parser("tick")
    sub.add_argument("--at", help="Reloj reproducible para pruebas")
    sub = commands.add_parser("delete")
    sub.add_argument("id")
    sub.add_argument("--confirm", action="store_true", required=True)
    commands.add_parser("erase").add_argument("--confirm", action="store_true", required=True)
    return p.parse_args()


def tick(vault, now):
    with vault.transaction(write=True) as state:
        cfg = state["schedule"]
        if not cfg:
            return {"status": "disabled"}
        if datetime.fromisoformat(cfg["next"]) > now:
            return {"status": "not_due"}
        result = reflect(state["events"].values(), now)
        changed = result != state["insight"]
        state["insight"] = result
        cfg["next"] = (now + timedelta(hours=cfg["hours"])).isoformat()
        cfg["last"] = now.isoformat()
        cfg["status"] = "abstained" if result is None else "generated" if changed else "unchanged"
        state["last_run"] = {"at": cfg["last"], "status": cfg["status"]}
        return {"status": cfg["status"], "next": cfg["next"]}


def cycle(vault):
    scan(vault)
    return tick(vault, datetime.now(timezone.utc))


def run(a):
    if a.cmd == "stdio":
        from probe import stdio
        return stdio()
    if a.cmd == "sources":
        return json.loads(Path(__file__).with_name("sources.json").read_text())
    v = Vault(a.profile)
    if a.cmd in ("worker", "desk"):
        require(1 <= a.interval <= 3600, "Intervalo entre 1 y 3600 segundos.")
    if a.cmd == "desk":
        from desk import serve
        return serve(v, a.interval)
    if a.cmd in ("inbox-on", "inbox-off"):
        return configure_inbox(v, a.kind, a.cmd == "inbox-on")
    if a.cmd == "scan":
        return scan(v, retry=a.retry)
    if a.cmd == "init":
        v.init()
        return {"initialized": a.profile}
    if a.cmd == "erase":
        v.erase()
        return {"erased": a.profile}
    if a.cmd in ("capture", "import"):
        return ingest(v, a)
    if a.cmd == "tick":
        return tick(v, datetime.fromisoformat(instant(a.at)) if a.at else datetime.now(timezone.utc))
    if a.cmd == "worker":
        while True:
            cycle(v)
            time.sleep(a.interval)
    with v.transaction(write=a.cmd in ("grant", "revoke", "delete", "schedule")) as state:
        if a.cmd in ("grant", "revoke"):
            grants = set(state["grants"])
            (grants.add if a.cmd == "grant" else grants.discard)(a.provider)
            state["grants"] = sorted(grants)
            return {"enabled_for_selection": state["grants"]}
        if a.cmd == "delete":
            require(a.id in state["events"], "No existe ese ID en este perfil.")
            del state["events"][a.id]
            state.setdefault("deleted", []).append(a.id)
            state["insight"] = None
            return {"deleted": a.id}
        if a.cmd == "schedule":
            if a.off:
                state["schedule"] = None
            else:
                require(1 <= a.hours <= 8760, "Intervalo entre 1 y 8760 horas.")
                now = datetime.now(timezone.utc)
                start = instant(a.start) if a.start else (now + timedelta(hours=a.hours)).isoformat()
                state["schedule"] = {"hours": a.hours, "next": start}
        if a.cmd == "show":
            return {"insight": state["insight"]}
        if a.cmd == "list":
            return sorted(state["events"].values(), key=lambda e: (e["at"] or "", e["id"]))
        return summary(state)


if __name__ == "__main__":
    try:
        output = run(options())
        if output is not None:
            print(json.dumps(output, ensure_ascii=False, indent=2))
    except KeyboardInterrupt:
        sys.exit(130)
    except MirrorError as error:
        sys.exit(f"Mirror: {error}")
    except FileNotFoundError:
        sys.exit("Mirror: falta el archivo de entrada, la bóveda o su clave. Para un perfil nuevo usá init.")
    except InvalidTag:
        sys.exit("Mirror: clave incorrecta o bóveda alterada.")
    except (ValueError, OSError, KeyError, TypeError, AttributeError, OverflowError, sqlite3.Error, zipfile.BadZipFile, RecursionError):
        # Never echo arbitrary input fields, filenames, private text or tracebacks to service logs.
        sys.exit("Mirror: operación rechazada. Revisá perfil, permiso, formato, fecha y límites en README.md.")
